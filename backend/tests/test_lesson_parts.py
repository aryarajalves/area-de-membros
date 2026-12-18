import json
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from app.models.course import Course, Module, Lesson, LessonVideo, LessonTranscription, UserCourse
from app.models.user import User
from app.core.security import get_password_hash
from app.services.ai_multipart_transcription_service import (
    process_multipart_lesson_transcription,
    translate_lesson_transcription,
)
from tests.conftest import TestingSessionLocal, client


@pytest.fixture
def db():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


def test_lesson_multiple_parts_model(db):
    course = Course(title="Curso de Teste Partes", description="Desc")
    db.add(course)
    db.commit()
    db.refresh(course)

    module = Module(course_id=course.id, title="Módulo 1", order_index=1)
    db.add(module)
    db.commit()
    db.refresh(module)

    lesson = Lesson(
        module_id=module.id,
        title="Aula do Sol",
        description="Aula completa dividida em 3 partes",
        video_url="https://b2.com/parte1.mp4",
        video_type="upload",
    )
    db.add(lesson)
    db.commit()
    db.refresh(lesson)

    part1 = LessonVideo(
        lesson_id=lesson.id, order_index=0, duration="15:30",
        language="pt", language_label="Português", title="Parte 1 - Visão Geral",
        video_url="https://b2.com/parte1.mp4", video_type="upload",
    )
    part2 = LessonVideo(
        lesson_id=lesson.id, order_index=1, duration="22:15",
        language="pt", language_label="Português", title="Parte 2 - Prática",
        video_url="https://b2.com/parte2.mp4", video_type="upload",
    )
    part3 = LessonVideo(
        lesson_id=lesson.id, order_index=2, duration="18:45",
        language="pt", language_label="Português", title="Parte 3 - Conclusão",
        video_url="https://b2.com/parte3.mp4", video_type="upload",
    )
    db.add_all([part1, part2, part3])
    db.commit()

    queried_lesson = db.query(Lesson).filter(Lesson.id == lesson.id).first()
    assert queried_lesson is not None
    assert len(queried_lesson.videos) == 3
    assert queried_lesson.videos[0].order_index == 0
    assert queried_lesson.videos[1].order_index == 1
    assert queried_lesson.videos[2].order_index == 2


