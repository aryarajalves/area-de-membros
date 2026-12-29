import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.core.limiter import limiter
from tests.conftest import app

LOGIN_URL = "/api/v1/auth/login"
CLOUDFLARE_IP = "172.71.10.162"
PROXY_IP = "10.0.1.5"
DOCKERFILE = Path(__file__).resolve().parents[1] / "Dockerfile"


@pytest.fixture(autouse=True)
def enable_limiter():
    limiter.enabled = True
    limiter.reset()
    yield
    limiter.reset()
    limiter.enabled = False


@pytest.fixture
def proxied_client():
    """Reproduz produção: Uvicorn atrás do proxy, com a mesma lista de confiança do Dockerfile."""
    trusted = re.search(r"--forwarded-allow-ips=(\S+)", DOCKERFILE.read_text(encoding="utf-8")).group(1)
    return TestClient(ProxyHeadersMiddleware(app, trusted_hosts=trusted), client=(PROXY_IP, 50000))


def login(client, forwarded_for, cf_ip=None):
    headers = {"X-Forwarded-For": forwarded_for}
    if cf_ip:
        headers["CF-Connecting-IP"] = cf_ip
    payload = {"email": "ninguem@teste.com", "password": "SenhaErrada123!"}
    return client.post(LOGIN_URL, json=payload, headers=headers).status_code


def test_alunos_no_mesmo_ip_do_cloudflare_nao_dividem_limite(proxied_client):
    codes = [login(proxied_client, f"{CLOUDFLARE_IP}, {PROXY_IP}", f"200.1.1.{i}") for i in range(1, 8)]
    assert codes == [401] * 7


def test_mesmo_aluno_por_ips_diferentes_do_cloudflare_e_bloqueado(proxied_client):
    codes = [login(proxied_client, f"172.71.10.{i}, {PROXY_IP}", "200.2.2.2") for i in range(1, 7)]
    assert codes == [401] * 5 + [429]


def test_acesso_direto_ignora_cf_connecting_ip_forjado(proxied_client):
    codes = [login(proxied_client, f"187.18.1.1, {PROXY_IP}", f"9.9.9.{i}") for i in range(1, 7)]
    assert codes == [401] * 5 + [429]


def test_acesso_direto_ignora_x_forwarded_for_forjado(proxied_client):
    codes = [login(proxied_client, f"9.9.8.{i}, 187.18.2.2, {PROXY_IP}") for i in range(1, 7)]
    assert codes == [401] * 5 + [429]


def test_acesso_direto_separa_alunos_diferentes(proxied_client):
    codes = [login(proxied_client, f"187.18.3.{i}, {PROXY_IP}") for i in range(1, 8)]
    assert codes == [401] * 7


def test_cf_connecting_ip_invalido_mantem_ip_do_cloudflare(proxied_client):
    codes = [login(proxied_client, f"{CLOUDFLARE_IP}, {PROXY_IP}", "invalido") for _ in range(6)]
    assert codes == [401] * 5 + [429]
