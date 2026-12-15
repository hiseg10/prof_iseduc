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
