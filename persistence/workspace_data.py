# -*- coding: utf-8 -*-
"""Armazenamento local (JSON) dos dados coletados do portal por workspace.

Estrutura:
  workspaces/<id>/workspace.json            cadastro (escola/turmas/alunos)
  workspaces/<id>/dados/aulas_registradas.json
  workspaces/<id>/dados/notas_portal.json
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core import paths
from persistence import workspaces as ws_store


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ws_dir(workspace_id: str) -> Path:
    return paths.WORKSPACES_DIR / str(workspace_id)


def dados_dir(workspace_id: str) -> Path:
    d = _ws_dir(workspace_id) / "dados"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _gravar_json(caminho: Path, dados: Any) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_suffix(caminho.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(dados, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, caminho)


def _ler_json(caminho: Path, default: Any) -> Any:
    if not caminho.exists():
        return default
    try:
        with open(caminho, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def salvar_aulas_registradas(workspace_id: str, registros: list[dict[str, Any]],
                             meta: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = {
        "coletado_em": _agora(),
        "meta": dict(meta or {}),
        "registros": registros,
        "total": len(registros),
    }
    _gravar_json(dados_dir(workspace_id) / "aulas_registradas.json", payload)
    return payload


def carregar_aulas_registradas(workspace_id: str) -> dict[str, Any]:
    return _ler_json(dados_dir(workspace_id) / "aulas_registradas.json",
                     {"coletado_em": "", "meta": {}, "registros": [], "total": 0})


def _notas_path(workspace_id: str) -> Path:
    return dados_dir(workspace_id) / "notas_portal.json"


def salvar_notas_portal(workspace_id: str, turma_codigo: str, disciplina: str,
                        trimestre: int, dados: dict[str, Any]) -> dict[str, Any]:
    arquivo = _notas_path(workspace_id)
    atual = _ler_json(arquivo, {})
    chave = f"{turma_codigo}|{disciplina}|{int(trimestre)}"
    registro = {
        "coletado_em": _agora(),
        "turma_codigo": str(turma_codigo),
        "disciplina": str(disciplina),
        "trimestre": int(trimestre),
        "dados": dados,
    }
    atual[chave] = registro
    _gravar_json(arquivo, atual)
    return registro


def carregar_notas_portal(workspace_id: str) -> dict[str, Any]:
    return _ler_json(_notas_path(workspace_id), {})


def obter_notas_portal(workspace_id: str, turma_codigo: str, disciplina: str,
                       trimestre: int) -> dict[str, Any] | None:
    chave = f"{turma_codigo}|{disciplina}|{int(trimestre)}"
    return carregar_notas_portal(workspace_id).get(chave)


def salvar_horario_semanal(workspace_id: str, dados: dict[str, Any]) -> dict[str, Any]:
    payload = dict(dados or {})
    payload.setdefault("gerado_em", _agora())
    _gravar_json(dados_dir(workspace_id) / "horario_semanal.json", payload)
    return payload


def carregar_horario_semanal(workspace_id: str) -> dict[str, Any]:
    return _ler_json(dados_dir(workspace_id) / "horario_semanal.json",
                     {"gerado_em": "", "fonte": "", "itens": []})


def listar_resumo_dados(workspace_id: str) -> dict[str, Any]:
    aulas = carregar_aulas_registradas(workspace_id)
    notas = carregar_notas_portal(workspace_id)
    horario = carregar_horario_semanal(workspace_id)
    return {
        "aulas_coletadas": aulas.get("total", len(aulas.get("registros") or [])),
        "aulas_coletado_em": aulas.get("coletado_em") or "",
        "notas_coletas": len(notas),
        "horario_itens": len(horario.get("itens") or []),
    }


def workspace_existe(workspace_id: str) -> dict[str, Any] | None:
    return ws_store.carregar_workspace(workspace_id)
