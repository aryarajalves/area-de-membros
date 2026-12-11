from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
from math import ceil
from sqlalchemy.orm import Session
from sqlalchemy import desc, or_, func
from fastapi import HTTPException, status
from app.core.logger import logger
from app.models.chat import ChatMessage, ChatMessageLike, ChatMessageMention
from app.models.user import User
from app.models.course import Course, UserCourse
from app.models.gamification import GamificationPoint
from app.schemas.chat import (
    ChatMentionContactItem,
    ChatMentionNotificationItem,
    ChatNotificationItem,
    ChatNotificationCountsResponse,
    ChatUser,
    ChatMemberItem,
    ChatChannelMembersResponse,
    ChatMessageLikeUserItem,
    ChatMessageLikesListResponse,
    ChatDmCandidateItem,
    ChatDmCandidatesResponse,
)


def get_mentionable_contacts(db: Session, limit: int = 100) -> List[ChatMentionContactItem]:
    """Lista usuários ativos para sugestão ao digitar @."""
    users = (
        db.query(User)
        .filter(User.is_active == True)
        .order_by(User.name.asc())
        .limit(limit)
        .all()
    )
    return [
        ChatMentionContactItem(
            id=u.id,
            name=u.name,
            email=u.email,
            role=u.role,
            avatar_url=u.avatar_url,
        )
        for u in users
    ]


def get_chat_media_gallery_items(
    db: Session,
    channel_type: str,
    course_id: Optional[int],
    media_type: Optional[str],
    limit: int = 50,
    offset: int = 0,
) -> Dict[str, Any]:
    """Lista as mensagens com anexos de mídias para a galeria."""
    query = db.query(ChatMessage).filter(
        ChatMessage.channel_type == channel_type,
        ChatMessage.media_url.isnot(None),
        ChatMessage.media_url != "",
    )
    if channel_type == "course":
        query = query.filter(ChatMessage.course_id == course_id)

    if media_type and media_type != "all":
        if media_type == "file":
            query = query.filter(ChatMessage.media_type.in_(["file", "document"]))
        else:
            query = query.filter(ChatMessage.media_type == media_type)

    total = query.count()
    messages = query.order_by(desc(ChatMessage.id)).offset(offset).limit(limit).all()

    items = []
    for msg in messages:
        items.append({
            "id": msg.id,
            "message": msg.message or "",
            "media_url": msg.media_url,
            "media_type": msg.media_type or "file",
            "created_at": msg.created_at.isoformat() if msg.created_at else None,
            "user": {
                "id": msg.user.id if msg.user else 0,
                "name": msg.user.name if msg.user else "Usuário Desconhecido",
                "email": msg.user.email if msg.user else "",
                "role": msg.user.role if msg.user else "aluno",
                "avatar_url": msg.user.avatar_url if msg.user else None,
            }
        })

    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def get_user_chat_notifications(
    db: Session,
    user: User,
    tab: str = "inbox",
    limit: int = 50,
) -> List[ChatNotificationItem]:
    """
    Retorna notificações unificadas do chat para o usuário:
    - 'inbox': Todas as não lidas (menções + respostas em threads)
    - 'mentions': Todas as menções com @ ao usuário
    - 'threads': Respostas dentro das threads iniciadas pelo usuário
    - 'all': Todas combinadas (lidas e não lidas)
    """
    notifications: List[ChatNotificationItem] = []

    # 1. Menções
    if tab in ("inbox", "mentions", "all"):
        query_m = (
            db.query(ChatMessageMention)
            .join(ChatMessage, ChatMessage.id == ChatMessageMention.message_id)
            .filter(ChatMessageMention.mentioned_user_id == user.id)
        )
        if tab == "inbox":
            query_m = query_m.filter(ChatMessageMention.is_read == False)

        mentions = query_m.order_by(desc(ChatMessageMention.created_at)).limit(limit).all()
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
            notifications.append(
                ChatNotificationItem(
                    id=m.id,
                    type="mention",
                    message_id=m.message_id,
                    parent_id=msg.parent_id if msg else None,
                    channel_type=msg.channel_type if msg else "general",
                    course_id=msg.course_id if msg else None,
                    message_text=msg.message if msg else "",
                    sender=sender_info,
                    created_at=m.created_at,
                    is_read=m.is_read,
                )
            )

    # 2. Respostas em Threads do usuário
    if tab in ("inbox", "threads", "all"):
        # Mensagens que são respostas (parent_id is not None)
        # onde o criador da mensagem pai (parent.user_id) é o usuário atual
        # e quem respondeu não é o próprio usuário (user_id != user.id)
        from sqlalchemy.orm import aliased
        ParentMessage = aliased(ChatMessage)

        query_t = (
            db.query(ChatMessage)
            .join(ParentMessage, ChatMessage.parent_id == ParentMessage.id)
            .filter(
                ChatMessage.parent_id.isnot(None),
                ParentMessage.user_id == user.id,
                ChatMessage.user_id != user.id,
            )
        )
        if tab == "inbox":
            query_t = query_t.filter(ChatMessage.is_read == False)

        threads = query_t.order_by(desc(ChatMessage.created_at)).limit(limit).all()
        for t in threads:
            sender_user = t.user
            sender_info = ChatUser(
                id=sender_user.id if sender_user else 0,
                name=sender_user.name if sender_user else "Usuário Desconhecido",
                email=sender_user.email if sender_user else "",
                role=sender_user.role if sender_user else "aluno",
                avatar_url=sender_user.avatar_url if sender_user else None,
            )
            notifications.append(
                ChatNotificationItem(
                    id=t.id,
                    type="thread_reply",
                    message_id=t.id,
                    parent_id=t.parent_id,
                    channel_type=t.channel_type or "general",
                    course_id=t.course_id,
                    message_text=t.message or "",
                    sender=sender_info,
                    created_at=t.created_at,
                    is_read=t.is_read,
                )
            )

    # Ordenar por mais recentes decrescente
    notifications.sort(key=lambda x: x.created_at, reverse=True)
    return notifications[:limit]


