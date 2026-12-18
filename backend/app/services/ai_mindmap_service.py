"""
Serviço de Geração de Mapas Mentais Interativos com IA a partir de Transcrições de Aulas.
Gera diagramas em Mermaid.js integrados em páginas HTML autônomas com visual Dark Premium Neon.
Salva o arquivo como anexo da aula (LessonAttachment) acessível em nova aba pelos alunos.
"""
import os
import re
import json
import uuid
import asyncio
from typing import Dict, Any, Optional, List
import httpx
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.core.logger import logger
from app.core.config import settings
from app.models.course import Lesson, LessonVideo, LessonTranscription, LessonAttachment, Course, Module
from app.services.ai_transcription_service import get_openai_api_key, CHAT_COMPLETIONS_ENDPOINT
from app.services.storage import upload_media_file

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ATTACHMENTS_DIR = os.path.join(BASE_DIR, "uploads", "attachments")
os.makedirs(ATTACHMENTS_DIR, exist_ok=True)


MINDMAP_SYSTEM_PROMPT = """Você é um arquiteto pedagógico especialista em síntese visual e design instrucional.
Sua missão é transformar a transcrição de uma aula em um Mapa Mental rico, didático e visual usando a sintaxe Mermaid.js.

Regras obrigatórias de formatação:
1. Comece SEMPRE com: flowchart TD
2. O nó central DEVE ser o tema/título da aula: Central(["🧠 Título Central"])
3. Crie de 4 a 5 ramos principais (pilares conceituais da aula) saindo de Central: Central --> P1["Pilar 1"], Central --> P2["Pilar 2"], etc.
4. Para cada pilar principal, adicione de 2 a 4 subnós empilhados VERTICALMENTE em coluna abaixo do pilar (ligue o pilar ao 1º subnó e encadeie os subnós seguintes entre si sem seta usando `---`, exemplo: `P1 --> P1_A["Sub 1"]`, `P1_A --- P1_B["Sub 2"]`, `P1_B --- P1_C["Sub 3"]`). Isso evita que o mapa fique largo demais na horizontal.
5. Mantenha textos curtos (3 a 6 palavras por nó) para leitura rápida.
6. Use sintaxe Mermaid 100% válida:
   - Sempre coloque os textos dos nós entre aspas duplas, exemplo: id["Texto Aqui"]
   - Nunca use caracteres como parênteses ou colchetes dentro do texto sem aspas duplas.
   - IDs de nós simples: ex. T1, T2, P1_A, P2_B, etc. (as cores dos ramos são aplicadas automaticamente).
7. Retorne estritamente um JSON com a seguinte estrutura:
{
  "mermaid_code": "flowchart TD\\n  ...",
  "central_theme": "Título curto",
  "summary_points": [
    {"topic": "Nome do Tópico 1", "description": "Breve explicação em 1-2 frases do conceito."},
    {"topic": "Nome do Tópico 2", "description": "Breve explicação em 1-2 frases do conceito."}
  ],
  "node_explanations": {
    "Central": "Resumo geral do tema central da aula em 2 frases.",
    "P1": "Explicação clara de 1-2 frases sobre o Pilar 1.",
    "P1_A": "Explicação prática de 1-2 frases sobre o subtópico P1_A."
  }
}
Não inclua crases markdown adicionais antes ou depois do JSON."""


from app.services.ai_mindmap_html import (  # noqa: F401
    _BRANCH_PALETTE,
    _decorate_mermaid_branches,
    generate_dark_premium_html,
)


