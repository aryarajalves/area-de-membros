"""Serviço de Auditoria Automática de Integridade e Performance dos Cursos."""
import ipaddress
import json
import socket
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.core.logger import logger
from app.models.course import (
    Course,
    Lesson,
    LessonAttachment,
    LessonProgress,
    LessonTranscription,
    LessonVideo,
    Module,
    QuizOption,
    QuizQuestion,
)
from app.models.course_audit import CourseHealthAudit
from app.models.user import User
from app.services.platform_health_checks import (
    audit_bundles_and_certificates,
    audit_course_rules_and_certificates,
    audit_integrations,
    audit_tutorials,
    audit_webhooks,
)


def _is_safe_public_http_url(url: str) -> bool:
    """Valida se a URL é http(s) pública, bloqueando IPs privados/loopback (anti-SSRF)."""
    if not url or not isinstance(url, str):
        return False
    try:
        parsed = urlparse(url.strip())
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return False
        host = parsed.hostname.lower()
        if host in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
            return False
        try:
            ip = ipaddress.ip_address(host)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                return False
        except ValueError:
            try:
                resolved = socket.gethostbyname(host)
                ip = ipaddress.ip_address(resolved)
                if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                    return False
            except Exception:
                return False
        return True
    except Exception:
        return False


def _probe_media_url(url: str, timeout: float = 4.0) -> Dict[str, Any]:
    """Testa acessibilidade e TTFB de uma URL de mídia sem baixar o arquivo inteiro."""
    if url.startswith("/"):
        return {"ok": True, "status_code": 200, "ttfb_ms": 0.0, "skipped_local": True}
    if not _is_safe_public_http_url(url):
        return {"ok": False, "status_code": None, "ttfb_ms": 0.0, "error": "URL inválida ou bloqueada por segurança"}

    start = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            resp = client.head(url)
            if resp.status_code in (403, 405):
                resp = client.get(url, headers={"Range": "bytes=0-0"})
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            ok = 200 <= resp.status_code < 400
            return {"ok": ok, "status_code": resp.status_code, "ttfb_ms": elapsed_ms}
    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        return {"ok": False, "status_code": None, "ttfb_ms": elapsed_ms, "error": str(exc)[:120]}


class _SqlQueryProfiler:
    """Context manager para contar queries SQL e latência no SQLAlchemy."""

    def __init__(self, bind_engine):
        self.engine = bind_engine
        self.count = 0
        self.total_ms = 0.0
        self._starts: Dict[int, float] = {}

    def _before(self, conn, cursor, statement, parameters, context, executemany):
        self._starts[id(context)] = time.perf_counter()

    def _after(self, conn, cursor, statement, parameters, context, executemany):
        self.count += 1
        t0 = self._starts.pop(id(context), None)
        if t0 is not None:
            self.total_ms += (time.perf_counter() - t0) * 1000

    def __enter__(self):
        event.listen(self.engine, "before_cursor_execute", self._before)
        event.listen(self.engine, "after_cursor_execute", self._after)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        event.remove(self.engine, "before_cursor_execute", self._before)
        event.remove(self.engine, "after_cursor_execute", self._after)


def _classify_perf(load_ms: float, sql_queries: int) -> str:
    if load_ms > 500 or sql_queries > 40:
        return "slow"
    if load_ms > 150 or sql_queries > 20:
        return "attention"
    return "fast"


