# -*- coding: utf-8 -*-
"""Caminhos e diretórios padrão do prof_iseduc."""
from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
WORKSPACES_DIR = PROJECT_ROOT / "workspaces"
LOGS_DIR = ARTIFACTS_DIR / "logs"

STATUS_FILE = DATA_DIR / "bootloader_status.json"


def garantir_dirs() -> None:
    """Cria os diretórios locais básicos caso não existam."""
    for path in (DATA_DIR, ARTIFACTS_DIR, WORKSPACES_DIR, LOGS_DIR):
        os.makedirs(path, exist_ok=True)


def modo_cloud() -> bool:
    """True quando rodando no deploy online (sem automação do portal)."""
    valor = str(os.environ.get("PROF_ISEDUC_MODE") or "").strip().lower()
    if not valor:
        try:
            import streamlit as st
            valor = str(st.secrets.get("PROF_ISEDUC_MODE") or "").strip().lower()
        except Exception:
            valor = ""
    return valor in ("cloud", "online", "nuvem")