@pytest.mark.asyncio
async def test_incremental_transcription_skips_already_transcribed_part(db):
    course = Course(title="Curso Cache Transcrição", description="Desc")
    db.add(course)
    db.commit()
    db.refresh(course)

    module = Module(course_id=course.id, title="Módulo Cache", order_index=1)
    db.add(module)
    db.commit()
    db.refresh(module)

    lesson = Lesson(module_id=module.id, title="Aula Sol Cache", video_url="https://b2.com/p1.mp4")
    db.add(lesson)
    db.commit()
    db.refresh(lesson)

    # Parte 1 JÁ TRANSCRITA com cache completo (texto + capítulos + segments)
    p1 = LessonVideo(
        lesson_id=lesson.id, order_index=0, language="pt", language_label="Português",
        title="Parte 1", video_url="https://b2.com/p1.mp4", duration="02:00",
        transcript_text="Texto da Parte 1 ja salvo em cache.",
        transcribed_video_url="https://b2.com/p1.mp4",
        summary_data_json=json.dumps({
            "summary_html": "<p>Resumo Parte 1</p>",
            "summary_markdown": "Resumo Parte 1",
            "key_takeaways": ["Ponto P1"],
            "chapters": [{"time": "00:00", "seconds": 0.0, "title": "Intro Parte 1", "part_index": 0}],
            "segments": [{"start": 0.0, "text": "Texto da Parte 1 ja salvo em cache.", "part_index": 0}],
            "audio_duration_seconds": 120.0,
        }),
    )
    # Parte 2 NOVA (sem cache)
    p2 = LessonVideo(
        lesson_id=lesson.id, order_index=1, language="pt", language_label="Português",
        title="Parte 2", video_url="https://b2.com/p2.mp4",
    )
    db.add_all([p1, p2])
    db.commit()

    mock_single = AsyncMock(return_value={
        "text": "Texto recem transcrito da Parte 2.",
        "segments": [{"start": 0.0, "text": "Inicio Parte 2"}, {"start": 65.0, "text": "Meio Parte 2"}],
        "duration_seconds": 120.0,
    })
    mock_summary = AsyncMock(return_value={
        "summary_html": "<p>Resumo Completo</p>",
        "summary_markdown": "Resumo Completo",
        "key_takeaways": ["Ponto 1"],
        "chapters": [{"time": "00:00", "seconds": 0.0, "title": "Início Parte 2"}],
        "prompt_tokens": 100,
        "completion_tokens": 50,
    })

    with patch("app.services.ai_multipart_transcription_service.transcribe_single_video_part", mock_single), \
         patch("app.services.ai_multipart_transcription_service.ai_transcription_service.generate_summary_and_html", mock_summary):
        trans = await process_multipart_lesson_transcription(db=db, lesson_id=lesson.id)

    # Deve ter chamado o Whisper APENAS 1 vez (para a Parte 2)!
    assert mock_single.call_count == 1
    assert mock_single.call_args[0][0] == "https://b2.com/p2.mp4"

    # A transcrição consolidada deve conter as 2 partes
    assert "Texto da Parte 1 ja salvo em cache." in trans.full_transcript
    assert "Texto recem transcrito da Parte 2." in trans.full_transcript

    # O cache da Parte 2 deve ter sido gravado completo no banco (texto, duração, capítulos e segments)
    db.refresh(p2)
    assert p2.transcript_text == "Texto recem transcrito da Parte 2."
    assert p2.transcribed_video_url == "https://b2.com/p2.mp4"
    assert p2.duration == "02:00"
    p2_saved = json.loads(p2.summary_data_json)
    assert len(p2_saved["chapters"]) == 1
    assert len(p2_saved["segments"]) == 2
    assert p2_saved["audio_duration_seconds"] == 120.0


@pytest.mark.asyncio
async def test_translation_caches_result_per_language(db):
    course = Course(title="Curso Traducao", description="Desc")
    db.add(course)
    db.commit()
    db.refresh(course)

    module = Module(course_id=course.id, title="Módulo Trad", order_index=1)
    db.add(module)
    db.commit()
    db.refresh(module)

    lesson = Lesson(module_id=module.id, title="Aula Trad", video_url="https://b2.com/p1.mp4")
    db.add(lesson)
    db.commit()
    db.refresh(lesson)

    trans = LessonTranscription(
        lesson_id=lesson.id,
        full_transcript="Texto em portugues",
        summary_html="<p>Resumo PT</p>",
        summary_markdown="Resumo PT",
        key_takeaways=json.dumps(["Ponto PT"]),
        chapters=json.dumps([{"time": "00:00", "seconds": 0, "title": "Inicio", "part_index": 0}]),
        status="completed",
    )
    db.add(trans)
    db.commit()

    fake_openai_response = MagicMock()
    fake_openai_response.status_code = 200
    fake_openai_response.json.return_value = {
        "choices": [{
            "message": {
                "content": json.dumps({
                    "summary_html": "<p>English Summary</p>",
                    "summary_markdown": "English Summary",
                    "key_takeaways": ["Point EN"],
                    "chapters": [{"time": "00:00", "seconds": 0, "title": "Intro", "part_index": 0}],
                })
            }
        }]
    }

    with patch("app.services.ai_multipart_transcription_service.get_openai_api_key", return_value="sk-test"), \
         patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=fake_openai_response) as mock_post:
        # 1ª chamada: traduz e salva em cache
        res1 = await translate_lesson_transcription(db=db, lesson_id=lesson.id, target_language="en")
        assert res1["summary_html"] == "<p>English Summary</p>"
        assert mock_post.call_count == 1

        # 2ª chamada: deve ler do cache e NÃO chamar a OpenAI
        res2 = await translate_lesson_transcription(db=db, lesson_id=lesson.id, target_language="en")
        assert res2["summary_html"] == "<p>English Summary</p>"
        assert mock_post.call_count == 1