class AiMindmapService:
    async def request_mindmap_structure_from_ai(self, lesson_title: str, full_transcript: str) -> Dict[str, Any]:
        """Envia o texto da transcrição para a OpenAI e recebe o código Mermaid estruturado."""
        api_key = get_openai_api_key()
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }

        # Trunca transcrição se for excessivamente longa (limite de contexto seguro ~40k chars)
        transcript_sample = full_transcript[:35000]

        user_content = (
            f"Aula: {lesson_title}\n\n"
            f"Transcrição Integral:\n{transcript_sample}\n\n"
            f"Gere o mapa mental em Mermaid com os pilares conceituais, subtópicos e o JSON estruturado."
        )

        payload = {
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "system", "content": MINDMAP_SYSTEM_PROMPT},
                {"role": "user", "content": user_content}
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.3,
            "max_tokens": 2500
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            res = await client.post(CHAT_COMPLETIONS_ENDPOINT, headers=headers, json=payload)
            if res.status_code != 200:
                logger.error(f"[AI Mindmap] Falha na OpenAI: {res.status_code} - {res.text}")
                msg = "Falha ao comunicar com a inteligência artificial para estruturação do mapa mental."
                try:
                    err_json = res.json()
                    err_msg = err_json.get("error", {}).get("message", res.text)
                    code = err_json.get("error", {}).get("code")
                    if code == "credit_balance_exhausted" or "no credits remaining" in err_msg.lower() or "insufficient_quota" in res.text.lower():
                        msg = "Saldo de créditos da OpenAI esgotado. Recarregue seus créditos na OpenAI (https://platform.openai.com) para gerar mapas mentais com IA."
                    else:
                        msg = f"Erro na API da OpenAI: {err_msg}"
                except Exception:
                    msg = f"Erro na API da OpenAI: {res.text[:150]}"

                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=msg
                )
            data = res.json()
            content = data["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            return parsed

    async def generate_mindmap_for_lesson(
        self,
        lesson_id: int,
        db: Session,
        allow_overwrite: bool = False,
        video_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Gera o mapa mental em HTML e anexa aos materiais complementares da aula (ou parte específica)."""
        lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
        if not lesson:
            raise HTTPException(status_code=404, detail="Aula não encontrada.")

        active_part = None
        if video_id is not None:
            lesson_videos = (
                db.query(LessonVideo)
                .filter(LessonVideo.lesson_id == lesson_id)
                .order_by(LessonVideo.order_index.asc(), LessonVideo.id.asc())
                .all()
            )
            active_part = next((v for v in lesson_videos if v.id == video_id), None)
            if active_part is None:
                raise HTTPException(status_code=404, detail="Parte da aula não encontrada.")

        transcript_text = ""
        if active_part is not None and (active_part.transcript_text or "").strip():
            transcript_text = active_part.transcript_text.strip()
        else:
            transcription = db.query(LessonTranscription).filter(
                LessonTranscription.lesson_id == lesson_id
            ).first()
            if transcription and (transcription.full_transcript or "").strip():
                transcript_text = transcription.full_transcript.strip()

        lesson_title = (
            active_part.title.strip()
            if (active_part is not None and active_part.title and active_part.title.strip())
            else (lesson.title or "Aula")
        )

        if not transcript_text:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"A aula '{lesson_title}' ainda não possui transcrição de áudio. Por favor, processe a transcrição primeiro."
            )

        module = db.query(Module).filter(Module.id == lesson.module_id).first()
        course = db.query(Course).filter(Course.id == module.course_id).first() if module else None

        course_title = course.title if course else "Curso"
        module_title = module.title if module else "Módulo"

        existing_query = db.query(LessonAttachment).filter(
            LessonAttachment.lesson_id == lesson_id,
            LessonAttachment.title.ilike("%Mapa Mental%")
        )
        if video_id is not None:
            existing_query = existing_query.filter(LessonAttachment.video_id == video_id)
        existing_check = existing_query.first()
        if existing_check and not allow_overwrite:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Esta parte da aula já possui um Mapa Mental gerado. Exclua o mapa atual para gerar um novo."
                if video_id is not None
                else "Esta aula já possui um Mapa Mental gerado. Exclua o mapa atual para gerar um novo."
            )

        logger.info(f"[AI Mindmap] Gerando mapa mental para aula #{lesson_id} (video_id={video_id}, {lesson_title})...")

        # 1. Obter estrutura da IA
        ai_data = await self.request_mindmap_structure_from_ai(lesson_title, transcript_text)
        mermaid_code = ai_data.get("mermaid_code", "flowchart TD\n  A[\"Aula\"]")
        summary_points = ai_data.get("summary_points", [])
        node_explanations = ai_data.get("node_explanations", {})

        # 2. Compilar HTML Dark Premium Neon
        html_content = generate_dark_premium_html(
            course_title=course_title,
            module_title=module_title,
            lesson_title=lesson_title,
            mermaid_code=mermaid_code,
            summary_points=summary_points,
            node_explanations=node_explanations,
        )

        html_bytes = html_content.encode("utf-8")
        filename = f"mapa_mental_aula_{lesson.id}_{uuid.uuid4().hex[:8]}.html"

        # 3. Armazenar arquivo (B2 ou local)
        uploaded_url = upload_media_file(
            file_bytes=html_bytes,
            filename=filename,
            content_type="text/html",
            folder="AreaDeMembros/attachments/"
        )

        final_url = uploaded_url
        if not final_url:
            local_path = os.path.join(ATTACHMENTS_DIR, filename)
            with open(local_path, "wb") as f:
                f.write(html_bytes)
            final_url = f"/api/v1/courses/attachments/{filename}"

        # 4. Criar ou atualizar anexo em lesson_attachments
        attachment_title = f"🧠 Mapa Mental - {lesson_title}"
        existing_att_query = db.query(LessonAttachment).filter(
            LessonAttachment.lesson_id == lesson_id,
            LessonAttachment.title.ilike("%Mapa Mental%")
        )
        if video_id is not None:
            existing_att_query = existing_att_query.filter(LessonAttachment.video_id == video_id)
        existing_att = existing_att_query.first()

        if existing_att:
            existing_att.title = attachment_title
            existing_att.file_url = final_url
            existing_att.file_type = "html"
            existing_att.file_size_bytes = len(html_bytes)
            existing_att.video_id = video_id
            existing_att.description = "Mapa mental interativo gerado por IA com base na transcrição da aula."
            target_att = existing_att
        else:
            target_att = LessonAttachment(
                lesson_id=lesson_id,
                video_id=video_id,
                title=attachment_title,
                description="Mapa mental interativo gerado por IA com base na transcrição da aula.",
                file_url=final_url,
                file_type="html",
                file_size_bytes=len(html_bytes)
            )
            db.add(target_att)

        db.commit()
        db.refresh(target_att)

        logger.info(f"[AI Mindmap] Sucesso ao gerar mapa mental da aula #{lesson_id} (video_id={video_id}). Anexo ID #{target_att.id}")
        return {
            "success": True,
            "lesson_id": lesson_id,
            "video_id": target_att.video_id,
            "attachment_id": target_att.id,
            "file_url": final_url,
            "title": target_att.title,
            "attachment": {
                "id": target_att.id,
                "lesson_id": target_att.lesson_id,
                "video_id": target_att.video_id,
                "title": target_att.title,
                "description": target_att.description,
                "file_url": target_att.file_url,
                "file_type": target_att.file_type,
                "file_size_bytes": target_att.file_size_bytes,
                "created_at": target_att.created_at.isoformat() if target_att.created_at else None,
            },
        }

    async def generate_mindmaps_for_module(self, module_id: int, course_id: int, db: Session) -> Dict[str, Any]:
        """Varre todas as aulas do módulo com transcrição e gera os mapas mentais."""
        lessons = db.query(Lesson).filter(Lesson.module_id == module_id).order_by(Lesson.order_index).all()
        if not lessons:
            return {"total_lessons": 0, "processed": 0, "skipped": 0, "results": []}

        results = []
        processed = 0
        skipped = 0

        for l in lessons:
            has_transcript = db.query(LessonTranscription).filter(
                LessonTranscription.lesson_id == l.id,
                LessonTranscription.full_transcript != None,
                LessonTranscription.full_transcript != ""
            ).first()

            if not has_transcript:
                skipped += 1
                results.append({"lesson_id": l.id, "title": l.title, "status": "skipped", "reason": "Sem transcrição"})
                continue

            try:
                res = await self.generate_mindmap_for_lesson(l.id, db)
                processed += 1
                results.append({"lesson_id": l.id, "title": l.title, "status": "success", "file_url": res["file_url"]})
            except Exception as exc:
                logger.error(f"[AI Mindmap Module] Erro na aula #{l.id}: {exc}")
                results.append({"lesson_id": l.id, "title": l.title, "status": "error", "error": str(exc)})

        return {
            "module_id": module_id,
            "total_lessons": len(lessons),
            "processed": processed,
            "skipped": skipped,
            "results": results
        }

    async def generate_mindmaps_for_course(self, course_id: int, db: Session) -> Dict[str, Any]:
        """Varre todas as aulas do curso inteiro que tenham transcrição e gera os mapas mentais."""
        modules = db.query(Module).filter(Module.course_id == course_id).order_by(Module.order_index).all()
        total_lessons = 0
        processed = 0
        skipped = 0
        results = []

        for mod in modules:
            mod_res = await self.generate_mindmaps_for_module(mod.id, course_id, db)
            total_lessons += mod_res["total_lessons"]
            processed += mod_res["processed"]
            skipped += mod_res["skipped"]
            results.extend(mod_res["results"])

        return {
            "course_id": course_id,
            "total_lessons": total_lessons,
            "processed": processed,
            "skipped": skipped,
            "results": results
        }


ai_mindmap_service = AiMindmapService()
