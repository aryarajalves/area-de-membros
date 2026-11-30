"""
Testes Unitários e de Integração para:
1. Perfil OWASP do Argon2id (19 MiB = 19456 KiB, time_cost=2, parallelism=1)
2. Retrocompatibilidade com hashes legados (64 MiB) e detecção de rehash
3. Rehash transparente automático no login bem-sucedido
4. Semáforo de concorrência de hashing/verificação (20 vagas padrão e respeito ao limite)
5. Timeout do semáforo gerando PasswordHashOverloadError e HTTP 503 sem incrementar tentativas falhas
"""
import threading
import time
from unittest.mock import MagicMock
import pytest
from argon2 import PasswordHasher, Type

from tests.conftest import client, TestingSessionLocal
from app.core import security
from app.core.config import settings
from app.models.user import User
from app.services.auth_security_service import maybe_rehash_user_password


def test_argon2id_owasp_19mb_parameters_and_hash_roundtrip():
    """Valida que o PasswordHasher padrão utiliza 19 MiB (19456 KiB), time_cost=2 e parallelism=1."""
    assert settings.ARGON2_MEMORY_COST_KIB == 19456
    assert settings.ARGON2_TIME_COST == 2
    assert settings.ARGON2_PARALLELISM == 1
    assert settings.PASSWORD_HASH_MAX_CONCURRENCY == 20

    assert security.ph.memory_cost == 19456
    assert security.ph.time_cost == 2
    assert security.ph.parallelism == 1

    hashed = security.get_password_hash("SenhaForte@2026")
    assert "$argon2id$" in hashed
    assert "m=19456,t=2,p=1" in hashed
    assert security.verify_password("SenhaForte@2026", hashed) is True
    assert security.verify_password("SenhaErrada@2026", hashed) is False
    assert security.needs_password_rehash(hashed) is False


def test_legacy_64mb_hash_remains_valid_and_triggers_rehash():
    """Garante compatibilidade total com senhas antigas de 64 MiB e detecção de rehash."""
    legacy_ph = PasswordHasher(
        time_cost=3,
        memory_cost=65536,
        parallelism=4,
        hash_len=32,
        salt_len=16,
        type=Type.ID,
    )
    peppered = security._apply_pepper("SenhaLegada@123")
    legacy_hash = legacy_ph.hash(peppered)

    assert "m=65536,t=3,p=4" in legacy_hash
    assert security.verify_password("SenhaLegada@123", legacy_hash) is True
    assert security.needs_password_rehash(legacy_hash) is True
    assert security.needs_password_rehash("$2b$12$fakebcrypthash") is True
    assert security.needs_password_rehash("") is False


def test_maybe_rehash_user_password_updates_legacy_and_handles_overload(monkeypatch):
    """Testa atualização automática para 19 MiB e resiliência caso o semáforo sature durante rehash."""
    legacy_ph = PasswordHasher(
        time_cost=3,
        memory_cost=65536,
        parallelism=4,
        hash_len=32,
        salt_len=16,
        type=Type.ID,
    )
    legacy_hash = legacy_ph.hash(security._apply_pepper("MinhaSenha@99"))
    user = User(id=42, email="legado@teste.com", hashed_password=legacy_hash, role="aluno")
    db_mock = MagicMock()

    # 1. Migra hash legado 64 MiB -> 19 MiB
    changed = maybe_rehash_user_password(user, "MinhaSenha@99", db_mock)
    assert changed is True
    assert "m=19456,t=2,p=1" in user.hashed_password
    assert security.verify_password("MinhaSenha@99", user.hashed_password) is True
    db_mock.commit.assert_called_once()

    # 2. Segunda chamada com hash já em 19 MiB não altera nem commita novamente
    db_mock.reset_mock()
    changed_again = maybe_rehash_user_password(user, "MinhaSenha@99", db_mock)
    assert changed_again is False
    db_mock.commit.assert_not_called()

    # 3. Se ocorrer PasswordHashOverloadError no rehash, não propaga exceção
    user.hashed_password = legacy_hash
    monkeypatch.setattr(
        security,
        "get_password_hash",
        MagicMock(side_effect=security.PasswordHashOverloadError("lotado")),
    )
    changed_overload = maybe_rehash_user_password(user, "MinhaSenha@99", db_mock)
    assert changed_overload is False
    assert user.hashed_password == legacy_hash


