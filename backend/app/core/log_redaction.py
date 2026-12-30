"""
Remoção de credenciais (tokens de login, convites e redefinição de senha) dos textos de log.

O Uvicorn registra a URL completa de cada requisição e conexão WebSocket. Este módulo troca
o valor dos parâmetros sensíveis por [REDIGIDO] antes de a linha ser escrita.
"""
import logging
import re
from typing import Any

REDACTED = "[REDIGIDO]"

# token=..., access_token=..., refresh_token=... (também com o "=" codificado como %3D)
_TOKEN_PARAM_RE = re.compile(r"(?i)\b((?:access_|refresh_|auth_)?token(?:=|%3D))[^&\s\"'#]+")
# Qualquer JWT solto no texto (cabeçalho.conteúdo.assinatura)
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")

UVICORN_LOGGERS = ("uvicorn", "uvicorn.error", "uvicorn.access")


def redact_text(text: str) -> str:
    """Troca tokens presentes no texto por [REDIGIDO]."""
    return _JWT_RE.sub(REDACTED, _TOKEN_PARAM_RE.sub(rf"\1{REDACTED}", text))


def redact_value(value: Any) -> Any:
    """Aplica redact_text em textos, inclusive dentro de listas, tuplas e dicionários."""
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        return {k: redact_value(v) for k, v in value.items()}
    if type(value) in (list, tuple):
        return type(value)(redact_value(v) for v in value)
    return value


class TokenRedactionFilter(logging.Filter):
    """Limpa a mensagem e os argumentos do registro, sem descartar nenhuma linha."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact_value(record.msg)
        record.args = redact_value(record.args)
        return True


def install_log_redaction() -> None:
    """Instala o filtro nos loggers do Uvicorn e da aplicação (pode ser chamada mais de uma vez)."""
    for name in (*UVICORN_LOGGERS, "area_de_membros"):
        target = logging.getLogger(name)
        if not any(isinstance(f, TokenRedactionFilter) for f in target.filters):
            target.addFilter(TokenRedactionFilter())
