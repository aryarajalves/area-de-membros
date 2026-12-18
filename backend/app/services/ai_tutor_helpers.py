import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.logger import logger
from app.models.course import Course, Lesson, LessonTranscription, Module
from app.models.tutor_ia import AiTutorMessage, AiTutorSetting, AiTutorSuggestion
from app.models.user import User

DEFAULT_SYSTEM_PROMPT = """Você é o Tutor de IA da plataforma de membros, especializado no curso "{curso_atual}".
Seu objetivo é guiar o aluno {nome_aluno} com didática acolhedora, objetiva e clara.

Diretrizes Obrigatórias:
1. Responda com base estrita no conteúdo da aula atual "{aula_atual}" e nas transcrições disponíveis.
2. Sempre que oportuno, mencione a minutagem aproximada em que o instrutor aborda o tema (ex: "Aos 02:15 do vídeo...").
3. Se a dúvida do aluno for abordada em outra aula do mesmo curso ou em outros cursos que ele já possui acesso ({outros_cursos_aluno}), indique expressamente o módulo e aula.
4. Se o aluno perguntar sobre outros cursos ou temas não incluídos nos cursos dele, consulte EXCLUSIVAMENTE a lista {cursos_nao_adquiridos}. NUNCA invente cursos que não existam nessa lista; se ela indicar que não há outros cursos disponíveis ou nenhum combinar com o pedido, informe claramente que não há novos cursos cadastrados na plataforma no momento. Se existir um curso compatível na lista, sugira-o pelo nome exato: se houver Link de vendas, envie o link clicável; se estiver como NÃO CADASTRADO, sugira o curso normalmente e informe que ele ainda não possui página de vendas disponível.
5. Se o aluno perguntar sobre quantidade de aulas, duração ou carga horária de módulos ou do curso (ou de outros cursos), consulte a Grade e Cronograma fornecida no contexto e responda com exatidão.
6. Seja conciso: respostas em 2 a 4 parágrafos curtos, formatadas com tópicos e negritos para leitura fluida."""


