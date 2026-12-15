# -*- coding: utf-8 -*-
"""Configuração da grade horária semanal (rótulos, tipo de carga e disciplinas)."""
from __future__ import annotations

import copy
from datetime import datetime, timezone
from typing import Any

from core import horario as horario_mod
from persistence import workspace_data as wdata

DIAS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado"]
HORARIOS_PADRAO = ["07:10", "08:10", "09:10", "09:30", "10:10", "10:30",
                   "11:30", "12:30", "13:30", "14:30", "14:50", "15:50"]


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def inferir_tipo_disciplina(nome: str) -> str:
    n = str(nome or "").upper()
    if any(x in n for x in ("PENSAMENTO COMPUTACIONAL", "MENTORIAS", "INTELIGÊNCIA ARTIFICIAL", "INTELIGENCIA ARTIFICIAL")):
        return "anual"
    return "mensal"


def _workspace_turmas(workspace: dict[str, Any]) -> list[dict[str, Any]]:
    return [t for t in (workspace.get("turmas") or []) if t.get("codigo")]


def montar_config_inicial(workspace: dict[str, Any], existente: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = copy.deepcopy(existente) if isinstance(existente, dict) else {}
    cfg.setdefault("rotulos", [
        {"nome": "Anual", "tipo": "anual"},
        {"nome": "Mensal", "tipo": "mensal"},
        {"nome": "Disc.Tec.", "tipo": "mensal"},
    ])
    cfg.setdefault("horarios", list(HORARIOS_PADRAO))
    tipos = cfg.setdefault("tipos_disciplinas", {})
    turmas_cfg = cfg.setdefault("turmas", {})
    for t in _workspace_turmas(workspace):
        code = str(t.get("codigo"))
        for d in t.get("disciplinas") or []:
            d = str(d)
            if d and d not in tipos:
                tipos[d] = inferir_tipo_disciplina(d)
        tc = turmas_cfg.setdefault(code, {"nome": t.get("nome_portal") or t.get("nome") or code, "grade": {}})
        tc["nome"] = t.get("nome_portal") or t.get("nome") or code
        grade = tc.setdefault("grade", {})
        for dia in DIAS:
            dia_grade = grade.setdefault(dia, {})
            for h in cfg["horarios"]:
                cel = dia_grade.setdefault(h, {"rotulo": "", "disciplina": ""})
                if isinstance(cel, str):
                    dia_grade[h] = {"rotulo": cel, "disciplina": ""}
    return cfg


def carregar_config(workspace_id: str, workspace: dict[str, Any]) -> dict[str, Any]:
    arq = wdata.dados_dir(workspace_id) / "grade_horaria.json"
    existente = wdata._ler_json(arq, {})
    cfg = montar_config_inicial(workspace, existente if isinstance(existente, dict) else None)
    return cfg


def salvar_config(workspace_id: str, cfg: dict[str, Any]) -> dict[str, Any]:
    caminho = wdata.dados_dir(workspace_id) / "grade_horaria.json"
    cfg = dict(cfg)
    cfg["atualizado_em"] = _agora()
    wdata._gravar_json(caminho, cfg)
    # Exporta o horário semanal efetivo para o planejamento/dashboard
    itens = gerar_itens_horario(cfg)
    horario = {
        "gerado_em": _agora(),
        "fonte": "settings",
        "manual": True,
        "itens": itens,
    }
    wdata.salvar_horario_semanal(workspace_id, horario)
    return cfg


def _tipo_disciplina(cfg: dict[str, Any], disciplina: str, rotulo: str = "") -> str:
    tipos = cfg.get("tipos_disciplinas") or {}
    if disciplina and disciplina in tipos:
        return str(tipos[disciplina])
    if rotulo:
        for r in cfg.get("rotulos") or []:
            if r.get("nome") == rotulo and r.get("tipo"):
                return str(r["tipo"])
    return "mensal"


def gerar_itens_horario(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    itens = []
    for code, turma in (cfg.get("turmas") or {}).items():
        grade = turma.get("grade") or {}
        for dia in DIAS:
            for h in cfg.get("horarios") or HORARIOS_PADRAO:
                cel = (grade.get(dia) or {}).get(h) or {}
                rotulo = str(cel.get("rotulo") or "").strip()
                disciplina = str(cel.get("disciplina") or "").strip()
                if not rotulo and not disciplina:
                    continue
                intervalos = cfg.get("horarios_intervalos") or {}
                itens.append({
                    "turma_codigo": str(code),
                    "disciplina": disciplina or rotulo,
                    "rotulo": rotulo,
                    "dia_semana": dia,
                    "horario": (str(intervalos.get(h)) if intervalos.get(h)
                                else (h if " - " in h else f"{h} - {_somar_hora(h)}")),
                    "tipo_carga": _tipo_disciplina(cfg, disciplina, rotulo),
                    "ocorrencias": 1,
                })
    itens.sort(key=lambda x: (x["turma_codigo"], horario_mod.DIAS_ORDEM.get(x["dia_semana"], 9), x["horario"], x["disciplina"]))
    return itens


def _somar_hora(hhmm: str) -> str:
    try:
        h, m = [int(x) for x in str(hhmm).split(":")[:2]]
        return f"{(h + 1) % 24:02d}:{m:02d}"
    except Exception:
        return str(hhmm)


def adicionar_ou_editar_rotulo(cfg: dict[str, Any], nome: str, tipo: str) -> None:
    nome = str(nome or "").strip()
    tipo = str(tipo or "mensal").strip().lower()
    if not nome:
        raise ValueError("Informe o nome do rótulo.")
    if tipo not in ("anual", "mensal"):
        raise ValueError("Tipo de carga inválido.")
    for r in cfg.setdefault("rotulos", []):
        if str(r.get("nome")) == nome:
            r["tipo"] = tipo
            return
    cfg["rotulos"].append({"nome": nome, "tipo": tipo})


def remover_rotulo(cfg: dict[str, Any], nome: str) -> None:
    cfg["rotulos"] = [r for r in (cfg.get("rotulos") or []) if r.get("nome") != nome]


def preencher_rotulos_com_disciplina(cfg: dict[str, Any], turma_codigo: str,
                                     rotulos: list[str], disciplina: str) -> int:
    turma = (cfg.get("turmas") or {}).get(str(turma_codigo))
    if not turma:
        raise ValueError("Turma não encontrada na grade.")
    alvos = {str(r) for r in (rotulos or [])}
    if not alvos:
        raise ValueError("Selecione ao menos um rótulo.")
    n = 0
    for dia in DIAS:
        for h, cel in (turma.get("grade") or {}).get(dia, {}).items():
            if not isinstance(cel, dict):
                continue
            if str(cel.get("rotulo") or "") in alvos:
                cel["disciplina"] = str(disciplina or "").strip()
                n += 1
    return n


def limpar_disciplina_dos_rotulos(cfg: dict[str, Any], turma_codigo: str,
                                  rotulos: list[str]) -> int:
    return preencher_rotulos_com_disciplina(cfg, turma_codigo, rotulos, "")