def test_lesson_video_is_transcribed_property():
    v_done = LessonVideo(
        lesson_id=1,
        video_url="https://b2.com/p1.mp4",
        transcript_text="Texto transcrito",
        transcribed_video_url="https://b2.com/p1.mp4",
    )
    v_new = LessonVideo(
        lesson_id=1,
        video_url="https://b2.com/p2.mp4",
        transcript_text=None,
        transcribed_video_url=None,
    )
    v_changed = LessonVideo(
        lesson_id=1,
        video_url="https://b2.com/p1-v2.mp4",
        transcript_text="Texto antigo",
        transcribed_video_url="https://b2.com/p1.mp4",
    )
    assert v_done.is_transcribed is True
    assert v_new.is_transcribed is False
    assert v_changed.is_transcribed is False


def test_lesson_multipart_progress_per_part(db):
    aluno_email = "aluna_partes@teste.com"
    aluno = db.query(User).filter(User.email == aluno_email).first()
    if not aluno:
        aluno = User(
            name="Aluna Partes",
            email=aluno_email,
            hashed_password=get_password_hash("Senha123!"),
            role="aluno",
            is_active=True,
        )
        db.add(aluno)
        db.commit()
        db.refresh(aluno)

    course = Course(title="Curso Progresso Partes", description="Desc", is_published=True)
    db.add(course)
    db.commit()
    db.refresh(course)

    db.add(UserCourse(user_id=aluno.id, course_id=course.id))
    module = Module(course_id=course.id, title="Módulo 1", order_index=1)
    db.add(module)
    db.commit()
    db.refresh(module)

    lesson = Lesson(module_id=module.id, title="Sol nos Signos", video_url="https://b2.com/sol1.mp4")
    db.add(lesson)
    db.commit()
    db.refresh(lesson)

    p1 = LessonVideo(lesson_id=lesson.id, order_index=0, language="pt", language_label="Português", title="Parte 1", video_url="https://b2.com/sol1.mp4")
    p2 = LessonVideo(lesson_id=lesson.id, order_index=1, language="pt", language_label="Português", title="Parte 2", video_url="https://b2.com/sol2.mp4")
    db.add_all([p1, p2])
    db.commit()
    db.refresh(p1)
    db.refresh(p2)

    login_res = client.post("/api/v1/auth/login", json={"email": aluno_email, "password": "Senha123!"})
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # 1. Marca apenas Parte 1 -> 50% (is_completed=False)
    res1 = client.post(
        f"/api/v1/courses/{course.id}/lessons/{lesson.id}/progress",
        headers=headers,
        json={"is_completed": True, "video_id": p1.id},
    )
    assert res1.status_code == 200
    d1 = res1.json()
    assert d1["is_completed"] is False
    assert d1["completed_parts_count"] == 1
    assert d1["total_parts_count"] == 2
    assert d1["lesson_progress_pct"] == 50
    assert d1["completed_video_ids"] == [p1.id]

    prog_mid = client.get(f"/api/v1/courses/{course.id}/progress", headers=headers).json()
    assert lesson.id not in prog_mid["completed_lesson_ids"]
    assert prog_mid["lesson_parts_progress"][str(lesson.id)] == [p1.id]

    # 2. Marca Parte 2 -> 100% (is_completed=True e aula concluída)
    res2 = client.post(
        f"/api/v1/courses/{course.id}/lessons/{lesson.id}/progress",
        headers=headers,
        json={"is_completed": True, "video_id": p2.id},
    )
    assert res2.status_code == 200
    d2 = res2.json()
    assert d2["is_completed"] is True
    assert d2["completed_parts_count"] == 2
    assert d2["total_parts_count"] == 2
    assert d2["lesson_progress_pct"] == 100
    assert set(d2["completed_video_ids"]) == {p1.id, p2.id}

    prog_end = client.get(f"/api/v1/courses/{course.id}/progress", headers=headers).json()
    assert lesson.id in prog_end["completed_lesson_ids"]