def test_password_semaphore_enforces_max_concurrency(monkeypatch):
    """Valida que o semáforo limita o paralelismo simultâneo ao teto configurado."""
    test_sem = threading.BoundedSemaphore(2)
    monkeypatch.setattr(security, "_password_hash_semaphore", test_sem)
    monkeypatch.setattr(settings, "PASSWORD_HASH_MAX_CONCURRENCY", 2)
    monkeypatch.setattr(settings, "PASSWORD_HASH_ACQUIRE_TIMEOUT_SECONDS", 5.0)

    active = 0
    max_observed = 0
    lock = threading.Lock()
    errors = []

    class SlowMockHasher:
        def hash(self, value: str) -> str:
            nonlocal active, max_observed
            with lock:
                active += 1
                if active > max_observed:
                    max_observed = active
            time.sleep(0.06)
            with lock:
                active -= 1
            return "$argon2id$v=19$m=19456,t=2,p=1$fake$hash"

    monkeypatch.setattr(security, "ph", SlowMockHasher())

    def worker():
        try:
            security.get_password_hash("SenhaTeste@123")
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=5)

    assert not errors
    assert max_observed <= 2
    assert max_observed == 2


def test_password_semaphore_timeout_raises_overload_error(monkeypatch):
    """Garante que timeout do semáforo lança PasswordHashOverloadError em hash e verify (não retorna False)."""
    exhausted_sem = threading.BoundedSemaphore(1)
    assert exhausted_sem.acquire(blocking=False) is True

    monkeypatch.setattr(security, "_password_hash_semaphore", exhausted_sem)
    monkeypatch.setattr(settings, "PASSWORD_HASH_MAX_CONCURRENCY", 1)
    monkeypatch.setattr(settings, "PASSWORD_HASH_ACQUIRE_TIMEOUT_SECONDS", 0.05)

    try:
        with pytest.raises(security.PasswordHashOverloadError):
            security.get_password_hash("QualquerSenha@1")

        with pytest.raises(security.PasswordHashOverloadError):
            security.verify_password("QualquerSenha@1", "$argon2id$v=19$m=19456,t=2,p=1$fake$hash")
    finally:
        exhausted_sem.release()


def test_login_endpoint_returns_503_on_semaphore_overload_without_locking_account(monkeypatch):
    """Testa na rota /api/v1/auth/login que saturação retorna HTTP 503 e não incrementa falhas do usuário."""
    db = TestingSessionLocal()
    try:
        aluno = User(
            email="aluno_semaforo@teste.com",
            name="Aluno Semáforo",
            hashed_password=security.get_password_hash("SenhaCorreta@2026"),
            role="aluno",
            is_active=True,
            failed_login_attempts=0,
        )
        db.add(aluno)
        db.commit()
    finally:
        db.close()

    exhausted_sem = threading.BoundedSemaphore(1)
    assert exhausted_sem.acquire(blocking=False) is True
    monkeypatch.setattr(security, "_password_hash_semaphore", exhausted_sem)
    monkeypatch.setattr(settings, "PASSWORD_HASH_MAX_CONCURRENCY", 1)
    monkeypatch.setattr(settings, "PASSWORD_HASH_ACQUIRE_TIMEOUT_SECONDS", 0.05)

    try:
        res = client.post(
            "/api/v1/auth/login",
            json={"email": "aluno_semaforo@teste.com", "password": "SenhaCorreta@2026"},
        )
        assert res.status_code == 503
        assert res.headers.get("retry-after") == "5"
        assert "Muitos acessos simultâneos" in res.json().get("detail", "")
    finally:
        exhausted_sem.release()

    # Confirma que a tentativa não foi contabilizada como erro de senha
    db = TestingSessionLocal()
    try:
        aluno_db = db.query(User).filter(User.email == "aluno_semaforo@teste.com").first()
        assert aluno_db is not None
        assert (aluno_db.failed_login_attempts or 0) == 0
        assert aluno_db.locked_until is None
    finally:
        db.close()

    # Após liberar o semáforo, o login normal funciona
    ok_res = client.post(
        "/api/v1/auth/login",
        json={"email": "aluno_semaforo@teste.com", "password": "SenhaCorreta@2026"},
    )
    assert ok_res.status_code == 200
    assert "access_token" in ok_res.json()