def get_chat_notification_counts(db: Session, user: User) -> ChatNotificationCountsResponse:
    """Retorna os contadores de notificações não lidas."""
    from sqlalchemy.orm import aliased
    ParentMessage = aliased(ChatMessage)

    unread_mentions = (
        db.query(ChatMessageMention)
        .filter(
            ChatMessageMention.mentioned_user_id == user.id,
            ChatMessageMention.is_read == False,
        )
        .count()
    )

    unread_threads = (
        db.query(ChatMessage)
        .join(ParentMessage, ChatMessage.parent_id == ParentMessage.id)
        .filter(
            ChatMessage.parent_id.isnot(None),
            ParentMessage.user_id == user.id,
            ChatMessage.user_id != user.id,
            ChatMessage.is_read == False,
        )
        .count()
    )

    return ChatNotificationCountsResponse(
        inbox=unread_mentions + unread_threads,
        mentions=unread_mentions,
        threads=unread_threads,
        total_unread=unread_mentions + unread_threads,
    )


def mark_user_mention_read(db: Session, user: User, mention_id: int):
    """Marca menção individual como lida e notifica via WebSocket."""
    mention = (
        db.query(ChatMessageMention)
        .filter(
            ChatMessageMention.id == mention_id,
            ChatMessageMention.mentioned_user_id == user.id,
        )
        .first()
    )
    if not mention:
        raise HTTPException(status_code=404, detail="Menção não encontrada.")
    mention.is_read = True
    db.commit()
    from app.services.chat_ws_manager import chat_manager
    chat_manager.send_to_user_sync(user.id, "notifications_updated", {"user_id": user.id})
    return {"ok": True, "message": "Menção marcada como lida."}


def mark_user_thread_reply_read(db: Session, user: User, message_id: int):
    """Marca uma resposta em thread do usuário como lida e notifica via WebSocket."""
    from sqlalchemy.orm import aliased
    ParentMessage = aliased(ChatMessage)

    reply_msg = (
        db.query(ChatMessage)
        .join(ParentMessage, ChatMessage.parent_id == ParentMessage.id)
        .filter(
            ChatMessage.id == message_id,
            ChatMessage.parent_id.isnot(None),
            ParentMessage.user_id == user.id,
            ChatMessage.user_id != user.id,
        )
        .first()
    )
    if not reply_msg:
        raise HTTPException(status_code=404, detail="Notificação de thread não encontrada.")

    reply_msg.is_read = True
    db.commit()
    from app.services.chat_ws_manager import chat_manager
    chat_manager.send_to_user_sync(user.id, "notifications_updated", {"user_id": user.id})
    return {"ok": True, "message": "Resposta da thread marcada como lida."}


