from app.core.limiter import limiter
from fastapi import Request, APIRouter, Depends, HTTPException, Query, status, UploadFile, File, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
import json, os, uuid, re
from typing import List, Optional
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy import or_, desc, asc, func
from app.core.database import get_db, SessionLocal
from app.core.logger import logger
from app.core.path_security import SAFE_FILE_HEADERS, safe_resolve_file
from app.core.security import decode_access_token
from app.api.v1.endpoints.users import get_current_user, require_admin_or_superadmin
from app.models.user import User
from app.models.course import Course, UserCourse
from app.models.chat import ChatMessage, ChatMessageLike, ChatMessageFavorite, ChatMessageMention
from app.schemas.chat import (
    ChatChannelItem, ChatMessageResponse, ChatMessageCreate, ChatMessageUpdate, ChatUser,
    ChatMessageLikeToggleResponse, ChatMessageFavoriteToggleResponse,
    ChatMentionNotificationItem, ChatNotificationItem, ChatNotificationCountsResponse,
    ChatMentionContactItem, ChatDmConversationItem, ChatUnreadSummaryResponse,
)
from app.services.chat_ws_manager import chat_manager
from app.services.chat_gamification import get_users_gamification_map, build_chat_user
from app.services.chat_media_service import process_chat_media_upload, CHAT_MEDIA_DIR
from app.services.chat_dm_service import get_user_dm_conversations, get_dm_messages_history, mark_dm_as_read
from app.services.chat_encryption_service import encrypt_dm_message, decrypt_dm_message
from app.services.chat_unread_service import (
    get_channel_last_read_map, get_channel_unread_count, get_user_chat_unread_summary,
    mark_channel_as_read, get_channel_items_list, mark_all_chat_as_read,
)
from app.services.chat_query_service import (
    get_chat_media_gallery_items,
    get_mentionable_contacts,
    get_user_chat_notifications,
    get_chat_notification_counts,
    mark_user_mention_read,
    mark_user_thread_reply_read,
    mark_user_all_notifications_read,
)


router = APIRouter(tags=["Chat da Comunidade"])



def check_channel_access(user: User, channel_type: str, course_id: Optional[int], db: Session) -> bool:
    """
    Verifica se o usuário tem permissão para visualizar e enviar mensagens no canal e se o canal não está bloqueado.
    """
    from app.services.course_access import is_course_channel_locked_for_user, is_global_channel_locked_for_user

    if channel_type == "general":
        locked, _, reason = is_global_channel_locked_for_user(db, user, "general_chat")
        if locked:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=reason or "Canal bloqueado.")
        return True

    if channel_type == "dm":
        locked, _, reason = is_global_channel_locked_for_user(db, user, "dm")
        if locked:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=reason or "Mensagens diretas bloqueadas.")
        return True

    if channel_type == "course":
        if not course_id:
            return False
        if user.role in ("superadmin", "admin"):
            return True
        now = datetime.now(timezone.utc)
        user_course = db.query(UserCourse).filter(
            UserCourse.user_id == user.id,
            UserCourse.course_id == course_id,
            or_(UserCourse.expires_at.is_(None), UserCourse.expires_at > now),
        ).first()
        if user_course is None:
            return False
        locked, _, reason = is_course_channel_locked_for_user(db, user, course_id, "course_chat")
        if locked:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=reason or "Canal do curso bloqueado.")
        return True

    return False


