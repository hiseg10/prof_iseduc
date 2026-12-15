# -*- coding: utf-8 -*-
"""Configurações anuais por workspace: calendário letivo, horários e ementas."""
from __future__ import annotations

import copy
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from persistence import workspace_data as wdata

DIAS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado"]
HORAS_PADRAO = ["07:10", "08:10", "09:10", "09:30", "10:10", "10:30",
                "11:30", "12:30", "13:30", "14:30", "14:50", "15:50"]


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _somar_hora(hhmm: str) -> str:
    try:
        h, m = [int(x) for x in str(hhmm).split(":")[:2]]
        return f"{(h + 1) % 24:02d}:{m:02d}"
    except Exception:
        return str(hhmm)


def caminho(workspace_id: str, nome: str) -> Path:
    return wdata.dados_dir(workspace_id) / nome


def _ler(workspace_id: str, nome: str, default: Any) -> Any:
    arq = caminho(workspace_id, nome)
    if not arq.exists():
        return copy.deepcopy(default)
    try:
        return json.loads(arq.read_text(encoding="utf-8"))
    except Exception:
        return copy.deepcopy(default)


def _gravar(workspace_id: str, nome: str, dados: Any) -> Any:
    arq = caminho(workspace_id, nome)
    tmp = arq.with_suffix(arq.suffix + ".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, arq)
    return dados


# ---------------- Calendário anual ----------------

def _calendario_padrao_arquivo(ano: int) -> dict[str, Any] | None:
    """Calendário oficial SEDUC empacotado (ex.: Piauí 2026), se existir."""
    from core import paths
    base = paths.RESOURCES_DIR / "config" / "calendarios"
    arq = base / f"seduc_piaui_{ano}.json"
    if not arq.exists():
        return None
    try:
        dados = json.loads(arq.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(dados, dict) or int(dados.get("ano_letivo") or 0) != int(ano):
        return None
    return dados


def calendario_padrao() -> dict[str, Any]:
    ano = datetime.now().year
    base: dict[str, Any] = {
        "ano_letivo": ano,
        "inicio": "",
        "fim": "",
        "trimestres": {
            "1": {"inicio": "", "fim": "", "limite_iseduc": "", "dias_letivos": None},
            "2": {"inicio": "", "fim": "", "limite_iseduc": "", "dias_letivos": None},
            "3": {"inicio": "", "fim": "", "limite_iseduc": "", "dias_letivos": None},
        },
        "feriados": [],
        "sabados_letivos": [],
        "observacoes": "",
        "atualizado_em": "",
    }
    predef = _calendario_padrao_arquivo(ano)
    if predef:
        trimestres = dict(base["trimestres"])
        for k, v in (predef.get("trimestres") or {}).items():
            if isinstance(v, dict):
                t = dict(trimestres.get(str(k)) or {})
                t.update({kk: vv for kk, vv in v.items() if vv not in (None, "")})
                trimestres[str(k)] = t
        base.update({k: v for k, v in predef.items() if k != "trimestres"})
        base["trimestres"] = trimestres
    return base


def carregar_calendario(workspace_id: str) -> dict[str, Any]:
    base = calendario_padrao()
    dados = _ler(workspace_id, "calendario_anual.json", {})
    if isinstance(dados, dict):
        base.update(dados)
        if not isinstance(base.get("trimestres"), dict):
            base["trimestres"] = calendario_padrao()["trimestres"]
    return base


def salvar_calendario(workspace_id: str, dados: dict[str, Any]) -> dict[str, Any]:
    dados = dict(dados or {})
    dados["atualizado_em"] = _agora()
    return _gravar(workspace_id, "calendario_anual.json", dados)


def fundir_calendario(workspace_id: str, extraido: dict[str, Any]) -> dict[str, Any]:
    atual = carregar_calendario(workspace_id)
    if not isinstance(extraido, dict):
        return atual
    for campo in ("ano_letivo", "inicio", "fim"):
        if extraido.get(campo):
            atual[campo] = extraido[campo]
    for k, v in (extraido.get("trimestres") or {}).items():
        if isinstance(v, dict):
            t = atual.setdefault("trimestres", {}).setdefault(str(k), {})
            for sub in ("inicio", "fim", "limite_iseduc", "dias_letivos"):
                if v.get(sub) not in (None, ""):
                    t[sub] = v[sub]
    for campo in ("feriados", "sabados_letivos"):
        if extraido.get(campo):
            atual[campo] = extraido[campo]
    if extraido.get("observacoes"):
        atual["observacoes"] = str(extraido["observacoes"])
    return salvar_calendario(workspace_id, atual)


# ---------------- Horários das aulas ----------------

def horarios_padrao() -> list[dict[str, Any]]:
    return [{"inicio": h, "fim": _somar_hora(h), "tipo": "Aula", "descricao": ""}
            for h in HORAS_PADRAO]


def carregar_horarios(workspace_id: str) -> list[dict[str, Any]]:
    dados = _ler(workspace_id, "horarios_aula.json", None)
    if isinstance(dados, list) and dados:
        return dados
    return horarios_padrao()


def salvar_horarios(workspace_id: str, horarios: list[dict[str, Any]],
                    workspace: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    limpos = []
    for h in horarios or []:
        if not isinstance(h, dict):
            continue
        ini = str(h.get("inicio") or "").strip()
        fim = str(h.get("fim") or "").strip()
        if not ini:
            continue
        if not fim:
            fim = _somar_hora(ini)
        limpos.append({
            "inicio": ini,
            "fim": fim,
            "tipo": str(h.get("tipo") or "Aula").strip() or "Aula",
            "descricao": str(h.get("descricao") or "").strip(),
        })
    if not limpos:
        limpos = horarios_padrao()
    limpos.sort(key=lambda x: (x["inicio"], x["fim"]))
    _gravar(workspace_id, "horarios_aula.json", limpos)
    _sincronizar_horarios_com_grade(workspace_id, limpos, workspace)
    return limpos


def _sincronizar_horarios_com_grade(workspace_id: str, horarios: list[dict[str, Any]],
                                    workspace: dict[str, Any] | None = None) -> None:
    """Atualiza a lista de horários da grade semanal com os intervalos de aula."""
    from persistence import grade_horaria as gh
    try:
        from persistence import workspaces as ws_store
        ws = workspace or ws_store.carregar_workspace(workspace_id) or {"turmas": []}
        cfg = gh.carregar_config(workspace_id, ws)
        aulas = [h for h in horarios if str(h.get("tipo") or "Aula").lower() != "intervalo"]
        inicios = [h["inicio"] for h in aulas] or list(gh.HORARIOS_PADRAO)
        cfg["horarios"] = inicios
        cfg["horarios_intervalos"] = {h["inicio"]: f"{h['inicio']} - {h['fim']}" for h in aulas}
        gh.montar_config_inicial(ws, cfg)
        gh.salvar_config(workspace_id, cfg)
    except Exception:
        pass


# ---------------- Ementas ----------------

def _ementas_padrao_arquivo() -> dict[str, Any]:
    """Ementas empacotadas (ex.: curso técnico integrado 2024), se existirem."""
    from core import paths
    arq = paths.RESOURCES_DIR / "config" / "ementas" / "desenvolvimento_sistemas_2024.json"
    if not arq.exists():
        return {}
    try:
        dados = json.loads(arq.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return dados if isinstance(dados, dict) else {}


def _norm_nome(s: Any) -> str:
    import unicodedata
    t = unicodedata.normalize("NFD", str(s or ""))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return " ".join("".join(c if c.isalnum() else " " for c in t.upper()).split())


def obter_ementa(ementas: dict[str, Any], disciplina: str) -> dict[str, Any]:
    """Busca ementa por nome exato ou aproximado (acentos/espaços/hífen)."""
    disciplinas = (ementas or {}).get("disciplinas") or {}
    if disciplina in disciplinas:
        return dict(disciplinas[disciplina] or {})
    alvo = _norm_nome(disciplina)
    if not alvo:
        return {}
    for nome, dados in disciplinas.items():
        nn = _norm_nome(nome)
        if nn == alvo or (len(alvo) >= 4 and (alvo in nn or nn in alvo)):
            return dict(dados or {})
    return {}


def ementas_padrao() -> dict[str, Any]:
    padrao = _ementas_padrao_arquivo()
    return {
        "atualizado_em": "",
        "fontes": [],
        "disciplinas": copy.deepcopy(padrao.get("disciplinas") or {}),
    }


def carregar_ementas(workspace_id: str) -> dict[str, Any]:
    dados = _ler(workspace_id, "ementas.json", {})
    base = ementas_padrao()
    if isinstance(dados, dict):
        disciplinas = dict(base.get("disciplinas") or {})
        for nome, info in (dados.get("disciplinas") or {}).items():
            atual = dict(disciplinas.get(nome) or {})
            if isinstance(info, dict):
                atual.update({k: v for k, v in info.items() if v not in (None, "")})
            disciplinas[nome] = atual
        base.update({k: v for k, v in dados.items() if k != "disciplinas"})
        base["disciplinas"] = disciplinas
        if not isinstance(base.get("disciplinas"), dict):
            base["disciplinas"] = {}
    return base


def salvar_ementas(workspace_id: str, dados: dict[str, Any]) -> dict[str, Any]:
    dados = dict(dados or {})
    dados["atualizado_em"] = _agora()
    return _gravar(workspace_id, "ementas.json", dados)


# ---------------- Configurações pedagógicas (frequência) ----------------

def config_pedagogica_padrao() -> dict[str, Any]:
    return {
        "frequencia_ativa": True,
        "alunos_ignorados": {},
        "atualizado_em": "",
    }


def carregar_config_pedagogica(workspace_id: str) -> dict[str, Any]:
    base = config_pedagogica_padrao()
    dados = _ler(workspace_id, "config_pedagogica.json", {})
    if isinstance(dados, dict):
        base.update(dados)
        if not isinstance(base.get("alunos_ignorados"), dict):
            base["alunos_ignorados"] = {}
    return base


def salvar_config_pedagogica(workspace_id: str, dados: dict[str, Any]) -> dict[str, Any]:
    base = config_pedagogica_padrao()
    if isinstance(dados, dict):
        base.update(dados)
    base["atualizado_em"] = _agora()
    return _gravar(workspace_id, "config_pedagogica.json", base)


def alunos_para_frequencia(workspace: dict[str, Any], turma_codigo: str,
                           cfg: dict[str, Any] | None = None) -> list[dict[str, str]]:
    """Alunos ativos na lista de faltas (todos, menos os ignorados em Configurações)."""
    turma = next((t for t in (workspace.get("turmas") or [])
                  if str(t.get("codigo")) == str(turma_codigo)), None)
    if not turma:
        return []
    ignorados = {str(x) for x in ((cfg or {}).get("alunos_ignorados") or {}).get(str(turma_codigo), [])}
    alunos = []
    for a in turma.get("alunos") or []:
        ra = str(a.get("ra") or "").strip()
        nome = str(a.get("nome") or "").strip()
        if ra and nome and ra not in ignorados:
            alunos.append({"ra": ra, "nome": nome})
    alunos.sort(key=lambda x: (x["nome"], x["ra"]))
    return alunos


def fundir_ementas(workspace_id: str, ementas_novas: dict[str, Any],
                   fontes: list[str] | None = None) -> dict[str, Any]:
    atual = carregar_ementas(workspace_id)
    disciplinas = atual.setdefault("disciplinas", {})
    for nome, dados in (ementas_novas or {}).items():
        if not nome or not isinstance(dados, dict):
            continue
        existente = disciplinas.get(nome, {})
        merge = dict(existente)
        for campo, valor in dados.items():
            if valor not in (None, "", {}, []):
                merge[campo] = valor
        disciplinas[nome] = merge
    atuais_fontes = list(atual.get("fontes") or [])
    for f in fontes or []:
        if f and f not in atuais_fontes:
            atuais_fontes.append(f)
    atual["fontes"] = atuais_fontes
    return salvar_ementas(workspace_id, atual)
