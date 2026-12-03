"""
Testes unitários do servidor MCP (Model Context Protocol) — Tier 1.
Cobre autenticação via API Token (sk_live_...), protocolo Streamable HTTP (JSON-RPC 2.0),
todas as 8 ferramentas do Tier 1 e rate limiting por token.
"""
import hashlib
import json
import secrets
from typing import Dict, Tuple

import pytest
from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.core.limiter import limiter
from app.core.security import get_password_hash
from app.main import app
from app.models.api_token import ApiToken
from app.models.course import Course, CourseBundle, Lesson, Module, UserCourse
from app.models.user import Invite, PasswordResetToken, User
from app.services.mcp_rate_limit import (
    MCP_WRITE_MAX_REQUESTS,
    reset_mcp_rate_limits,
)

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


def _create_api_token_for_user(db, user: User, name: str, is_active: bool = True) -> Tuple[str, ApiToken]:
    raw_key = f"sk_live_{secrets.token_urlsafe(24)}"
    key_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
    record = ApiToken(
        user_id=user.id,
        name=name,
        token=key_hash,
        masked_token=f"sk_live_••••{raw_key[-4:]}",
        is_active=is_active,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return raw_key, record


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
def mcp_env():
    """Prepara superadmin, aluno, tokens e cursos/combo para os testes e limpa ao final."""
    db = SessionLocal()
    created_user_ids = []
    created_token_ids = []
    created_course_ids = []
    created_invite_ids = []

    suffix = secrets.token_hex(4)

    admin = db.query(User).filter(User.role == "superadmin").first()
    if not admin:
        admin = User(
            email=f"mcp_admin_{suffix}@test.com",
            name="MCP Admin",
            role="superadmin",
            hashed_password=get_password_hash("StrongAdmin@2026!"),
            is_active=True,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
        created_user_ids.append(admin.id)

    student_owner = User(
        email=f"mcp_student_owner_{suffix}@test.com",
        name="Aluno Sem Permissao",
        role="aluno",
        hashed_password=get_password_hash("StrongStudent@2026!"),
        is_active=True,
    )
    db.add(student_owner)
    db.commit()
    db.refresh(student_owner)
    created_user_ids.append(student_owner.id)

    raw_admin_token, admin_token_rec = _create_api_token_for_user(db, admin, f"MCP Test {suffix}")
    raw_admin_token_2, admin_token_rec_2 = _create_api_token_for_user(db, admin, f"MCP Test 2 {suffix}")
    raw_inactive_token, inactive_token_rec = _create_api_token_for_user(
        db, admin, f"MCP Inactive {suffix}", is_active=False
    )
    raw_student_token, student_token_rec = _create_api_token_for_user(db, student_owner, f"MCP Student {suffix}")
    created_token_ids.extend([
        admin_token_rec.id,
        admin_token_rec_2.id,
        inactive_token_rec.id,
        student_token_rec.id,
    ])

    course_parent = Course(
        title=f"Curso Principal MCP {suffix}",
        description="Curso completo de testes MCP",
        item_type="course",
        order_index=1,
        is_published=True,
    )
    course_extra = Course(
        title=f"Ferramenta Combo MCP {suffix}",
        description="Ferramenta inclusa no combo",
        item_type="tool",
        tool_url="https://app.exemplo.com",
        order_index=2,
        is_published=True,
    )
    course_standalone = Course(
        title=f"Curso Avulso MCP {suffix}",
        description="Curso independente para testes de revogação",
        item_type="course",
        order_index=3,
        is_published=True,
    )
    db.add_all([course_parent, course_extra, course_standalone])
    db.commit()
    for c in (course_parent, course_extra, course_standalone):
        db.refresh(c)
        created_course_ids.append(c.id)

    # Vincula course_extra dentro do combo de course_parent
    bundle = CourseBundle(parent_course_id=course_parent.id, bundled_course_id=course_extra.id)
    db.add(bundle)

    mod1 = Module(course_id=course_parent.id, title="Módulo 1 MCP", order_index=1)
    db.add(mod1)
    db.commit()
    db.refresh(mod1)

    lesson1 = Lesson(module_id=mod1.id, title="Aula 1 MCP", order_index=1)
    db.add(lesson1)
    db.commit()

    yield {
        "suffix": suffix,
        "admin": admin,
        "admin_headers": {"Authorization": f"Bearer {raw_admin_token}"},
        "admin_x_api_headers": {"X-API-Key": raw_admin_token},
        "admin_headers_2": {"Authorization": f"Bearer {raw_admin_token_2}"},
        "inactive_headers": {"Authorization": f"Bearer {raw_inactive_token}"},
        "student_headers": {"Authorization": f"Bearer {raw_student_token}"},
        "course_parent_id": course_parent.id,
        "course_extra_id": course_extra.id,
        "course_standalone_id": course_standalone.id,
        "track_user_id": created_user_ids.append,
        "track_invite_id": created_invite_ids.append,
    }

    # Cleanup
    try:
        if created_invite_ids:
            db.query(Invite).filter(Invite.id.in_(created_invite_ids)).delete(synchronize_session=False)
        if created_user_ids:
            db.query(PasswordResetToken).filter(
                PasswordResetToken.user_id.in_(created_user_ids)
            ).delete(synchronize_session=False)
            db.query(UserCourse).filter(UserCourse.user_id.in_(created_user_ids)).delete(synchronize_session=False)
            db.query(User).filter(User.id.in_(created_user_ids)).delete(synchronize_session=False)
        if created_token_ids:
            db.query(ApiToken).filter(ApiToken.id.in_(created_token_ids)).delete(synchronize_session=False)
        if created_course_ids:
            db.query(Course).filter(Course.id.in_(created_course_ids)).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def test_mcp_authentication_and_authorization(mcp_env):
    # Sem credencial -> 401
    res_no_auth = client.post("/api/v1/mcp", json=_rpc("ping"))
    assert res_no_auth.status_code == 401

    # Chave inexistente -> 401
    res_bad = client.post(
        "/api/v1/mcp",
        json=_rpc("ping"),
        headers={"Authorization": "Bearer sk_live_invalida_123"},
    )
    assert res_bad.status_code == 401

    # Chave inativa -> 401
    res_inactive = client.post("/api/v1/mcp", json=_rpc("ping"), headers=mcp_env["inactive_headers"])
    assert res_inactive.status_code == 401

    # Token de aluno -> 403
    res_student = client.post("/api/v1/mcp", json=_rpc("ping"), headers=mcp_env["student_headers"])
    assert res_student.status_code == 403

    # Bearer válido e X-API-Key válido -> 200
    assert client.post("/api/v1/mcp", json=_rpc("ping"), headers=mcp_env["admin_headers"]).status_code == 200
    assert client.post("/api/v1/mcp", json=_rpc("ping"), headers=mcp_env["admin_x_api_headers"]).status_code == 200


def test_mcp_protocol_lifecycle_and_discovery(mcp_env):
    headers = mcp_env["admin_headers"]

    # Discovery GET e DELETE
    res_get = client.get("/api/v1/mcp", headers=headers)
    assert res_get.status_code == 200
    disc = res_get.json()
    assert disc["tier"] == 2
    assert disc["tools_count"] == 13

    res_del = client.delete("/api/v1/mcp", headers=headers)
    assert res_del.status_code == 200
    assert res_del.json()["status"] == "closed"

    # initialize
    res_init = client.post("/api/v1/mcp", json=_rpc("initialize", {"clientInfo": {"name": "Georges"}}), headers=headers)
    assert res_init.status_code == 200
    assert res_init.json()["result"]["serverInfo"]["name"] == "area-de-membros-mcp"

    # notifications/initialized -> 202
    res_notif = client.post(
        "/api/v1/mcp",
        json={"jsonrpc": "2.0", "method": "notifications/initialized"},
        headers=headers,
    )
    assert res_notif.status_code == 202

    # tools/list -> 13 tools (Tier 1 + Tier 2)
    res_list = client.post("/api/v1/mcp", json=_rpc("tools/list"), headers=headers)
    assert res_list.status_code == 200
    tools = res_list.json()["result"]["tools"]
    tool_names = {t["name"] for t in tools}
    assert tool_names == {
        "list_courses",
        "get_course_details",
        "search_students",
        "create_student",
        "create_invite_link",
        "grant_student_courses",
        "revoke_student_courses",
        "generate_password_reset_link",
        "set_student_ai_tutor",
        "get_course_curriculum",
        "search_course_knowledge",
        "get_lesson_knowledge",
        "get_student_course_access",
    }

    # Método desconhecido -> -32601
    res_unknown_method = client.post("/api/v1/mcp", json=_rpc("resources/list"), headers=headers)
    assert res_unknown_method.json()["error"]["code"] == -32601

    # Tool desconhecida -> isError: True
    res_unknown_tool = _call_tool(headers, "delete_everything", {})
    assert res_unknown_tool.status_code == 200
    assert res_unknown_tool.json()["result"]["isError"] is True


def test_mcp_tier1_courses_and_student_lifecycle(mcp_env):
    headers = mcp_env["admin_headers"]
    suffix = mcp_env["suffix"]

    # 1. list_courses
    res_courses = _call_tool(headers, "list_courses", {"search": suffix, "page": 1, "limit": 10})
    assert res_courses.status_code == 200
    courses_data = res_courses.json()["result"]["structuredContent"]
    assert courses_data["total"] == 3

    # 2. get_course_details (valida módulos, aulas e combo)
    res_det = _call_tool(headers, "get_course_details", {"course_id": mcp_env["course_parent_id"]})
    det = res_det.json()["result"]["structuredContent"]
    assert det["modules"][0]["lessons_count"] == 1
    assert any(b["id"] == mcp_env["course_extra_id"] for b in det["bundled_courses"])

    # 3. create_student (sem senha -> gera automática + retorna generated_password + birth_date + propaga combo + cria link de reset)
    student_email = f"georges_lead_{suffix}@example.com"
    res_create = _call_tool(
        headers,
        "create_student",
        {
            "name": f"Contato Georges {suffix}",
            "email": student_email,
            "phone": "5511999990000",
            "birth_date": "1995-07-15",
            "course_access": [
                {"course_id": mcp_env["course_parent_id"], "access_duration": "1_year"}
            ],
            "generate_reset_link": True,
        },
    )
    assert res_create.status_code == 200
    create_result = res_create.json()["result"]
    assert create_result["isError"] is False
    created_payload = create_result["structuredContent"]
    new_student_id = created_payload["student"]["id"]
    mcp_env["track_user_id"](new_student_id)

    assert created_payload["student"]["birth_date"] == "1995-07-15"
    assert created_payload["password_auto_generated"] is True
    assert isinstance(created_payload["generated_password"], str)
    assert len(created_payload["generated_password"]) >= 12
    assert created_payload["reset_password_url"].startswith("/reset-password?token=")
    granted_ids = {c["course_id"] for c in created_payload["courses"]}
    assert mcp_env["course_parent_id"] in granted_ids
    assert mcp_env["course_extra_id"] in granted_ids  # Propagação automática de combo!

    # 4. search_students
    res_search = _call_tool(headers, "search_students", {"search": student_email})
    search_data = res_search.json()["result"]["structuredContent"]
    assert search_data["total"] == 1
    assert search_data["items"][0]["id"] == new_student_id
    assert search_data["items"][0]["birth_date"] == "1995-07-15"
    assert search_data["items"][0]["ai_tutor_active"] is False

    # 5. grant_student_courses (INCREMENTAL: adiciona avulso sem perder parent/extra)
    res_grant = _call_tool(
        headers,
        "grant_student_courses",
        {
            "student_email": student_email,
            "course_access": [
                {"course_id": mcp_env["course_standalone_id"], "access_duration": "6_months"}
            ],
        },
    )
    grant_data = res_grant.json()["result"]["structuredContent"]
    after_grant_ids = {c["course_id"] for c in grant_data["courses"]}
    assert {
        mcp_env["course_parent_id"],
        mcp_env["course_extra_id"],
        mcp_env["course_standalone_id"],
    }.issubset(after_grant_ids)

    # 6. revoke_student_courses (INCREMENTAL: remove apenas avulso, preserva os outros)
    res_revoke = _call_tool(
        headers,
        "revoke_student_courses",
        {
            "student_id": new_student_id,
            "course_ids": [mcp_env["course_standalone_id"]],
        },
    )
    revoke_data = res_revoke.json()["result"]["structuredContent"]
    assert revoke_data["revoked_count"] == 1
    after_revoke_ids = {c["course_id"] for c in revoke_data["courses"]}
    assert mcp_env["course_standalone_id"] not in after_revoke_ids
    assert mcp_env["course_parent_id"] in after_revoke_ids

    # 7. generate_password_reset_link (funciona para aluno, bloqueia admin)
    res_reset = _call_tool(headers, "generate_password_reset_link", {"student_id": new_student_id})
    reset_data = res_reset.json()["result"]["structuredContent"]
    assert reset_data["reset_url"].startswith("/reset-password?token=")

    res_reset_admin = _call_tool(headers, "generate_password_reset_link", {"student_id": mcp_env["admin"].id})
    assert res_reset_admin.json()["result"]["isError"] is True

    # 8. create_invite_link
    res_inv = _call_tool(
        headers,
        "create_invite_link",
        {
            "duration_hours": 48,
            "course_access": [{"course_id": mcp_env["course_parent_id"], "access_duration": "lifetime"}],
        },
    )
    inv_data = res_inv.json()["result"]["structuredContent"]
    mcp_env["track_invite_id"](inv_data["invite_id"])
    assert inv_data["role"] == "aluno"
    assert inv_data["invite_url"].startswith("/register?token=")

    # 9. set_student_ai_tutor (ativar, renovar incrementalmente, desativar e bloquear admin)
    res_tutor_on = _call_tool(
        headers,
        "set_student_ai_tutor",
        {
            "student_email": student_email,
            "ai_tutor_active": True,
            "duration": "1_month",
            "custom_monthly_limit": 200,
        },
    )
    tutor_on = res_tutor_on.json()["result"]["structuredContent"]
    assert tutor_on["ai_tutor_active"] is True
    assert tutor_on["ai_tutor_custom_monthly_limit"] == 200
    first_exp = tutor_on["ai_tutor_expires_at"]
    assert first_exp is not None

    res_tutor_renew = _call_tool(
        headers,
        "set_student_ai_tutor",
        {
            "student_id": new_student_id,
            "ai_tutor_active": True,
            "duration": "1_month",
            "extend_from_current": True,
        },
    )
    tutor_renew = res_tutor_renew.json()["result"]["structuredContent"]
    assert tutor_renew["ai_tutor_expires_at"] > first_exp

    res_tutor_off = _call_tool(
        headers,
        "set_student_ai_tutor",
        {"student_id": new_student_id, "ai_tutor_active": False},
    )
    assert res_tutor_off.json()["result"]["structuredContent"]["ai_tutor_active"] is False

    res_tutor_admin = _call_tool(
        headers,
        "set_student_ai_tutor",
        {"student_id": mcp_env["admin"].id, "ai_tutor_active": True},
    )
    assert res_tutor_admin.json()["result"]["isError"] is True


def test_mcp_write_rate_limit_isolated_per_token(mcp_env):
    headers_1 = mcp_env["admin_headers"]
    headers_2 = mcp_env["admin_headers_2"]

    # Consome todo o limite de escrita do Token 1 com generate_password_reset_link
    # Cria um aluno alvo primeiro (conta como 1ª escrita)
    email = f"ratelimit_{mcp_env['suffix']}@example.com"
    res_create = _call_tool(headers_1, "create_student", {"name": "Rate Limit User", "email": email})
    assert res_create.status_code == 200
    student_id = res_create.json()["result"]["structuredContent"]["student"]["id"]
    mcp_env["track_user_id"](student_id)

    for i in range(MCP_WRITE_MAX_REQUESTS - 1):
        r = _call_tool(headers_1, "generate_password_reset_link", {"student_id": student_id}, req_id=i + 2)
        assert r.status_code == 200

    # Próxima chamada de escrita do Token 1 deve retornar 429 com Retry-After
    blocked = _call_tool(headers_1, "generate_password_reset_link", {"student_id": student_id}, req_id=99)
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers
    assert "detail" in blocked.json()

    # Token 2 continua operando normalmente (rate limit isolado por token)
    res_token2 = _call_tool(headers_2, "generate_password_reset_link", {"student_id": student_id}, req_id=100)
    assert res_token2.status_code == 200
