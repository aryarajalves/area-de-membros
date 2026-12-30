"""Rotas complementares do Chat da Comunidade: Mídia, Menções, Notificações, DMs e WebSocket."""
import json
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect, status
from fastapi.responses import FileResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.api.v1.endpoints.users import get_current_user
from app.core.database import get_db
from app.core.logger import logger
from app.core.path_security import SAFE_FILE_HEADERS, safe_resolve_file
from app.core.security import decode_access_token
from app.models.chat import ChatMessage, ChatMessageMention
from app.models.user import User
from app.schemas.chat import (
    ChatDmConversationItem,
    ChatMentionContactItem,
    ChatMentionNotificationItem,
    ChatMessageResponse,
    ChatNotificationCountsResponse,
    ChatNotificationItem,
    ChatUser,
)
from app.services.auth_security_service import validate_token_version
from app.services.chat_dm_service import get_dm_messages_history, get_user_dm_conversations
from app.services.chat_media_service import CHAT_MEDIA_DIR, process_chat_media_upload
from app.services.chat_query_service import (
    get_chat_media_gallery_items,
    get_chat_notification_counts,
    get_mentionable_contacts,
    get_user_chat_notifications,
    mark_user_all_notifications_read,
    mark_user_mention_read,
    mark_user_thread_reply_read,
)
from app.services.chat_ws_manager import chat_manager
from app.services.presence_service import mark_user_activity

router = APIRouter(tags=["Chat da Comunidade"])

# Subprotocolo do WebSocket: o navegador envia [CHAT_WS_PROTOCOL, <jwt>] no cabeçalho Sec-WebSocket-Protocol
CHAT_WS_PROTOCOL = "membros.auth"


