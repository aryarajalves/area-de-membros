import os
import uuid
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Request, status
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import desc

from app.core.database import get_db
from app.core.file_validation import validate_file_magic_bytes
from app.core.limiter import limiter
from app.core.logger import logger
from app.models.user import User
from app.models.community_feed import (
    CommunityPost,
    CommunityPostPollVote,
    CommunityPostReport,
)
from app.schemas.community_feed import (
    PollVoteIn,
    PostReportIn,
    PostReportOut,
    CommunityPostOut,
    FollowToggleOut,
    FollowUserItem,
    PaginatedFollowUsersResponse,
    PostInsightsOut,
)
from app.services.gamification_service import award_points
from app.services.community_feed_service import format_post
from app.services.community_follow_service import (
    require_community_manager,
    toggle_follow_user,
    get_user_followers,
    get_user_following,
)
from app.services.community_insights_service import record_post_view, get_post_insights

router = APIRouter()

COMMUNITY_UPLOAD_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "..",
    "uploads",
    "community"
)
os.makedirs(COMMUNITY_UPLOAD_DIR, exist_ok=True)


@router.post("/feed/{post_id}/poll/vote", response_model=CommunityPostOut, summary="Votar em Enquete", description="Registra o voto do aluno em uma opção da enquete de um post.")
@limiter.limit("30/minute")
def vote_poll(
    request: Request,
    post_id: int,
    data: PollVoteIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_community_manager),
):
    """
    Registra o voto do aluno em uma opção da enquete de um post.
    """
    post = db.query(CommunityPost).filter(CommunityPost.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Publicação não encontrada.")

    if not post.poll_question or not post.poll_options:
        raise HTTPException(status_code=400, detail="Esta publicação não possui uma enquete ativa.")

    # Validar se a opção existe
    valid_option_ids = []
    if isinstance(post.poll_options, list):
        for opt in post.poll_options:
            if isinstance(opt, dict) and "id" in opt:
                valid_option_ids.append(opt["id"])

    if valid_option_ids and data.option_id not in valid_option_ids:
        raise HTTPException(status_code=400, detail="Opção de enquete inválida.")

    # Verificar se já votou
    existing_vote = (
        db.query(CommunityPostPollVote)
        .filter(CommunityPostPollVote.post_id == post_id, CommunityPostPollVote.user_id == current_user.id)
        .first()
    )
    if existing_vote:
        raise HTTPException(status_code=400, detail="Você já votou nesta enquete.")

    new_vote = CommunityPostPollVote(
        post_id=post_id,
        user_id=current_user.id,
        option_id=data.option_id,
    )
    db.add(new_vote)
    db.commit()

    # Gamificação: pontua aluno por interagir na enquete (+2 XP)
    if current_user.role == "aluno":
        try:
            award_points(db, current_user, "community_poll_vote", post.id)
        except Exception as e:
            logger.warning(f"Erro ao atribuir pontos de enquete: {e}")

    # Retorna o post atualizado com novas porcentagens
    updated_post = (
        db.query(CommunityPost)
        .options(
            joinedload(CommunityPost.user),
            joinedload(CommunityPost.course),
            joinedload(CommunityPost.likes),
            joinedload(CommunityPost.bookmarks),
            joinedload(CommunityPost.poll_votes),
        )
        .filter(CommunityPost.id == post_id)
        .first()
    )
    return format_post(updated_post, current_user.id)


@router.post("/feed/{post_id}/report", response_model=PostReportOut, summary="Denunciar Publicação", description="Registra uma denúncia de postagem para moderação da equipe.")
@limiter.limit("20/minute")
def report_post(
    request: Request,
    post_id: int,
    data: PostReportIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_community_manager),
):
    """
    Registra uma denúncia de postagem para moderação da equipe.
    """
    post = db.query(CommunityPost).filter(CommunityPost.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Publicação não encontrada.")

    # Verificar se já denunciou
    existing = (
        db.query(CommunityPostReport)
        .filter(CommunityPostReport.post_id == post_id, CommunityPostReport.reporter_id == current_user.id)
        .first()
    )
    if existing:
        return PostReportOut(
            id=existing.id,
            post_id=existing.post_id,
            reporter_id=existing.reporter_id,
            reporter_name=current_user.name,
            reason=existing.reason,
            description=existing.description,
            status=existing.status,
            post_content_snippet=post.content[:100] if post.content else "",
            created_at=existing.created_at,
            message="Sua denúncia já está sob análise da nossa moderação.",
        )

    report = CommunityPostReport(
        post_id=post_id,
        reporter_id=current_user.id,
        reason=data.reason,
        description=data.description,
        status="pending",
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    logger.info(f"[FEED] Denúncia registrada id={report.id} no post={post_id} por user={current_user.id} motivo={data.reason}")

    return PostReportOut(
        id=report.id,
        post_id=report.post_id,
        reporter_id=report.reporter_id,
        reporter_name=current_user.name,
        reason=report.reason,
        description=report.description,
        status=report.status,
        post_content_snippet=post.content[:100] if post.content else "",
        created_at=report.created_at,
        message="Denúncia enviada com sucesso. A moderação irá analisar o conteúdo.",
    )


@router.get("/feed/admin/reports", summary="Listar Denúncias do Feed (Admin)", description="Lista as publicações denunciadas para análise da equipe de moderação com paginação no banco.")
@limiter.limit("30/minute")
def list_reports(
    request: Request,
    status_filter: Optional[str] = Query("pending", alias="status", description="'pending', 'resolved', 'dismissed', 'all'"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_community_manager),
):
    """
    Lista publicações denunciadas para análise da equipe de moderação de forma paginada.
    """
    if current_user.role not in ["admin", "superadmin"]:
        raise HTTPException(status_code=403, detail="Acesso exclusivo para administradores.")

    base_query = db.query(CommunityPostReport)
    if status_filter and status_filter != "all":
        base_query = base_query.filter(CommunityPostReport.status == status_filter)

    total = base_query.count()
    total_pages = max(1, (total + limit - 1) // limit)
    reports = (
        base_query.options(
            joinedload(CommunityPostReport.post).joinedload(CommunityPost.user),
            joinedload(CommunityPostReport.reporter),
        )
        .order_by(desc(CommunityPostReport.created_at), desc(CommunityPostReport.id))
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    items = []
    for r in reports:
        items.append({
            "id": r.id,
            "post_id": r.post_id,
            "post_author_id": r.post.user_id if r.post else None,
            "reason": r.reason,
            "description": r.description,
            "status": r.status,
            "created_at": r.created_at,
            "reporter_name": r.reporter.name if r.reporter else "Desconhecido",
            "reporter_email": r.reporter.email if r.reporter else None,
            "post_content": r.post.content if r.post else "[Post removido]",
            "post_author_name": r.post.user.name if (r.post and r.post.user) else None,
        })

    return {
        "items": items,
        "reports": items,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
    }


@router.put("/feed/admin/reports/{report_id}", summary="Moderar Denúncia (Admin)", description="Resolve, descarta ou remove uma publicação denunciada.")
@limiter.limit("30/minute")
def moderate_report(
    request: Request,
    report_id: int,
    action: str = Query(..., description="'resolve', 'dismiss', 'delete_post'"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_community_manager),
):
    """
    Resolve, descarta ou remove uma publicação denunciada.
    """
    if current_user.role not in ["admin", "superadmin"]:
        raise HTTPException(status_code=403, detail="Acesso exclusivo para administradores.")

    report = db.query(CommunityPostReport).filter(CommunityPostReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Denúncia não encontrada.")

    if action == "delete_post":
        post = db.query(CommunityPost).filter(CommunityPost.id == report.post_id).first()
        if post:
            db.delete(post)
        report.status = "resolved"
        msg = "Publicação removida e denúncia resolvida."
    elif action == "dismiss":
        report.status = "dismissed"
        msg = "Denúncia descartada."
    elif action == "resolve":
        report.status = "resolved"
        msg = "Denúncia marcada como resolvida."
    else:
        raise HTTPException(status_code=400, detail="Ação de moderação inválida.")

    db.commit()
    return {"message": msg, "report_id": report.id, "status": report.status}


_ALLOWED_AUDIO_EXTS = {".webm", ".ogg", ".mp3", ".wav", ".m4a"}
_MIME_TO_AUDIO_EXT = {
    "audio/webm": ".webm",
    "video/webm": ".webm",
    "audio/ogg": ".ogg",
    "audio/mpeg": ".mp3",
    "audio/mp3": ".mp3",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/x-m4a": ".m4a",
    "audio/mp4": ".m4a",
}


@router.post("/feed/comments/upload-audio", summary="Upload de Áudio para Comentário", description="Faz upload de áudio gravado no microfone para incluir no comentário.")
@limiter.limit("20/minute")
async def upload_comment_audio(
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(require_community_manager),
):
    """
    Faz upload de áudio gravado no microfone para incluir no comentário.
    """
    raw_ext = os.path.splitext(file.filename or "")[1].lower()
    if raw_ext:
        if raw_ext not in _ALLOWED_AUDIO_EXTS:
            raise HTTPException(status_code=400, detail="Formato de arquivo de áudio não suportado.")
        ext = raw_ext
    else:
        mime_base = (file.content_type or "").split(";")[0].strip().lower()
        ext = _MIME_TO_AUDIO_EXT.get(mime_base)
        if not ext:
            raise HTTPException(status_code=400, detail="Formato de arquivo de áudio não suportado.")

    max_bytes = 15 * 1024 * 1024  # 15MB
    chunks = []
    total_bytes = 0
    while True:
        chunk = await file.read(65536)
        if not chunk:
            break
        total_bytes += len(chunk)
        if total_bytes > max_bytes:
            raise HTTPException(status_code=400, detail="O áudio não pode ultrapassar 15MB.")
        chunks.append(chunk)

    content = b"".join(chunks)
    if not content:
        raise HTTPException(status_code=400, detail="Arquivo de áudio vazio.")

    validate_file_magic_bytes(content, f"audio{ext}")

    filename = f"audio_{uuid.uuid4().hex[:12]}{ext}"
    filepath = os.path.join(COMMUNITY_UPLOAD_DIR, filename)

    with open(filepath, "wb") as f:
        f.write(content)

    return {"audio_url": f"/api/v1/feed/media/{filename}"}


@router.post(
    "/feed/comments/{comment_id}/react",
    summary="Reagir a um Comentário",
    description="Adiciona ou remove uma reação (emoji) em um comentário do Feed da Comunidade.",
)
@limiter.limit("60/minute")
def toggle_comment_reaction(
    request: Request,
    comment_id: int,
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_community_manager),
):
    from app.models.community_feed import CommunityPostComment, CommunityCommentReaction
    from app.schemas.community_feed import CommentReactionToggleRequest
    from app.services.community_feed_service import get_comment_reactions_summary

    parsed = CommentReactionToggleRequest(**payload)
    emoji = parsed.emoji.strip()

    comment = db.query(CommunityPostComment).filter(CommunityPostComment.id == comment_id).first()
    if not comment:
        raise HTTPException(status_code=404, detail="Comentário não encontrado.")

    existing = (
        db.query(CommunityCommentReaction)
        .filter(
            CommunityCommentReaction.comment_id == comment_id,
            CommunityCommentReaction.user_id == current_user.id,
            CommunityCommentReaction.emoji == emoji,
        )
        .first()
    )

    if existing:
        db.delete(existing)
        active = False
    else:
        db.add(
            CommunityCommentReaction(
                comment_id=comment_id,
                user_id=current_user.id,
                emoji=emoji,
            )
        )
        active = True

    db.commit()
    reactions = get_comment_reactions_summary(db, comment_id, current_user.id)
    return {
        "comment_id": comment_id,
        "emoji": emoji,
        "active": active,
        "reactions": [r.model_dump() for r in reactions],
    }


@router.get("/feed/post/{post_id}", response_model=CommunityPostOut, summary="Obter Publicação por ID", description="Retorna os dados completos e atualizados de uma publicação individual.")
@limiter.limit("60/minute")
def get_post_detail(
    request: Request,
    post_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_community_manager),
):
    post = (
        db.query(CommunityPost)
        .options(
            joinedload(CommunityPost.user),
            joinedload(CommunityPost.course),
            joinedload(CommunityPost.likes),
            joinedload(CommunityPost.bookmarks),
            joinedload(CommunityPost.comments),
            joinedload(CommunityPost.poll_votes),
        )
        .filter(CommunityPost.id == post_id)
        .first()
    )
    if not post:
        raise HTTPException(status_code=404, detail="Publicação não encontrada.")

    return format_post(post, current_user.id)


@router.post("/feed/{post_id}/share", summary="Compartilhar Publicação", description="Registra o compartilhamento de uma publicação e incrementa o contador de shares.")
@limiter.limit("60/minute")
def share_post(
    request: Request,
    post_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_community_manager),
):
    post = db.query(CommunityPost).filter(CommunityPost.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Publicação não encontrada.")

    post.shares_count = (post.shares_count or 0) + 1
    db.commit()
    return {"shares_count": post.shares_count}


@router.post("/feed/{post_id}/publish-now", response_model=CommunityPostOut, summary="Publicar Post Agendado Imediatamente", description="Publica imediatamente uma postagem que estava agendada.")
@limiter.limit("30/minute")
def publish_post_now(
    request: Request,
    post_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_community_manager),
):
    post = (
        db.query(CommunityPost)
        .options(
            joinedload(CommunityPost.user),
            joinedload(CommunityPost.course),
            joinedload(CommunityPost.likes),
            joinedload(CommunityPost.bookmarks),
        )
        .filter(CommunityPost.id == post_id)
        .first()
    )
    if not post:
        raise HTTPException(status_code=404, detail="Publicação não encontrada.")

    if post.user_id != current_user.id and current_user.role not in ("admin", "superadmin"):
        raise HTTPException(status_code=403, detail="Você não tem permissão para publicar esta postagem.")

    post.is_scheduled = False
    post.scheduled_at = None
    post.created_at = datetime.utcnow()
    db.commit()
    db.refresh(post)

    logger.info(f"[FEED] Post id={post.id} publicado imediatamente por user_id={current_user.id}")
    return format_post(post, current_user.id)


@router.post("/feed/users/{user_id}/follow", response_model=FollowToggleOut, summary="Seguir/Deixar de Seguir Membro", description="Seguir ou deixar de seguir um membro da comunidade.")
@limiter.limit("60/minute")
def toggle_follow(
    request: Request,
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_community_manager),
):
    """
    Seguir ou deixar de seguir um membro da comunidade.
    """
    return toggle_follow_user(db, follower_id=current_user.id, target_user_id=user_id)


@router.get("/feed/users/{user_id}/followers", response_model=PaginatedFollowUsersResponse, summary="Listar Seguidores do Membro", description="Lista os seguidores de um membro da comunidade com paginação no banco.")
@limiter.limit("60/minute")
def list_user_followers(
    request: Request,
    user_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_community_manager),
):
    """
    Lista os seguidores paginados de um membro da comunidade.
    """
    return get_user_followers(
        db,
        target_user_id=user_id,
        current_user_id=current_user.id,
        page=page,
        limit=limit,
    )