def test_update_lesson_does_not_copy_part1_description_to_part2(db):
    admin_email = "admin_partes_desc@teste.com"
    admin = db.query(User).filter(User.email == admin_email).first()
    if not admin:
        admin = User(
            name="Admin Partes",
            email=admin_email,
            hashed_password=get_password_hash("Senha123!"),
            role="admin",
            is_active=True,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)

    course = Course(title="Curso Descrição Partes", description="Desc", is_published=True)
    db.add(course)
    db.commit()
    db.refresh(course)

    module = Module(course_id=course.id, title="Módulo Planetas", order_index=1)
    db.add(module)
    db.commit()
    db.refresh(module)

    lesson = Lesson(
        module_id=module.id,
        title="Lua nos Signos",
        description="Descrição exclusiva da Parte 1 sobre a Lua.",
        video_url="https://b2.com/lua1.mp4",
        video_type="upload",
    )
    db.add(lesson)
    db.commit()
    db.refresh(lesson)

    p1 = LessonVideo(
        lesson_id=lesson.id,
        order_index=0,
        language="pt",
        language_label="Português",
        title="Lua nos Signos",
        description="Descrição exclusiva da Parte 1 sobre a Lua.",
        video_url="https://b2.com/lua1.mp4",
        transcript_text="Transcricao parte 1",
        transcribed_video_url="https://b2.com/lua1.mp4",
    )
    db.add(p1)
    db.commit()

    login_res = client.post("/api/v1/auth/login", json={"email": admin_email, "password": "Senha123!"})
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # Adiciona Parte 2 com descrição vazia (None / "")
    res = client.patch(
        f"/api/v1/courses/{course.id}/modules/{module.id}/lessons/{lesson.id}",
        headers=headers,
        json={
            "videos": [
                {
                    "order_index": 0,
                    "language": "pt",
                    "language_label": "Português",
                    "title": "Lua nos Signos",
                    "description": "Descrição exclusiva da Parte 1 sobre a Lua.",
                    "video_url": "https://b2.com/lua1.mp4",
                    "video_type": "upload",
                },
                {
                    "order_index": 1,
                    "language": "pt",
                    "language_label": "Parte 2",
                    "title": "Parte 2",
                    "description": None,
                    "video_url": "https://b2.com/lua2.mp4",
                    "video_type": "upload",
                },
            ]
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert len(data["videos"]) == 2
    assert data["videos"][0]["description"] == "Descrição exclusiva da Parte 1 sobre a Lua."
    assert data["videos"][1]["description"] is None

    # Atualização geral apenas do título/descrição da aula (sem enviar videos) NÃO sobrescreve a Parte 2
    res_meta = client.patch(
        f"/api/v1/courses/{course.id}/modules/{module.id}/lessons/{lesson.id}",
        headers=headers,
        json={"description": "Nova descrição atualizada da Parte 1."},
    )
    assert res_meta.status_code == 200
    data_meta = res_meta.json()
    assert data_meta["videos"][0]["description"] == "Nova descrição atualizada da Parte 1."
    assert data_meta["videos"][1]["description"] is None


@pytest.mark.asyncio
async def test_per_part_summary_chapters_and_metadata_isolation(db):
    admin_email = "admin_partes_iso@teste.com"
    admin = db.query(User).filter(User.email == admin_email).first()
    if not admin:
        admin = User(
            name="Admin Isolamento",
            email=admin_email,
            hashed_password=get_password_hash("Senha123!"),
            role="admin",
            is_active=True,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)

    course = Course(title="Curso Sol Partes Isoladas", description="Desc", is_published=True)
    db.add(course)
    db.commit()
    db.refresh(course)

    module = Module(course_id=course.id, title="Módulo Sol", order_index=1)
    db.add(module)
    db.commit()
    db.refresh(module)

    lesson = Lesson(
        module_id=module.id,
        title="A Influência do Sol nos Signos",
        description="Descrição original da Parte 1 (Áries a Virgem)",
        video_url="https://b2.com/sol_p1.mp4",
        video_type="upload",
    )
    db.add(lesson)
    db.commit()
    db.refresh(lesson)

    p1 = LessonVideo(
        lesson_id=lesson.id,
        order_index=0,
        duration="27:38",
        language="pt",
        language_label="Português",
        title="Parte 1 - Áries a Virgem",
        description="Descrição original da Parte 1 (Áries a Virgem)",
        video_url="https://b2.com/sol_p1.mp4",
        transcript_text="Conteudo da parte 1 sobre Aries Touro Gemeos Cancer Leao e Virgem.",
        transcribed_video_url="https://b2.com/sol_p1.mp4",
        summary_data_json=json.dumps({
            "summary_html": "<p>Resumo Parte 1</p>",
            "summary_markdown": "Resumo exclusivo da Parte 1",
            "key_takeaways": ["Sol de Áries a Virgem"],
            "chapters": [{"time": "00:00", "seconds": 0.0, "title": "Áries a Virgem", "part_index": 0}],
        }),
    )
    p2 = LessonVideo(
        lesson_id=lesson.id,
        order_index=1,
        duration="25:59",
        language="pt",
        language_label="Parte 2",
        title="Parte 2",
        description=None,
        video_url="https://b2.com/sol_p2.mp4",
    )
    db.add_all([p1, p2])
    db.commit()
    db.refresh(p1)
    db.refresh(p2)

    mock_single_p2 = AsyncMock(return_value={
        "text": "Conteudo exclusivo da parte 2 sobre Libra Escorpiao Sagitario Capricornio Aquario e Peixes.",
        "segments": [{"start": 0.0, "text": "Sol em Libra"}, {"start": 600.0, "text": "Sol em Escorpiao"}],
        "duration_seconds": 1559.0,
    })
    mock_summary_p2 = AsyncMock(return_value={
        "summary_html": "<p>Resumo Parte 2</p>",
        "summary_markdown": "Resumo exclusivo da Parte 2 (Libra a Peixes)",
        "key_takeaways": ["Sol de Libra a Peixes"],
        "chapters": [
            {"time": "00:00", "seconds": 0.0, "title": "Sol em Libra"},
            {"time": "10:00", "seconds": 600.0, "title": "Sol em Escorpião"},
        ],
        "prompt_tokens": 120,
        "completion_tokens": 60,
    })

    with patch("app.services.ai_multipart_transcription_service.transcribe_single_video_part", mock_single_p2), \
         patch("app.services.ai_multipart_transcription_service.ai_transcription_service.generate_summary_and_html", mock_summary_p2):
        await process_multipart_lesson_transcription(
            db=db, lesson_id=lesson.id, target_video_id=p2.id
        )

    # Whisper e GPT foram chamados apenas para a Parte 2 (com duração de 1559s = 25:59)
    assert mock_single_p2.call_count == 1
    assert mock_summary_p2.call_count == 1
    assert mock_summary_p2.call_args.kwargs["audio_duration_seconds"] == 1559.0
    assert "Libra Escorpiao" in mock_summary_p2.call_args.kwargs["transcript"]
    assert "Aries Touro" not in mock_summary_p2.call_args.kwargs["transcript"]

    login_res = client.post("/api/v1/auth/login", json={"email": admin_email, "password": "Senha123!"})
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # GET /transcription?video_id=p1.id retorna apenas o resumo e capítulos da Parte 1
    r1 = client.get(
        f"/api/v1/courses/{course.id}/modules/{module.id}/lessons/{lesson.id}/transcription?video_id={p1.id}",
        headers=headers,
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["summary_markdown"] == "Resumo exclusivo da Parte 1"
    assert d1["chapters"][0]["title"] == "Áries a Virgem"
    assert "Aries Touro" in d1["full_transcript"]
    assert "Libra Escorpiao" not in d1["full_transcript"]

    # GET /transcription?video_id=p2.id retorna apenas o resumo e capítulos da Parte 2 (00:00..10:00)
    r2 = client.get(
        f"/api/v1/courses/{course.id}/modules/{module.id}/lessons/{lesson.id}/transcription?video_id={p2.id}",
        headers=headers,
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["summary_markdown"] == "Resumo exclusivo da Parte 2 (Libra a Peixes)"
    assert d2["chapters"][0]["title"] == "Sol em Libra"
    assert d2["chapters"][-1]["seconds"] == 600.0
    assert "Libra Escorpiao" in d2["full_transcript"]
    assert "Aries Touro" not in d2["full_transcript"]

    # POST /generate-metadata com video_id=p2.id gera título e descrição APENAS para a Parte 2
    mock_meta_p2 = AsyncMock(return_value={
        "title": "Sol de Libra a Peixes: Relacionamentos e Transcendência",
        "description": "Descrição gerada exclusivamente para a Parte 2 sobre Libra a Peixes.",
    })
    with patch("app.api.v1.endpoints.lesson_transcriptions.ai_transcription_service.generate_lesson_title_and_description", mock_meta_p2):
        rm = client.post(
            f"/api/v1/courses/{course.id}/modules/{module.id}/lessons/{lesson.id}/generate-metadata",
            headers=headers,
            json={"video_id": p2.id},
        )
    assert rm.status_code == 200
    dm = rm.json()
    # A Parte 1 mantém seu título e descrição intactos, e a Parte 2 recebe os novos metadados
    v1_out = next(v for v in dm["videos"] if v["id"] == p1.id)
    v2_out = next(v for v in dm["videos"] if v["id"] == p2.id)
    assert v1_out["description"] == "Descrição original da Parte 1 (Áries a Virgem)"
    assert v2_out["title"] == "Sol de Libra a Peixes: Relacionamentos e Transcendência"
    assert v2_out["description"] == "Descrição gerada exclusivamente para a Parte 2 sobre Libra a Peixes."


@pytest.mark.asyncio
async def test_retranscribes_with_whisper_when_cached_part_missing_chapters_or_segments(db):
    course = Course(title="Curso Cache Incompleto", description="Desc", is_published=True)
    db.add(course)
    db.commit()
    db.refresh(course)

    module = Module(course_id=course.id, title="Módulo Lua", order_index=1)
    db.add(module)
    db.commit()
    db.refresh(module)

    lesson = Lesson(module_id=module.id, title="Emoções e Apegos", video_url="https://b2.com/lua_p1.mp4")
    db.add(lesson)
    db.commit()
    db.refresh(lesson)

    # Caso real: Parte 2 tinha texto antigo salvo, mas sem capítulos/segments e sem duration
    p2 = LessonVideo(
        lesson_id=lesson.id,
        order_index=1,
        duration=None,
        language="pt",
        language_label="Parte 2",
        title="Parte 2 - Lua",
        video_url="https://b2.com/lua_p2.mp4",
        transcript_text="Texto legado antigo sem timestamps.",
        transcribed_video_url="https://b2.com/lua_p2.mp4",
        summary_data_json=None,
    )
    db.add(p2)
    db.commit()
    db.refresh(p2)

    mock_single = AsyncMock(return_value={
        "text": "Texto completo Parte 2 com Lua em Libra ate Peixes.",
        "segments": [
            {"start": 0.0, "text": "Introdução"},
            {"start": 75.0, "text": "Lua em Libra"},
            {"start": 2100.0, "text": "Lua em Peixes"},
        ],
        "duration_seconds": 2407.0,  # 40:07
    })
    mock_summary = AsyncMock(return_value={
        "summary_html": "<p>Resumo Lua</p>",
        "summary_markdown": "Resumo Lua",
        "key_takeaways": ["Lua em Libra a Peixes"],
        "chapters": [
            {"time": "00:00", "seconds": 0.0, "title": "Introdução"},
            {"time": "01:15", "seconds": 75.0, "title": "Lua em Libra"},
            {"time": "35:00", "seconds": 2100.0, "title": "Lua em Peixes"},
        ],
        "prompt_tokens": 200,
        "completion_tokens": 90,
    })

    with patch("app.services.ai_multipart_transcription_service.transcribe_single_video_part", mock_single), \
         patch("app.services.ai_multipart_transcription_service.ai_transcription_service.generate_summary_and_html", mock_summary):
        await process_multipart_lesson_transcription(
            db=db,
            lesson_id=lesson.id,
            force_retranscribe=True,
            target_video_id=p2.id,
        )

    assert mock_single.call_count == 1
    assert mock_summary.call_count == 1
    assert mock_summary.call_args.kwargs["audio_duration_seconds"] == 2407.0
    assert len(mock_summary.call_args.kwargs["segments"]) == 3

    db.refresh(p2)
    assert p2.duration == "40:07"
    assert p2.transcript_text == "Texto completo Parte 2 com Lua em Libra ate Peixes."
    saved = json.loads(p2.summary_data_json)
    assert len(saved["chapters"]) == 3
    assert len(saved["segments"]) == 3
    assert saved["audio_duration_seconds"] == 2407.0


@pytest.mark.asyncio
async def test_reuses_complete_cache_with_segments_and_respects_force_retranscribe(db):
    course = Course(title="Curso Cache Completo", description="Desc", is_published=True)
    db.add(course)
    db.commit()
    db.refresh(course)

    module = Module(course_id=course.id, title="Módulo Completo", order_index=1)
    db.add(module)
    db.commit()
    db.refresh(module)

    lesson = Lesson(module_id=module.id, title="Aula Completa", video_url="https://b2.com/c1.mp4")
    db.add(lesson)
    db.commit()
    db.refresh(lesson)

    p2 = LessonVideo(
        lesson_id=lesson.id,
        order_index=1,
        duration="40:07",
        language="pt",
        language_label="Parte 2",
        title="Parte 2",
        video_url="https://b2.com/c2.mp4",
        transcript_text="Texto completo ja salvo.",
        transcribed_video_url="https://b2.com/c2.mp4",
        summary_data_json=json.dumps({
            "summary_html": "<p>Resumo antigo</p>",
            "summary_markdown": "Resumo antigo",
            "key_takeaways": ["Item 1"],
            "chapters": [{"time": "00:00", "seconds": 0.0, "title": "Intro", "part_index": 1}],
            "segments": [{"start": 0.0, "text": "Intro", "part_index": 1}],
            "audio_duration_seconds": 2407.0,
        }),
    )
    db.add(p2)
    db.commit()
    db.refresh(p2)

    mock_single = AsyncMock(return_value={
        "text": "Texto re-transcrito pelo Whisper.",
        "segments": [{"start": 0.0, "text": "Novo inicio"}],
        "duration_seconds": 2407.0,
    })
    mock_summary = AsyncMock(return_value={
        "summary_html": "<p>Resumo atualizado</p>",
        "summary_markdown": "Resumo atualizado",
        "key_takeaways": ["Novo item"],
        "chapters": [{"time": "00:00", "seconds": 0.0, "title": "Intro Atualizada"}],
        "prompt_tokens": 110,
        "completion_tokens": 45,
    })

    # 1. Sem force_retranscribe -> NÃO chama Whisper, mas envia os segments e duração salvos ao GPT
    with patch("app.services.ai_multipart_transcription_service.transcribe_single_video_part", mock_single), \
         patch("app.services.ai_multipart_transcription_service.ai_transcription_service.generate_summary_and_html", mock_summary):
        await process_multipart_lesson_transcription(
            db=db,
            lesson_id=lesson.id,
            force_retranscribe=False,
            target_video_id=p2.id,
        )

    assert mock_single.call_count == 0
    assert mock_summary.call_count == 1
    assert mock_summary.call_args.kwargs["audio_duration_seconds"] == 2407.0
    assert mock_summary.call_args.kwargs["segments"] == [{"start": 0.0, "text": "Intro", "part_index": 1}]

    # 2. Com force_retranscribe=True -> CHAMA Whisper novamente para atualizar texto e timestamps
    with patch("app.services.ai_multipart_transcription_service.transcribe_single_video_part", mock_single), \
         patch("app.services.ai_multipart_transcription_service.ai_transcription_service.generate_summary_and_html", mock_summary):
        await process_multipart_lesson_transcription(
            db=db,
            lesson_id=lesson.id,
            force_retranscribe=True,
            target_video_id=p2.id,
        )

    assert mock_single.call_count == 1
    db.refresh(p2)
    assert p2.transcript_text == "Texto re-transcrito pelo Whisper."
    saved_after = json.loads(p2.summary_data_json)
    assert saved_after["segments"] == [{"start": 0.0, "end": 0.0, "text": "Novo inicio", "part_index": 0}]



