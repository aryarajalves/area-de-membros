import json
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc, func

from app.core.ai_security import get_tutor_rate_limit_key
from app.core.database import get_db
from app.core.limiter import limiter
from app.core.logger import logger
from app.models.user import User
from app.models.course import Course, Lesson, LessonVideo, Module
from app.models.tutor_ia import AiTutorSetting, AiTutorMessage, AiKnowledgeChunk, AiTutorSuggestion
from app.api.v1.endpoints.users import get_current_user, require_admin_or_superadmin
from app.schemas.tutor_ia import (
    AiTutorSettingResponse,
    AiTutorSettingUpdate,
    AiTutorStatusResponse,
    AiTutorChatRequest,
    AiTutorChatResponse,
    AiTutorMessageResponse,
    StudentAiTutorUpdate,
    HotmartSubscriptionWebhookPayload,
    BatchIndexLessonsRequest,
    SuggestedQuestionsResponse,
    AiTutorFeedbackRequest,
    AiTutorSuggestionCreate,
    AiTutorSuggestionUpdate,
    AiTutorSuggestionResponse,
    RagSimulateSearchRequest,
    QaChunkUpdateRequest,
)
from app.services.ai_tutor_service import (
    get_or_create_tutor_settings,
    get_student_tutor_quota,
    generate_tutor_response,
    generate_tutor_response_stream,
    DEFAULT_SYSTEM_PROMPT,
)

router = APIRouter(prefix="/tutor-ia", tags=["Tutor IA Interativo"])


