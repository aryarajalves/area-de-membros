"""Testes de integração para isolamento 100% por parte (video_id) em aulas multi-parte."""

import uuid
from fastapi.testclient import TestClient

from app.core.database import Base
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models.course import (
    Course,
    Lesson,
    LessonTranscription,
    LessonVideo,
    Module,
    UserCourse,
)
from app.models.tutor_ia import AiKnowledgeChunk, AiTutorMessage
from app.models.user import User
from tests.conftest import TestingSessionLocal, engine

client = TestClient(app)


def _auth(user_id: int) -> dict:
    token = create_access_token(data={"sub": str(user_id), "token_version": 1})
    return {"Authorization": f"Bearer {token}"}


def test_full_part_isolation_notes_comments_attachments_tutor_and_transcription():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        admin = User(
            email=f"part_admin_{uuid.uuid4().hex[:8]}@example.com",
            name="Admin Partes",
            hashed_password=get_password_hash("SenhaForte123!"),
            role="admin",
            is_active=True,
            token_version=1,
        )
        aluno = User(
            email=f"part_aluno_{uuid.uuid4().hex[:8]}@example.com",
            name="Aluno Partes",
            hashed_password=get_password_hash("SenhaForte123!"),
            role="aluno",
            is_active=True,
            token_version=1,
        )
        db.add_all([admin, aluno])
        db.flush()

        course = Course(title="Curso Multi-Parte", is_published=True)
        db.add(course)
        db.flush()
        db.add(UserCourse(user_id=aluno.id, course_id=course.id))

        mod = Module(course_id=course.id, title="Módulo 1", order_index=0)
        db.add(mod)
        db.flush()

        lesson = Lesson(module_id=mod.id, title="Aula 3 Partes", content_type="video", order_index=0)
        db.add(lesson)
        db.flush()

        v1 = LessonVideo(lesson_id=lesson.id, order_index=0, title="Parte 1", video_url="https://example.com/p1.mp4")
        v2 = LessonVideo(lesson_id=lesson.id, order_index=1, title="Parte 2", video_url="https://example.com/p2.mp4")
        db.add_all([v1, v2])
        db.flush()

        # Transcrição/capítulos salvos apenas na Parte 1 (lesson_transcriptions)
        db.add(
            LessonTranscription(
                lesson_id=lesson.id,
                full_transcript="Conteúdo da parte 1",
                summary_html="<p>Resumo P1</p>",
                chapters='[{"time":"00:00","title":"Intro P1"}]',
                status="completed",
            )
        )
        # Mensagens do Tutor IA em partes diferentes
        db.add(AiTutorMessage(user_id=aluno.id, course_id=course.id, lesson_id=lesson.id, video_id=v1.id, role="user", content="Pergunta P1"))
        db.add(AiTutorMessage(user_id=aluno.id, course_id=course.id, lesson_id=lesson.id, video_id=v2.id, role="user", content="Pergunta P2"))
        db.commit()

        # 1. Transcrição da Parte 2 sem resumo próprio NÃO deve vazar capítulos da Parte 1
        res_t2 = client.get(
            f"/api/v1/courses/{course.id}/modules/{mod.id}/lessons/{lesson.id}/transcription?video_id={v2.id}",
            headers=_auth(aluno.id),
        )
        assert res_t2.status_code == 200
        assert res_t2.json()["chapters"] == []
        assert res_t2.json()["summary_html"] == ""

        # 2. Anotações isoladas por parte
        assert client.post(
            f"/api/v1/courses/{course.id}/lessons/{lesson.id}/notes",
            headers=_auth(aluno.id),
            json={"content": "Nota P1", "video_id": v1.id},
        ).status_code == 200
        assert client.post(
            f"/api/v1/courses/{course.id}/lessons/{lesson.id}/notes",
            headers=_auth(aluno.id),
            json={"content": "Nota P2", "video_id": v2.id},
        ).status_code == 200

        notes_p1 = client.get(
            f"/api/v1/courses/{course.id}/lessons/{lesson.id}/notes?video_id={v1.id}",
            headers=_auth(aluno.id),
        ).json()["items"]
        notes_p2 = client.get(
            f"/api/v1/courses/{course.id}/lessons/{lesson.id}/notes?video_id={v2.id}",
            headers=_auth(aluno.id),
        ).json()["items"]
        assert [n["content"] for n in notes_p1] == ["Nota P1"]
        assert [n["content"] for n in notes_p2] == ["Nota P2"]

        # 3. Comentários isolados por parte
        assert client.post(
            f"/api/v1/courses/{course.id}/modules/{mod.id}/lessons/{lesson.id}/comments",
            headers=_auth(aluno.id),
            json={"content": "Comentário P1", "video_id": v1.id},
        ).status_code == 201
        assert client.post(
            f"/api/v1/courses/{course.id}/modules/{mod.id}/lessons/{lesson.id}/comments",
            headers=_auth(aluno.id),
            json={"content": "Comentário P2", "video_id": v2.id},
        ).status_code == 201

        comments_p1 = client.get(
            f"/api/v1/courses/{course.id}/modules/{mod.id}/lessons/{lesson.id}/comments?video_id={v1.id}",
            headers=_auth(aluno.id),
        ).json()["items"]
        comments_p2 = client.get(
            f"/api/v1/courses/{course.id}/modules/{mod.id}/lessons/{lesson.id}/comments?video_id={v2.id}",
            headers=_auth(aluno.id),
        ).json()["items"]
        assert [c["content"] for c in comments_p1] == ["Comentário P1"]
        assert [c["content"] for c in comments_p2] == ["Comentário P2"]

        # 4. Anexos guardam video_id
        att_res = client.post(
            f"/api/v1/courses/{course.id}/modules/{mod.id}/lessons/{lesson.id}/attachments",
            headers=_auth(admin.id),
            json={"title": "PDF P2", "file_url": "https://example.com/p2.pdf", "file_type": "pdf", "video_id": v2.id},
        )
        assert att_res.status_code == 201
        assert att_res.json()["video_id"] == v2.id

        # 5. Histórico do Tutor IA isolado por parte
        hist_p1 = client.get(
            f"/api/v1/tutor-ia/history?course_id={course.id}&lesson_id={lesson.id}&video_id={v1.id}",
            headers=_auth(aluno.id),
        ).json()
        hist_p2 = client.get(
            f"/api/v1/tutor-ia/history?course_id={course.id}&lesson_id={lesson.id}&video_id={v2.id}",
            headers=_auth(aluno.id),
        ).json()
        assert [m["content"] for m in hist_p1] == ["Pergunta P1"]
        assert [m["content"] for m in hist_p2] == ["Pergunta P2"]

        # 6. RAG (chunks e perguntas sugeridas) isolado por video_id
        db.add(AiKnowledgeChunk(
            course_id=course.id,
            module_id=mod.id,
            lesson_id=lesson.id,
            video_id=v1.id,
            chunk_type="qa_pair",
            chunk_index=0,
            question_text="O que são trânsitos astrológicos?",
            content="Resposta da Parte 1 sobre trânsitos.",
            embedding_json="[]",
        ))
        db.add(AiKnowledgeChunk(
            course_id=course.id,
            module_id=mod.id,
            lesson_id=lesson.id,
            video_id=v2.id,
            chunk_type="transcript",
            chunk_index=1,
            content="Três sinais de que seus alunos vão sumir.",
            embedding_json="[]",
        ))
        db.commit()

        sugg_p1 = client.get(
            f"/api/v1/tutor-ia/suggested-questions?course_id={course.id}&lesson_id={lesson.id}&video_id={v1.id}",
            headers=_auth(aluno.id),
        ).json()
        sugg_p2 = client.get(
            f"/api/v1/tutor-ia/suggested-questions?course_id={course.id}&lesson_id={lesson.id}&video_id={v2.id}",
            headers=_auth(aluno.id),
        ).json()
        assert sugg_p1["has_custom_qa"] is True
        assert sugg_p1["questions"] == ["O que são trânsitos astrológicos?"]
        assert sugg_p2["has_custom_qa"] is False
        assert sugg_p2["questions"] == []

        status_p1 = client.get(
            f"/api/v1/tutor-ia/status?course_id={course.id}&lesson_id={lesson.id}&video_id={v1.id}",
            headers=_auth(aluno.id),
        ).json()
        status_p2 = client.get(
            f"/api/v1/tutor-ia/status?course_id={course.id}&lesson_id={lesson.id}&video_id={v2.id}",
            headers=_auth(aluno.id),
        ).json()
        assert status_p1["lesson_rag_chunks_count"] == 1
        assert status_p1["lesson_rag_qa_count"] == 1
        assert status_p2["lesson_rag_chunks_count"] == 1
        assert status_p2["lesson_rag_qa_count"] == 0

        # 7. Trava de minutagem pela duração real da parte (ex.: 35 segundos)
        from app.services.ai_rag_service import split_text_into_chunks
        short_chunks = split_text_into_chunks(
            "palavra " * 120,
            chapters=[],
            duration_seconds=35,
        )
        assert len(short_chunks) >= 1
        for sc in short_chunks:
            assert sc["start_time_seconds"] <= 35
            assert sc["end_time_seconds"] <= 35
    finally:
        db.close()


