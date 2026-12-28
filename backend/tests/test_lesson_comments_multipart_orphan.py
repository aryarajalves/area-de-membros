from app.core.security import get_password_hash
from app.models.course import Course, Lesson, LessonComment, LessonVideo, Module
from app.models.user import User
from app.services.lesson_comments_service import list_paginated_lesson_comments
from tests.conftest import TestingSessionLocal


def test_part1_includes_legacy_null_video_id_comments_and_part2_excludes_them():
    """
    Regressão: em aulas multi-partes, comentários legados (video_id=None) devem aparecer na Parte 1
    para não ficarem invisíveis enquanto o contador geral mostra total > 0.
    """
    db = TestingSessionLocal()
    try:
        user = db.query(User).filter(User.email == "comment_orphan@test.com").first()
        if not user:
            user = User(
                email="comment_orphan@test.com",
                name="Aluno Comentário",
                role="aluno",
                hashed_password=get_password_hash("CommentOrphan123!"),
                is_active=True,
            )
            db.add(user)
            db.flush()

        course = Course(title="Curso Comentário Órfão", is_published=True)
        db.add(course)
        db.flush()

        module = Module(course_id=course.id, title="Módulo 1", order_index=0)
        db.add(module)
        db.flush()

        lesson = Lesson(module_id=module.id, title="Aula Multi-parte", order_index=0)
        db.add(lesson)
        db.flush()

        v1 = LessonVideo(lesson_id=lesson.id, language="pt", title="Parte 1", video_url="https://cdn/p1.mp4", order_index=0)
        v2 = LessonVideo(lesson_id=lesson.id, language="pt", title="Parte 2", video_url="https://cdn/p2.mp4", order_index=1)
        db.add_all([v1, v2])
        db.flush()

        # Comentário legado sem video_id (criado antes de a aula virar multi-partes)
        c_legacy = LessonComment(lesson_id=lesson.id, user_id=user.id, content="Comentário legado", video_id=None)
        db.add(c_legacy)
        db.commit()

        # Parte 1 deve exibir o comentário legado
        res_p1 = list_paginated_lesson_comments(db, lesson.id, user.id, video_id=v1.id)
        assert res_p1.total == 1
        assert res_p1.items[0].content == "Comentário legado"

        # Parte 2 não deve duplicar o comentário legado
        res_p2 = list_paginated_lesson_comments(db, lesson.id, user.id, video_id=v2.id)
        assert res_p2.total == 0
    finally:
        db.close()
