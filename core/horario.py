# -*- coding: utf-8 -*-
"""Montagem do horário semanal do professor a partir dos registros de aula."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

DIAS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]
DIAS_ORDEM = {d: i for i, d in enumerate(DIAS)}


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _parse_data(valor: Any):
    s = str(valor or "").strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d/%m/%y"):
        try:
            return datetime.strptime(s[:10], fmt).date()
        except ValueError:
            continue
    return None


def _horario_curto(valor: Any) -> str:
    s = str(valor or "").strip()
    m = re.search(r"(\d{1,2}:\d{2})", s)
    if not m:
        return s
    ini = m.group(1).zfill(5)
    # tenta capturar o horário final (após 'às' ou '-')
    m2 = re.search(r"(?:às|-|as)\s*(\d{1,2}:\d{2})", s, re.I)
    if m2:
        return f"{ini} - {m2.group(1).zfill(5)}"
    return ini


def derivar_horario_semanal(workspace: dict[str, Any],
                            registros: list[dict[str, Any]]) -> dict[str, Any]:
    """Deriva dia da semana × horário × disciplina por turma dos registros confirmados."""
    contagem: dict[tuple[str, str, str, str], int] = {}
    for r in registros or []:
        status = str(r.get("status") or "").strip().lower()
        if "exclu" in status or "aguardando" in status:
            continue
        if status and "confirmada" not in status:
            continue
        dt = _parse_data(r.get("data"))
        if not dt:
            continue
        dia = DIAS[dt.weekday()]
        turma = str(r.get("turma_codigo") or "").strip()
        disc = str(r.get("disciplina") or "").strip()
        hor = _horario_curto(r.get("horario"))
        if not turma or not disc or not hor:
            continue
        chave = (turma, disc, dia, hor)
        contagem[chave] = contagem.get(chave, 0) + 1

    itens = []
    for (turma, disc, dia, hor), n in contagem.items():
        itens.append({
            "turma_codigo": turma,
            "disciplina": disc,
            "dia_semana": dia,
            "horario": hor,
            "ocorrencias": n,
        })
    itens.sort(key=lambda x: (
        x["turma_codigo"],
        x["disciplina"],
        DIAS_ORDEM.get(x["dia_semana"], 9),
        x["horario"],
    ))
    return {
        "gerado_em": _agora(),
        "fonte": "aulas_registradas",
        "itens": itens,
    }


def sugerir_horarios(horario: dict[str, Any] | None, turma_codigo: str,
                     disciplina: str, dia_semana: str) -> list[str]:
    """Retorna horários do horário semanal para turma/disciplina/dia."""
    if not horario:
        return []
    saida = []
    for it in horario.get("itens") or []:
        if (str(it.get("turma_codigo")) == str(turma_codigo)
                and str(it.get("disciplina")) == str(disciplina)
                and str(it.get("dia_semana")) == str(dia_semana)):
            h = str(it.get("horario") or "")
            if h and h not in saida:
                saida.append(h)
    return saida
