"""
Serviço para leitura e monitoramento de logs dos contêineres Docker do projeto.
Utiliza comunicação direta via socket Unix (/var/run/docker.sock) sem necessidade de bibliotecas externas pesadas.
"""
import os
import re
import socket
import json
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import List, Dict, Any, Tuple
from app.core.log_redaction import redact_text
from app.core.logger import logger

DOCKER_SOCKET_PATH = "/var/run/docker.sock"
BR_TIMEZONE = ZoneInfo("America/Sao_Paulo")

# Contêineres monitorados do projeto (backend, frontend e worker)
CONTAINER_SERVICES = {
    "backend": "area_de_membros_backend",
    "frontend": "area_de_membros_frontend",
    "worker": "area_de_membros_worker",
}

# 1. Regex para timestamp oficial do Docker no início da linha: 2026-09-29T18:04:29.123456789Z
DOCKER_TS_RE = re.compile(r'^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z)\s*')
# 2. Regex para Nginx access log: [29/Sep/2026:17:59:35 +0000]
NGINX_DATE_RE = re.compile(r'\[(\d{2})/([A-Za-z]{3})/(\d{4}):(\d{2}):(\d{2}):(\d{2})\s*([+-]\d{4})?\]')
# 3. Regex para Nginx error log interno: 2026/09/30 22:40:30
NGINX_ERROR_DATE_RE = re.compile(r'(\d{4})/(\d{2})/(\d{2}) (\d{2}):(\d{2}):(\d{2})')
# 4. Regex para data redundante após o timestamp convertido de Brasília: [DD/MM/AAAA HH:MM:SS] YYYY/MM/DD HH:MM:SS ou [YYYY-MM-DD HH:MM:SS]
DUPLICATE_DATE_RE = re.compile(r'^(\[\d{2}/\d{2}/\d{4},?\s*\d{2}:\d{2}:\d{2}\])\s+(?:\[?\d{4}[/-]\d{2}[/-]\d{2}[ T]\d{2}:\d{2}:\d{2}(?:,\d+)?\]?)\s*')
# 5. Regex para ISO 8601 avulso: 2026-09-29T17:59:35.123456Z ou 2026-09-29T17:59:35Z
ISO_DATE_RE = re.compile(r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?)(?:Z|([+-]\d{2}:?\d{2}))?')

MONTH_MAP = {
    "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
    "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12
}

def format_to_brasilia_time(line: str) -> str:
    """Converte datas/horas encontradas na linha de log para o Horário de Brasília (America/Sao_Paulo)."""
    # 1. Tratar timestamp do Docker no início da linha (ex: 2026-09-29T18:04:29.123456789Z)
    docker_match = DOCKER_TS_RE.match(line)
    if docker_match:
        raw_ts = docker_match.group(1)
        base_ts = raw_ts.split(".")[0] + "+00:00"
        try:
            dt = datetime.fromisoformat(base_ts)
            br_dt = dt.astimezone(BR_TIMEZONE)
            ts_str = f"[{br_dt.strftime('%d/%m/%Y %H:%M:%S')}] "
            line = ts_str + line[docker_match.end():]
        except Exception:
            pass

    # 2. Converter formato Nginx: [29/Sep/2026:17:59:35 +0000]
    def replace_nginx_date(match):
        day, mon_str, year, hour, minute, sec, tz_str = match.groups()
        mon = MONTH_MAP.get(mon_str, 1)
        try:
            # Assume UTC caso seja +0000 ou ausente
            dt = datetime(int(year), mon, int(day), int(hour), int(minute), int(sec), tzinfo=ZoneInfo("UTC"))
            br_dt = dt.astimezone(BR_TIMEZONE)
            return f"[{br_dt.strftime('%d/%m/%Y %H:%M:%S')}]"
        except Exception:
            return match.group(0)

    line = NGINX_DATE_RE.sub(replace_nginx_date, line)

    # 3. Remover timestamp redundante interno caso já tenhamos o timestamp oficial de Brasília no início
    line = DUPLICATE_DATE_RE.sub(r'\1 ', line)

    # 4. Converter formato Nginx error log (YYYY/MM/DD HH:MM:SS) se presente sem timestamp inicial
    def replace_nginx_error_date(match):
        year, month, day, hour, minute, sec = match.groups()
        try:
            dt = datetime(int(year), int(month), int(day), int(hour), int(minute), int(sec), tzinfo=ZoneInfo("UTC"))
            br_dt = dt.astimezone(BR_TIMEZONE)
            return f"[{br_dt.strftime('%d/%m/%Y %H:%M:%S')}]"
        except Exception:
            return match.group(0)

    if not line.startswith("["):
        line = NGINX_ERROR_DATE_RE.sub(replace_nginx_error_date, line)

    # 5. Converter formato ISO 8601 se presente
    def replace_iso_date(match):
        iso_str, tz_offset = match.groups()
        try:
            base_iso = iso_str.split(".")[0]
            dt = datetime.fromisoformat(base_iso)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=ZoneInfo("UTC"))
            br_dt = dt.astimezone(BR_TIMEZONE)
            return f"[{br_dt.strftime('%d/%m/%Y %H:%M:%S')}]"
        except Exception:
            return match.group(0)

    line = ISO_DATE_RE.sub(replace_iso_date, line)
    return line

