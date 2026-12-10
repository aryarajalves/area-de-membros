"""Checagens de integridade da plataforma: Comece Aqui, Drip Content, Webhooks, Certificados e Integrações."""
import os
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logger import logger
from app.models.certificate import Certificate
from app.models.course import Course, CourseBundle, Lesson, LessonProgress, Module, UserCourse
from app.models.tutor_ia import AiKnowledgeChunk, AiTutorSetting
from app.models.tutorial import Tutorial
from app.models.webhook import Webhook, WebhookLog


def audit_tutorials(
    db: Session,
    probe_media_fn: Callable[[str], Dict[str, Any]],
    check_media_urls: bool = True,
) -> Dict[str, Any]:
    """Audita tutoriais da tela Comece Aqui (vídeos e artigos em texto)."""
    issues: List[Dict[str, Any]] = []
    tutorials = db.query(Tutorial).filter(Tutorial.is_active == True).order_by(Tutorial.order_index.asc()).all()
    for tut in tutorials:
        ctype = (tut.content_type or "video").lower()
        if ctype == "video":
            if not tut.video_url:
                issues.append({
                    "course_id": None, "course_title": "Comece Aqui (Tutoriais)",
                    "module_title": "Onboarding", "lesson_id": tut.id, "lesson_title": tut.title,
                    "severity": "error", "category": "tutorial",
                    "message": "Tutorial de vídeo sem URL ou arquivo vinculado.",
                    "recommendation": "Acesse 'Comece Aqui', edite este tutorial e envie o arquivo de vídeo ou cole um link válido (YouTube/Vimeo).",
                })
            elif check_media_urls:
                probe = probe_media_fn(tut.video_url)
                if not probe["ok"]:
                    issues.append({
                        "course_id": None, "course_title": "Comece Aqui (Tutoriais)",
                        "module_title": "Onboarding", "lesson_id": tut.id, "lesson_title": tut.title,
                        "severity": "error", "category": "tutorial",
                        "message": f"Vídeo do tutorial inacessível (HTTP {probe.get('status_code') or probe.get('error')}).",
                        "recommendation": "Reenvie o vídeo ou verifique se o link externo/Backblaze B2 continua público e válido.",
                    })
        elif ctype == "text":
            if not (tut.text_content and tut.text_content.strip()):
                issues.append({
                    "course_id": None, "course_title": "Comece Aqui (Tutoriais)",
                    "module_title": "Onboarding", "lesson_id": tut.id, "lesson_title": tut.title,
                    "severity": "warning", "category": "tutorial",
                    "message": "Tutorial em artigo sem conteúdo textual.",
                    "recommendation": "Edite o tutorial na aba 'Comece Aqui' e preencha o texto do artigo antes de publicar.",
                })
    return {"total_tutorials": len(tutorials), "issues": issues}


def audit_course_rules_and_certificates(
    course: Course,
    modules: List[Module],
    lessons: List[Lesson],
) -> List[Dict[str, Any]]:
    """Verifica regras de liberação (Drip Content) e configuração de certificados."""
    issues: List[Dict[str, Any]] = []

    if course.certificate_enabled and (course.workload_hours is None or course.workload_hours <= 0):
        issues.append({
            "course_id": course.id, "course_title": course.title,
            "module_title": "-", "lesson_id": None, "lesson_title": "Certificado",
            "severity": "warning", "category": "certificate",
            "message": "Certificado habilitado sem carga horária válida (workload_hours <= 0).",
            "recommendation": "Abra a edição do curso e preencha a carga horária (em horas) para que o certificado seja emitido corretamente.",
        })

    if course.is_published and modules and all((m.release_type or "immediate") == "closed" for m in modules):
        issues.append({
            "course_id": course.id, "course_title": course.title,
            "module_title": "-", "lesson_id": None, "lesson_title": "Liberação de Módulos",
            "severity": "warning", "category": "drip",
            "message": "Curso publicado está com todos os módulos fechados para alunos.",
            "recommendation": "Abra o curso e libere ao menos um módulo como 'Imediato' ou 'Data específica' se já houver alunos matriculados.",
        })

    mod_map = {m.id: m for m in modules}
    for mod in modules:
        if mod.release_type == "specific_date" and not mod.release_date:
            issues.append({
                "course_id": course.id, "course_title": course.title,
                "module_title": mod.title, "lesson_id": None, "lesson_title": mod.title,
                "severity": "error", "category": "drip",
                "message": "Módulo configurado para data específica, mas sem data definida.",
                "recommendation": "Edite o módulo e informe a data/hora de liberação ou mude o modo para 'Imediato'.",
            })

    for lesson in lessons:
        if lesson.release_type == "specific_date" and not lesson.release_date:
            mod_title = mod_map.get(lesson.module_id).title if lesson.module_id in mod_map else "Módulo"
            issues.append({
                "course_id": course.id, "course_title": course.title,
                "module_title": mod_title, "lesson_id": lesson.id, "lesson_title": lesson.title,
                "severity": "error", "category": "drip",
                "message": "Aula configurada para data específica, mas sem data definida.",
                "recommendation": "Edite a aula e informe a data/hora de liberação ou altere para 'Imediato'.",
            })

    return issues