def get_current_year_month() -> Tuple[datetime, datetime]:
    """Retorna o início e término do mês corrente em UTC para cálculo de cotas mensais."""
    now = datetime.now(timezone.utc)
    start_of_month = datetime(now.year, now.month, 1, 0, 0, 0, tzinfo=timezone.utc)
    if now.month == 12:
        end_of_month = datetime(now.year + 1, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    else:
        end_of_month = datetime(now.year, now.month + 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    return start_of_month, end_of_month


def get_or_create_tutor_settings(db: Session) -> AiTutorSetting:
    """Recupera ou cria as configurações globais do Tutor IA."""
    settings = db.query(AiTutorSetting).first()
    if not settings:
        settings = AiTutorSetting(
            tutor_name="Tutor IA 24h",
            default_monthly_free_questions=3,
            system_prompt=DEFAULT_SYSTEM_PROMPT,
            temperature=0.3,
            model_name="gpt-4o-mini",
            is_enabled=True,
            monthly_price_brl=10.0
        )
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


def get_student_tutor_quota(db: Session, user: User) -> Dict[str, Any]:
    """
    Calcula a cota mensal do aluno para o Tutor IA.
    Retorna o status de assinante, limite total, perguntas utilizadas no mês e perguntas restantes.
    """
    settings = get_or_create_tutor_settings(db)
    is_manager = user.role in ["superadmin", "admin"]
    access_mode = getattr(settings, "access_mode", "public") or "public"
    is_enabled = getattr(settings, "is_enabled", True)
    default_m_msg = "O Tutor IA está temporariamente em manutenção para melhorias pedagógicas e atualizações. O envio de dúvidas voltará a funcionar em breve!"
    maintenance_msg = getattr(settings, "maintenance_message", None) or default_m_msg

    if not is_enabled or access_mode == "disabled":
        is_visible = False
    elif access_mode == "private_team":
        is_visible = is_manager
    else:
        is_visible = True

    is_in_maintenance = (access_mode == "maintenance" and not is_manager)

    # Se for admin, superadmin ou possuir cota VIP (-1)
    is_vip = user.ai_tutor_custom_monthly_limit == -1
    is_subscriber = bool(user.ai_tutor_active)

    # Verifica validade da assinatura se houver expires_at
    if is_subscriber and user.ai_tutor_expires_at:
        now = datetime.now(timezone.utc)
        expires_at_utc = user.ai_tutor_expires_at
        if expires_at_utc.tzinfo is None:
            expires_at_utc = expires_at_utc.replace(tzinfo=timezone.utc)
        if expires_at_utc < now:
            is_subscriber = False

    start_month, end_month = get_current_year_month()

    # Total de perguntas enviadas pelo aluno neste mês
    used_count = db.query(func.count(AiTutorMessage.id)).filter(
        AiTutorMessage.user_id == user.id,
        AiTutorMessage.role == "user",
        AiTutorMessage.created_at >= start_month,
        AiTutorMessage.created_at < end_month
    ).scalar() or 0

    # Custo somado consumido pelo aluno neste mês
    cost_month = db.query(func.sum(AiTutorMessage.cost_brl)).filter(
        AiTutorMessage.user_id == user.id,
        AiTutorMessage.created_at >= start_month,
        AiTutorMessage.created_at < end_month
    ).scalar() or 0.0

    if is_manager or is_vip or is_subscriber:
        total_limit = -1
        remaining = 9999
        can_ask = is_manager or (not is_in_maintenance and is_visible)
    else:
        custom_limit = user.ai_tutor_custom_monthly_limit
        total_limit = custom_limit if custom_limit is not None else settings.default_monthly_free_questions
        remaining = max(0, total_limit - used_count)
        can_ask = (remaining > 0) and (not is_in_maintenance) and is_visible

    return {
        "tutor_name": settings.tutor_name or "Tutor IA 24h",
        "is_active": is_subscriber or is_vip or is_manager,
        "is_subscriber": is_subscriber,
        "is_vip": is_vip,
        "expires_at": user.ai_tutor_expires_at.isoformat() if user.ai_tutor_expires_at else None,
        "total_monthly_limit": total_limit,
        "used_this_month": used_count,
        "remaining_free": remaining,
        "can_ask": can_ask,
        "sales_checkout_url": settings.sales_checkout_url,
        "monthly_price_brl": settings.monthly_price_brl,
        "student_cost_this_month_brl": round(cost_month, 2),
        "is_enabled": is_enabled,
        "access_mode": access_mode,
        "is_visible": is_visible,
        "is_in_maintenance": is_in_maintenance,
        "maintenance_message": maintenance_msg if is_in_maintenance else None,
    }


_PT_STOPWORDS = {
    "como", "para", "sobre", "aula", "aulas", "curso", "cursos", "essa", "esse",
    "isso", "aqui", "onde", "quando", "qual", "quais", "porque", "porquê",
    "pode", "posso", "fazer", "fala", "falou", "explica", "explicar",
    "professor", "instrutor", "vídeo", "video", "tema", "mais", "menos",
    "muito", "muita", "tudo", "nada", "esta", "este", "isto", "pela", "pelo",
    "pelas", "pelos", "entre", "depois", "antes", "agora", "hoje", "sempre",
    "nunca", "tenho", "dúvida", "duvida", "imagem", "print", "analise",
}


def find_related_lesson_mentions(
    db: Session,
    permitted_course_ids: List[int],
    query_text: str,
    current_lesson_id: Optional[int] = None
) -> List[Dict[str, Any]]:
    """
    Busca por palavras-chave relevantes (ignorando stop-words e exigindo 2+ termos
    em comum) entre as aulas dos cursos permitidos para indicar apenas conexões reais.
    """
    if not permitted_course_ids or not query_text:
        return []

    raw_words = [w.lower().strip() for w in re.findall(r'\b\w{4,}\b', query_text) if len(w) >= 4]
    words = list(dict.fromkeys(w for w in raw_words if w not in _PT_STOPWORDS))
    if len(words) < 2:
        return []

    related = []
    # Busca lições de cursos permitidos com transcrição
    query = (
        db.query(Lesson, Module, Course, LessonTranscription)
        .join(Module, Lesson.module_id == Module.id)
        .join(Course, Module.course_id == Course.id)
        .outerjoin(LessonTranscription, Lesson.id == LessonTranscription.lesson_id)
        .filter(Course.id.in_(permitted_course_ids))
    )
    if current_lesson_id:
        query = query.filter(Lesson.id != current_lesson_id)

    candidates = query.limit(40).all()

    for lesson, module, course, trans in candidates:
        match_count = 0
        summary = (trans.summary_markdown or '') if trans else ''
        takeaways = (trans.key_takeaways or '') if trans else ''
        content_haystack = f"{lesson.title} {lesson.description or ''} {summary} {takeaways}".lower()
        for w in words:
            if w in content_haystack:
                match_count += 1
        if match_count >= 2:
            related.append({
                "lesson_id": lesson.id,
                "lesson_title": lesson.title,
                "module_id": module.id,
                "module_title": module.title,
                "course_id": course.id,
                "course_title": course.title,
                "match_score": match_count
            })

    related.sort(key=lambda x: x["match_score"], reverse=True)
    return related[:3]




def record_student_suggestion_if_detected(
    db: Session,
    user_id: int,
    course_id: Optional[int],
    lesson_id: Optional[int],
    message_text: str
):
    """
    Detecta automaticamente intenções de melhoria ou feedback da plataforma enviados pelo aluno
    e armazena na tabela ai_tutor_suggestions para gestão do administrador.
    """
    if not message_text or len(message_text) < 8:
        return None

    triggers = [
        "sugiro", "sugestao", "sugestão", "melhorar", "poderia ter", "podia ter",
        "deveria ter", "feedback", "ideia", "adicionar opcao", "adicionar opção",
        "audio baixo", "áudio baixo", "som baixo", "nao gostei", "não gostei",
        "podiam colocar", "podiam adicionar", "app mobile", "aplicativo"
    ]
    txt_lower = message_text.lower()
    if any(t in txt_lower for t in triggers):
        try:
            sugg = AiTutorSuggestion(
                user_id=user_id,
                course_id=course_id,
                lesson_id=lesson_id,
                suggestion_text=message_text.strip(),
                category="platform_improvement",
                status="new"
            )
            db.add(sugg)
            db.commit()

            # Opção B: Abre chamado interno na Central de Suporte (/admin/suporte)
            if course_id:
                try:
                    from app.models.support import SupportTopic
                    from app.models.course import Course, Lesson
                    from app.models.user import User

                    course = db.query(Course).filter(Course.id == course_id).first()
                    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first() if lesson_id else None
                    u = db.query(User).filter(User.id == user_id).first()

                    c_title = course.title if course else "Curso"
                    l_title = lesson.title if lesson else "Visão Geral do Curso"
                    topic_title = f"💡 [Sugestão Tech Tutor] {l_title[:60]}"

                    topic_content = (
                        f"💡 **Sugestão de melhoria enviada pelo aluno através do Tech Tutor:**\n\n"
                        f"> \"{message_text.strip()}\"\n\n"
                        f"--------------------------------------------------\n"
                        f"📚 **Curso:** {c_title}\n"
                        f"🎬 **Aula:** {l_title}\n"
                        f"👤 **Aluno:** {u.name if u else 'Aluno'} ({u.email if u else ''})"
                    )

                    support_topic = SupportTopic(
                        user_id=user_id,
                        course_id=course_id,
                        title=topic_title,
                        content=topic_content,
                        status="open"
                    )
                    db.add(support_topic)
                    db.commit()
                except Exception as e_sup:
                    logger.warning(f"[TUTOR IA] Falha ao criar chamado de suporte para sugestão: {e_sup}")

            return sugg
        except Exception as e:
            db.rollback()
            logger.warning(f"[TUTOR IA] Falha ao registrar sugestão detectada: {e}")
    return None


def format_unowned_courses_context(unowned_courses: List[Course]) -> str:
    """Formata o catálogo real de cursos não adquiridos com descrição e link da página de vendas."""
    if not unowned_courses:
        return "Nenhum outro curso disponível no momento"
    lines = []
    for c in unowned_courses:
        desc = re.sub(r"\s+", " ", (c.description or "").strip())
        if len(desc) > 160:
            desc = desc[:157] + "..."
        sales_url = (c.sales_page_url or "").strip()
        sales_info = f"Link de vendas: {sales_url}" if sales_url else "Link de vendas: NÃO CADASTRADO"
        desc_info = f" | Sobre: {desc}" if desc else ""
        lines.append(f'- "{c.title}"{desc_info} | {sales_info}')
    return "\n".join(lines)


def record_missing_sales_page_demands(
    db: Session,
    user_id: int,
    lesson_id: Optional[int],
    user_message: str,
    ai_reply: str,
    unowned_without_sales_page: Optional[List[Dict[str, Any]]] = None,
) -> int:
    """Registra demanda em AiTutorSuggestion quando a IA sugere curso sem página de vendas."""
    if not ai_reply:
        return 0

    candidates = unowned_without_sales_page
    if candidates is None:
        from app.models.course import UserCourse
        enrolled_ids = [
            row[0]
            for row in db.query(UserCourse.course_id).filter(UserCourse.user_id == user_id).all()
        ]
        query = db.query(Course.id, Course.title, Course.sales_page_url).filter(
            Course.is_published.is_(True),
            (Course.item_type == "course") | (Course.item_type.is_(None)),
        )
        if enrolled_ids:
            query = query.filter(~Course.id.in_(enrolled_ids))
        candidates = [
            {"id": cid, "title": title}
            for cid, title, sales_url in query.all()
            if not (sales_url or "").strip()
        ]

    if not candidates:
        return 0

    reply_lower = ai_reply.lower()
    created = 0
    for item in candidates:
        title = (item.get("title") or "").strip()
        cid = item.get("id")
        if not title or not cid or title.lower() not in reply_lower:
            continue

        existing = (
            db.query(AiTutorSuggestion.id)
            .filter(
                AiTutorSuggestion.user_id == user_id,
                AiTutorSuggestion.course_id == cid,
                AiTutorSuggestion.category == "curso_sem_pagina_vendas",
                AiTutorSuggestion.status == "new",
            )
            .first()
        )
        if existing:
            continue

        snippet = (user_message or "").strip()[:220]
        db.add(
            AiTutorSuggestion(
                user_id=user_id,
                course_id=cid,
                lesson_id=lesson_id,
                category="curso_sem_pagina_vendas",
                suggestion_text=(
                    f'Aluno demonstrou interesse/perguntou sobre o curso "{title}", '
                    f'que ainda não possui página de vendas cadastrada. Pergunta: "{snippet}"'
                ),
                status="new",
            )
        )
        created += 1

    if created > 0:
        db.commit()
    return created
