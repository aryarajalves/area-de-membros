"""
Serviço de Segurança de Autenticação.
Contém regras de Account Lockout (bloqueio temporário), Invalidação de Sessão (Token Version)
e Proteção Anti-Pirataria (Single-Session Enforcement).
"""
import math
from datetime import datetime, timedelta, timezone
from typing import Optional
from sqlalchemy.orm import Session
from app.models.user import User
from app.core.logger import logger

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_DURATION_MINUTES = 15


def check_account_lockout(user: User, db: Optional[Session] = None) -> Optional[int]:
    """
    Verifica se a conta do usuário está bloqueada por excesso de tentativas.
    Retorna o número de minutos restantes do bloqueio, ou None se não estiver bloqueada.
    Se o tempo de bloqueio já tiver expirado, limpa os contadores no banco.
    """
    if not user.locked_until:
        return None

    now = datetime.now(timezone.utc)
    lock_time = user.locked_until
    if lock_time.tzinfo is None:
        lock_time = lock_time.replace(tzinfo=timezone.utc)

    if now < lock_time:
        remaining_seconds = (lock_time - now).total_seconds()
        remaining_minutes = max(1, math.ceil(remaining_seconds / 60))
        return remaining_minutes

    # O tempo de bloqueio expirou: redefinir automaticamente
    user.locked_until = None
    user.failed_login_attempts = 0
    if db:
        try:
            db.commit()
        except Exception as e:
            logger.warning(f"[AUTH_SECURITY] Falha ao resetar lockout expirado para user {user.id}: {e}")
            db.rollback()

    return None


def record_failed_login(user: User, db: Session) -> dict:
    """
    Registra uma tentativa de login com senha incorreta.
    Retorna um dicionário com:
    - 'locked': bool
    - 'remaining_attempts': int
    - 'lockout_minutes': int (se bloqueado)
    """
    current_attempts = (user.failed_login_attempts or 0) + 1
    user.failed_login_attempts = current_attempts

    if current_attempts >= MAX_FAILED_ATTEMPTS:
        user.locked_until = datetime.now(timezone.utc) + timedelta(minutes=LOCKOUT_DURATION_MINUTES)
        db.commit()
        logger.warning(
            f"[AUTH_SECURITY] Conta do usuário {user.email} (ID: {user.id}) bloqueada por {LOCKOUT_DURATION_MINUTES} minutos "
            f"após {current_attempts} tentativas incorretas."
        )
        return {
            "locked": True,
            "remaining_attempts": 0,
            "lockout_minutes": LOCKOUT_DURATION_MINUTES
        }

    db.commit()
    remaining = MAX_FAILED_ATTEMPTS - current_attempts
    logger.info(
        f"[AUTH_SECURITY] Tentativa de login incorreta para {user.email}. Tentativa {current_attempts}/{MAX_FAILED_ATTEMPTS}."
    )
    return {
        "locked": False,
        "remaining_attempts": remaining,
        "lockout_minutes": 0
    }


def reset_failed_login(user: User, db: Session) -> None:
    """
    Zera as tentativas de login falhas e remove qualquer bloqueio após login bem-sucedido.
    """
    if (user.failed_login_attempts or 0) > 0 or user.locked_until is not None:
        user.failed_login_attempts = 0
        user.locked_until = None
        db.commit()


def invalidate_user_sessions(user: User, db: Session) -> int:
    """
    Incrementa o token_version do usuário no banco.
    Isso invalida imediatamente todos os tokens JWT emitidos anteriormente.
    """
    current_ver = user.token_version if user.token_version is not None else 1
    new_ver = current_ver + 1
    user.token_version = new_ver
    db.commit()
    logger.info(f"[AUTH_SECURITY] Sessões do usuário {user.email} (ID: {user.id}) invalidadas. Nova token_version={new_ver}.")
    return new_ver


def enforce_single_session_on_login(user: User, db: Session) -> int:
    """
    Mantém o token_version atual do usuário no login normal para permitir que
    alunos e administradores utilizem múltiplos dispositivos simultaneamente
    (ex: Computador + Celular / App Android + Navegador) sem desconexões abruptas.
    A invalidação de sessões (incremento de token_version) ocorre apenas quando
    o usuário altera/redefine a senha, é bloqueado/inativado ou exclui a conta.
    """
    if user.token_version is None:
        user.token_version = 1
        db.commit()
    return user.token_version


def validate_token_version(user: User, token_version_claim: Optional[int]) -> bool:
    """
    Verifica se o token_version do payload JWT é compatível com o do usuário no banco.
    Se o token tiver a claim e for diferente da do banco, retorna False.
    """
    if token_version_claim is None or user.token_version is None:
        return True
    return int(token_version_claim) == int(user.token_version)


def track_user_login_and_dispatch(user: User, db: Session) -> bool:
    """
    Rastreia e persiste o 1º login e o contador de acessos do usuário.
    Se for o primeiro login de um aluno, aciona os funis automáticos de primeiro login.
    Retorna True se foi o primeiro login, False caso contrário.
    """
    is_first_login = (user.first_login_at is None and (user.login_count or 0) == 0)
    now_utc = datetime.now(timezone.utc)
    if is_first_login:
        user.first_login_at = now_utc
    user.last_login_at = now_utc
    user.login_count = (user.login_count or 0) + 1
    db.commit()
    db.refresh(user)

    if is_first_login and user.role in ("aluno", "user"):
        try:
            from app.services.funnel_trigger_service import dispatch_first_login_funnels
            dispatch_first_login_funnels(db, user.id)
        except Exception as fn_err:
            logger.error(f"[Login] Falha ao acionar funis de primeiro login para aluno #{user.id}: {fn_err}")

    return is_first_login


def maybe_rehash_user_password(user: User, plain_password: str, db: Session) -> bool:
    """
    Atualiza silenciosamente o hash de senha legado (ex: 64 MiB ou bcrypt) para o perfil
    atual do Argon2id (19 MiB) após um login válido, sem nunca falhar a autenticação em caso de carga.
    """
    from app.core.security import needs_password_rehash, get_password_hash, PasswordHashOverloadError

    if not needs_password_rehash(user.hashed_password):
        return False

    try:
        user.hashed_password = get_password_hash(plain_password)
        db.commit()
        logger.info(
            f"[AUTH_SECURITY] Hash de senha do usuário #{user.id} migrado automaticamente para o perfil atual do Argon2id."
        )
        return True
    except PasswordHashOverloadError:
        logger.warning(
            f"[AUTH_SECURITY] Rehash automático adiado para usuário #{user.id} por sobrecarga temporária no semáforo."
        )
        return False
    except Exception as exc:
        logger.warning(f"[AUTH_SECURITY] Falha ao realizar rehash automático da senha do usuário #{user.id}: {exc}")
        try:
            db.rollback()
        except Exception:
            pass
        return False


