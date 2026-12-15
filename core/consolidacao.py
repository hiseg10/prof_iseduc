# -*- coding: utf-8 -*-
"""Consolidação de aulas: carga × registradas no portal × planos (pendentes/prontas)."""
from __future__ import annotations

from typing import Any


def _status_norm(s: Any) -> str:
    return str(s or "").strip().lower()


def calcular_consolidacao(workspace: dict[str, Any],
                          aulas_registradas: list[dict[str, Any]],
                          planos: list[dict[str, Any]],
                          carga_padrao: int = 40) -> list[dict[str, Any]]:
    turmas = workspace.get("turmas") or []
    linhas: list[dict[str, Any]] = []
    for turma in turmas:
        codigo = str(turma.get("codigo") or "")
        nome_turma = turma.get("nome_portal") or turma.get("nome") or codigo
        for disciplina in turma.get("disciplinas") or []:
            regs = [r for r in aulas_registradas
                    if str(r.get("turma_codigo") or "") == codigo
                    and str(r.get("disciplina") or "") == str(disciplina)]
            confirmadas = aguardando = excluidas = outras = 0
            for r in regs:
                st = _status_norm(r.get("status"))
                if "exclu" in st:
                    excluidas += 1
                elif "aguardando" in st:
                    aguardando += 1
                elif "confirmada" in st:
                    confirmadas += 1
                elif st:
                    outras += 1
            pls = [p for p in planos
                   if str(p.get("turma_codigo") or "") == codigo
                   and str(p.get("disciplina") or "") == str(disciplina)]
            pendentes = sum(1 for p in pls if _status_norm(p.get("status")) == "pendente")
            prontos = sum(1 for p in pls if _status_norm(p.get("status")) == "pronto")
            registrados_plano = sum(1 for p in pls if _status_norm(p.get("status")) == "registrado")
            carga = int(turma.get("carga_horaria") or carga_padrao or 40)
            faltantes = max(0, carga - confirmadas - pendentes - prontos)
            pct = round(100 * confirmadas / carga) if carga else 0
            linhas.append({
                "Turma": nome_turma,
                "Codigo": codigo,
                "Disciplina": disciplina,
                "Carga": carga,
                "Registradas": confirmadas,
                "Aguardando": aguardando,
                "Excluidas": excluidas,
                "Outras": outras,
                "Prontas": prontos,
                "Pendentes": pendentes,
                "Planos registrados": registrados_plano,
                "Faltantes": faltantes,
                "%": pct,
            })
    return linhas