def test_compute_lesson_mindmap_status_requires_all_parts():
    from types import SimpleNamespace
    from app.services.course_superadmin_audit import compute_lesson_mindmap_status

    # Aula single-part sem e com mapa mental
    single_video = [SimpleNamespace(id=1, order_index=0)]
    assert compute_lesson_mindmap_status(single_video, [])["missing_mindmap"] is True
    assert compute_lesson_mindmap_status(
        single_video,
        [SimpleNamespace(video_id=1, file_type="html", file_url="a.html", title="Mapa Mental")],
    )["missing_mindmap"] is False

    # Aula 3 partes: apenas Parte 1 gerada -> continua faltando (Parte 2 e 3)
    three_parts = [
        SimpleNamespace(id=10, order_index=0),
        SimpleNamespace(id=11, order_index=1),
        SimpleNamespace(id=12, order_index=2),
    ]
    only_p1 = compute_lesson_mindmap_status(
        three_parts,
        [SimpleNamespace(video_id=10, file_type="html", file_url="p1.html", title="Mapa Mental P1")],
    )
    assert only_p1["missing_mindmap"] is True
    assert only_p1["mindmap_covered_parts"] == 1
    assert only_p1["mindmap_parts_count"] == 3

    # Aula 3 partes: legado (video_id=None) cobre apenas a Parte 1
    legacy_p1 = compute_lesson_mindmap_status(
        three_parts,
        [SimpleNamespace(video_id=None, file_type="html", file_url="old.html", title="Mapa Mental")],
    )
    assert legacy_p1["missing_mindmap"] is True
    assert legacy_p1["mindmap_covered_parts"] == 1

    # Aula 3 partes: todas geradas -> não aparece mais como pendente
    all_done = compute_lesson_mindmap_status(
        three_parts,
        [
            SimpleNamespace(video_id=10, file_type="html", file_url="p1.html", title="Mapa Mental P1"),
            SimpleNamespace(video_id=11, file_type="html", file_url="p2.html", title="Mapa Mental P2"),
            SimpleNamespace(video_id=12, file_type="html", file_url="p3.html", title="Mapa Mental P3"),
        ],
    )
    assert all_done["missing_mindmap"] is False
    assert all_done["mindmap_covered_parts"] == 3