@router.post(
    "/upload-media",
    summary="Upload de Mídia para o Chat",
    description="Permite o envio de imagens (JPG, PNG, WEBP, GIF), vídeos (MP4, MOV, MKV), áudios (MP3, WAV, OGG, M4A, WEBM) ou documentos (PDF, DOCX, XLSX, TXT, ZIP) de até 25 MB para o chat.",
)
async def upload_chat_media(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    return await process_chat_media_upload(file)


@router.get(
    "/media-gallery",
    summary="Listar Mídias e Documentos do Canal",
    description="Retorna todas as mensagens com mídias ou documentos anexados no canal selecionado.",
)
def list_chat_media_gallery(
    channel_type: str = Query(default="general"),
    course_id: Optional[int] = Query(default=None),
    media_type: Optional[str] = Query(default=None, description="Filtro: all, image, video, audio, file"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Lista as mídias trocadas no canal para o popup de galeria de mídias."""
    from app.api.v1.endpoints.chat import check_channel_access

    if not check_channel_access(current_user, channel_type, course_id, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não tem permissão para acessar este canal de bate-papo.",
        )
    return get_chat_media_gallery_items(
        db, channel_type=channel_type, course_id=course_id, media_type=media_type, limit=limit, offset=offset
    )


@router.get(
    "/mention-contacts",
    response_model=List[ChatMentionContactItem],
    summary="Listar Contatos para Menção no Chat",
    description="Retorna usuários ativos para sugestão ao digitar @ na caixa de mensagens.",
)
def list_mentionable_contacts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Lista usuários da plataforma para autocomplete ao digitar @."""
    return get_mentionable_contacts(db, limit=100)


@router.get(
    "/mentions",
    response_model=List[ChatMentionNotificationItem],
    summary="Listar Mensagens em que o Usuário Foi Mencionado",
    description="Retorna as menções recebidas pelo usuário logado no chat.",
)
def list_my_mentions(
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retorna a lista de mensagens em que o usuário foi citado com @."""
    mentions = (
        db.query(ChatMessageMention)
        .join(ChatMessage, ChatMessage.id == ChatMessageMention.message_id)
        .filter(ChatMessageMention.mentioned_user_id == current_user.id)
        .order_by(desc(ChatMessageMention.created_at), desc(ChatMessageMention.id))
        .limit(limit)
        .all()
    )

    result = []
    for m in mentions:
        msg = m.message
        sender_user = msg.user if msg else None
        sender_info = ChatUser(
            id=sender_user.id if sender_user else 0,
            name=sender_user.name if sender_user else "Usuário Desconhecido",
            email=sender_user.email if sender_user else "",
            role=sender_user.role if sender_user else "aluno",
            avatar_url=sender_user.avatar_url if sender_user else None,
        )
        result.append(
            ChatMentionNotificationItem(
                id=m.id,
                message_id=m.message_id,
                channel_type=msg.channel_type if msg else "general",
                course_id=msg.course_id if msg else None,
                message_text=msg.message if msg else "",
                sender=sender_info,
                created_at=m.created_at,
                is_read=m.is_read,
            )
        )
    return result


@router.patch(
    "/mentions/{mention_id}/read",
    summary="Marcar Menção como Lida",
)
def mark_mention_as_read(
    mention_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Marca uma notificação de menção como lida."""
    return mark_user_mention_read(db, current_user, mention_id)


@router.patch(
    "/threads/{message_id}/read",
    summary="Marcar Resposta em Thread como Lida",
)
def mark_thread_reply_as_read(
    message_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Marca uma notificação de resposta em thread como lida."""
    return mark_user_thread_reply_read(db, current_user, message_id)


@router.get(
    "/notifications",
    response_model=List[ChatNotificationItem],
    summary="Listar Notificações Unificadas do Chat",
    description="Retorna notificações agrupadas por abas: inbox (não lidas), mentions (menções @), threads (respostas) e all.",
)
def list_chat_notifications(
    tab: str = Query(default="inbox", description="Aba: inbox | mentions | threads | all"),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retorna a lista de notificações para a Central de Notificações."""
    return get_user_chat_notifications(db, current_user, tab=tab, limit=limit)


@router.get(
    "/notifications/counts",
    response_model=ChatNotificationCountsResponse,
    summary="Contadores de Notificações Não Lidas",
    description="Retorna o total não lido na inbox, em menções e em threads.",
)
def get_notification_counts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retorna os contadores numéricos para as abas de notificações."""
    return get_chat_notification_counts(db, current_user)


@router.post(
    "/notifications/mark-all-read",
    summary="Marcar Todas as Notificações como Lidas",
    description="Marca todas as menções e respostas em threads do usuário como lidas.",
)
def mark_all_notifications_read(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Marca menções e respostas de threads pendentes do usuário como lidas."""
    return mark_user_all_notifications_read(db, current_user)


@router.get(
    "/dm/conversations",
    response_model=List[ChatDmConversationItem],
    summary="Listar Conversas de Mensagens Diretas (Inbox)",
    description="Retorna os contatos com histórico de DM e contagem de mensagens não lidas.",
)
def list_dm_conversations(
    unread_only: bool = Query(default=False, description="Filtrar apenas conversas com mensagens não lidas"),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retorna as conversas da inbox privada de DMs."""
    from app.api.v1.endpoints.chat import check_channel_access

    check_channel_access(current_user, "dm", None, db)
    return get_user_dm_conversations(db, current_user, unread_only=unread_only, limit=limit)


@router.get(
    "/dm/messages/{contact_id}",
    response_model=List[ChatMessageResponse],
    summary="Listar Mensagens Diretas com um Contato",
    description="Retorna o histórico de mensagens 1-a-1 com o contato e marca as mensagens como lidas.",
)
def list_dm_messages(
    contact_id: int,
    limit: int = Query(default=50, ge=1, le=100),
    before_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Busca as mensagens privadas trocadas com o contato especificado."""
    from app.api.v1.endpoints.chat import check_channel_access

    check_channel_access(current_user, "dm", None, db)
    return get_dm_messages_history(db, current_user, contact_id=contact_id, limit=limit, before_id=before_id)


@router.get("/media/{filename}", include_in_schema=False)
def get_chat_media(filename: str):
    """Serve um arquivo de mídia do chat armazenado localmente no servidor."""
    filepath = safe_resolve_file(CHAT_MEDIA_DIR, filename)
    return FileResponse(str(filepath), headers=SAFE_FILE_HEADERS)


@router.websocket("/ws")
async def chat_websocket_endpoint(
    websocket: WebSocket,
    token: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """
    Endpoint WebSocket para comunicação em tempo real no Chat da Comunidade.
    Permite receber novas mensagens, curtidas, fixações e exclusões instantaneamente.

    O token vem no cabeçalho Sec-WebSocket-Protocol, para não aparecer em logs de URL.
    O parâmetro ?token= continua aceito para navegadores com a versão antiga em cache
    e para o app Android já instalado.
    """
    auth_token = token
    subprotocol = None
    offered = websocket.scope.get("subprotocols") or []
    if len(offered) == 2 and offered[0] == CHAT_WS_PROTOCOL:
        subprotocol, auth_token = offered

    if not auth_token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    payload = decode_access_token(auth_token)
    if not payload or "sub" not in payload:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    user_id = payload.get("sub")
    try:
        user = db.query(User).filter(User.id == int(user_id)).first()
        if not user or not user.is_active or not validate_token_version(user, payload.get("token_version")):
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        user_name = user.name
        user_role = user.role
        u_id = user.id
    except Exception as exc:
        logger.error(f"Erro ao autenticar usuário no WebSocket do Chat: {exc}")
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await chat_manager.connect(websocket, u_id, user_role, user_name, subprotocol=subprotocol)
    mark_user_activity(db, u_id)

    try:
        while True:
            raw_text = await websocket.receive_text()
            try:
                msg_data = json.loads(raw_text)
                if msg_data.get("type") == "ping":
                    mark_user_activity(db, u_id)
                    await websocket.send_text(json.dumps({"type": "pong"}))
            except Exception:
                pass
    except (WebSocketDisconnect, Exception) as exc:
        logger.debug(f"Desconexão no WebSocket do Chat: {exc}")
    finally:
        await chat_manager.disconnect(websocket)
        mark_user_activity(db, u_id)