def mark_user_all_notifications_read(db: Session, user: User):
    """Marca todas as notificações do usuário como lidas e notifica via WebSocket."""
    from sqlalchemy.orm import aliased
    ParentMsg = aliased(ChatMessage)

    db.query(ChatMessageMention).filter(
        ChatMessageMention.mentioned_user_id == user.id,
        ChatMessageMention.is_read == False,
    ).update({"is_read": True}, synchronize_session=False)

    thread_messages = (
        db.query(ChatMessage)
        .join(ParentMsg, ChatMessage.parent_id == ParentMsg.id)
        .filter(
            ChatMessage.parent_id.isnot(None),
            ParentMsg.user_id == user.id,
            ChatMessage.user_id != user.id,
            ChatMessage.is_read == False,
        )
        .all()
    )
    for tm in thread_messages:
        tm.is_read = True

    db.commit()
    from app.services.chat_ws_manager import chat_manager
    chat_manager.send_to_user_sync(user.id, "notifications_updated", {"user_id": user.id})
    return {"ok": True, "message": "Todas as notificações foram marcadas como lidas."}


def get_channel_members(
    db: Session,
    channel_type: str = "general",
    course_id: Optional[int] = None,
    search: Optional[str] = None,
    students_page: int = 1,
    students_limit: int = 20,
) -> ChatChannelMembersResponse:
    """
    Retorna os usuários que têm permissão para visualizar e participar deste canal de chat:
    - Super Admins (acesso global)
    - Administradores (acesso global)
    - Alunos (paginados em até `students_limit` por página, ordenados por online primeiro e A-Z):
        * 'general': Todos os alunos ativos cadastrados no sistema.
        * 'course': Alunos ativos com matrícula válida/não expirada no respectivo curso.
    """
    from app.services.chat_ws_manager import chat_manager

    online_ids = chat_manager.get_online_user_ids()
    channel_name = "Comunidade Geral"
    search_term = (search or "").strip()

    def _apply_search(query):
        if not search_term:
            return query
        pattern = f"%{search_term}%"
        return query.filter(or_(User.name.ilike(pattern), User.email.ilike(pattern)))

    # 1. Super Admins
    superadmin_query = db.query(User).filter(User.role == "superadmin", User.is_active == True)
    superadmin_users = _apply_search(superadmin_query).order_by(User.name.asc()).all()

    # 2. Administradores
    admin_query = db.query(User).filter(User.role == "admin", User.is_active == True)
    admin_users = _apply_search(admin_query).order_by(User.name.asc()).all()

    # 3. Alunos
    if channel_type == "course" and course_id:
        course = db.query(Course).filter(Course.id == course_id).first()
        if course:
            channel_name = f"Curso: {course.title}"
        now = datetime.now(timezone.utc)
        student_query = (
            db.query(User)
            .join(UserCourse, User.id == UserCourse.user_id)
            .filter(
                UserCourse.course_id == course_id,
                User.role.in_(["aluno", "user"]),
                User.is_active == True,
                or_(UserCourse.expires_at.is_(None), UserCourse.expires_at > now),
            )
            .distinct()
        )
        student_users = _apply_search(student_query).order_by(User.name.asc()).all()
    else:
        student_query = db.query(User).filter(User.role.in_(["aluno", "user"]), User.is_active == True)
        student_users = _apply_search(student_query).order_by(User.name.asc()).all()

    def _to_member_item(u: User) -> ChatMemberItem:
        return ChatMemberItem(
            id=u.id,
            name=u.name,
            email=u.email,
            role=u.role,
            avatar_url=u.avatar_url,
            phone=u.phone,
            created_at=u.created_at,
            is_online=u.id in online_ids,
        )

    def _sort_online_first_alpha(items: List[ChatMemberItem]) -> List[ChatMemberItem]:
        return sorted(items, key=lambda item: (not item.is_online, (item.name or "").lower()))

    superadmins_dto = _sort_online_first_alpha([_to_member_item(u) for u in superadmin_users])
    admins_dto = _sort_online_first_alpha([_to_member_item(u) for u in admin_users])
    students_dto = _sort_online_first_alpha([_to_member_item(u) for u in student_users])

    students_total = len(students_dto)
    safe_limit = max(1, min(students_limit, 50))
    students_total_pages = max(1, ceil(students_total / safe_limit))
    safe_page = max(1, min(students_page, students_total_pages))
    start_idx = (safe_page - 1) * safe_limit
    paginated_students = students_dto[start_idx : start_idx + safe_limit]

    total = len(superadmins_dto) + len(admins_dto) + students_total

    return ChatChannelMembersResponse(
        channel_type=channel_type,
        course_id=course_id,
        channel_name=channel_name,
        total_members=total,
        superadmins=superadmins_dto,
        admins=admins_dto,
        students=paginated_students,
        students_total=students_total,
        students_page=safe_page,
        students_limit=safe_limit,
        students_total_pages=students_total_pages,
        students_has_next=safe_page < students_total_pages,
        students_has_prev=safe_page > 1,
    )


