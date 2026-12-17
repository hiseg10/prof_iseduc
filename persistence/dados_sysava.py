# -*- coding: utf-8 -*-
"""Armazenamento local de dados importados do SysAva (frequência e metadados)."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any

from persistence import workspace_data as wdata


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def salvar_frequencia(workspace_id: str, registros: list[dict[str, Any]],
                      meta: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = {
        "importado_em": _agora(),
        "meta": dict(meta or {}),
        "total": len(registros),
        "registros": registros,
    }
    wdata._gravar_json(wdata.dados_dir(workspace_id) / "frequencia_sysava.json", payload)
    return payload


def carregar_frequencia(workspace_id: str) -> dict[str, Any]:
    return wdata._ler_json(
        wdata.dados_dir(workspace_id) / "frequencia_sysava.json",
        {"importado_em": "", "meta": {}, "total": 0, "registros": []},
    )


def salvar_importacao_meta(workspace_id: str, resumo: dict[str, Any]) -> dict[str, Any]:
    payload = {"importado_em": _agora(), **dict(resumo or {})}
    wdata._gravar_json(wdata.dados_dir(workspace_id) / "sysava_import.json", payload)
    return payload


def carregar_importacao_meta(workspace_id: str) -> dict[str, Any]:
    return wdata._ler_json(wdata.dados_dir(workspace_id) / "sysava_import.json", {})
