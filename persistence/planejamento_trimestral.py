# -*- coding: utf-8 -*-
"""Planejamento trimestral: dados editáveis por turma/disciplina/trimestre."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from persistence import workspace_data as wdata

CAMPOS = ("objetivos", "conteudos", "metodologia", "recursos", "avaliacao", "observacoes")


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _arquivo(workspace_id: str) -> Path:
    return wdata.dados_dir(workspace_id) / "planejamentos_trimestrais.json"


def _chave(turma_codigo: str, disciplina: str, trimestre: Any) -> str:
    return f"{str(turma_codigo or '').strip()}|{str(disciplina or '').strip()}|{int(trimestre)}"


def carregar_todos(workspace_id: str) -> dict[str, Any]:
    arq = _arquivo(workspace_id)
    if not arq.exists():
        return {}
    try:
        dados = json.loads(arq.read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) else {}
    except Exception:
        return {}


def obter_planejamento(workspace_id: str, turma_codigo: str,
                       disciplina: str, trimestre: Any) -> dict[str, Any]:
    todos = carregar_todos(workspace_id)
    item = todos.get(_chave(turma_codigo, disciplina, trimestre)) or {}
    return dict(item) if isinstance(item, dict) else {}


def salvar_planejamento(workspace_id: str, turma_codigo: str, disciplina: str,
                        trimestre: Any, dados: dict[str, Any]) -> dict[str, Any]:
    todos = carregar_todos(workspace_id)
    chave = _chave(turma_codigo, disciplina, trimestre)
    atual = dict(todos.get(chave) or {})
    for campo in CAMPOS:
        if campo in (dados or {}):
            atual[campo] = str((dados or {}).get(campo) or "").strip()
    atual["turma_codigo"] = str(turma_codigo or "").strip()
    atual["disciplina"] = str(disciplina or "").strip()
    atual["trimestre"] = int(trimestre)
    atual["atualizado_em"] = _agora()
    todos[chave] = atual
    arq = _arquivo(workspace_id)
    tmp = arq.with_suffix(arq.suffix + ".tmp")
    tmp.write_text(json.dumps(todos, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, arq)
    return atual
