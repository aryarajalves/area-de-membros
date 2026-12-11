"""Smoke test dinâmico (autoatualizável) de rotas, seed mínimo, permissões e duplicidades.

1. Descobre automaticamente todas as rotas GET registradas no app FastAPI (`app.openapi()`),
   cobrindo automaticamente qualquer endpoint novo criado no futuro.
2. Popula um seed mínimo (curso/módulo/aula, post/comentário no feed, canal/mensagem no chat, convite)
   para garantir que os formatadores e serializers rodem de verdade (não apenas em banco vazio).
3. Garante que nenhuma rota GET retorne HTTP 500 para Super Admin.
4. Garante que nenhuma rota GET administrativa retorne HTTP 200 para um usuário comum (`aluno`).
5. Garante que não existam pares `(METHOD, path)` duplicados silenciosamente no servidor.
"""
from datetime import datetime, timedelta, timezone
from typing import List, Tuple

from fastapi.testclient import TestClient

from app.core.database import Base
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models.chat import ChatMessage
from app.models.community_feed import CommunityPost, CommunityPostComment
from app.models.course import Course, Lesson, Module
from app.models.user import Invite, User
from tests.conftest import TestingSessionLocal, engine

client = TestClient(app, raise_server_exceptions=False)

# Rotas de streaming infinito (SSE), docs ou rotas sintéticas injetadas por testes
SKIP_PATH_PREFIXES = (
    "/openapi.json",
    "/docs",
    "/redoc",
    "/api/v1/chat/stream",
    "/api/v1/notifications/stream",
    "/test-",
)

# Prefixos estritamente administrativos que nunca podem responder HTTP 200 para um aluno comum
ADMIN_ONLY_PREFIXES = (
    "/api/v1/course-audit",
    "/api/v1/invites",
    "/api/v1/users",
    "/api/v1/students",
    "/api/v1/backup",
    "/api/v1/server-logs",
    "/api/v1/infrastructure",
    "/api/v1/admin",
)

# Exceções legítimas onde um aluno pode ler seus próprios dados sob prefixo compartilhado
STUDENT_ALLOWED_EXCEPTIONS = {
    "/api/v1/users/me",
}


def _discover_static_get_routes() -> List[str]:
    """Retorna todas as rotas GET sem parâmetros dinâmicos `{param}` registradas no app."""
    paths = set()
    schema = app.openapi()
    for path, methods_dict in (schema.get("paths") or {}).items():
        if "get" not in {m.lower() for m in methods_dict.keys()}:
            continue
        if "{" in path or "}" in path:
            continue
        if any(path.startswith(prefix) for prefix in SKIP_PATH_PREFIXES):
            continue
        paths.add(path)
    return sorted(paths)


