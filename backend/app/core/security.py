import hmac
import hashlib
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Optional
from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError
import jwt
from app.core.config import settings
from app.core.logger import logger


class PasswordHashOverloadError(Exception):
    """Exceção lançada quando o semáforo de hashing/verificação de senhas atinge o timeout."""


# Argon2id hasher com custo de memória configurado (padrão OWASP: 19 MiB = 19456 KiB, 2 iterações, paralelismo 1)
ph = PasswordHasher(
    time_cost=settings.ARGON2_TIME_COST,
    memory_cost=settings.ARGON2_MEMORY_COST_KIB,
    parallelism=settings.ARGON2_PARALLELISM,
    hash_len=32,
    salt_len=16,
    type=Type.ID  # Argon2id
)

# Semáforo de concorrência para evitar picos simultâneos de RAM/CPU em operações de senha
_password_hash_semaphore = threading.BoundedSemaphore(settings.PASSWORD_HASH_MAX_CONCURRENCY)


@contextmanager
def _acquire_password_hash_slot(operation: str):
    """Reserva uma vaga no semáforo de hashing/verificação com timeout configurável."""
    acquired = _password_hash_semaphore.acquire(timeout=settings.PASSWORD_HASH_ACQUIRE_TIMEOUT_SECONDS)
    if not acquired:
        logger.warning(
            f"[SEGURANÇA] Semáforo de senha saturado (limite={settings.PASSWORD_HASH_MAX_CONCURRENCY}, "
            f"timeout={settings.PASSWORD_HASH_ACQUIRE_TIMEOUT_SECONDS}s) durante operação '{operation}'."
        )
        raise PasswordHashOverloadError(
            "Muitos acessos simultâneos no momento. Aguarde alguns segundos e tente novamente."
        )
    try:
        yield
    finally:
        _password_hash_semaphore.release()


def _apply_pepper(password: str) -> str:
    """
    Aplica pepper secreto via HMAC-SHA256 antes de calcular o hash Argon2id.
    Isso impede que atacantes que obtenham um dump do banco consigam quebrar os hashes
    sem ter a chave secreta do servidor (pepper).
    """
    pepper_key = settings.SECURITY_PASSWORD_PEPPER.encode("utf-8")
    return hmac.new(pepper_key, password.encode("utf-8"), hashlib.sha256).hexdigest()

def get_password_hash(password: str) -> str:
    """Calcula o hash Argon2id + pepper respeitando o semáforo de concorrência."""
    peppered = _apply_pepper(password)
    with _acquire_password_hash_slot("hash"):
        return ph.hash(peppered)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifica senha contra Argon2id + pepper (ou bcrypt legado) respeitando o semáforo de concorrência."""
    peppered = _apply_pepper(plain_password)
    with _acquire_password_hash_slot("verify"):
        try:
            return ph.verify(hashed_password, peppered)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            # Fallback para senhas salvas anteriormente com bcrypt (para retrocompatibilidade)
            try:
                import bcrypt
                password_bytes = plain_password[:72].encode("utf-8")
                hashed_bytes = hashed_password.encode("utf-8")
                return bcrypt.checkpw(password_bytes, hashed_bytes)
            except Exception:
                return False
        except Exception:
            return False

def needs_password_rehash(hashed_password: str) -> bool:
    """Indica se um hash salvo pertence a um perfil legado (ex: 64 MiB ou bcrypt) e deve ser atualizado."""
    if not hashed_password:
        return False
    if not hashed_password.startswith("$argon2"):
        return True
    try:
        return ph.check_needs_rehash(hashed_password)
    except Exception:
        return False

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

def decode_access_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except Exception:
        return None

def perform_startup_security_check(secret_key: Optional[str] = None, pepper: Optional[str] = None) -> dict:
    """
    Inspeciona as configurações de ambiente no startup para alertar sobre credenciais padrão e fracas.
    Retorna um dicionário com o diagnóstico de segurança.
    """
    from app.core.logger import logger

    warnings = []
    insecure_keys = {
        "supersecret-jwt-key-projeto-base-981273491",
        "supersecret",
        "secret",
        "changeme",
        "123456",
        "secret-key",
        "default"
    }

    raw_jwt = (secret_key if secret_key is not None else settings.SECRET_KEY or "").strip()
    if raw_jwt in insecure_keys or len(raw_jwt) < 32:
        msg = (
            "[SEGURANÇA] ATENÇÃO: A variável SECRET_KEY utiliza uma chave padrão ou fraca. "
            "Em produção, defina uma chave forte aleatória com pelo menos 32 caracteres no seu arquivo .env "
            "(ex: openssl rand -hex 32)."
        )
        logger.warning(msg)
        warnings.append("SECRET_KEY_INSECURE")

    raw_pepper = (pepper if pepper is not None else settings.SECURITY_PASSWORD_PEPPER or "").strip()
    if raw_pepper in insecure_keys or len(raw_pepper) < 16:
        msg = (
            "[SEGURANÇA] ATENÇÃO: A variável SECURITY_PASSWORD_PEPPER não está configurada ou é fraca. "
            "Defina uma string aleatória única no .env para blindar o hash das senhas."
        )
        logger.warning(msg)
        warnings.append("PEPPER_INSECURE")

    if not warnings:
        logger.info("[SEGURANÇA] Verificação de segurança de inicialização: Chaves criptográficas em conformidade.")
        return {"status": "ok", "warnings": []}

    return {"status": "warning", "warnings": warnings}