@router.get("/status", response_model=AiTutorStatusResponse)
def get_tutor_status(
    course_id: Optional[int] = Query(None),
    lesson_id: Optional[int] = Query(None),
    video_id: Optional[int] = Query(None, ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retorna o status de cota, perguntas restantes e dados de assinatura do aluno logado."""
    quota = get_student_tutor_quota(db, current_user)
    if lesson_id is not None:
        from app.models.course import LessonTranscription, LessonVideo
        from app.services.course_superadmin_audit import compute_lesson_rag_status

        chunk_query = db.query(func.count(AiKnowledgeChunk.id), func.max(AiKnowledgeChunk.updated_at)).filter(
            AiKnowledgeChunk.lesson_id == lesson_id
        )
        if video_id is not None:
            chunk_query = chunk_query.filter(AiKnowledgeChunk.video_id == video_id)
        chunks_cnt, latest_chunk_at = chunk_query.first() or (0, None)
        chunks_cnt = int(chunks_cnt or 0)
        qa_query = db.query(func.count(AiKnowledgeChunk.id)).filter(
            AiKnowledgeChunk.lesson_id == lesson_id,
            AiKnowledgeChunk.chunk_type == "qa_pair",
        )
        if video_id is not None:
            qa_query = qa_query.filter(AiKnowledgeChunk.video_id == video_id)
        qa_cnt = int(qa_query.scalar() or 0)
        videos = db.query(LessonVideo).filter(LessonVideo.lesson_id == lesson_id).all()
        tr = db.query(LessonTranscription).filter(LessonTranscription.lesson_id == lesson_id).first()
        rag_info = compute_lesson_rag_status(videos, tr, chunks_cnt, latest_chunk_at)

        quota["lesson_rag_chunks_count"] = chunks_cnt
        quota["lesson_rag_qa_count"] = qa_cnt
        quota["lesson_rag_indexed"] = chunks_cnt > 0 if video_id is not None else rag_info["rag_indexed"]
        quota["lesson_rag_status"] = ("indexed" if chunks_cnt > 0 else "pending") if video_id is not None else rag_info["rag_status"]
        quota["lesson_parts_count"] = rag_info["parts_count"]
        quota["lesson_rag_indexed_parts"] = rag_info["indexed_parts_count"]
    return AiTutorStatusResponse(**quota)


@router.post("/chat", response_model=AiTutorChatResponse)
@limiter.limit("15/minute", key_func=get_tutor_rate_limit_key)
async def send_message_to_tutor(
    request: Request,
    payload: AiTutorChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Envia uma dúvida para o Tutor IA e recebe a resposta contextualizada com minutagem e busca em aulas."""
    result = await generate_tutor_response(
        db=db,
        user=current_user,
        course_id=payload.course_id,
        lesson_id=payload.lesson_id,
        user_message=payload.message,
        image_url=payload.image_url,
        video_id=payload.video_id,
    )
    return AiTutorChatResponse(**result)


@router.post("/chat/stream")
@limiter.limit("15/minute", key_func=get_tutor_rate_limit_key)
async def send_message_to_tutor_stream(
    request: Request,
    payload: AiTutorChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Envia uma dúvida para o Tutor IA e transmite a resposta em tempo real via Server-Sent Events (SSE).
    """
    settings = get_or_create_tutor_settings(db)
    is_manager = current_user.role in ["superadmin", "admin"]
    access_mode = getattr(settings, "access_mode", "public") or "public"

    if not settings.is_enabled or access_mode == "disabled":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="O Tutor IA está temporariamente desativado no momento."
        )

    if access_mode == "private_team" and not is_manager:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="O Tutor IA está em acesso restrito à equipe no momento."
        )

    if access_mode == "maintenance" and not is_manager:
        m_msg = getattr(settings, "maintenance_message", None) or "O Tutor IA está temporariamente em manutenção para melhorias pedagógicas. O envio de dúvidas voltará a funcionar em breve!"
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=m_msg
        )

    generator = generate_tutor_response_stream(
        db=db,
        user=current_user,
        course_id=payload.course_id,
        lesson_id=payload.lesson_id,
        user_message=payload.message,
        image_url=payload.image_url,
        video_id=payload.video_id,
    )
    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@router.get("/history", response_model=List[AiTutorMessageResponse])
def get_chat_history(
    course_id: int = Query(...),
    lesson_id: Optional[int] = Query(None),
    video_id: Optional[int] = Query(None, ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retorna o histórico de conversas do aluno naquele curso e opcionalmente filtrado pela aula/parte."""
    query = db.query(AiTutorMessage).filter(
        AiTutorMessage.user_id == current_user.id,
        AiTutorMessage.course_id == course_id
    )
    if lesson_id:
        query = query.filter(AiTutorMessage.lesson_id == lesson_id)
    if video_id is not None:
        query = query.filter(AiTutorMessage.video_id == video_id)

    messages = query.order_by(AiTutorMessage.created_at.asc()).limit(50).all()

    response = []
    for m in messages:
        rel = None
        if m.related_lessons_json:
            try:
                rel = json.loads(m.related_lessons_json)
            except Exception:
                rel = None
        response.append(AiTutorMessageResponse(
            id=m.id,
            role=m.role,
            content=m.content,
            image_url=getattr(m, "image_url", None),
            course_id=m.course_id,
            lesson_id=m.lesson_id,
            video_id=getattr(m, "video_id", None),
            cost_brl=m.cost_brl,
            related_lessons=rel,
            feedback_rating=m.feedback_rating,
            feedback_text=m.feedback_text,
            created_at=m.created_at.isoformat()
        ))
    return response


@router.post("/messages/{message_id}/feedback")
def submit_message_feedback(
    message_id: int,
    payload: AiTutorFeedbackRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Registra avaliação (Like / Dislike) e justificativa opcional do aluno para uma resposta do Tutor IA.
    """
    message = db.query(AiTutorMessage).filter(AiTutorMessage.id == message_id).first()
    if not message:
        raise HTTPException(status_code=404, detail="Mensagem não encontrada.")

    # Apenas o autor da conversa ou administrador pode avaliar
    if message.user_id != current_user.id and current_user.role not in ["superadmin", "admin"]:
        raise HTTPException(status_code=403, detail="Você não tem permissão para avaliar esta mensagem.")

    if message.role != "assistant":
        raise HTTPException(status_code=400, detail="Apenas respostas do assistente podem receber avaliação.")

    if payload.rating is None:
        message.feedback_rating = None
        message.feedback_text = None
        message.feedback_at = None
        db.commit()
        logger.info(
            f"[TUTOR IA FEEDBACK] Feedback removido da mensagem #{message_id} pelo usuário #{current_user.id}."
        )
        return {
            "status": "removed",
            "message_id": message_id,
            "rating": None,
            "feedback_text": None,
        }

    message.feedback_rating = payload.rating
    message.feedback_text = payload.feedback_text.strip() if payload.feedback_text else None
    message.feedback_at = datetime.now(timezone.utc)
    db.commit()

    logger.info(
        f"[TUTOR IA FEEDBACK] Mensagem #{message_id} avaliada como '{payload.rating}' pelo usuário #{current_user.id} "
        f"(Justificativa: {message.feedback_text[:60] if message.feedback_text else 'Nenhuma'})"
    )

    return {
        "status": "success",
        "message_id": message.id,
        "rating": message.feedback_rating,
        "feedback_text": message.feedback_text
    }


@router.delete("/history")
def clear_chat_history(
    course_id: int = Query(...),
    lesson_id: Optional[int] = Query(None),
    video_id: Optional[int] = Query(None, ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Limpa o histórico de conversas do aluno daquela aula/parte ou curso."""
    query = db.query(AiTutorMessage).filter(
        AiTutorMessage.user_id == current_user.id,
        AiTutorMessage.course_id == course_id
    )
    if lesson_id:
        query = query.filter(AiTutorMessage.lesson_id == lesson_id)
    if video_id is not None:
        query = query.filter(AiTutorMessage.video_id == video_id)
    deleted_count = query.delete(synchronize_session=False)
    db.commit()
    return {"status": "success", "deleted_count": deleted_count}


@router.get("/suggested-questions", response_model=SuggestedQuestionsResponse)
def get_suggested_questions(
    course_id: int = Query(...),
    lesson_id: Optional[int] = Query(None),
    video_id: Optional[int] = Query(None, ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Retorna 3 a 5 perguntas sugeridas inteligentes para a aula (baseadas no Q&A gerado pela IA)
    ou perguntas gerais sobre o curso caso nenhuma aula específica esteja selecionada.
    """
    if lesson_id:
        qa_query = db.query(AiKnowledgeChunk).filter(
            AiKnowledgeChunk.lesson_id == lesson_id,
            AiKnowledgeChunk.chunk_type == "qa_pair",
            AiKnowledgeChunk.question_text.isnot(None)
        )
        if video_id is not None:
            lesson_videos = (
                db.query(LessonVideo.id)
                .filter(LessonVideo.lesson_id == lesson_id)
                .order_by(LessonVideo.order_index.asc(), LessonVideo.id.asc())
                .all()
            )
            is_first_part = not lesson_videos or lesson_videos[0][0] == video_id
            if is_first_part:
                qa_query = qa_query.filter(
                    (AiKnowledgeChunk.video_id == video_id) | (AiKnowledgeChunk.video_id.is_(None))
                )
            else:
                qa_query = qa_query.filter(AiKnowledgeChunk.video_id == video_id)

        # 1. Tenta buscar as perguntas sintéticas (Q&A) geradas para esta aula/parte específica
        qa_chunks = (
            qa_query
            .order_by(AiKnowledgeChunk.chunk_index.asc())
            .limit(5)
            .all()
        )
        questions = [c.question_text.strip() for c in qa_chunks if c.question_text and c.question_text.strip()]
        if questions:
            return SuggestedQuestionsResponse(
                lesson_id=lesson_id,
                questions=questions,
                has_custom_qa=True
            )

        # 2. Se a aula ainda não foi indexada com Q&A, não exibe perguntas genéricas
        return SuggestedQuestionsResponse(
            lesson_id=lesson_id,
            questions=[],
            has_custom_qa=False
        )

    # Escopo do curso geral (Drawer 'all')
    course = db.query(Course).filter(Course.id == course_id).first()
    course_title = course.title.strip() if course and course.title else "este treinamento"
    course_questions = [
        f"Quantos módulos e aulas tem o curso '{course_title}'?",
        "Qual é a carga horária e duração total deste treinamento?",
        "Qual a melhor ordem e cronograma para eu estudar este curso?",
        "O que vou ser capaz de fazer ao concluir todas as aulas?"
    ]
    return SuggestedQuestionsResponse(
        lesson_id=None,
        questions=course_questions,
        has_custom_qa=False
    )


# =========================================================================
# ENDPOINTS ADMINISTRATIVOS (Superadmin e Admin)
# =========================================================================

@router.get("/knowledge-base")
def get_admin_knowledge_base(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin),
):
    """Retorna métricas e lista de todas as aulas com status de indexação vetorial no RAG."""
    from app.services.ai_rag_service import get_knowledge_base_overview
    return get_knowledge_base_overview(db)


@router.get("/knowledge-base/lessons/{lesson_id}/chunks")
def get_lesson_chunks(
    lesson_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin),
):
    """Retorna todos os fragmentos e minutagens indexados de uma aula específica."""
    from app.models.tutor_ia import AiKnowledgeChunk
    from app.services.ai_rag_service import seconds_to_time
    chunks = db.query(AiKnowledgeChunk).filter(
        AiKnowledgeChunk.lesson_id == lesson_id
    ).order_by(AiKnowledgeChunk.chunk_index).all()

    return [
        {
            "id": c.id,
            "chunk_index": c.chunk_index,
            "chunk_type": getattr(c, "chunk_type", "transcript") or "transcript",
            "question_text": getattr(c, "question_text", None),
            "answer_text": getattr(c, "answer_text", None),
            "content": c.content,
            "start_time_seconds": c.start_time_seconds,
            "end_time_seconds": c.end_time_seconds,
            "start_time_str": seconds_to_time(c.start_time_seconds),
            "end_time_str": seconds_to_time(c.end_time_seconds),
            "token_count": c.token_count,
            "created_at": c.created_at.isoformat() if c.created_at else None
        }
        for c in chunks
    ]


@router.post("/knowledge-base/lessons/{lesson_id}/index")
async def trigger_lesson_indexing(
    lesson_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin),
):
    """Força a indexação ou re-indexação vetorial de uma aula no RAG."""
    from app.services.ai_rag_service import index_lesson_rag
    res = await index_lesson_rag(db, lesson_id)
    if res.get("status") == "error":
        raise HTTPException(status_code=400, detail=res.get("message", "Falha ao indexar aula"))
    return res


@router.post("/knowledge-base/lessons/{lesson_id}/generate-qa")
async def trigger_generate_lesson_qa(
    lesson_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin),
):
    """Gera ou re-gera exclusivamente os 5 pares pedagógicos de Perguntas e Respostas via IA."""
    from app.services.ai_rag_service import generate_and_save_lesson_qa
    res = await generate_and_save_lesson_qa(db, lesson_id)
    if res.get("status") == "error":
        raise HTTPException(status_code=400, detail=res.get("message", "Falha ao gerar perguntas e respostas"))
    return res


@router.put("/knowledge-base/chunks/{chunk_id}/qa")
async def update_qa_chunk_and_reembed(
    chunk_id: int,
    payload: QaChunkUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin),
):
    """Edita um par de Pergunta & Resposta (Q&A) e regenera seu vetor no banco vetorial."""
    from app.services.ai_rag_service import update_and_reembed_qa_chunk
    res = await update_and_reembed_qa_chunk(db, chunk_id, payload.question_text, payload.answer_text)
    if res.get("status") == "not_found":
        raise HTTPException(status_code=404, detail=res.get("message", "Fragmento não encontrado"))
    if res.get("status") == "error":
        raise HTTPException(status_code=400, detail=res.get("message", "Falha ao atualizar Q&A no banco vetorial"))
    return res


@router.post("/knowledge-base/batch-index")
async def trigger_batch_lessons_indexing(
    payload: BatchIndexLessonsRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin),
):
    """Executa a indexação vetorial sob demanda de uma lista específica de aulas."""
    from app.services.ai_rag_service import batch_index_lessons_rag
    return await batch_index_lessons_rag(db, payload.lesson_ids)


@router.post("/knowledge-base/index-all")
async def trigger_index_all_lessons(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin),
):
    """Executa a indexação vetorial em lote de todas as aulas com transcrição no sistema."""
    from app.services.ai_rag_service import index_all_transcribed_lessons
    return await index_all_transcribed_lessons(db)


@router.post("/knowledge-base/refresh-outdated-qa")
async def refresh_outdated_qa_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin),
):
    """Regenera apenas os 5 Q&As das aulas longas que ainda usam a versão antiga do gerador."""
    from app.services.ai_rag_service import get_knowledge_base_overview, generate_and_save_lesson_qa

    overview = get_knowledge_base_overview(db)
    outdated_lessons = [item for item in overview.get("lessons", []) if item.get("qa_outdated")]
    updated_count = 0
    errors = []

    for item in outdated_lessons:
        lid = item["lesson_id"]
        try:
            res = await generate_and_save_lesson_qa(db, lid)
            if res.get("status") == "success":
                updated_count += 1
            else:
                errors.append({"lesson_id": lid, "detail": res.get("message", "Erro desconhecido")})
        except Exception as exc:
            logger.error(f"[RAG Q&A REFRESH] Erro ao atualizar Q&A da aula {lid}: {exc}")
            errors.append({"lesson_id": lid, "detail": str(exc)})

    return {
        "status": "success",
        "total_outdated": len(outdated_lessons),
        "updated_count": updated_count,
        "errors": errors,
        "message": f"{updated_count} aula(s) tiveram os Q&As atualizados com cobertura completa.",
    }


@router.post("/knowledge-base/simulate-search")
async def simulate_rag_search(
    payload: RagSimulateSearchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin),
):
    """Simulador para o administrador testar a busca semântica vetorial e ver os chunks retornados."""
    query = payload.query.strip()
    if not query:
        raise HTTPException(status_code=400, detail="O termo de busca é obrigatório.")

    course_id = payload.course_id
    from app.services.ai_rag_service import search_rag_chunks
    from app.models.course import Course

    if course_id:
        permitted_ids = [course_id]
    else:
        permitted_ids = [c[0] for c in db.query(Course.id).all()]

    results = await search_rag_chunks(
        db=db,
        query_text=query,
        permitted_course_ids=permitted_ids,
        limit=6,
        min_similarity=0.1
    )
    return {"query": query, "results": results}


