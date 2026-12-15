# -*- coding: utf-8 -*-
"""Sessão persistente do portal (Playwright storage_state) por professor."""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any

from core import paths


def _slug(texto: Any) -> str:
    s = unicodedata.normalize("NFD", str(texto or ""))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower() or "padrao"


def chave_para_workspace(workspace: dict[str, Any] | None) -> str:
    ws = workspace or {}
    prof = ws.get("professor") or {}
    return str(prof.get("ra") or prof.get("nome") or ws.get("id") or "padrao")


def caminho_sessao(chave: str) -> Path:
    d = paths.DATA_DIR / "sessoes_portal"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{_slug(chave)}.json"


def existe_sessao(chave: str) -> bool:
    try:
        p = caminho_sessao(chave)
        return p.exists() and p.stat().st_size > 10
    except Exception:
        return False


def salvar_sessao(context, chave: str) -> bool:
    """Salva cookies/storage do contexto Playwright (após login bem-sucedido)."""
    try:
        destino = caminho_sessao(chave)
        context.storage_state(path=str(destino))
        return destino.exists()
    except Exception:
        return False


def remover_sessao(chave: str) -> bool:
    try:
        p = caminho_sessao(chave)
        if p.exists():
            p.unlink()
            return True
    except Exception:
        pass
    return False