def _get_or_create_user(db, email: str, name: str, role: str) -> User:
    user = db.query(User).filter(User.email == email).first()
    if not user:
        user = User(
            email=email,
            name=name,
            hashed_password=get_password_hash("SenhaForte123!"),
            role=role,
            is_active=True,
            token_version=1,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def _ensure_minimal_seed(db, admin_user: User) -> None:
    """Cria 1 exemplo mínimo de cada entidade principal para exercitar serializers reais."""
    if db.query(Course).count() == 0:
        course = Course(title="Curso Smoke Seed", description="Seed automático", is_published=True)
        db.add(course)
        db.flush()
        mod = Module(course_id=course.id, title="Módulo Seed", order_index=0)
        db.add(mod)
        db.flush()
        db.add(Lesson(module_id=mod.id, title="Aula Seed", content_type="text", text_content="Ok", order_index=0))

    if db.query(CommunityPost).count() == 0:
        post = CommunityPost(user_id=admin_user.id, content="Post seed para smoke test")
        db.add(post)
        db.flush()
        db.add(CommunityPostComment(post_id=post.id, user_id=admin_user.id, content="Comentário seed"))

    if db.query(ChatMessage).count() == 0:
        db.add(ChatMessage(channel_type="general", user_id=admin_user.id, message="Olá seed"))

    if db.query(Invite).count() == 0:
        db.add(
            Invite(
                token="smoke-seed-invite-token-123",
                role="aluno",
                expires_at=datetime.now(timezone.utc) + timedelta(days=7),
            )
        )

    db.commit()


def _collect_all_method_paths(routes, prefix: str = "") -> List[Tuple[str, str]]:
    """Coleta recursivamente todos os pares (METHOD, path) registrados no app FastAPI."""
    pairs: List[Tuple[str, str]] = []
    for route in routes:
        sub_routes = getattr(route, "routes", None)
        if sub_routes:
            sub_prefix = prefix + (getattr(route, "prefix", "") or getattr(route, "path", "") or "")
            pairs.extend(_collect_all_method_paths(sub_routes, sub_prefix))
            continue
        path = getattr(route, "path", None)
        methods = getattr(route, "methods", None) or set()
        if not path:
            continue
        full_path = (prefix + path).replace("//", "/")
        for method in methods:
            if method in ("HEAD", "OPTIONS"):
                continue
            pairs.append((method.upper(), full_path))
    return pairs


def test_all_discovered_get_routes_with_seed_never_return_500():
    """Garante 0 erros HTTP 500 em todas as rotas GET descobertas dinamicamente (com seed mínimo)."""
    Base.metadata.create_all(bind=engine)
    db_session = TestingSessionLocal()
    try:
        admin = _get_or_create_user(db_session, "smoke_superadmin@example.com", "Smoke SuperAdmin", "superadmin")
        _ensure_minimal_seed(db_session, admin)

        token = create_access_token(data={"sub": str(admin.id), "token_version": admin.token_version})
        headers = {"Authorization": f"Bearer {token}"}

        discovered_paths = _discover_static_get_routes()
        assert len(discovered_paths) > 10, "Esperava descobrir mais de 10 rotas GET na aplicação."

        failures = []
        for path in discovered_paths:
            resp = client.get(path, headers=headers)
            # 500 = erro interno do nosso backend (502/503 podem ocorrer por serviço externo offline)
            if resp.status_code == 500:
                failures.append(f"GET {path} -> HTTP {resp.status_code}: {resp.text[:200]}")

        assert not failures, (
            f"Smoke test dinâmico detectou {len(failures)} rota(s) retornando HTTP 500:\n"
            + "\n".join(failures)
        )
    finally:
        db_session.close()


def test_admin_routes_block_student_access():
    """Garante que um usuário comum (aluno) nunca receba HTTP 200 em rotas administrativas."""
    Base.metadata.create_all(bind=engine)
    db_session = TestingSessionLocal()
    try:
        student = _get_or_create_user(db_session, "smoke_aluno@example.com", "Smoke Aluno", "aluno")
        token = create_access_token(data={"sub": str(student.id), "token_version": student.token_version})
        headers = {"Authorization": f"Bearer {token}"}

        discovered_paths = _discover_static_get_routes()
        admin_paths = [
            p for p in discovered_paths
            if any(p.startswith(prefix) for prefix in ADMIN_ONLY_PREFIXES)
            and p not in STUDENT_ALLOWED_EXCEPTIONS
        ]
        assert len(admin_paths) >= 3, "Esperava descobrir rotas administrativas para validação de permissão."

        leaks = []
        for path in admin_paths:
            resp = client.get(path, headers=headers)
            if resp.status_code == 200:
                leaks.append(f"GET {path} retornou HTTP 200 para role='aluno'!")

        assert not leaks, (
            f"Vazamento de permissão detectado em {len(leaks)} rota(s) administrativa(s):\n"
            + "\n".join(leaks)
        )
    finally:
        db_session.close()


def test_no_duplicate_api_routes():
    """Detecta pares (METHOD, path) duplicados silenciosamente no roteamento FastAPI."""
    pairs = _collect_all_method_paths(app.routes)
    seen = set()
    duplicates = []
    for pair in pairs:
        if pair in seen and pair not in duplicates:
            duplicates.append(pair)
        seen.add(pair)

    assert not duplicates, (
        "Rotas duplicadas detectadas no backend (risco de sobrescrita de response_model/handler): "
        + ", ".join(f"{m} {p}" for m, p in duplicates)
    )