def audit_webhooks(db: Session) -> Dict[str, Any]:
    """Audita webhooks ativos e falhas recentes de disparo."""
    issues: List[Dict[str, Any]] = []
    webhooks = db.query(Webhook).filter(Webhook.is_active == True).all()
    for wh in webhooks:
        if not wh.url or not wh.url.startswith(("http://", "https://")):
            issues.append({
                "course_id": wh.course_id, "course_title": "Webhooks",
                "module_title": "Integrações", "lesson_id": None, "lesson_title": wh.name,
                "severity": "warning", "category": "webhook",
                "message": "Webhook ativo com URL inválida.",
                "recommendation": "Vá em 'Integrações' e corrija a URL do webhook (deve começar com http:// ou https://) ou desative-o.",
            })

    cutoff = datetime.now(timezone.utc) - timedelta(days=7)
    recent_failures = (
        db.query(WebhookLog)
        .join(Webhook, Webhook.id == WebhookLog.webhook_id)
        .filter(Webhook.is_active == True, WebhookLog.success == False, WebhookLog.created_at >= cutoff)
        .count()
    )
    if recent_failures > 0:
        issues.append({
            "course_id": None, "course_title": "Webhooks",
            "module_title": "Últimos 7 dias", "lesson_id": None, "lesson_title": "Disparos de Webhook",
            "severity": "warning", "category": "webhook",
            "message": f"{recent_failures} falha(s) de disparo de webhook nos últimos 7 dias.",
            "recommendation": "Acesse a aba 'Integrações', confira os logs de disparo dos webhooks e verifique se o servidor de destino (Kiwify/n8n/Typebot) está respondendo 200 OK.",
        })
    return {"active_webhooks": len(webhooks), "recent_failures": recent_failures, "issues": issues}


def audit_integrations(db: Session) -> Dict[str, Any]:
    """Verifica saúde de Redis, Backblaze B2, E-mail e Tutor IA (sem expor segredos)."""
    issues: List[Dict[str, Any]] = []
    integrations: Dict[str, Dict[str, Any]] = {}

    # 1. Redis
    redis_url = getattr(settings, "REDIS_URL", None) or os.getenv("REDIS_URL", "")
    if not redis_url:
        integrations["redis"] = {"status": "warning", "detail": "REDIS_URL não configurado"}
    else:
        try:
            import redis
            t0 = time.perf_counter()
            client = redis.from_url(redis_url, socket_connect_timeout=2, socket_timeout=2)
            client.ping()
            ms = round((time.perf_counter() - t0) * 1000, 2)
            integrations["redis"] = {"status": "ok", "detail": f"Conectado ({ms} ms)"}
        except Exception as exc:
            logger.warning(f"[PlatformHealth] Falha ao pingar Redis: {exc}")
            integrations["redis"] = {"status": "error", "detail": "Falha de conexão com Redis"}
            issues.append({
                "course_id": None, "course_title": "Infraestrutura",
                "module_title": "Redis", "lesson_id": None, "lesson_title": "Redis Cache / PubSub",
                "severity": "error", "category": "integration",
                "message": "Não foi possível conectar ao Redis.",
                "recommendation": "Verifique se o container 'area_de_membros_redis' está rodando e se a variável REDIS_URL no .env está correta.",
            })

    # 2. Backblaze B2 / Storage
    b2_ok = bool(getattr(settings, "B2_KEY_ID", "") and getattr(settings, "B2_APPLICATION_KEY", "") and getattr(settings, "B2_BUCKET_NAME", ""))
    integrations["storage_b2"] = {
        "status": "ok" if b2_ok else "warning",
        "detail": "Credenciais B2 configuradas" if b2_ok else "Credenciais B2 ausentes",
    }

    # 3. E-mail (Resend ou SMTP)
    has_resend = bool(os.getenv("RESEND_API_KEY", ""))
    has_smtp = bool(os.getenv("SMTP_HOST", ""))
    email_ok = has_resend or has_smtp
    integrations["email"] = {
        "status": "ok" if email_ok else "warning",
        "detail": "Resend configurado" if has_resend else ("SMTP configurado" if has_smtp else "Nenhum provedor de e-mail configurado"),
    }

    # 4. Tutor IA / OpenAI
    openai_ok = bool(os.getenv("OPENAI_API_KEY", ""))
    tutor_setting = db.query(AiTutorSetting).first()
    tutor_enabled = bool(tutor_setting and tutor_setting.is_enabled)
    chunks_count = db.query(AiKnowledgeChunk).count() if tutor_enabled else 0
    if tutor_enabled and not openai_ok:
        integrations["tutor_ia"] = {"status": "error", "detail": "Tutor IA ativo sem OPENAI_API_KEY"}
        issues.append({
            "course_id": None, "course_title": "Tutor IA",
            "module_title": "Configuração", "lesson_id": None, "lesson_title": "Chave OpenAI",
            "severity": "error", "category": "integration",
            "message": "Tutor IA está ativado, mas OPENAI_API_KEY não está configurada.",
            "recommendation": "Adicione OPENAI_API_KEY no arquivo .env do backend e reinicie o container.",
        })
    elif tutor_enabled and chunks_count == 0:
        integrations["tutor_ia"] = {"status": "warning", "detail": "Tutor ativo, mas base RAG vazia (0 chunks)"}
        issues.append({
            "course_id": None, "course_title": "Tutor IA",
            "module_title": "Base RAG", "lesson_id": None, "lesson_title": "Indexação",
            "severity": "warning", "category": "integration",
            "message": "Tutor IA está ativado, mas não há conteúdo indexado na base de conhecimento.",
            "recommendation": "Abra um módulo do curso e clique em indexar/sincronizar aulas para o RAG do Tutor IA.",
        })
    else:
        integrations["tutor_ia"] = {
            "status": "ok",
            "detail": f"Ativo ({chunks_count} chunks)" if tutor_enabled else "Desativado",
        }

    return {"integrations": integrations, "issues": issues}