def clean_docker_stream(body: bytes) -> List[str]:
    """Decodifica o formato de multiplexação de stream do Docker (8-byte header por frame)."""
    lines = []
    payload = body

    # Se houver cabeçalhos de chunked transfer-encoding HTTP/1.1, ignora a linha de tamanho inicial
    if b"\r\n" in payload:
        first_line, remainder = payload.split(b"\r\n", 1)
        try:
            int(first_line, 16)
            payload = remainder
        except ValueError:
            pass

    idx = 0
    total_len = len(payload)
    while idx < total_len:
        if idx + 8 > total_len:
            break
        # stream_type: 1 = stdout, 2 = stderr
        stream_type = payload[idx]
        if stream_type not in (1, 2):
            idx += 1
            continue

        size = int.from_bytes(payload[idx+4:idx+8], byteorder="big")
        idx += 8
        if size <= 0 or idx + size > total_len:
            break

        frame_bytes = payload[idx:idx+size]
        idx += size
        text = frame_bytes.decode("utf-8", errors="replace")
        for line in text.splitlines():
            cleaned = line.strip("\r\n")
            if cleaned and cleaned != "0":
                formatted = redact_text(format_to_brasilia_time(cleaned))
                lines.append(formatted)
    return lines

def resolve_container_target(service_name: str) -> Tuple[str, str]:
    """
    Localiza dinamicamente o container no Docker daemon, retornando (target_id_ou_nome, nome_legivel).
    Suporta tanto Docker Compose tradicional quanto Docker Swarm / Portainer stacks
    onde o container ganha sufixos dinâmicos como .1.<hash>.
    """
    default_name = CONTAINER_SERVICES.get(service_name, f"area_de_membros_{service_name}")
    if not os.path.exists(DOCKER_SOCKET_PATH):
        return default_name, default_name

    try:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(3.0)
        sock.connect(DOCKER_SOCKET_PATH)
        req = b"GET /containers/json?all=1 HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n"
        sock.sendall(req)
        res = b""
        while True:
            chunk = sock.recv(4096)
            if not chunk:
                break
            res += chunk
        sock.close()

        _, _, body = res.partition(b"\r\n\r\n")
        all_containers = []
        for line in body.splitlines():
            line = line.strip()
            if line.startswith(b"[{") and line.endswith(b"}]"):
                try:
                    all_containers = json.loads(line.decode("utf-8"))
                    break
                except Exception:
                    pass

        # 1. Match por labels do Swarm (com.docker.swarm.service.name) e status running
        for c in all_containers:
            labels = c.get("Labels") or {}
            swarm_service = labels.get("com.docker.swarm.service.name", "")
            state = c.get("State", "")
            if state == "running" and (swarm_service.endswith(f"_{service_name}") or swarm_service == service_name):
                c_names = c.get("Names", [])
                clean_n = c_names[0].lstrip("/") if c_names else swarm_service
                return c.get("Id", clean_n), clean_n

        # 2. Match por imagem contendo 'area-de-membros' e service_name em containers rodando
        for c in all_containers:
            img = c.get("Image", "")
            state = c.get("State", "")
            if "area-de-membros" in img and service_name in img and state == "running":
                c_names = c.get("Names", [])
                clean_n = c_names[0].lstrip("/") if c_names else f"area_de_membros_{service_name}"
                return c.get("Id", clean_n), clean_n

        # 3. Match com nomes exatos ou prefixos conhecidos
        for c in all_containers:
            for n in c.get("Names", []):
                clean_n = n.lstrip("/")
                if clean_n in (f"area_de_membros_{service_name}", f"area_aulas_{service_name}"):
                    return c.get("Id", clean_n), clean_n
                if any(clean_n.startswith(p) for p in (
                    f"area_aulas_{service_name}.",
                    f"area_de_membros_{service_name}.",
                    f"areademembros_{service_name}.",
                    f"membros_{service_name}."
                )):
                    return c.get("Id", clean_n), clean_n

        # 4. Match genérico onde o nome termine em _{service_name} ou contenha _{service_name}.
        for c in all_containers:
            for n in c.get("Names", []):
                clean_n = n.lstrip("/")
                if f"_{service_name}." in clean_n or clean_n.endswith(f"_{service_name}"):
                    return c.get("Id", clean_n), clean_n

    except Exception as err:
        logger.warning(f"Erro ao resolver container dinâmico para '{service_name}': {err}")

    return default_name, default_name

