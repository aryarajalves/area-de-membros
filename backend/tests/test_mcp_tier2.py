"""
Testes unitários do servidor MCP (Model Context Protocol) — Tier 2.
Cobre grade/metadados do curso, busca semântica RAG, conhecimento por aula e acesso comercial do aluno.
"""
import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import Dict, Tuple
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.core.limiter import limiter
from app.core.security import get_password_hash
from app.main import app
from app.models.api_token import ApiToken
from app.models.course import (
    Course,
    Lesson,
    LessonAttachment,
    LessonTranscription,
    LessonVideo,
    Module,
    UserCourse,
)
from app.models.course_upsell import CourseUpsellOffer
from app.models.tutor_ia import AiKnowledgeChunk
from app.models.user import User
from app.services.mcp_rate_limit import reset_mcp_rate_limits

client = TestClient(app)


def _rpc(method: str, params: dict = None, req_id: int = 1) -> dict:
    payload = {"jsonrpc": "2.0", "id": req_id, "method": method}
    if params is not None:
        payload["params"] = params
    return payload


def _call_tool(headers: Dict[str, str], name: str, arguments: dict = None, req_id: int = 1):
    return client.post(
        "/api/v1/mcp",
        json=_rpc("tools/call", {"name": name, "arguments": arguments or {}}, req_id=req_id),
        headers=headers,
    )