def _run_completion_simulation(db: Session, target_lesson: Optional[Lesson]) -> Dict[str, Any]:
    """Simula marcação de conclusão de aula em savepoint com rollback automático."""
    if not target_lesson:
        return {"tested": False, "ok": True, "duration_ms": 0.0, "detail": "Nenhuma aula disponível para simulação."}

    sim_user = db.query(User).filter(User.is_active == True).order_by(User.id.asc()).first()
    if not sim_user:
        return {"tested": False, "ok": True, "duration_ms": 0.0, "detail": "Nenhum usuário ativo para simulação."}

    t0 = time.perf_counter()
    try:
        with db.begin_nested():
            existing = (
                db.query(LessonProgress)
                .filter(LessonProgress.user_id == sim_user.id, LessonProgress.lesson_id == target_lesson.id)
                .first()
            )
            if existing:
                existing.is_completed = True
                prog = existing
            else:
                prog = LessonProgress(
                    user_id=sim_user.id,
                    lesson_id=target_lesson.id,
                    is_completed=True,
                )
                db.add(prog)
            db.flush()

            verified = (
                db.query(LessonProgress)
                .filter(LessonProgress.user_id == sim_user.id, LessonProgress.lesson_id == target_lesson.id)
                .first()
            )
            ok = bool(verified and verified.is_completed)
            raise _RollbackSavepoint()
    except _RollbackSavepoint:
        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        return {
            "tested": True,
            "ok": ok,
            "lesson_id": target_lesson.id,
            "lesson_title": target_lesson.title,
            "duration_ms": duration_ms,
        }
    except Exception as exc:
        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        logger.error(f"[CourseHealthAudit] Falha na simulação de conclusão da aula #{target_lesson.id}: {exc}")
        return {
            "tested": True,
            "ok": False,
            "lesson_id": target_lesson.id,
            "lesson_title": target_lesson.title,
            "duration_ms": duration_ms,
            "error": str(exc)[:180],
        }


class _RollbackSavepoint(Exception):
    """Exceção interna para reverter o savepoint de simulação sem afetar dados reais."""