def test_split_segments_into_chunks_and_timestamp_audit_status():
    import json
    from types import SimpleNamespace
    from app.services.ai_rag_service import split_segments_into_chunks
    from app.services.course_superadmin_audit import compute_lesson_timestamp_status

    segments = [
        {"start": 12.0, "end": 18.5, "text": "Primeiro conceito explicado com clareza."},
        {"start": 18.5, "end": 26.0, "text": "Segundo exemplo prático da aula."},
    ]
    chunks = split_segments_into_chunks(segments, chunk_size_words=50, duration_seconds=35)
    assert len(chunks) == 1
    assert chunks[0]["start_time_seconds"] == 12
    assert chunks[0]["end_time_seconds"] == 26
    assert chunks[0]["exact_timestamps"] is True

    # Auditoria: só sai de "Minutagem Antiga" quando TODAS as partes tiverem segments
    v_ok = SimpleNamespace(summary_data_json=json.dumps({"segments": segments}))
    v_old = SimpleNamespace(summary_data_json=json.dumps({"chapters": []}))
    assert compute_lesson_timestamp_status([v_ok, v_old])["missing_exact_timestamps"] is True
    assert compute_lesson_timestamp_status([v_ok, v_ok])["missing_exact_timestamps"] is False


def test_tutor_context_omits_timestamps_for_legacy_chunks():
    import asyncio
    import json
    import uuid
    from unittest.mock import AsyncMock, patch
    from app.services.ai_tutor_service import prepare_tutor_chat_context

    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        uid = uuid.uuid4().hex[:8]
        aluno = User(name="Aluno TS", email=f"ts_{uid}@example.com", hashed_password=get_password_hash("Senha123!"), role="aluno", is_active=True, token_version=1)
        db.add(aluno)
        course = Course(title="Curso TS", is_published=True)
        db.add(course)
        db.flush()
        db.add(UserCourse(user_id=aluno.id, course_id=course.id))
        mod = Module(course_id=course.id, title="M1", order_index=0)
        db.add(mod)
        db.flush()
        lesson = Lesson(module_id=mod.id, title="Aula Legada", duration="03:35", order_index=0)
        db.add(lesson)
        db.flush()
        v_old = LessonVideo(lesson_id=lesson.id, order_index=0, language="pt", title="Aula Legada", video_url="https://example.com/v1.mp4", summary_data_json=None)
        db.add(v_old)
        db.commit()

        fake_chunks = [{
            "lesson_id": lesson.id,
            "video_id": v_old.id,
            "lesson_title": lesson.title,
            "course_id": course.id,
            "course_title": course.title,
            "module_id": mod.id,
            "module_title": mod.title,
            "is_current_lesson": True,
            "similarity": 0.9,
            "start_time_str": "02:00",
            "end_time_str": "02:30",
            "content": "Conteúdo legado.",
        }]
        with patch("app.services.ai_rag_service.search_rag_chunks", new=AsyncMock(return_value=fake_chunks)):
            _, _, _, payload_old, _ = asyncio.run(prepare_tutor_chat_context(db, aluno, course.id, lesson.id, "explica isso"))
        prompt_blob_old = json.dumps(payload_old, ensure_ascii=False)
        assert "02:00" not in prompt_blob_old
        assert "Sem minutagem exata disponível" in prompt_blob_old

        v_old.summary_data_json = json.dumps({"segments": [{"start": 120.0, "end": 150.0, "text": "Conteúdo exato."}]})
        db.commit()
        with patch("app.services.ai_rag_service.search_rag_chunks", new=AsyncMock(return_value=fake_chunks)):
            _, _, _, payload_new, _ = asyncio.run(prepare_tutor_chat_context(db, aluno, course.id, lesson.id, "explica isso"))
        prompt_blob_new = json.dumps(payload_new, ensure_ascii=False)
        assert "Minutagem exata: 02:00 a 02:30" in prompt_blob_new
    finally:
        db.close()
