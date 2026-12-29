import ipaddress

# Faixas IPv4 oficiais do Cloudflare (https://www.cloudflare.com/ips-v4, consultado em 29/12/2026).
# O DNS do projeto só tem registro A, então o Cloudflare chega à VPS por IPv4.
CLOUDFLARE_NETWORKS = tuple(
    ipaddress.ip_network(cidr)
    for cidr in (
        "173.245.48.0/20", "103.21.244.0/22", "103.22.200.0/22", "103.31.4.0/22",
        "141.101.64.0/18", "108.162.192.0/18", "190.93.240.0/20", "188.114.96.0/20",
        "197.234.240.0/22", "198.41.128.0/17", "162.158.0.0/15", "104.16.0.0/13",
        "104.24.0.0/14", "172.64.0.0/13", "131.0.72.0/22",
    )
)


def _parse_ip(value: str):
    try:
        return ipaddress.ip_address(value.strip())
    except ValueError:
        return None


class CloudflareClientIPMiddleware:
    """
    Troca o IP do Cloudflare pelo IP real do aluno em request.client.

    O cabeçalho CF-Connecting-IP só é aceito quando a conexão veio de uma faixa do
    Cloudflare; em acesso direto à VPS ele é ignorado, pois poderia ser forjado.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket") and scope.get("client"):
            peer_ip = _parse_ip(scope["client"][0])
            if peer_ip and any(peer_ip in network for network in CLOUDFLARE_NETWORKS):
                header = dict(scope["headers"]).get(b"cf-connecting-ip", b"")
                real_ip = _parse_ip(header.decode("latin1"))
                if real_ip:
                    scope["client"] = (str(real_ip), 0)
        await self.app(scope, receive, send)