def run_course_health_audit(
    db: Session,
    *,
    course_id: Optional[int] = None,
    trigger_type: str = "manual",
    triggered_by_user_id: Optional[int] = None,
    check_media_urls: bool = True,
    simulate_completion: bool = True,
) -> Dict[str, Any]:
    """Executa auditoria completa de integridade e velocidade dos cursos e persiste no banco."""
    audit_start = time.perf_counter()
    bind_engine = db.get_bind()

    # 1. Mede velocidade da Vitrine de Cursos
    with _SqlQueryProfiler(bind_engine) as vitrine_prof:
        courses_query = db.query(Course).filter(Course.item_type != "tool").order_by(Course.order_index.asc(), Course.id.asc())
        if course_id is not None:
            courses_query = courses_query.filter(Course.id == course_id)
        courses = courses_query.all()
    vitrine_ms = round(vitrine_prof.total_ms, 2)

    issues: List[Dict[str, Any]] = []
    courses_detail: List[Dict[str, Any]] = []
    media_ttfb_samples: List[float] = []
    total_lessons = 0
    healthy_lessons = 0
    total_sql_queries = vitrine_prof.count
    query_times_ms: List[float] = [vitrine_ms] if courses else []
    first_lesson_for_sim: Optional[Lesson] = None
    probe_cache: Dict[str, Dict[str, Any]] = {}

    def _cached_probe(url: str) -> Dict[str, Any]:
        if url not in probe_cache:
            probe_cache[url] = _probe_media_url(url, timeout=3.0)
        return probe_cache[url]

    for course in courses:
        with _SqlQueryProfiler(bind_engine) as course_prof:
            t_c0 = time.perf_counter()
            modules = (
                db.query(Module)
                .filter(Module.course_id == course.id)
                .order_by(Module.order_index.asc(), Module.id.asc())
                .all()
            )
            mod_ids = [m.id for m in modules]
            lessons = (
                db.query(Lesson)
                .filter(Lesson.module_id.in_(mod_ids))
                .order_by(Lesson.order_index.asc(), Lesson.id.asc())
                .all()
            ) if mod_ids else []
            lesson_ids = [l.id for l in lessons]

            videos = db.query(LessonVideo).filter(LessonVideo.lesson_id.in_(lesson_ids)).all() if lesson_ids else []
            attachments = db.query(LessonAttachment).filter(LessonAttachment.lesson_id.in_(lesson_ids)).all() if lesson_ids else []
            transcriptions = db.query(LessonTranscription).filter(LessonTranscription.lesson_id.in_(lesson_ids)).all() if lesson_ids else []
            questions = db.query(QuizQuestion).filter(QuizQuestion.lesson_id.in_(lesson_ids)).all() if lesson_ids else []
            q_ids = [q.id for q in questions]
            options = db.query(QuizOption).filter(QuizOption.question_id.in_(q_ids)).all() if q_ids else []
            course_load_ms = round((time.perf_counter() - t_c0) * 1000, 2)

            if check_media_urls:
                urls_to_prewarm: List[str] = []
                for lesson in lessons:
                    if (lesson.content_type or "video").lower() == "video":
                        l_vids = [v.video_url for v in videos if v.lesson_id == lesson.id and v.video_url]
                        if not l_vids and lesson.video_url:
                            l_vids = [lesson.video_url]
                        urls_to_prewarm.extend(l_vids[:5])
                urls_to_prewarm.extend([att.file_url for att in attachments if att.file_url])
                unique_urls = [u for u in dict.fromkeys(urls_to_prewarm) if u and u not in probe_cache]
                if unique_urls:
                    with ThreadPoolExecutor(max_workers=12) as pool:
                        results = list(pool.map(lambda u: _probe_media_url(u, timeout=3.0), unique_urls))
                    for u, res in zip(unique_urls, results):
                        probe_cache[u] = res

        total_sql_queries += course_prof.count
        query_times_ms.append(course_load_ms)

        mod_map = {m.id: m for m in modules}
        videos_by_lesson: Dict[int, List[LessonVideo]] = {}
        for v in videos:
            videos_by_lesson.setdefault(v.lesson_id, []).append(v)
        att_by_lesson: Dict[int, List[LessonAttachment]] = {}
        for a in attachments:
            att_by_lesson.setdefault(a.lesson_id, []).append(a)
        trans_by_lesson = {t.lesson_id: t for t in transcriptions}
        q_by_lesson: Dict[int, List[QuizQuestion]] = {}
        for q in questions:
            q_by_lesson.setdefault(q.lesson_id, []).append(q)
        opt_by_q: Dict[int, List[QuizOption]] = {}
        for o in options:
            opt_by_q.setdefault(o.question_id, []).append(o)

        for lesson in lessons:
            total_lessons += 1
            if first_lesson_for_sim is None:
                first_lesson_for_sim = lesson
            mod_title = mod_map.get(lesson.module_id).title if lesson.module_id in mod_map else "Módulo"
            lesson_has_error = False
            lesson_has_warning = False
            ctype = (lesson.content_type or "video").lower()

            if ctype == "video":
                l_videos = videos_by_lesson.get(lesson.id, [])
                urls_to_check = [v.video_url for v in l_videos if v.video_url]
                if not urls_to_check and lesson.video_url:
                    urls_to_check = [lesson.video_url]

                if not urls_to_check:
                    lesson_has_error = True
                    issues.append({
                        "course_id": course.id, "course_title": course.title,
                        "module_title": mod_title, "lesson_id": lesson.id, "lesson_title": lesson.title,
                        "severity": "error", "category": "video",
                        "message": "Aula de vídeo sem URL ou arquivo vinculado.",
                        "recommendation": "Abra a aula no curso, faça upload do vídeo ou informe uma URL válida (MP4/YouTube/Vimeo).",
                    })
                elif check_media_urls:
                    for idx, v_url in enumerate(urls_to_check[:5], start=1):
                        probe = _cached_probe(v_url)
                        if probe.get("ttfb_ms"):
                            media_ttfb_samples.append(probe["ttfb_ms"])
                        if not probe["ok"]:
                            lesson_has_error = True
                            issues.append({
                                "course_id": course.id, "course_title": course.title,
                                "module_title": mod_title, "lesson_id": lesson.id, "lesson_title": lesson.title,
                                "severity": "error", "category": "video",
                                "message": f"Parte/Vídeo #{idx} inacessível (HTTP {probe.get('status_code') or probe.get('error')}).",
                                "recommendation": "Reenvie esta parte do vídeo ou verifique se o arquivo no Backblaze B2/CDN não foi removido ou bloqueado.",
                            })

            elif ctype == "text":
                if not (lesson.text_content and lesson.text_content.strip()):
                    lesson_has_error = True
                    issues.append({
                        "course_id": course.id, "course_title": course.title,
                        "module_title": mod_title, "lesson_id": lesson.id, "lesson_title": lesson.title,
                        "severity": "error", "category": "text",
                        "message": "Aula em texto sem conteúdo preenchido.",
                        "recommendation": "Edite a aula no curso e adicione o conteúdo em texto/Markdown.",
                    })

            elif ctype == "quiz":
                l_qs = q_by_lesson.get(lesson.id, [])
                if not l_qs:
                    lesson_has_error = True
                    issues.append({
                        "course_id": course.id, "course_title": course.title,
                        "module_title": mod_title, "lesson_id": lesson.id, "lesson_title": lesson.title,
                        "severity": "error", "category": "quiz",
                        "message": "Quiz sem nenhuma pergunta cadastrada.",
                        "recommendation": "Edite a aula de Quiz e cadastre ao menos 1 pergunta com alternativas.",
                    })
                else:
                    for q in l_qs:
                        q_opts = opt_by_q.get(q.id, [])
                        if not any(o.is_correct for o in q_opts):
                            lesson_has_warning = True
                            issues.append({
                                "course_id": course.id, "course_title": course.title,
                                "module_title": mod_title, "lesson_id": lesson.id, "lesson_title": lesson.title,
                                "severity": "warning", "category": "quiz",
                                "message": "Pergunta de quiz sem alternativa marcada como correta.",
                                "recommendation": "Edite as perguntas do Quiz e marque pelo menos 1 alternativa como correta.",
                            })

            # Checa anexos
            for att in att_by_lesson.get(lesson.id, []):
                if not att.file_url:
                    lesson_has_warning = True
                    issues.append({
                        "course_id": course.id, "course_title": course.title,
                        "module_title": mod_title, "lesson_id": lesson.id, "lesson_title": lesson.title,
                        "severity": "warning", "category": "attachment",
                        "message": f"Anexo '{att.title or att.id}' sem URL.",
                        "recommendation": "Edite a aula e reenvie o arquivo do anexo ou remova o anexo vazio.",
                    })
                elif check_media_urls:
                    probe = _cached_probe(att.file_url)
                    if not probe["ok"]:
                        lesson_has_warning = True
                        issues.append({
                            "course_id": course.id, "course_title": course.title,
                            "module_title": mod_title, "lesson_id": lesson.id, "lesson_title": lesson.title,
                            "severity": "warning", "category": "attachment",
                            "message": f"Anexo '{att.title or att.id}' inacessível (HTTP {probe.get('status_code') or probe.get('error')}).",
                            "recommendation": "Reenvie este arquivo anexo na aula para gerar uma nova URL válida.",
                        })

            # Checa transcrição IA com falha
            trans = trans_by_lesson.get(lesson.id)
            if trans and trans.status == "error":
                lesson_has_warning = True
                issues.append({
                    "course_id": course.id, "course_title": course.title,
                    "module_title": mod_title, "lesson_id": lesson.id, "lesson_title": lesson.title,
                    "severity": "warning", "category": "ai_transcription",
                    "message": "Transcrição/Resumo IA com status de erro.",
                    "recommendation": "Abra a aba de Transcrição IA na aula e clique em 'Tentar Novamente'.",
                })

            if not lesson_has_error and not lesson_has_warning:
                healthy_lessons += 1

        issues.extend(audit_course_rules_and_certificates(course, modules, lessons))

        perf_status = _classify_perf(course_load_ms, course_prof.count)
        if perf_status == "slow":
            issues.append({
                "course_id": course.id, "course_title": course.title,
                "module_title": "-", "lesson_id": None, "lesson_title": "Performance do Curso",
                "severity": "warning", "category": "performance",
                "message": f"Carregamento lento no banco: {course_load_ms}ms ({course_prof.count} queries SQL).",
                "recommendation": "Considere ativar cache no Redis para este curso ou revisar índices/queries N+1 se o tempo continuar alto em produção.",
            })

        courses_detail.append({
            "course_id": course.id,
            "title": course.title,
            "modules_count": len(modules),
            "lessons_count": len(lessons),
            "load_ms": course_load_ms,
            "sql_queries": course_prof.count,
            "perf_status": perf_status,
        })

    # Simulação funcional de conclusão de aula
    completion_sim = (
        _run_completion_simulation(db, first_lesson_for_sim)
        if simulate_completion
        else {"tested": False, "ok": True, "duration_ms": 0.0}
    )
    if completion_sim.get("tested") and not completion_sim.get("ok"):
        issues.append({
            "course_id": course_id,
            "course_title": courses[0].title if len(courses) == 1 else "Plataforma",
            "module_title": "-",
            "lesson_id": completion_sim.get("lesson_id"),
            "lesson_title": completion_sim.get("lesson_title") or "Simulação de Conclusão",
            "severity": "error",
            "category": "completion_simulation",
            "message": f"Falha ao simular conclusão de aula no banco: {completion_sim.get('error', 'não persistiu')}",
            "recommendation": "Verifique os logs do backend e a integridade da tabela 'lesson_progress' no PostgreSQL.",
        })

    # Checagens de Plataforma (Integrações, Combos/Certificados, Comece Aqui e Webhooks)
    integ_res = audit_integrations(db)
    issues.extend(integ_res["issues"])
    bc_res = audit_bundles_and_certificates(db, course_id=course_id)
    issues.extend(bc_res["issues"])

    tutorials_count = 0
    webhooks_summary = None
    if course_id is None:
        tut_res = audit_tutorials(db, _cached_probe, check_media_urls=check_media_urls)
        tutorials_count = tut_res["total_tutorials"]
        issues.extend(tut_res["issues"])

        wh_res = audit_webhooks(db)
        webhooks_summary = {"active": wh_res["active_webhooks"], "recent_failures": wh_res["recent_failures"]}
        issues.extend(wh_res["issues"])

    def _cat_status(cats: tuple[str, ...]) -> str:
        sevs = [i["severity"] for i in issues if i.get("category") in cats]
        if "error" in sevs:
            return "error"
        if "warning" in sevs:
            return "warning"
        return "ok"

    checklist = [
        {"id": "lessons_media", "label": "Vídeos, Textos, Quizzes e Anexos", "status": _cat_status(("video", "text", "quiz", "attachment", "ai_transcription")), "detail": f"{healthy_lessons}/{total_lessons} aulas saudáveis"},
        {"id": "drip", "label": "Regras de Liberação (Drip Content)", "status": _cat_status(("drip",)), "detail": "Sem travas pendentes" if _cat_status(("drip",)) == "ok" else "Revisar datas/módulos"},
        {"id": "completion_sim", "label": "Simulação de Conclusão no Banco", "status": "ok" if completion_sim.get("ok") else "error", "detail": f"OK ({completion_sim.get('duration_ms', 0)} ms)" if completion_sim.get("tested") and completion_sim.get("ok") else ("Falhou" if completion_sim.get("tested") else "Desativada")},
        {"id": "bundles", "label": "Combos (CourseBundle)", "status": _cat_status(("bundle",)), "detail": f"{bc_res['bundles_checked']} vínculo(s) verificado(s)"},
        {"id": "certificates", "label": "Certificados (100% concluído)", "status": _cat_status(("certificate",)), "detail": "Tudo consistente" if _cat_status(("certificate",)) == "ok" else f"{bc_res['missing_certificates']} pendência(s)"},
        {"id": "integrations", "label": "Integrações (Redis, B2, E-mail, IA)", "status": _cat_status(("integration",)), "detail": "Serviços verificados"},
    ]
    if course_id is None:
        checklist.extend([
            {"id": "tutorials", "label": "Comece Aqui (Tutoriais)", "status": _cat_status(("tutorial",)), "detail": f"{tutorials_count} tutorial(is) verificado(s)"},
            {"id": "webhooks", "label": "Webhooks de Vendas", "status": _cat_status(("webhook",)), "detail": f"{webhooks_summary['active']} ativo(s) • {webhooks_summary['recent_failures']} falha(s) 7d"},
        ])

    error_count = sum(1 for i in issues if i["severity"] == "error")
    warning_count = sum(1 for i in issues if i["severity"] == "warning")
    overall_status = "critical" if error_count > 0 else ("warning" if warning_count > 0 else "ok")
    duration_ms = round((time.perf_counter() - audit_start) * 1000, 2)
    avg_db_ms = round(sum(query_times_ms) / len(query_times_ms), 2) if query_times_ms else 0.0
    max_db_ms = round(max(query_times_ms), 2) if query_times_ms else 0.0
    media_avg_ttfb_ms = round(sum(media_ttfb_samples) / len(media_ttfb_samples), 2) if media_ttfb_samples else 0.0

    perf_metrics = {
        "vitrine_ms": vitrine_ms,
        "completion_simulation": completion_sim,
        "media_avg_ttfb_ms": media_avg_ttfb_ms,
        "courses_detail": sorted(courses_detail, key=lambda x: x["load_ms"], reverse=True),
        "platform_checks": {
            "integrations": integ_res["integrations"],
            "tutorials_checked": tutorials_count,
            "webhooks": webhooks_summary,
            "checklist": checklist,
        },
    }

    audit_record = CourseHealthAudit(
        trigger_type=trigger_type,
        scope="single" if course_id is not None else "all",
        target_course_id=course_id,
        target_course_title=courses[0].title if (course_id is not None and courses) else None,
        triggered_by_user_id=triggered_by_user_id,
        status=overall_status,
        total_courses=len(courses),
        total_lessons=total_lessons,
        healthy_lessons=healthy_lessons,
        warning_count=warning_count,
        error_count=error_count,
        duration_ms=duration_ms,
        avg_db_query_ms=avg_db_ms,
        max_db_query_ms=max_db_ms,
        total_sql_queries=total_sql_queries,
        issues_json=json.dumps(issues, ensure_ascii=False),
        perf_metrics_json=json.dumps(perf_metrics, ensure_ascii=False),
    )
    db.add(audit_record)
    db.commit()
    db.refresh(audit_record)

    logger.info(
        f"[CourseHealthAudit] Auditoria #{audit_record.id} ({trigger_type}) concluída em {duration_ms}ms: "
        f"{len(courses)} cursos, {total_lessons} aulas, {error_count} erros, {warning_count} avisos."
    )
    return serialize_audit_record(audit_record)


