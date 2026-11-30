"""
Utilitários centralizados de segurança para resolução de caminhos de arquivos locais
e cabeçalhos seguros de entrega (anti-Path Traversal e isolamento de HTML).
"""
import os
from pathlib import Path
from typing import Optional
from fastapi import HTTPException, status

SAFE_FILE_HEADERS = {
    "X-Content-Type-Options": "nosniff",
}

# Sandbox sem allow-same-origin: permite scripts interativos (ex.: mapas mentais HTML),
# mas isola o documento em origem opaca sem acesso a localStorage, cookies ou APIs.
HTML_SANDBOX_CSP = "sandbox allow-scripts"


def safe_resolve_file(
    base_dir: str | Path,
    filename: str,
    not_found_detail: str = "Arquivo não encontrado.",
) -> Path:
    """
    Resolve com segurança um nome de arquivo dentro de `base_dir`, bloqueando
    tentativas de Path Traversal (../, ..\\, null bytes ou links fora da pasta).
    """
    if not filename or "\x00" in filename or "/" in filename or "\\" in filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nome de arquivo inválido.",
        )

    if filename in {".", ".."} or os.path.basename(filename) != filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nome de arquivo inválido.",
        )

    base = Path(base_dir).resolve()
    target = (base / filename).resolve()

    if not target.is_relative_to(base):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Caminho de arquivo inválido.",
        )

    if not target.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=not_found_detail,
        )

    return target


def safe_resolve_relative_path(
    base_dir: str | Path,
    rel_path: str,
) -> Optional[Path]:
    """
    Resolve com segurança um caminho relativo (com subpastas) dentro de `base_dir`.
    Retorna o Path resolvido se estiver estritamente contido em `base_dir` e existir; caso contrário, None.
    """
    if not rel_path or "\x00" in rel_path:
        return None

    normalized = rel_path.replace("\\", "/").lstrip("/")
    if not normalized or normalized.startswith("/") or ".." in normalized.split("/"):
        return None

    base = Path(base_dir).resolve()
    target = (base / normalized).resolve()

    if not target.is_relative_to(base) or not target.is_file():
        return None

    return target
