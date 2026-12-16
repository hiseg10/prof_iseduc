# -*- coding: utf-8 -*-
"""Caderno local de notas por workspace (para lançar/atualizar no portal)."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from persistence import workspace_data as wdata

COLUNAS_PADRAO = ["NM1", "NM2", "NM3"]


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _arquivo(workspace_id: str):
    return wdata.dados_dir(workspace_id) / "notas_locais.json"


def _chave(turma_codigo: str, disciplina: str, trimestre: Any) -> str:
    return f"{str(turma_codigo or '').strip()}|{str(disciplina or '').strip()}|{int(trimestre)}"


def carregar_todos(workspace_id: str) -> dict[str, Any]:
    dados = wdata._ler_json(_arquivo(workspace_id), {})
    return dados if isinstance(dados, dict) else {}


def obter_notas_local(workspace_id: str, turma_codigo: str, disciplina: str,
                      trimestre: Any) -> dict[str, Any] | None:
    item = carregar_todos(workspace_id).get(_chave(turma_codigo, disciplina, trimestre))
    return dict(item) if isinstance(item, dict) else None


def salvar_notas_local(workspace_id: str, turma_codigo: str, disciplina: str,
                       trimestre: Any, rows: list[dict[str, Any]],
                       headers: list[str] | None = None) -> dict[str, Any]:
    todos = carregar_todos(workspace_id)
    cols = [str(h).strip().upper() for h in (headers or COLUNAS_PADRAO) if str(h).strip()]
    if not cols:
        cols = list(COLUNAS_PADRAO)
    linhas = []
    vistos = set()
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        ra = str(r.get("ra") or "").strip()
        if not ra or ra in vistos:
            continue
        vistos.add(ra)
        valores = r.get("valores") if isinstance(r.get("valores"), dict) else {}
        valores_limpos = {}
        for c in cols:
            v = valores.get(c, valores.get(c.lower(), r.get(c)))
            valores_limpos[c] = "" if v is None else str(v).strip()
        linhas.append({
            "ra": ra,
            "nome": str(r.get("nome") or "").strip(),
            "valores": valores_limpos,
        })
    item = {
        "turma_codigo": str(turma_codigo or "").strip(),
        "disciplina": str(disciplina or "").strip(),
        "trimestre": int(trimestre),
        "headers": cols,
        "rows": linhas,
        "atualizado_em": _agora(),
    }
    todos[_chave(turma_codigo, disciplina, trimestre)] = item
    arq = _arquivo(workspace_id)
    tmp = arq.with_suffix(arq.suffix + ".tmp")
    tmp.parent.mkdir(parents=True, exist_ok=True)
    import json
    tmp.write_text(json.dumps(todos, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, arq)
    return item
