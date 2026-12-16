# -*- coding: utf-8 -*-
"""Notas de recuperação (RPT) locais por workspace/turma/disciplina/trimestre."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any

from persistence import workspace_data as wdata


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _arquivo(workspace_id: str):
    return wdata.dados_dir(workspace_id) / "recuperacoes_locais.json"


def _chave(turma_codigo: str, disciplina: str, trimestre: Any) -> str:
    return f"{str(turma_codigo or '').strip()}|{str(disciplina or '').strip()}|{int(trimestre)}"


def carregar_todos(workspace_id: str) -> dict[str, Any]:
    dados = wdata._ler_json(_arquivo(workspace_id), {})
    return dados if isinstance(dados, dict) else {}


def obter_recuperacao_local(workspace_id: str, turma_codigo: str, disciplina: str,
                            trimestre: Any) -> dict[str, Any] | None:
    item = carregar_todos(workspace_id).get(_chave(turma_codigo, disciplina, trimestre))
    return dict(item) if isinstance(item, dict) else None


def salvar_recuperacao_local(workspace_id: str, turma_codigo: str, disciplina: str,
                             trimestre: Any, rows: list[dict[str, Any]]) -> dict[str, Any]:
    todos = carregar_todos(workspace_id)
    tri = int(trimestre)
    col = f"{tri}RPT"
    linhas = []
    vistos = set()
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        ra = str(r.get("ra") or "").strip()
        if not ra or ra in vistos:
            continue
        vistos.add(ra)
        valor = r.get("nota")
        if valor is None:
            vals = r.get("valores")
            if isinstance(vals, dict):
                valor = vals.get(col, vals.get(col.lower(), vals.get("RPT")))
        if valor is None:
            valor = r.get(col)
        linhas.append({
            "ra": ra,
            "nome": str(r.get("nome") or "").strip(),
            "nota": "" if valor is None else str(valor).strip(),
            "valores": {col: "" if valor is None else str(valor).strip()},
        })
    item = {
        "turma_codigo": str(turma_codigo or "").strip(),
        "disciplina": str(disciplina or "").strip(),
        "trimestre": tri,
        "coluna": col,
        "rows": linhas,
        "atualizado_em": _agora(),
    }
    todos[_chave(turma_codigo, disciplina, trimestre)] = item
    arq = _arquivo(workspace_id)
    tmp = arq.with_suffix(arq.suffix + ".tmp")
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(json.dumps(todos, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, arq)
    return item