def fetch_container_logs(
    service_name: str,
    tail: int = 100,
    target_date: str = None,
    start_time: str = None,
    end_time: str = None
) -> Dict[str, Any]:
    """Obtém as linhas de log do contêiner Docker, com suporte opcional a filtro de data e horário de Brasília."""
    default_name = CONTAINER_SERVICES.get(service_name)
    if not default_name:
        return {
            "service": service_name,
            "container": "unknown",
            "available": False,
            "logs": [],
            "error": f"Serviço '{service_name}' inválido. Disponíveis: backend, frontend, worker."
        }

    target_id, display_name = resolve_container_target(service_name)

    if not os.path.exists(DOCKER_SOCKET_PATH):
        return {
            "service": service_name,
            "container": display_name,
            "available": False,
            "logs": [f"[{service_name.upper()}] Socket do Docker ({DOCKER_SOCKET_PATH}) não está acessível no container."],
            "error": "Docker socket indisponível."
        }

    try:
        query_params = ["stdout=1", "stderr=1", "timestamps=1"]

        # Se houver filtro de data específica (formato YYYY-MM-DD no Horário de Brasília)
        if target_date:
            try:
                # Valida formato YYYY-MM-DD
                parts = target_date.split("-")
                year, month, day = int(parts[0]), int(parts[1]), int(parts[2])

                sh, sm = 0, 0
                if start_time and ":" in start_time:
                    t_parts = start_time.split(":")
                    sh, sm = int(t_parts[0]), int(t_parts[1])

                eh, em = 23, 59
                if end_time and ":" in end_time:
                    t_parts = end_time.split(":")
                    eh, em = int(t_parts[0]), int(t_parts[1])

                dt_start = datetime(year, month, day, sh, sm, 0, tzinfo=BR_TIMEZONE)
                dt_end = datetime(year, month, day, eh, em, 59, tzinfo=BR_TIMEZONE)

                since_epoch = int(dt_start.timestamp())
                until_epoch = int(dt_end.timestamp())

                query_params.append(f"since={since_epoch}")
                query_params.append(f"until={until_epoch}")
                query_params.append(f"tail={max(tail, 500)}")
            except Exception as parse_err:
                logger.warning(f"Erro ao parsear filtro de data/hora ({target_date}, {start_time}, {end_time}): {parse_err}")
                query_params.append(f"tail={tail}")
        else:
            query_params.append(f"tail={tail}")

        query_str = "&".join(query_params)

        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(5.0)
        sock.connect(DOCKER_SOCKET_PATH)

        request = (
            f"GET /containers/{target_id}/logs?{query_str} HTTP/1.1\r\n"
            f"Host: localhost\r\n"
            f"Connection: close\r\n\r\n"
        )
        sock.sendall(request.encode("utf-8"))

        response = b""
        while True:
            chunk = sock.recv(4096)
            if not chunk:
                break
            response += chunk
        sock.close()

        header_bytes, _, body_bytes = response.partition(b"\r\n\r\n")
        header_text = header_bytes.decode("utf-8", errors="ignore")
        status_line = header_text.splitlines()[0] if header_text else ""

        if "200" not in status_line:
            logger.error(f"Erro ao consultar logs do container {display_name} ({target_id}): {status_line}")
            return {
                "service": service_name,
                "container": display_name,
                "available": False,
                "logs": [f"Erro da API Docker: {status_line}"],
                "error": status_line
            }

        parsed_logs = clean_docker_stream(body_bytes)
        return {
            "service": service_name,
            "container": display_name,
            "available": True,
            "logs": parsed_logs,
            "total_lines": len(parsed_logs),
            "filter": {
                "date": target_date,
                "start_time": start_time,
                "end_time": end_time
            },
            "error": None
        }
    except Exception as e:
        logger.error(f"Falha de conexão com Docker socket para logs de {display_name}: {e}")
        return {
            "service": service_name,
            "container": display_name,
            "available": False,
            "logs": [f"Erro ao obter logs: {str(e)}"],
            "error": str(e)
        }
