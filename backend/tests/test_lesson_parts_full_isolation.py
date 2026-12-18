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
        assert status_p2["lesson_rag_chunks_count"] == 1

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