def get_dm_candidates(
    db: Session,
    current_user_id: int,
    search: Optional[str] = None,
    role: Optional[str] = "all",
    course_id: Optional[int] = None,
    order_by: str = "name_asc",
    page: int = 1,
    limit: int = 20,
) -> ChatDmCandidatesResponse:
    """
    Lista usuários para iniciar uma nova conversa no DM com filtros avançados:
    - Busca por nome/e-mail
    - Filtro por perfil (all, superadmin, admin, aluno)
    - Filtro por curso matriculado
    - Ordenação (name_asc, name_desc, level_desc, recent, oldest)
    - Paginação de 20 por página
    """
    from app.services.chat_ws_manager import chat_manager
    from app.services.gamification_level_service import calculate_student_level

    query = db.query(User).filter(User.is_active == True, User.id != current_user_id)

    # 1. Filtro por Perfil
    if role and role != "all":
        if role == "admin":
            query = query.filter(User.role.in_(["admin", "superadmin"]))
        elif role == "aluno":
            query = query.filter(User.role.in_(["aluno", "user"]))
        elif role == "superadmin":
            query = query.filter(User.role == "superadmin")

    # 2. Filtro por Busca (Nome ou E-mail)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(or_(User.name.ilike(term), User.email.ilike(term)))

    # 3. Filtro por Curso
    if course_id:
        query = query.join(UserCourse, UserCourse.user_id == User.id).filter(
            UserCourse.course_id == course_id
        )

    # 4. Ordenação
    if order_by == "level_desc":
        pts_subq = (
            db.query(
                GamificationPoint.user_id,
                func.coalesce(func.sum(GamificationPoint.points), 0).label("pts"),
            )
            .group_by(GamificationPoint.user_id)
            .subquery()
        )
        query = query.outerjoin(pts_subq, User.id == pts_subq.c.user_id).order_by(
            desc(func.coalesce(pts_subq.c.pts, 0)), User.name.asc()
        )
    elif order_by == "name_desc":
        query = query.order_by(User.name.desc())
    elif order_by == "recent":
        query = query.order_by(User.created_at.desc())
    elif order_by == "oldest":
        query = query.order_by(User.created_at.asc())
    else:  # name_asc padrão
        query = query.order_by(User.name.asc())

    total = query.count()
    pages = max(1, ceil(total / limit)) if limit > 0 else 1
    offset = max(0, (page - 1) * limit)

    users = query.offset(offset).limit(limit).all()
    user_ids = [u.id for u in users]

    # Carregar Cursos Vinculados
    course_map: Dict[int, List[int]] = {}
    if user_ids:
        uc_rows = (
            db.query(UserCourse.user_id, UserCourse.course_id)
            .filter(UserCourse.user_id.in_(user_ids))
            .all()
        )
        for uid, cid in uc_rows:
            course_map.setdefault(uid, []).append(cid)

    # Carregar Pontos de Gamificação para Nível RPG
    points_map: Dict[int, int] = {}
    if user_ids:
        pts_rows = (
            db.query(
                GamificationPoint.user_id,
                func.coalesce(func.sum(GamificationPoint.points), 0).label("pts"),
            )
            .filter(GamificationPoint.user_id.in_(user_ids))
            .group_by(GamificationPoint.user_id)
            .all()
        )
        for uid, pts in pts_rows:
            points_map[uid] = int(pts)

    online_ids = chat_manager.get_online_user_ids()

    items = []
    for u in users:
        pts = points_map.get(u.id, 0)
        level_info = calculate_student_level(pts)
        items.append(
            ChatDmCandidateItem(
                id=u.id,
                name=u.name,
                email=u.email,
                role=u.role,
                avatar_url=u.avatar_url,
                is_online=u.id in online_ids,
                last_seen_at=u.last_seen_at,
                level=level_info["level"],
                level_title=level_info["level_title"],
                level_tier=level_info["level_tier"],
                total_points=pts,
                course_ids=course_map.get(u.id, []),
            )
        )

    return ChatDmCandidatesResponse(
        items=items,
        total=total,
        page=page,
        limit=limit,
        pages=pages,
    )