def attach_ui_audit_report(
    db: Session,
    audit_id: int,
    ui_report: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """Anexa o relatório da varredura de interface (barra lateral/botões) a uma auditoria existente."""
    record = db.query(CourseHealthAudit).filter(CourseHealthAudit.id == audit_id).first()
    if not record:
        return None

    issues: List[Dict[str, Any]] = json.loads(record.issues_json) if record.issues_json else []
    perf_metrics: Dict[str, Any] = json.loads(record.perf_metrics_json) if record.perf_metrics_json else {}

    # Remove issues anteriores de ui_audit caso seja reenviado
    issues = [i for i in issues if i.get("category") != "ui_audit"]

    sections = ui_report.get("sections") or []
    ui_error_count = 0
    for sec in sections:
        label = sec.get("label") or sec.get("id") or "Tela"
        for api_err in sec.get("api_errors") or []:
            ui_error_count += 1
            issues.append({
                "course_id": None,
                "course_title": "Interface (Barra Lateral)",
                "module_title": label,
                "lesson_id": None,
                "lesson_title": "Erro de Requisição / API",
                "severity": "error",
                "category": "ui_audit",
                "message": str(api_err)[:300],
                "recommendation": "Verifique os logs do backend e o endpoint retornado com erro ao abrir esta seção.",
            })
        for js_err in sec.get("js_errors") or []:
            ui_error_count += 1
            issues.append({
                "course_id": None,
                "course_title": "Interface (Barra Lateral)",
                "module_title": label,
                "lesson_id": None,
                "lesson_title": "Erro de Interface / Console",
                "severity": "error",
                "category": "ui_audit",
                "message": str(js_err)[:300],
                "recommendation": "Verifique o componente React desta seção e corrija a exceção no frontend.",
            })

    perf_metrics["ui_audit"] = ui_report
    platform_checks = perf_metrics.setdefault("platform_checks", {})
    checklist = [c for c in (platform_checks.get("checklist") or []) if c.get("id") != "ui_sidebar_audit"]
    total_sections = int(ui_report.get("total_sections") or len(sections))
    passed_sections = int(ui_report.get("passed_sections") or 0)
    total_buttons = int(ui_report.get("total_buttons_tested") or 0)
    checklist.append({
        "id": "ui_sidebar_audit",
        "label": "Telas & Botões da Barra Lateral (UI)",
        "status": "error" if ui_error_count > 0 else "ok",
        "detail": f"{passed_sections}/{total_sections} telas OK • {total_buttons} botões testados",
    })
    platform_checks["checklist"] = checklist

    error_count = sum(1 for i in issues if i.get("severity") == "error")
    warning_count = sum(1 for i in issues if i.get("severity") == "warning")
    record.error_count = error_count
    record.warning_count = warning_count
    record.status = "critical" if error_count > 0 else ("warning" if warning_count > 0 else "ok")
    record.issues_json = json.dumps(issues, ensure_ascii=False)
    record.perf_metrics_json = json.dumps(perf_metrics, ensure_ascii=False)

    db.commit()
    db.refresh(record)
    logger.info(
        f"[CourseHealthAudit] Relatório de UI anexado à auditoria #{record.id}: "
        f"{passed_sections}/{total_sections} telas OK, {total_buttons} botões testados, {ui_error_count} erro(s) de UI."
    )
    return serialize_audit_record(record)


def serialize_audit_record(record: CourseHealthAudit) -> Dict[str, Any]:
    """Serializa um registro CourseHealthAudit para resposta JSON."""
    return {
        "id": record.id,
        "trigger_type": record.trigger_type,
        "scope": record.scope,
        "target_course_id": record.target_course_id,
        "target_course_title": record.target_course_title,
        "status": record.status,
        "total_courses": record.total_courses,
        "total_lessons": record.total_lessons,
        "healthy_lessons": record.healthy_lessons,
        "warning_count": record.warning_count,
        "error_count": record.error_count,
        "duration_ms": record.duration_ms,
        "avg_db_query_ms": record.avg_db_query_ms,
        "max_db_query_ms": record.max_db_query_ms,
        "total_sql_queries": record.total_sql_queries,
        "issues": json.loads(record.issues_json) if record.issues_json else [],
        "perf_metrics": json.loads(record.perf_metrics_json) if record.perf_metrics_json else {},
        "created_at": record.created_at.isoformat() if record.created_at else None,
    }
