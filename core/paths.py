# -*- coding: utf-8 -*-
"""Caminhos e diretórios padrão do prof_iseduc."""
from __future__ import annotations

import os
import sys
from pathlib import Path

_SRC_ROOT = Path(__file__).resolve().parent.parent
_FROZEN = bool(getattr(sys, "frozen", False))

def _pasta_documentos() -> Path:
    """Pasta Documentos do usuário (respeita redirecionamento do Windows)."""
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
            ) as chave:
                valor, _ = winreg.QueryValueEx(chave, "Personal")
                if valor:
                    caminho = Path(os.path.expandvars(str(valor)))
                    if str(caminho):
                        return caminho
        except Exception:
            pass
    return Path.home() / "Documents"


if _FROZEN:
    # Recursos empacotados pelo PyInstaller (app/, config/) ficam em sys._MEIPASS.
    APP_ROOT = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    # Dados graváveis do professor ficam em Documentos\prof_iseduc (ou override).
    override = str(os.environ.get("PROF_ISEDUC_HOME") or "").strip()
    PROJECT_ROOT = Path(override) if override else (_pasta_documentos() / "prof_iseduc")
else:
    APP_ROOT = _SRC_ROOT
    PROJECT_ROOT = _SRC_ROOT

RESOURCES_DIR = APP_ROOT
DATA_DIR = PROJECT_ROOT / "data"
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
WORKSPACES_DIR = PROJECT_ROOT / "workspaces"
BACKUPS_DIR = PROJECT_ROOT / "backups"
TROCA_DIR = PROJECT_ROOT / "troca_sysava"
LOGS_DIR = ARTIFACTS_DIR / "logs"

STATUS_FILE = DATA_DIR / "bootloader_status.json"


def garantir_dirs() -> None:
    """Cria os diretórios locais básicos caso não existam."""
    for path in (DATA_DIR, ARTIFACTS_DIR, WORKSPACES_DIR, BACKUPS_DIR,
                 TROCA_DIR, LOGS_DIR):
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