@router.get(
    "/channels",
    response_model=List[ChatChannelItem],
    summary="Listar Canais de Chat Disponíveis"
)
def list_chat_channels(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_channel_items_list(db, current_user)


@router.get(
    "/unread-summary",
    response_model=ChatUnreadSummaryResponse,
    summary="Resumo de Mensagens Não Lidas"
)
def get_unread_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_user_chat_unread_summary(db, current_user)


@router.post("/mark-all-read", response_model=ChatUnreadSummaryResponse, summary="Marcar Tudo como Lido")
def mark_all_read(scope: str = Query(default="all", pattern="^(all|dms|channels)$"), db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return mark_all_chat_as_read(db, current_user, scope=scope)


@router.post(
    "/channels/{channel_id}/read",
    summary="Marcar Canal como Lido"
)
def mark_channel_read(
    channel_id: str,
    last_message_id: Optional[int] = Query(default=None, description="ID da última mensagem lida"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    saved_id = mark_channel_as_read(db, current_user.id, channel_id, last_message_id)
    return {"status": "ok", "channel_id": channel_id, "last_read_message_id": saved_id}


@router.get(
    "/messages",
    response_model=List[ChatMessageResponse],
    summary="Listar Mensagens de um Canal"
)
def get_channel_messages(
    channel_type: str = Query(default="general", description="'general' ou 'course'"),
    course_id: Optional[int] = Query(default=None, description="ID do curso se canal for 'course'"),
    parent_id: Optional[int] = Query(default=None, description="Filtrar respostas da thread da mensagem com este ID"),
    limit: int = Query(default=50, ge=1, le=100, description="Quantidade de mensagens a retornar"),
    before_id: Optional[int] = Query(default=None, description="Buscar mensagens anteriores a esse ID (scroll infinito)"),
    after_id: Optional[int] = Query(default=None, description="Buscar novas mensagens posteriores a esse ID (polling)"),
    favorites_only: bool = Query(default=False, description="Filtrar apenas mensagens favoritadas pelo usuário logado"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not check_channel_access(current_user, channel_type, course_id, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não tem permissão para acessar este canal de bate-papo.",
        )

    is_privileged = current_user.role in ("superadmin", "admin")

    query = db.query(ChatMessage).filter(ChatMessage.channel_type == channel_type)
    if not is_privileged:
        query = query.filter(ChatMessage.is_deleted == False)

    if channel_type == "course":
        query = query.filter(ChatMessage.course_id == course_id)

    if parent_id is not None:
        query = query.filter(ChatMessage.parent_id == parent_id)
    elif not favorites_only:
        # No feed principal do canal, listar mensagens raízes (parent_id is None)
        query = query.filter(ChatMessage.parent_id.is_(None))

    if favorites_only:
        fav_ids_query = db.query(ChatMessageFavorite.message_id).filter(
            ChatMessageFavorite.user_id == current_user.id
        )
        query = query.filter(ChatMessage.id.in_(fav_ids_query))

    if after_id:
        query = query.filter(ChatMessage.id > after_id).order_by(asc(ChatMessage.id))
        messages = query.limit(limit).all()
    elif before_id:
        query = query.filter(ChatMessage.id < before_id).order_by(desc(ChatMessage.id))
        messages = query.limit(limit).all()
        messages.reverse()
    else:
        query = query.order_by(desc(ChatMessage.id))
        messages = query.limit(limit).all()
        messages.reverse()

    is_privileged = current_user.role in ("superadmin", "admin")
    all_msg_ids = [msg.id for msg in messages]

    user_liked_set = set()
    user_favorited_set = set()
    likes_count_map = {}
    reply_count_map = {}

    if all_msg_ids:
        user_likes = db.query(ChatMessageLike.message_id).filter(
            ChatMessageLike.message_id.in_(all_msg_ids),
            ChatMessageLike.user_id == current_user.id
        ).all()
        user_liked_set = {row[0] for row in user_likes}

        user_favs = db.query(ChatMessageFavorite.message_id).filter(
            ChatMessageFavorite.message_id.in_(all_msg_ids),
            ChatMessageFavorite.user_id == current_user.id
        ).all()
        user_favorited_set = {row[0] for row in user_favs}

        counts = db.query(
            ChatMessageLike.message_id,
            func.count(ChatMessageLike.id)
        ).filter(
            ChatMessageLike.message_id.in_(all_msg_ids)
        ).group_by(ChatMessageLike.message_id).all()
        likes_count_map = {row[0]: row[1] for row in counts}

        # Contagem de respostas de thread por mensagem
        replies_counts = db.query(
            ChatMessage.parent_id,
            func.count(ChatMessage.id)
        ).filter(
            ChatMessage.parent_id.in_(all_msg_ids)
        ).group_by(ChatMessage.parent_id).all()
        reply_count_map = {row[0]: row[1] for row in replies_counts}

    user_ids = [msg.user_id for msg in messages if msg.user_id]
    g_map = get_users_gamification_map(db, user_ids)
    result = []
    for msg in messages:
        user_info = build_chat_user(msg.user, g_map.get(msg.user_id))
        can_del = is_privileged or (msg.user_id == current_user.id)
        result.append(
            ChatMessageResponse(
                id=msg.id,
                channel_type=msg.channel_type,
                course_id=msg.course_id,
                parent_id=msg.parent_id,
                message=msg.message or "",
                media_url=msg.media_url,
                media_type=msg.media_type,
                button_text=msg.button_text,
                button_url=msg.button_url,
                button_action_type=msg.button_action_type,
                is_pinned=bool(msg.is_pinned),
                pinned_at=msg.pinned_at,
                pinned_by_user_id=msg.pinned_by_user_id,
                likes_count=likes_count_map.get(msg.id, 0),
                liked_by_me=msg.id in user_liked_set,
                is_favorited=msg.id in user_favorited_set,
                reply_count=reply_count_map.get(msg.id, 0),
                created_at=msg.created_at,
                user=user_info,
                can_delete=can_del,
                can_edit=(msg.user_id == current_user.id and not bool(msg.is_deleted)),
                is_edited=bool(msg.edited_at),
                edited_at=msg.edited_at,
                is_deleted=bool(msg.is_deleted),
                deleted_at=msg.deleted_at,
                deleted_by_user_id=msg.deleted_by_user_id,
            )
        )

    return result


@router.get(
    "/pinned-message",
    response_model=Optional[ChatMessageResponse],
    summary="Obter Mensagem Fixada do Canal"
)
def get_pinned_message(
    channel_type: str = Query(default="general"),
    course_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retorna a mensagem fixada atual no canal informado."""
    if not check_channel_access(current_user, channel_type, course_id, db):
        raise HTTPException(status_code=403, detail="Acesso não autorizado ao canal.")

    query = db.query(ChatMessage).filter(
        ChatMessage.channel_type == channel_type,
        ChatMessage.is_pinned == True,
        ChatMessage.parent_id.is_(None),
    )
    if channel_type == "course":
        query = query.filter(ChatMessage.course_id == course_id)

    msg = query.order_by(desc(ChatMessage.pinned_at), desc(ChatMessage.id)).first()
    if not msg:
        return None

    g_map_pin = get_users_gamification_map(db, [msg.user_id] if msg.user_id else [])
    user_info = build_chat_user(msg.user, g_map_pin.get(msg.user_id))
    is_privileged = current_user.role in ("superadmin", "admin")
    likes_count = db.query(func.count(ChatMessageLike.id)).filter(ChatMessageLike.message_id == msg.id).scalar() or 0
    liked_by_me = db.query(ChatMessageLike).filter(ChatMessageLike.message_id == msg.id, ChatMessageLike.user_id == current_user.id).first() is not None
    is_fav = db.query(ChatMessageFavorite).filter(ChatMessageFavorite.message_id == msg.id, ChatMessageFavorite.user_id == current_user.id).first() is not None

    return ChatMessageResponse(
        id=msg.id,
        channel_type=msg.channel_type,
        course_id=msg.course_id,
        parent_id=msg.parent_id,
        message=msg.message or "",
        media_url=msg.media_url,
        media_type=msg.media_type,
        is_pinned=True,
        pinned_at=msg.pinned_at,
        pinned_by_user_id=msg.pinned_by_user_id,
        likes_count=likes_count,
        liked_by_me=liked_by_me,
        is_favorited=is_fav,
        created_at=msg.created_at,
        user=user_info,
        can_delete=is_privileged or (msg.user_id == current_user.id),
        can_edit=(msg.user_id == current_user.id and not bool(msg.is_deleted)),
        is_edited=bool(msg.edited_at),
        edited_at=msg.edited_at,
    )


@router.post(
    "/messages",
    response_model=ChatMessageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Enviar Mensagem no Chat"
)
@limiter.limit("60/minute")
def send_chat_message(
    request: Request,
    payload: ChatMessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    clean_text = (payload.message or "").strip()
    media_url = (payload.media_url or "").strip() or None
    media_type = payload.media_type or ("image" if media_url else None)

    if not clean_text and not media_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A mensagem deve conter texto ou mídia anexada.",
        )

    if not check_channel_access(current_user, payload.channel_type, payload.course_id, db):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Você não tem permissão para enviar mensagens neste canal.")

    # Validar menções (@todos exclusivo para admin e limite de 5 para alunos)
    if "@" in clean_text:
        text_lower = clean_text.lower()
        is_admin = current_user.role in ("admin", "superadmin")
        if "@todos" in text_lower and not is_admin:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Apenas administradores podem utilizar a menção @todos.")
        if not is_admin and len(re.findall(r"@[A-Za-zÀ-ÿ0-9_]+", clean_text)) > 5:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Usuários comuns podem mencionar no máximo 5 contatos por mensagem.")

    parent_id = payload.parent_id
    if parent_id is not None:
        parent_msg = db.query(ChatMessage).filter(ChatMessage.id == parent_id).first()
        if not parent_msg or parent_msg.channel_type != payload.channel_type:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mensagem pai da thread não encontrada neste canal.")

    if payload.channel_type == "dm" and payload.recipient_id:
        from app.services.user_block_service import is_blocked_between
        if is_blocked_between(db, current_user.id, payload.recipient_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Não é possível enviar mensagem direta devido a um bloqueio entre os usuários.")

    try:
        saved_message_text = encrypt_dm_message(clean_text) if payload.channel_type == "dm" else clean_text
        new_msg = ChatMessage(
            channel_type=payload.channel_type,
            course_id=payload.course_id if payload.channel_type == "course" else None,
            parent_id=parent_id,
            user_id=current_user.id,
            recipient_id=payload.recipient_id if payload.channel_type == "dm" else None,
            dm_thread_admin_id=payload.dm_thread_admin_id if (payload.channel_type == "dm" and current_user.role == "superadmin") else None,
            message=saved_message_text,
            media_url=media_url,
            media_type=media_type,
            button_text=payload.button_text,
            button_url=payload.button_url,
            button_action_type=payload.button_action_type,
            is_pinned=False,
            is_read=False,
        )
        db.add(new_msg)
        db.commit()
        db.refresh(new_msg)

        # Detectar menções do tipo @Nome ou @todos
        if "@" in clean_text:
            try:
                active_users = db.query(User).filter(User.is_active == True, User.id != current_user.id).all()
                mentioned_set = set()
                text_lower = clean_text.lower()
                is_admin = current_user.role in ("admin", "superadmin")
                if "@todos" in text_lower and is_admin:
                    mentioned_set = {u.id for u in active_users}
                else:
                    for u in active_users:
                        if u.name:
                            m_tag = f"@{u.name.lower()}"
                            f_tag = f"@{u.name.lower().split()[0]}" if len(u.name.split()) > 1 else None
                            if m_tag in text_lower or (f_tag and f_tag in text_lower):
                                mentioned_set.add(u.id)

                for m_uid in mentioned_set:
                    db.add(ChatMessageMention(message_id=new_msg.id, mentioned_user_id=m_uid, is_read=False))
                if mentioned_set:
                    db.commit()
                    for m_uid in mentioned_set:
                        chat_manager.send_to_user_sync(m_uid, "new_notification", {"user_id": m_uid, "type": "mention", "message_id": new_msg.id})
            except Exception as m_exc:
                logger.error(f"Erro ao processar menções no chat: {m_exc}")

        # Se for resposta em thread, notifica o autor da mensagem pai
        if parent_id is not None and parent_msg.user_id != current_user.id:
            chat_manager.send_to_user_sync(
                parent_msg.user_id,
                "new_notification",
                {"user_id": parent_msg.user_id, "type": "thread_reply", "message_id": new_msg.id}
            )

        # Gamificação: pontua aluno respeitando o limite diário de mensagens
        try:
            from app.services.gamification_service import award_points
            award_points(db, current_user, "chat_message", reference_id=new_msg.id)
        except Exception as g_exc:
            logger.error(f"Erro ao atribuir pontos de gamificação no chat: {g_exc}")

        logger.info(
            f"Mensagem enviada no chat [{payload.channel_type}] pelo usuário {current_user.email} (ID {current_user.id})"
        )

        g_map_send = get_users_gamification_map(db, [current_user.id])
        user_info = build_chat_user(current_user, g_map_send.get(current_user.id))

        resp = ChatMessageResponse(
            id=new_msg.id,
            channel_type=new_msg.channel_type,
            course_id=new_msg.course_id,
            parent_id=new_msg.parent_id,
            recipient_id=new_msg.recipient_id,
            dm_thread_admin_id=new_msg.dm_thread_admin_id,
            message=decrypt_dm_message(new_msg.message) or "",
            media_url=new_msg.media_url,
            media_type=new_msg.media_type,
            button_text=new_msg.button_text,
            button_url=new_msg.button_url,
            button_action_type=new_msg.button_action_type,
            is_pinned=False,
            pinned_at=None,
            pinned_by_user_id=None,
            is_read=new_msg.is_read,
            likes_count=0,
            liked_by_me=False,
            is_favorited=False,
            reply_count=0,
            created_at=new_msg.created_at,
            user=user_info,
            can_delete=True,
            can_edit=True,
            is_edited=False,
            edited_at=None,
        )

        chat_manager.broadcast_sync(
            "new_message",
            resp.model_dump(mode="json"),
            channel_type=new_msg.channel_type,
            course_id=new_msg.course_id,
        )

        if payload.channel_type == "dm" and payload.recipient_id:
            try:
                mark_dm_as_read(db, current_user, payload.recipient_id)
            except Exception as _r_err:
                logger.warning(f"Erro ao marcar DM como lida no envio: {_r_err}")
            dm_payload = {
                "recipient_id": payload.recipient_id,
                "sender_id": current_user.id,
                "message_id": new_msg.id,
                "message": resp.model_dump(mode="json"),
            }
            chat_manager.send_to_user_sync(payload.recipient_id, "new_dm", dm_payload)
            chat_manager.send_to_user_sync(current_user.id, "dm_sent", dm_payload)
            if new_msg.dm_thread_admin_id:
                chat_manager.send_to_user_sync(new_msg.dm_thread_admin_id, "new_dm", dm_payload)
            from app.services.push_notification_service import notify_dm_push
            notify_dm_push(db, payload.recipient_id, current_user.name, current_user.id, new_msg.id, payload.message)


        return resp
    except Exception as exc:
        db.rollback()
        logger.error(f"Erro ao salvar mensagem no chat: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro interno ao registrar mensagem no chat.",
        )


@router.post(
    "/messages/{message_id}/like",
    response_model=ChatMessageLikeToggleResponse,
    summary="Curtir / Descurtir Mensagem do Chat"
)
def toggle_chat_message_like(
    message_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Alterna a curtida em uma mensagem do chat pelo usuário autenticado."""
    msg = db.query(ChatMessage).filter(ChatMessage.id == message_id).first()
    if not msg:
        raise HTTPException(status_code=404, detail="Mensagem não encontrada.")

    if not check_channel_access(current_user, msg.channel_type, msg.course_id, db):
        raise HTTPException(status_code=403, detail="Acesso não autorizado ao canal da mensagem.")

    existing_like = db.query(ChatMessageLike).filter(
        ChatMessageLike.message_id == message_id,
        ChatMessageLike.user_id == current_user.id
    ).first()

    if existing_like:
        db.delete(existing_like)
        db.commit()
        liked_by_me = False
    else:
        new_like = ChatMessageLike(
            message_id=message_id,
            user_id=current_user.id
        )
        db.add(new_like)
        db.commit()
        liked_by_me = True

        try:
            from app.services.gamification_service import award_points
            author = db.query(User).filter(User.id == msg.user_id).first()
            if author and author.id != current_user.id and author.role == "aluno":
                award_points(db, author, "chat_like_received", reference_id=msg.id)
        except Exception as g_exc:
            logger.error(f"Erro ao pontuar curtida em mensagem do chat: {g_exc}")

    count = db.query(func.count(ChatMessageLike.id)).filter(ChatMessageLike.message_id == message_id).scalar() or 0
    resp_like = ChatMessageLikeToggleResponse(
        message_id=message_id,
        likes_count=count,
        liked_by_me=liked_by_me,
        liked=liked_by_me,
    )
    chat_manager.broadcast_sync(
        "message_liked",
        {
            "message_id": message_id,
            "likes_count": count,
            "user_id": current_user.id,
            "liked": liked_by_me,
        },
        channel_type=msg.channel_type,
        course_id=msg.course_id,
    )
    return resp_like


@router.post(
    "/messages/{message_id}/favorite",
    response_model=ChatMessageFavoriteToggleResponse,
    summary="Favoritar / Desfavoritar Mensagem do Chat"
)
def toggle_chat_message_favorite(
    message_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Alterna o status de favorita para a mensagem do chat pelo usuário autenticado."""
    msg = db.query(ChatMessage).filter(ChatMessage.id == message_id).first()
    if not msg:
        raise HTTPException(status_code=404, detail="Mensagem não encontrada.")

    if not check_channel_access(current_user, msg.channel_type, msg.course_id, db):
        raise HTTPException(status_code=403, detail="Acesso não autorizado ao canal da mensagem.")

    existing_fav = db.query(ChatMessageFavorite).filter(
        ChatMessageFavorite.message_id == message_id,
        ChatMessageFavorite.user_id == current_user.id
    ).first()

    if existing_fav:
        db.delete(existing_fav)
        db.commit()
        chat_manager.send_to_user_sync(current_user.id, "favorites_updated", {"user_id": current_user.id, "message_id": message_id})
        is_favorited = False
    else:
        new_fav = ChatMessageFavorite(
            message_id=message_id,
            user_id=current_user.id
        )
        db.add(new_fav)
        db.commit()
        chat_manager.send_to_user_sync(current_user.id, "favorites_updated", {"user_id": current_user.id, "message_id": message_id})
        is_favorited = True

    return ChatMessageFavoriteToggleResponse(
        message_id=message_id,
        is_favorited=is_favorited,
        favorited=is_favorited,
    )



@router.patch(
    "/messages/{message_id}/pin",
    response_model=ChatMessageResponse,
    summary="Fixar / Desafixar Mensagem no Chat",
    description="Apenas administradores e superadmins podem fixar ou desafixar mensagens no topo do chat."
)
def toggle_pin_chat_message(
    message_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin),
):
    """Fixa ou desafixa uma mensagem no topo do canal do chat (restrito a gestores)."""
    msg = db.query(ChatMessage).filter(ChatMessage.id == message_id).first()
    if not msg:
        raise HTTPException(status_code=404, detail="Mensagem não encontrada.")

    if msg.is_pinned:
        msg.is_pinned = False
        msg.pinned_at = None
        msg.pinned_by_user_id = None
        logger.info(f"Mensagem ID {message_id} desafixada por {current_user.email}")
    else:
        unpin_q = db.query(ChatMessage).filter(ChatMessage.is_pinned == True, ChatMessage.id != msg.id)
        if msg.parent_id is not None:
            unpin_q = unpin_q.filter(ChatMessage.parent_id == msg.parent_id)
        else:
            unpin_q = unpin_q.filter(ChatMessage.channel_type == msg.channel_type, ChatMessage.parent_id.is_(None))
            if msg.channel_type == "course":
                unpin_q = unpin_q.filter(ChatMessage.course_id == msg.course_id)
        unpin_q.update({"is_pinned": False, "pinned_at": None, "pinned_by_user_id": None}, synchronize_session=False)
        msg.is_pinned, msg.pinned_at, msg.pinned_by_user_id = True, datetime.now(timezone.utc), current_user.id
        logger.info(f"Mensagem ID {message_id} fixada por {current_user.email}")

    db.commit()
    db.refresh(msg)

    g_map_toggle = get_users_gamification_map(db, [msg.user_id] if msg.user_id else [])
    user_info = build_chat_user(msg.user, g_map_toggle.get(msg.user_id))
    likes_count = db.query(func.count(ChatMessageLike.id)).filter(ChatMessageLike.message_id == msg.id).scalar() or 0
    liked_by_me = db.query(ChatMessageLike).filter(ChatMessageLike.message_id == msg.id, ChatMessageLike.user_id == current_user.id).first() is not None
    is_favorited = db.query(ChatMessageFavorite).filter(ChatMessageFavorite.message_id == msg.id, ChatMessageFavorite.user_id == current_user.id).first() is not None

    resp_pin = ChatMessageResponse(
        id=msg.id, channel_type=msg.channel_type, course_id=msg.course_id, parent_id=msg.parent_id,
        message=msg.message or "", media_url=msg.media_url, media_type=msg.media_type,
        is_pinned=msg.is_pinned, pinned_at=msg.pinned_at, pinned_by_user_id=msg.pinned_by_user_id,
        likes_count=likes_count, liked_by_me=liked_by_me, is_favorited=is_favorited,
        created_at=msg.created_at, user=user_info, can_delete=True,
    )
    chat_manager.broadcast_sync(
        "message_pinned",
        {
            "message_id": msg.id,
            "parent_id": msg.parent_id,
            "is_pinned": msg.is_pinned,
            "pinned_at": msg.pinned_at.isoformat() if msg.pinned_at else None,
            "pinned_message": resp_pin.model_dump(mode="json") if (msg.is_pinned and msg.parent_id is None) else None,
        },
        channel_type=msg.channel_type,
        course_id=msg.course_id,
    )
    return resp_pin


@router.patch(
    "/messages/{message_id}",
    response_model=ChatMessageResponse,
    summary="Editar Mensagem do Chat"
)
def edit_chat_message(
    message_id: int,
    payload: ChatMessageUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Permite que o autor edite o texto de sua própria mensagem no chat."""
    msg = db.query(ChatMessage).filter(ChatMessage.id == message_id).first()
    if not msg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mensagem não encontrada.",
        )

    if msg.is_deleted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Não é possível editar uma mensagem apagada.",
        )

    if msg.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você só pode editar suas próprias mensagens.",
        )

    if not check_channel_access(current_user, msg.channel_type, msg.course_id, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso não autorizado ao canal da mensagem.",
        )

    cleaned_text = (payload.message or "").strip()
    if not cleaned_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A mensagem não pode ficar vazia.",
        )

    try:
        now_utc = datetime.now(timezone.utc)
        msg.message = encrypt_dm_message(cleaned_text) if msg.channel_type == "dm" else cleaned_text
        msg.edited_at = now_utc
        db.commit()
        db.refresh(msg)

        logger.info(
            f"Mensagem ID {message_id} editada pelo autor {current_user.email} (ID {current_user.id})"
        )

        g_map = get_users_gamification_map(db, [current_user.id])
        user_info = build_chat_user(current_user, g_map.get(current_user.id))
        likes_count = db.query(func.count(ChatMessageLike.id)).filter(ChatMessageLike.message_id == msg.id).scalar() or 0
        liked_by_me = db.query(ChatMessageLike).filter(
            ChatMessageLike.message_id == msg.id,
            ChatMessageLike.user_id == current_user.id,
        ).first() is not None
        is_fav = db.query(ChatMessageFavorite).filter(
            ChatMessageFavorite.message_id == msg.id,
            ChatMessageFavorite.user_id == current_user.id,
        ).first() is not None
        reply_count = db.query(func.count(ChatMessage.id)).filter(ChatMessage.parent_id == msg.id).scalar() or 0

        resp = ChatMessageResponse(
            id=msg.id,
            channel_type=msg.channel_type,
            course_id=msg.course_id,
            parent_id=msg.parent_id,
            recipient_id=msg.recipient_id,
            dm_thread_admin_id=msg.dm_thread_admin_id,
            message=cleaned_text,
            media_url=msg.media_url,
            media_type=msg.media_type,
            button_text=msg.button_text,
            button_url=msg.button_url,
            button_action_type=msg.button_action_type,
            is_pinned=bool(msg.is_pinned),
            pinned_at=msg.pinned_at,
            pinned_by_user_id=msg.pinned_by_user_id,
            is_read=bool(msg.is_read),
            read_at=msg.read_at,
            likes_count=likes_count,
            liked_by_me=liked_by_me,
            is_favorited=is_fav,
            reply_count=reply_count,
            created_at=msg.created_at,
            user=user_info,
            can_delete=True,
            can_edit=True,
            is_edited=True,
            edited_at=msg.edited_at,
            is_deleted=False,
        )

        chat_manager.broadcast_sync(
            "message_edited",
            {
                "message_id": msg.id,
                "parent_id": msg.parent_id,
                "message": cleaned_text,
                "edited_at": msg.edited_at.isoformat() if msg.edited_at else now_utc.isoformat(),
                "is_edited": True,
            },
            channel_type=msg.channel_type,
            course_id=msg.course_id,
        )
        return resp
    except HTTPException:
        raise
    except Exception as exc:
        db.rollback()
        logger.error(f"Erro ao editar mensagem {message_id}: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro interno ao editar mensagem.",
        )


@router.delete(
    "/messages/{message_id}",
    summary="Excluir Mensagem do Chat"
)
def delete_chat_message(
    message_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    msg = db.query(ChatMessage).filter(ChatMessage.id == message_id).first()
    if not msg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mensagem não encontrada.",
        )

    is_privileged = current_user.role in ("superadmin", "admin")
    if not is_privileged and msg.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não tem permissão para excluir esta mensagem.",
        )

    try:
        channel_type = msg.channel_type
        course_id = msg.course_id

        if is_privileged:
            # Administrador / Super Admin: exclusão definitiva ("apagada definitivamente")
            db.delete(msg)
            db.commit()
            logger.info(f"Mensagem ID {message_id} excluída definitivamente por gestor {current_user.email}")
            chat_manager.broadcast_sync(
                "message_deleted",
                {"message_id": message_id, "permanent": True},
                channel_type=channel_type,
                course_id=course_id,
            )
            return {"ok": True, "message": "Mensagem excluída definitivamente com sucesso.", "permanent": True}
        else:
            # Aluno / usuário comum: exclusão com retenção (soft delete)
            # Ocultada para alunos, visível de forma transparente para Admin/Super Admin
            now_utc = datetime.now(timezone.utc)
            msg.is_deleted = True
            msg.deleted_at = now_utc
            msg.deleted_by_user_id = current_user.id
            db.commit()
            logger.info(f"Mensagem ID {message_id} ocultada por soft delete pelo autor {current_user.email}")
            chat_manager.broadcast_sync(
                "message_deleted",
                {
                    "message_id": message_id,
                    "permanent": False,
                    "is_deleted": True,
                    "deleted_at": now_utc.isoformat(),
                    "deleted_by_user_id": current_user.id,
                },
                channel_type=channel_type,
                course_id=course_id,
            )
            return {"ok": True, "message": "Mensagem excluída com sucesso.", "permanent": False}
    except Exception as exc:
        db.rollback()
        logger.error(f"Erro ao excluir mensagem {message_id}: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro ao excluir mensagem.",
        )


from app.api.v1.endpoints.chat_extras import router as chat_extras_router

router.include_router(chat_extras_router)


