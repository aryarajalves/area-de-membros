import pytest
from sqlalchemy import inspect

from app.core.security import get_password_hash
from app.models.course import Course, UserCourse, UserCourseBlock
from app.models.user import User
from app.services.startup_migrations import run_startup_auto_migrations
from tests.conftest import TestingSessionLocal, client, engine


def _login_headers(email: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _ensure_user(db, email: str, name: str, role: str, password: str) -> User:
    user = db.query(User).filter(User.email == email).first()
    if not user:
        user = User(
            email=email,
            name=name,
            role=role,
            hashed_password=get_password_hash(password),
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


@pytest.fixture
def free_course_env():
    db = TestingSessionLocal()
    try:
        admin = _ensure_user(db, "admin_free@test.com", "Admin Free", "admin", "AdminFree123!")
        aluno_a = _ensure_user(db, "aluno_free_a@test.com", "Aluno Free A", "aluno", "AlunoFree123!")
        aluno_b = _ensure_user(db, "aluno_free_b@test.com", "Aluno Free B", "aluno", "AlunoFree123!")

        # Limpa bloqueios e matrículas residuais desses usuários
        db.query(UserCourseBlock).filter(UserCourseBlock.user_id.in_([aluno_a.id, aluno_b.id])).delete(synchronize_session=False)
        db.query(UserCourse).filter(UserCourse.user_id.in_([aluno_a.id, aluno_b.id])).delete(synchronize_session=False)
        db.commit()

        yield {
            "db": db,
            "admin": admin,
            "aluno_a": aluno_a,
            "aluno_b": aluno_b,
            "admin_headers": _login_headers("admin_free@test.com", "AdminFree123!"),
            "aluno_a_headers": _login_headers("aluno_free_a@test.com", "AlunoFree123!"),
            "aluno_b_headers": _login_headers("aluno_free_b@test.com", "AlunoFree123!"),
        }
    finally:
        db.close()


def test_startup_migration_idempotent_for_free_courses():
    """Garante que a auto-migração de courses.is_free e user_course_blocks é idempotente."""
    run_startup_auto_migrations(engine)
    run_startup_auto_migrations(engine)

    inspector = inspect(engine)
    course_cols = {c["name"] for c in inspector.get_columns("courses")}
    assert "is_free" in course_cols
    assert "user_course_blocks" in inspector.get_table_names()


def test_free_course_auto_access_for_all_students_and_dynamic_reversion(free_course_env):
    """
    Modelo A:
    - Curso gratuito fica automaticamente liberado para todos os alunos ativos sem UserCourse.
    - Ao desmarcar is_free=False, quem não comprou perde acesso e quem comprou mantém.
    """
    env = free_course_env
    db = env["db"]

    # 1. Admin cria curso gratuito (Isca Digital)
    create_res = client.post(
        "/api/v1/courses",
        json={
            "title": "Lives Semanais Gratuitas",
            "description": "Acervo gratuito de lives.",
            "is_free": True,
            "is_published": True,
        },
        headers=env["admin_headers"],
    )
    assert create_res.status_code == 201, create_res.text
    course_id = create_res.json()["id"]
    assert create_res.json()["is_free"] is True

    # 2. Ambos os alunos (sem UserCourse) veem has_access=True e conseguem abrir o curso
    for headers in (env["aluno_a_headers"], env["aluno_b_headers"]):
        list_res = client.get("/api/v1/courses", headers=headers)
        assert list_res.status_code == 200
        found = next((c for c in list_res.json() if c["id"] == course_id), None)
        assert found is not None
        assert found["is_free"] is True
        assert found["has_access"] is True

        detail_res = client.get(f"/api/v1/courses/{course_id}", headers=headers)
        assert detail_res.status_code == 200

    # 3. Aluno B tem matrícula paga em UserCourse; Aluno A não tem
    db.add(UserCourse(user_id=env["aluno_b"].id, course_id=course_id, access_duration="lifetime"))
    db.commit()

    # 4. Admin desmarca o curso como gratuito (vira produto pago)
    patch_res = client.patch(
        f"/api/v1/courses/{course_id}",
        json={"is_free": False},
        headers=env["admin_headers"],
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["is_free"] is False

    # 5. Aluno A (sem compra) perde acesso; Aluno B (com compra) mantém acesso
    res_a = client.get(f"/api/v1/courses/{course_id}", headers=env["aluno_a_headers"])
    assert res_a.status_code == 403

    res_b = client.get(f"/api/v1/courses/{course_id}", headers=env["aluno_b_headers"])
    assert res_b.status_code == 200


def test_individual_block_on_free_course_and_unblock(free_course_env):
    """
    Bloqueio individual por aluno:
    - Bloquear curso gratuito para Aluno A trava apenas Aluno A (403), mantendo Aluno B liberado.
    - Listagem de usuários retorna blocked_course_ids corretamente.
    - IDs duplicados em blocked_course_ids não falham.
    - Desbloquear devolve acesso imediatamente.
    """
    env = free_course_env

    # Cria curso gratuito
    create_res = client.post(
        "/api/v1/courses",
        json={"title": "Comunidade Gratuita Lives", "is_free": True, "is_published": True},
        headers=env["admin_headers"],
    )
    assert create_res.status_code == 201
    free_course_id = create_res.json()["id"]

    # Admin bloqueia apenas Aluno A (enviando ID duplicado de propósito para testar deduplicação)
    block_res = client.patch(
        f"/api/v1/auth/users/{env['aluno_a'].id}",
        json={
            "role": "aluno",
            "blocked_course_ids": [free_course_id, free_course_id],
        },
        headers=env["admin_headers"],
    )
    assert block_res.status_code == 200, block_res.text
    assert block_res.json()["blocked_course_ids"] == [free_course_id]

    # Aluno A vê has_access=False na vitrine e toma 403 ao tentar acessar diretamente
    list_a = client.get("/api/v1/courses", headers=env["aluno_a_headers"])
    course_a = next(c for c in list_a.json() if c["id"] == free_course_id)
    assert course_a["has_access"] is False

    detail_a = client.get(f"/api/v1/courses/{free_course_id}", headers=env["aluno_a_headers"])
    assert detail_a.status_code == 403
    assert "bloqueado" in detail_a.json()["detail"].lower()

    # Aluno B continua com acesso normal (isolamento entre alunos)
    detail_b = client.get(f"/api/v1/courses/{free_course_id}", headers=env["aluno_b_headers"])
    assert detail_b.status_code == 200

    # Listagem paginada de usuários traz blocked_course_ids do Aluno A
    users_res = client.get(
        f"/api/v1/auth/users?search={env['aluno_a'].email}",
        headers=env["admin_headers"],
    )
    assert users_res.status_code == 200
    listed_a = next(u for u in users_res.json()["items"] if u["id"] == env["aluno_a"].id)
    assert free_course_id in listed_a["blocked_course_ids"]

    # Admin remove bloqueio (lista vazia) -> Aluno A volta a ter acesso imediatamente
    unblock_res = client.patch(
        f"/api/v1/auth/users/{env['aluno_a'].id}",
        json={"role": "aluno", "blocked_course_ids": []},
        headers=env["admin_headers"],
    )
    assert unblock_res.status_code == 200
    assert unblock_res.json()["blocked_course_ids"] == []

    detail_a_after = client.get(f"/api/v1/courses/{free_course_id}", headers=env["aluno_a_headers"])
    assert detail_a_after.status_code == 200


def test_individual_block_takes_precedence_over_enrollment(free_course_env):
    """Mesmo que o aluno tenha UserCourse, um bloqueio individual explícito deve prevalecer (HTTP 403)."""
    env = free_course_env
    db = env["db"]

    create_res = client.post(
        "/api/v1/courses",
        json={"title": "Curso Com Bloqueio Precedente", "is_free": False, "is_published": True},
        headers=env["admin_headers"],
    )
    assert create_res.status_code == 201
    course_id = create_res.json()["id"]

    db.add(UserCourse(user_id=env["aluno_a"].id, course_id=course_id, access_duration="lifetime"))
    db.add(UserCourseBlock(user_id=env["aluno_a"].id, course_id=course_id))
    db.commit()

    detail_res = client.get(f"/api/v1/courses/{course_id}", headers=env["aluno_a_headers"])
    assert detail_res.status_code == 403