def audit_bundles_and_certificates(db: Session, course_id: int | None = None) -> Dict[str, Any]:
    """Verifica inconsistências de Combos (CourseBundle) e alunos 100% sem certificado emitido."""
    issues: List[Dict[str, Any]] = []
    missing_bundle_grants = 0
    missing_certificates = 0

    # 1. Combos: aluno tem curso pai mas não tem acesso ao curso filho
    bundle_q = db.query(CourseBundle)
    if course_id is not None:
        bundle_q = bundle_q.filter(CourseBundle.parent_course_id == course_id)
    bundles = bundle_q.all()
    if bundles:
        parent_ids = list({b.parent_course_id for b in bundles})
        parent_access = db.query(UserCourse.user_id, UserCourse.course_id).filter(UserCourse.course_id.in_(parent_ids)).all()
        child_ids = list({b.bundled_course_id for b in bundles})
        child_access = set(db.query(UserCourse.user_id, UserCourse.course_id).filter(UserCourse.course_id.in_(child_ids)).all())
        children_by_parent: Dict[int, List[int]] = {}
        for b in bundles:
            children_by_parent.setdefault(b.parent_course_id, []).append(b.bundled_course_id)
        for uid, pid in parent_access:
            for cid in children_by_parent.get(pid, []):
                if (uid, cid) not in child_access:
                    missing_bundle_grants += 1

    if missing_bundle_grants > 0:
        issues.append({
            "course_id": course_id, "course_title": "Combos de Cursos",
            "module_title": "Matrículas", "lesson_id": None, "lesson_title": "Liberação de Combo",
            "severity": "warning", "category": "bundle",
            "message": f"{missing_bundle_grants} vínculo(s) de curso filho de combo não liberado(s) para alunos do curso pai.",
            "recommendation": "Edite o curso combo e salve novamente ou sincronize os acessos dos alunos deste combo.",
        })

    # 2. Certificados: curso com certificado habilitado e aluno com 100% das aulas sem registro em certificates
    cert_courses_q = db.query(Course).filter(Course.certificate_enabled == True, Course.item_type != "tool")
    if course_id is not None:
        cert_courses_q = cert_courses_q.filter(Course.id == course_id)
    for c in cert_courses_q.all():
        total_c_lessons = (
            db.query(func.count(Lesson.id))
            .join(Module, Module.id == Lesson.module_id)
            .filter(Module.course_id == c.id)
            .scalar() or 0
        )
        if total_c_lessons == 0:
            continue
        completed_by_user = (
            db.query(LessonProgress.user_id, func.count(LessonProgress.lesson_id))
            .join(Lesson, Lesson.id == LessonProgress.lesson_id)
            .join(Module, Module.id == Lesson.module_id)
            .filter(Module.course_id == c.id, LessonProgress.is_completed == True)
            .group_by(LessonProgress.user_id)
            .having(func.count(LessonProgress.lesson_id) >= total_c_lessons)
            .all()
        )
        if not completed_by_user:
            continue
        issued_users = {
            uid for (uid,) in db.query(Certificate.user_id).filter(Certificate.course_id == c.id).all()
        }
        missing_for_course = sum(1 for uid, _ in completed_by_user if uid not in issued_users)
        if missing_for_course > 0:
            missing_certificates += missing_for_course
            issues.append({
                "course_id": c.id, "course_title": c.title,
                "module_title": "Certificados", "lesson_id": None, "lesson_title": "Emissão 100%",
                "severity": "warning", "category": "certificate",
                "message": f"{missing_for_course} aluno(s) concluíram 100% do curso sem certificado emitido no banco.",
                "recommendation": "O certificado é gerado quando o aluno acessa a tela de conclusão/certificado do curso.",
            })

    return {
        "bundles_checked": len(bundles),
        "missing_bundle_grants": missing_bundle_grants,
        "missing_certificates": missing_certificates,
        "issues": issues,
    }