def get_message_likes(
    db: Session,
    current_user: User,
    message_id: int,
    page: int = 1,
    limit: int = 10,
) -> ChatMessageLikesListResponse:
    """
    Retorna de forma paginada (máximo 10 por página) os usuários que curtiram/reagiram
    a uma mensagem específica do chat, validando permissão de acesso ao canal (anti-IDOR).
    """
    msg = (
        db.query(ChatMessage)
        .filter(ChatMessage.id == message_id, ChatMessage.is_deleted == False)
        .first()
    )
    if not msg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mensagem não encontrada.",
        )

    # Validação de acesso ao canal da mensagem (prevenção de IDOR)
    if msg.channel_type == "dm":
        allowed_ids = {msg.user_id, msg.recipient_id, msg.dm_thread_admin_id}
        if current_user.role != "superadmin" and current_user.id not in allowed_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Acesso negado a esta mensagem.",
            )
    elif msg.channel_type == "course" and msg.course_id and current_user.role not in ("admin", "superadmin"):
        now = datetime.now(timezone.utc)
        enrolled = (
            db.query(UserCourse)
            .filter(
                UserCourse.user_id == current_user.id,
                UserCourse.course_id == msg.course_id,
                or_(UserCourse.expires_at.is_(None), UserCourse.expires_at > now),
            )
            .first()
        )
        if not enrolled:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Acesso negado a este canal.",
            )

    try:
        from app.services.chat_ws_manager import chat_manager

        online_ids = chat_manager.get_online_user_ids()
        safe_limit = max(1, min(limit, 10))

        base_query = (
            db.query(ChatMessageLike, User)
            .join(User, ChatMessageLike.user_id == User.id)
            .filter(ChatMessageLike.message_id == message_id)
            .order_by(ChatMessageLike.created_at.desc(), ChatMessageLike.id.desc())
        )

        total_likes = base_query.count()
        total_pages = max(1, ceil(total_likes / safe_limit))
        safe_page = max(1, min(page, total_pages))

        rows = base_query.offset((safe_page - 1) * safe_limit).limit(safe_limit).all()

        users_items = [
            ChatMessageLikeUserItem(
                id=u.id,
                name=u.name,
                role=u.role,
                avatar_url=u.avatar_url,
                is_online=u.id in online_ids,
                liked_at=like_row.created_at,
            )
            for like_row, u in rows
        ]

        return ChatMessageLikesListResponse(
            message_id=message_id,
            total_likes=total_likes,
            page=safe_page,
            limit=safe_limit,
            total_pages=total_pages,
            has_next=safe_page < total_pages,
            has_prev=safe_page > 1,
            users=users_items,
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(f"Erro ao listar curtidas da mensagem {message_id}: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro ao carregar a lista de reações da mensagem.",
        )




