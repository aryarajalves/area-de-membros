"""Garante que tokens nunca são gravados nos logs e que a documentação da API fica fechada."""
import logging
import struct

from app.core.config import settings
from app.core.log_redaction import TokenRedactionFilter, install_log_redaction, redact_text
from app.core.security import create_access_token
from app.main import app
from app.services.docker_logs_service import clean_docker_stream
from tests.conftest import client


def _capture(logger_name, msg, *args):
    """Escreve no logger real e devolve a linha final formatada."""
    lines = []

    class ListHandler(logging.Handler):
        def emit(self, record):
            lines.append(record.getMessage())

    target = logging.getLogger(logger_name)
    handler = ListHandler()
    old_level = target.level
    target.addHandler(handler)
    target.setLevel(logging.INFO)
    try:
        target.info(msg, *args)
    finally:
        target.removeHandler(handler)
        target.setLevel(old_level)
    return lines[0]


def test_uvicorn_websocket_and_access_lines_hide_token():
    token = create_access_token({"sub": "1", "role": "superadmin", "token_version": 1})

    ws_line = _capture(
        "uvicorn.error", '%s - "WebSocket %s" [accepted]', "1.2.3.4:0", f"/api/v1/chat/ws?token={token}"
    )
    assert token not in ws_line
    assert ws_line == '1.2.3.4:0 - "WebSocket /api/v1/chat/ws?token=[REDIGIDO]" [accepted]'

    # O formatador de acesso do Uvicorn exige os 5 argumentos com os tipos originais
    access_line = _capture(
        "uvicorn.access", '%s - "%s %s HTTP/%s" %d',
        "1.2.3.4:0", "GET", f"/x/html?token={token}&page=2", "1.1", 200,
    )
    assert access_line == '1.2.3.4:0 - "GET /x/html?token=[REDIGIDO]&page=2 HTTP/1.1" 200'


def test_redact_text_covers_loose_jwt_and_keeps_normal_text():
    token = create_access_token({"sub": "1"})
    assert redact_text(f"falhou com {token} no chat") == "falhou com [REDIGIDO] no chat"
    normal = "Sessões invalidadas. Nova token_version=2. GET /api/v1/courses?page=1"
    assert redact_text(normal) == normal


def test_install_log_redaction_is_idempotent():
    install_log_redaction()
    install_log_redaction()
    filters = [f for f in logging.getLogger("uvicorn.error").filters if isinstance(f, TokenRedactionFilter)]
    assert len(filters) == 1


def test_logs_panel_hides_tokens_already_written():
    token = create_access_token({"sub": "1"})
    line = f'INFO: "WebSocket /api/v1/chat/ws?token={token}" [accepted]\n'.encode()
    lines = clean_docker_stream(struct.pack(">BxxxL", 1, len(line)) + line)
    assert len(lines) == 1
    assert token not in lines[0]
    assert "token=[REDIGIDO]" in lines[0]


def test_api_docs_closed_by_default():
    assert settings.ENABLE_API_DOCS is False
    assert app.openapi_url is None
    for path in ("/docs", "/redoc", f"{settings.API_V1_STR}/openapi.json"):
        assert client.get(path).status_code == 404