@router.get("/feed/users/{user_id}/following", response_model=PaginatedFollowUsersResponse, summary="Listar Quem o Membro Está Seguindo", description="Lista quem o membro da comunidade está seguindo com paginação no banco.")
@limiter.limit("60/minute")
def list_user_following(
    request: Request,
    user_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_community_manager),
):
    """
    Lista de forma paginada quem o membro da comunidade está seguindo.
    """
    return get_user_following(
        db,
        target_user_id=user_id,
        current_user_id=current_user.id,
        page=page,
        limit=limit,
    )


@router.post("/feed/{post_id}/view", summary="Registrar Visualização de Publicação", description="Registra uma visualização única do post para métricas de alcance e insights.")
@limiter.limit("120/minute")
def track_post_view(
    request: Request,
    post_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_community_manager),
):
    """
    Registra uma visualização única do post para métricas de alcance e insights.
    """
    return record_post_view(db, post_id=post_id, user_id=current_user.id)


@router.get("/feed/{post_id}/insights", response_model=PostInsightsOut, summary="Métricas e Insights da Publicação", description="Retorna métricas de alcance, engajamento e lista paginada de visualizadores (apenas autor ou admin).")
@limiter.limit("60/minute")
def get_insights(
    request: Request,
    post_id: int,
    page: int = Query(default=1, ge=1, description="Página da lista de visualizadores"),
    limit: int = Query(default=15, ge=1, le=50, description="Quantidade de visualizadores por página (padrão 15)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_community_manager),
):
    """
    Retorna métricas de alcance e engajamento da publicação (apenas autor ou admin).
    """
    return get_post_insights(db, post_id=post_id, current_user=current_user, page=page, limit=limit)