def _create_api_token_for_user(db, user: User, name: str) -> Tuple[str, ApiToken]:
    raw_key = f"sk_live_{secrets.token_urlsafe(24)}"
    key_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
    record = ApiToken(
        user_id=user.id,
        name=name,
        token=key_hash,
        masked_token=f"sk_live_••••{raw_key[-4:]}",
        is_active=True,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return raw_key, record


def _unit_vec(index: int, dims: int = 1536) -> list:
    vec = [0.0] * dims
    vec[index] = 1.0
    return vec


@pytest.fixture(autouse=True)
def clean_rate_limits():
    reset_mcp_rate_limits()
    try:
        limiter._storage.reset()
    except Exception:
        pass
    yield
    reset_mcp_rate_limits()


@pytest.fixture
def mcp_tier2_env():
    """Prepara cursos, módulos, aulas, transcrições, chunks RAG, upsell e aluno para testes Tier 2."""
    db = SessionLocal()
    created_user_ids = []
    created_token_ids = []
    created_course_ids = []

    suffix = secrets.token_hex(4)

    admin = db.query(User).filter(User.role == "superadmin").first()
    if not admin:
        admin = User(
            email=f"mcp2_admin_{suffix}@test.com",
            name="MCP2 Admin",
            role="superadmin",
            hashed_password=get_password_hash("StrongAdmin@2026!"),
            is_active=True,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
        created_user_ids.append(admin.id)

    raw_admin_token, admin_token = _create_api_token_for_user(db, admin, f"MCP2 Admin {suffix}")
    created_token_ids.append(admin_token.id)

    student = User(
        email=f"mcp2_student_{suffix}@test.com",
        name="Aluno Tier 2",
        role="aluno",
        hashed_password=get_password_hash("StrongStudent@2026!"),
        is_active=True,
        ai_tutor_active=True,
    )
    db.add(student)
    db.commit()
    db.refresh(student)
    created_user_ids.append(student.id)

    # 1. Curso ativo: Bússola Astrológica (com 2 módulos e 4 aulas variadas)
    course_astro = Course(
        title=f"Bússola Astrológica {suffix}",
        description="Curso completo de astrologia prática.",
        instructor_name="Expert Astro",
        workload_hours=20,
        sales_page_url="https://vendas.exemplo.com/astrologia",
        is_published=True,
        order_index=1,
    )
    # 2. Curso expirado
    course_expired = Course(
        title=f"Curso Expirado {suffix}",
        description="Curso que já venceu para o aluno.",
        sales_page_url="https://vendas.exemplo.com/expirado",
        is_published=True,
        order_index=2,
    )
    # 3. Curso bloqueado com sales_page_url direto e certificado desativado: AstroWake
    course_astrowake = Course(
        title=f"AstroWake {suffix}",
        description="Formação avançada AstroWake.",
        sales_page_url="https://vendas.exemplo.com/astrowake",
        certificate_enabled=False,
        is_published=True,
        order_index=3,
    )
    # 4. Curso bloqueado sem sales_page_url, mas com oferta de upsell ativa
    course_upsell_only = Course(
        title=f"Bônus Upsell {suffix}",
        description="Curso ofertado via upsell.",
        sales_page_url=None,
        is_published=True,
        order_index=4,
    )
    db.add_all([course_astro, course_expired, course_astrowake, course_upsell_only])
    db.commit()
    for c in (course_astro, course_expired, course_astrowake, course_upsell_only):
        db.refresh(c)
        created_course_ids.append(c.id)

    # Oferta de upsell ativa para course_upsell_only
    upsell_offer = CourseUpsellOffer(
        course_id=course_astro.id,
        target_course_id=course_upsell_only.id,
        progress_pct=50,
        media_type="image",
        media_url="https://cdn.exemplo.com/banner.png",
        title="Conheça o Bônus",
        button_url="https://checkout.exemplo.com/upsell-bonus",
        is_active=True,
    )
    db.add(upsell_offer)

    # Matrículas do aluno
    now = datetime.now(timezone.utc)
    db.add_all([
        UserCourse(
            user_id=student.id,
            course_id=course_astro.id,
            access_duration="lifetime",
            expires_at=None,
        ),
        UserCourse(
            user_id=student.id,
            course_id=course_expired.id,
            access_duration="1_month",
            expires_at=now - timedelta(days=5),
        ),
    ])

    # Módulos do curso Astrologia
    mod1 = Module(course_id=course_astro.id, title="Módulo 1 - Fundamentos", order_index=1)
    mod2 = Module(course_id=course_astro.id, title="Módulo 2 - Prática", order_index=2)
    db.add_all([mod1, mod2])
    db.commit()
    db.refresh(mod1)
    db.refresh(mod2)

    # Aulas:
    # - lesson1: vídeo simples "10:00" (600s) + transcrição + resumo + anexo + chunks RAG
    # - lesson2: vídeo multiparte PT ("05:00" + "15:00" = 1200s) + parte EN ignorada na soma
    # - lesson3: sem duration, fallback em audio_duration_seconds (300s)
    # - lesson4: aula em texto puro
    lesson1 = Lesson(
        module_id=mod1.id,
        title="Mapa Natal Básico",
        description="Introdução ao mapa natal.",
        duration="10:00",
        content_type="video",
        order_index=1,
    )
    lesson2 = Lesson(
        module_id=mod1.id,
        title="Casas Astrológicas Multiparte",
        content_type="video",
        order_index=2,
    )
    lesson3 = Lesson(
        module_id=mod2.id,
        title="Trânsitos Planetários",
        content_type="video",
        order_index=1,
    )
    lesson4 = Lesson(
        module_id=mod2.id,
        title="Guia Escrito de Aspectos",
        content_type="text",
        text_content="Conteúdo textual completo sobre conjunção, quadratura e trígono.",
        order_index=2,
    )
    db.add_all([lesson1, lesson2, lesson3, lesson4])
    db.commit()
    for l in (lesson1, lesson2, lesson3, lesson4):
        db.refresh(l)

    # Vídeos multiparte na lesson2 (Parte 1 transcrita + com summary, Parte 2 pendente)
    db.add_all([
        LessonVideo(
            lesson_id=lesson2.id,
            order_index=0,
            duration="05:00",
            language="pt",
            language_label="Português",
            title="Parte 1 - Casas Pessoais",
            video_url="https://cdn.exemplo.com/l2_p1.mp4",
            transcript_text="Transcrição completa da Parte 1 sobre casas pessoais.",
            transcribed_video_url="https://cdn.exemplo.com/l2_p1.mp4",
            summary_data_json=json.dumps({
                "summary_markdown": "Resumo da Parte 1",
                "key_takeaways": ["Ponto 1"],
                "chapters": [{"title": "Intro P1", "seconds": 0}],
            }),
        ),
        LessonVideo(
            lesson_id=lesson2.id,
            order_index=1,
            duration="15:00",
            language="pt",
            language_label="Português",
            title="Parte 2 - Casas Sociais",
            video_url="https://cdn.exemplo.com/l2_p2.mp4",
        ),
        LessonVideo(
            lesson_id=lesson2.id,
            order_index=0,
            duration="20:00",
            language="en",
            language_label="English",
            video_url="https://cdn.exemplo.com/l2_en.mp4",
        ),
    ])

    # Transcrições
    tr1 = LessonTranscription(
        lesson_id=lesson1.id,
        full_transcript="Nesta aula explicamos o Sol, a Lua e o Ascendente no mapa natal.",
        summary_markdown="## Resumo\nAprenda os 3 pilares do mapa natal.",
        key_takeaways=json.dumps(["Sol representa essência", "Ascendente é a máscara social"]),
        chapters=json.dumps([{"title": "Introdução", "seconds": 0}, {"title": "Ascendente", "seconds": 240}]),
        status="ready",
        audio_duration_seconds=600.0,
    )
    tr3 = LessonTranscription(
        lesson_id=lesson3.id,
        full_transcript="Trânsitos de Saturno e Júpiter explicados passo a passo.",
        summary_markdown="Resumo de trânsitos.",
        status="ready",
        audio_duration_seconds=300.0,
    )
    db.add_all([tr1, tr3])

    # Anexo na lesson1
    db.add(LessonAttachment(
        lesson_id=lesson1.id,
        title="Apostila Mapa Natal.pdf",
        description="PDF de apoio da aula 1",
        file_url="/uploads/apostila.pdf",
        file_type="pdf",
    ))

    # Chunks RAG
    vec0 = _unit_vec(0)
    vec1 = _unit_vec(1)
    db.add_all([
        AiKnowledgeChunk(
            course_id=course_astro.id,
            module_id=mod1.id,
            lesson_id=lesson1.id,
            chunk_index=0,
            chunk_type="transcript",
            content="O Ascendente define a casa 1 do mapa natal.",
            start_time_seconds=240,
            end_time_seconds=300,
            embedding_json=json.dumps(vec0),
            token_count=12,
        ),
        AiKnowledgeChunk(
            course_id=course_astro.id,
            module_id=mod1.id,
            lesson_id=lesson1.id,
            chunk_index=1,
            chunk_type="qa_pair",
            question_text="O que é o Ascendente?",
            answer_text="É o signo que surgia no horizonte leste no momento do nascimento.",
            content="P: O que é o Ascendente? R: É o signo que surgia no horizonte leste.",
            start_time_seconds=240,
            end_time_seconds=300,
            embedding_json=json.dumps(vec1),
            token_count=20,
        ),
    ])
    db.commit()

    yield {
        "suffix": suffix,
        "admin_headers": {"Authorization": f"Bearer {raw_admin_token}"},
        "admin_id": admin.id,
        "student_id": student.id,
        "student_email": student.email,
        "course_astro_id": course_astro.id,
        "course_astro_title": course_astro.title,
        "course_expired_id": course_expired.id,
        "course_astrowake_id": course_astrowake.id,
        "course_astrowake_title": course_astrowake.title,
        "course_upsell_only_id": course_upsell_only.id,
        "mod1_id": mod1.id,
        "mod2_id": mod2.id,
        "lesson1_id": lesson1.id,
        "lesson2_id": lesson2.id,
        "lesson4_id": lesson4.id,
    }

    try:
        if created_user_ids:
            db.query(UserCourse).filter(UserCourse.user_id.in_(created_user_ids)).delete(synchronize_session=False)
            db.query(User).filter(User.id.in_(created_user_ids)).delete(synchronize_session=False)
        if created_token_ids:
            db.query(ApiToken).filter(ApiToken.id.in_(created_token_ids)).delete(synchronize_session=False)
        if created_course_ids:
            db.query(Course).filter(Course.id.in_(created_course_ids)).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def test_get_course_curriculum_by_id_and_name(mcp_tier2_env):
    headers = mcp_tier2_env["admin_headers"]

    # Modo enxuto padrão (sem aulas e sem descrições individuais, mantendo description do curso)
    res = _call_tool(headers, "get_course_curriculum", {"course_id": mcp_tier2_env["course_astro_id"]})
    assert res.status_code == 200
    body = res.json()["result"]
    assert body["isError"] is False
    data = body["structuredContent"]

    assert data["title"] == mcp_tier2_env["course_astro_title"]
    assert data["description"] == "Curso completo de astrologia prática."
    assert data["instructor_name"] == "Expert Astro"
    assert "workload_hours" not in data
    assert data["certificate"] == {"enabled": True, "hours_on_certificate": 1, "workload_label": "10 min"}
    assert data["sales_page_url"] == "https://vendas.exemplo.com/astrologia"
    assert data["total_modules"] == 2
    assert data["total_lessons"] == 4
    # 600s + 1200s + 300s + 0s = 2100s (35min) | média = 525s (8min)
    assert data["total_duration_seconds"] == 2100
    assert data["total_duration_formatted"] == "35min"
    assert data["avg_lesson_duration_seconds"] == 525
    assert data["avg_lesson_duration_formatted"] == "8min"
    assert data["rag_coverage"] == {
        "transcribed_lessons": 3,
        "summarized_lessons": 2,
        "indexed_lessons": 1,
        "total_chunks": 2,
    }
    assert data["modules"][0]["lessons_count"] == 2
    assert data["modules"][0]["duration_seconds"] == 1800
    assert data["modules"][1]["duration_seconds"] == 300
    assert "lessons" not in data["modules"][0]
    assert "description" not in data["modules"][0]

    # Busca sem acento ("Bussola Astrologica") acertando "Bússola Astrológica" na 1ª tentativa
    res_name = _call_tool(
        headers,
        "get_course_curriculum",
        {"course_name": f"Bussola Astrologica {mcp_tier2_env['suffix']}"},
    )
    assert res_name.json()["result"]["structuredContent"]["course_id"] == mcp_tier2_env["course_astro_id"]

    # Busca list_courses sem acento também funciona
    res_list = _call_tool(
        headers,
        "list_courses",
        {"search": f"bussola astrologica {mcp_tier2_env['suffix']}"},
    )
    list_items = res_list.json()["result"]["structuredContent"]["items"]
    assert len(list_items) == 1
    assert list_items[0]["id"] == mcp_tier2_env["course_astro_id"]

    # Filtro por module_id retorna apenas aquele módulo com suas aulas
    res_mod = _call_tool(
        headers,
        "get_course_curriculum",
        {
            "course_id": mcp_tier2_env["course_astro_id"],
            "module_id": mcp_tier2_env["mod1_id"],
        },
    )
    mod_data = res_mod.json()["result"]["structuredContent"]
    assert len(mod_data["modules"]) == 1
    assert mod_data["modules"][0]["id"] == mcp_tier2_env["mod1_id"]
    assert len(mod_data["modules"][0]["lessons"]) == 2
    assert "description" not in mod_data["modules"][0]["lessons"][0]

    # include_lessons=True retorna aulas em todos os módulos com numeração e lesson_url
    res_full = _call_tool(
        headers,
        "get_course_curriculum",
        {"course_id": mcp_tier2_env["course_astro_id"], "include_lessons": True},
    )
    full_data = res_full.json()["result"]["structuredContent"]
    assert len(full_data["modules"][0]["lessons"]) == 2
    assert len(full_data["modules"][1]["lessons"]) == 2
    assert full_data["modules"][0]["module_number"] == 1
    assert full_data["modules"][1]["module_number"] == 2
    l1_item = full_data["modules"][0]["lessons"][0]
    assert l1_item["lesson_number"] == 1
    assert l1_item["order_index"] == 1
    assert f"/?tab=courses&courseId={mcp_tier2_env['course_astro_id']}&lessonId={mcp_tier2_env['lesson1_id']}" in l1_item["lesson_url"]
    assert full_data["modules"][0]["lessons"][1]["parts_count"] == 2

    # module_ids filtrando múltiplos módulos
    res_mids = _call_tool(
        headers,
        "get_course_curriculum",
        {
            "course_id": mcp_tier2_env["course_astro_id"],
            "module_ids": [mcp_tier2_env["mod1_id"], mcp_tier2_env["mod2_id"]],
        },
    )
    assert len(res_mids.json()["result"]["structuredContent"]["modules"]) == 2

    # lesson_query sem acento ("transitos" -> "Trânsitos Planetários" no Módulo 2, Aula 1)
    res_lq = _call_tool(
        headers,
        "get_course_curriculum",
        {
            "course_id": mcp_tier2_env["course_astro_id"],
            "lesson_query": "transitos",
        },
    )
    lq_data = res_lq.json()["result"]["structuredContent"]
    assert lq_data["matched_lessons_count"] == 1
    assert len(lq_data["modules"]) == 1
    assert lq_data["modules"][0]["module_number"] == 2
    assert len(lq_data["modules"][0]["lessons"]) == 1
    assert lq_data["modules"][0]["lessons"][0]["lesson_number"] == 1
    assert lq_data["modules"][0]["lessons"][0]["title"] == "Trânsitos Planetários"
    assert "lesson_url" in lq_data["modules"][0]["lessons"][0]

    # Curso com certificado desativado não deve expor hours_on_certificate
    res_nocert = _call_tool(
        headers,
        "get_course_curriculum",
        {"course_id": mcp_tier2_env["course_astrowake_id"]},
    )
    assert res_nocert.json()["result"]["structuredContent"]["certificate"] == {"enabled": False}

    # Curso inexistente por nome -> isError True com dica de cursos disponíveis
    res_err_name = _call_tool(headers, "get_course_curriculum", {"course_name": "Curso Que Nao Existe XYZ"})
    assert res_err_name.json()["result"]["isError"] is True
    assert "Cursos disponíveis:" in res_err_name.json()["result"]["content"][0]["text"]

    # Curso inexistente por ID -> isError True
    res_err = _call_tool(headers, "get_course_curriculum", {"course_id": 99999999})
    assert res_err.json()["result"]["isError"] is True


def test_search_course_knowledge_rag(mcp_tier2_env):
    headers = mcp_tier2_env["admin_headers"]

    with patch(
        "app.services.ai_rag_service.generate_embeddings_batch",
        new=AsyncMock(return_value=[_unit_vec(0)]),
    ):
        res = _call_tool(
            headers,
            "search_course_knowledge",
            {
                "query": "O que define a casa 1?",
                "course_id": mcp_tier2_env["course_astro_id"],
                "top_k": 3,
                "min_similarity": 0.5,
            },
        )
        assert res.status_code == 200
        body = res.json()["result"]
        assert body["isError"] is False
        data = body["structuredContent"]
        assert data["total_results"] == 1
        assert data["results"][0]["lesson_id"] == mcp_tier2_env["lesson1_id"]
        assert f"/?tab=courses&courseId={mcp_tier2_env['course_astro_id']}&lessonId={mcp_tier2_env['lesson1_id']}" in data["results"][0]["lesson_url"]
        assert data["results"][0]["similarity"] == 1.0
        assert "Ascendente" in data["results"][0]["content"]

    # Busca sem match acima do threshold
    with patch(
        "app.services.ai_rag_service.generate_embeddings_batch",
        new=AsyncMock(return_value=[_unit_vec(99)]),
    ):
        res_empty = _call_tool(
            headers,
            "search_course_knowledge",
            {
                "query": "Tema inexistente",
                "course_name": f"Bussola Astrologica {mcp_tier2_env['suffix']}",
                "min_similarity": 0.8,
            },
        )
        assert res_empty.json()["result"]["structuredContent"]["total_results"] == 0


def test_get_lesson_knowledge_video_and_text(mcp_tier2_env):
    headers = mcp_tier2_env["admin_headers"]

    # Por padrão, include_transcript=False (economiza tokens)
    res_default = _call_tool(
        headers,
        "get_lesson_knowledge",
        {"lesson_id": mcp_tier2_env["lesson1_id"]},
    )
    data_default = res_default.json()["result"]["structuredContent"]
    assert data_default["full_transcript"] is None
    assert data_default["has_transcript"] is True
    assert "3 pilares" in data_default["summary_markdown"]
    assert len(data_default["qa_pairs"]) == 1

    # Aula de vídeo completa sob demanda (include_transcript=True)
    res = _call_tool(
        headers,
        "get_lesson_knowledge",
        {"lesson_id": mcp_tier2_env["lesson1_id"], "include_transcript": True, "include_qa_pairs": True},
    )
    assert res.status_code == 200
    data = res.json()["result"]["structuredContent"]
    assert data["lesson_title"] == "Mapa Natal Básico"
    assert f"/?tab=courses&courseId={mcp_tier2_env['course_astro_id']}&lessonId={mcp_tier2_env['lesson1_id']}" in data["lesson_url"]
    assert data["duration_seconds"] == 600
    assert data["has_transcript"] is True
    assert data["has_summary"] is True
    assert "3 pilares" in data["summary_markdown"]
    assert len(data["key_takeaways"]) == 2
    assert len(data["chapters"]) == 2
    assert "Sol, a Lua" in data["full_transcript"]
    assert len(data["qa_pairs"]) == 1
    assert data["qa_pairs"][0]["question"] == "O que é o Ascendente?"
    assert data["attachments"][0]["title"] == "Apostila Mapa Natal.pdf"

    # Sem transcrição e sem P&R
    res_min = _call_tool(
        headers,
        "get_lesson_knowledge",
        {"lesson_id": mcp_tier2_env["lesson1_id"], "include_transcript": False, "include_qa_pairs": False},
    )
    data_min = res_min.json()["result"]["structuredContent"]
    assert data_min["full_transcript"] is None
    assert data_min["qa_pairs"] is None

    # Aula em texto puro com include_transcript=True
    res_text = _call_tool(
        headers,
        "get_lesson_knowledge",
        {"lesson_id": mcp_tier2_env["lesson4_id"], "include_transcript": True},
    )
    data_text = res_text.json()["result"]["structuredContent"]
    assert data_text["content_type"] == "text"
    assert "conjunção" in data_text["full_transcript"]

    # Aula multiparte (lesson2): retorna array parts dividido e sem duplicar full_transcript
    res_multi = _call_tool(
        headers,
        "get_lesson_knowledge",
        {"lesson_id": mcp_tier2_env["lesson2_id"], "include_transcript": False},
    )
    data_multi = res_multi.json()["result"]["structuredContent"]
    assert data_multi["parts_count"] == 2
    assert len(data_multi["parts"]) == 2
    assert data_multi["parts"][0]["part_number"] == 1
    assert data_multi["parts"][0]["title"] == "Parte 1 - Casas Pessoais"
    assert data_multi["parts"][0]["is_transcribed"] is True
    assert data_multi["parts"][0]["summary_markdown"] == "Resumo da Parte 1"
    assert "transcript" not in data_multi["parts"][0]
    assert data_multi["parts"][1]["part_number"] == 2
    assert data_multi["parts"][1]["is_transcribed"] is False

    res_multi_tr = _call_tool(
        headers,
        "get_lesson_knowledge",
        {"lesson_id": mcp_tier2_env["lesson2_id"], "include_transcript": True},
    )
    data_multi_tr = res_multi_tr.json()["result"]["structuredContent"]
    assert data_multi_tr["full_transcript"] is None
    assert "casas pessoais" in data_multi_tr["parts"][0]["transcript"]
    assert data_multi_tr["parts"][1]["transcript"] is None

    # Aula inexistente
    res_err = _call_tool(headers, "get_lesson_knowledge", {"lesson_id": 99999999})
    assert res_err.json()["result"]["isError"] is True


def test_get_student_course_access_and_sales_links(mcp_tier2_env):
    headers = mcp_tier2_env["admin_headers"]

    # Consulta checando especificamente AstroWake por e-mail
    res = _call_tool(
        headers,
        "get_student_course_access",
        {
            "student_email": mcp_tier2_env["student_email"],
            "course_name": f"AstroWake {mcp_tier2_env['suffix']}",
        },
    )
    assert res.status_code == 200
    body = res.json()["result"]
    assert body["isError"] is False
    data = body["structuredContent"]

    assert data["student"]["id"] == mcp_tier2_env["student_id"]
    assert data["accessible_count"] == 1
    assert data["expired_count"] == 1
    assert data["accessible_courses"][0]["course_id"] == mcp_tier2_env["course_astro_id"]
    assert data["accessible_courses"][0]["description"] == "Curso completo de astrologia prática."
    assert data["expired_courses"][0]["course_id"] == mcp_tier2_env["course_expired_id"]
    assert data["expired_courses"][0]["description"] == "Curso que já venceu para o aluno."

    locked_by_id = {c["course_id"]: c for c in data["locked_courses"]}
    assert mcp_tier2_env["course_astrowake_id"] in locked_by_id
    assert locked_by_id[mcp_tier2_env["course_astrowake_id"]]["description"] == "Formação avançada AstroWake."
    assert locked_by_id[mcp_tier2_env["course_astrowake_id"]]["sales_page_url"] == "https://vendas.exemplo.com/astrowake"
    # Fallback de upsell quando sales_page_url está vazio
    assert locked_by_id[mcp_tier2_env["course_upsell_only_id"]]["sales_page_url"] == "https://checkout.exemplo.com/upsell-bonus"
    assert locked_by_id[mcp_tier2_env["course_upsell_only_id"]]["description"] == "Curso ofertado via upsell."

    checked = data["checked_course"]
    assert checked["found"] is True
    assert checked["has_access"] is False
    assert checked["status"] == "not_enrolled"
    assert checked["description"] == "Formação avançada AstroWake."
    assert checked["sales_page_url"] == "https://vendas.exemplo.com/astrowake"

    # Checando curso ativo por student_id + course_id
    res_active = _call_tool(
        headers,
        "get_student_course_access",
        {
            "student_id": mcp_tier2_env["student_id"],
            "course_id": mcp_tier2_env["course_astro_id"],
        },
    )
    checked_active = res_active.json()["result"]["structuredContent"]["checked_course"]
    assert checked_active["has_access"] is True
    assert checked_active["status"] == "active"

    # Checando curso expirado
    res_exp = _call_tool(
        headers,
        "get_student_course_access",
        {
            "student_id": mcp_tier2_env["student_id"],
            "course_id": mcp_tier2_env["course_expired_id"],
        },
    )
    checked_exp = res_exp.json()["result"]["structuredContent"]["checked_course"]
    assert checked_exp["has_access"] is False
    assert checked_exp["status"] == "expired"
    assert checked_exp["sales_page_url"] == "https://vendas.exemplo.com/expirado"

    # Bloqueio para conta não-aluno (admin)
    res_admin = _call_tool(headers, "get_student_course_access", {"student_id": mcp_tier2_env["admin_id"]})
    assert res_admin.json()["result"]["isError"] is True


def test_superadmin_audit_missing_rag_filter_is_independent(mcp_tier2_env):
    from app.services.course_superadmin_audit import run_course_superadmin_audit

    db = SessionLocal()
    try:
        # Atualiza descrição/thumbnail/capítulos/título na lesson3 para não ter outras pendências além de missing_rag
        l3 = db.query(Lesson).filter(Lesson.title == "Trânsitos Planetários").first()
        l3.description = "Descrição completa e detalhada da aula sobre trânsitos planetários."
        l3.thumbnail_url = "https://cdn.exemplo.com/thumb3.jpg"
        tr3 = db.query(LessonTranscription).filter(LessonTranscription.lesson_id == l3.id).first()
        tr3.chapters = json.dumps([{"title": "Cap 1", "seconds": 0}])
        db.commit()

        audit = run_course_superadmin_audit(
            mcp_tier2_env["course_astro_id"],
            db,
            lambda url: (False, 5.0, "MP4"),
        )
        assert audit["counts"]["total_lessons"] == 4
        assert audit["counts"]["missing_rag"] == 3

        l1_audit = audit["lessons"][str(mcp_tier2_env["lesson1_id"])]
        assert l1_audit["missing_rag"] is False
        assert l1_audit["rag_chunks_count"] == 2

        l3_audit = audit["lessons"][str(l3.id)]
        assert l3_audit["missing_rag"] is True
        assert l3_audit["rag_chunks_count"] == 0
        # Sem RAG é filtro separado: não deve ativar any_issue
        assert l3_audit["any_issue"] is False
    finally:
        db.close()
