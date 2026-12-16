# -*- coding: utf-8 -*-
"""Fila de planejamento de aulas por workspace (JSON local)."""
from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from persistence import workspace_data as wdata

STATUS_VALIDOS = ("pendente", "pronto", "registrado")
STATUS_LABEL = {"pendente": "Pendente", "pronto": "Pronto", "registrado": "Registrado"}


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _arquivo(workspace_id: str) -> Path:
    return wdata.dados_dir(workspace_id) / "planejamento.json"


def carregar_planos(workspace_id: str) -> list[dict[str, Any]]:
    arq = _arquivo(workspace_id)
    if not arq.exists():
        return []
    try:
        dados = json.loads(arq.read_text(encoding="utf-8"))
        if isinstance(dados, dict):
            dados = dados.get("planos") or []
        return [p for p in dados if isinstance(p, dict)] if isinstance(dados, list) else []
    except Exception:
        return []


def salvar_planos(workspace_id: str, planos: list[dict[str, Any]]) -> None:
    arq = _arquivo(workspace_id)
    tmp = arq.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"planos": planos}, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, arq)


def normalizar_frequencia(frequencia: Any) -> dict[str, Any]:
    """Normaliza a lista de faltas de um plano de aula.

    Estrutura: {"faltas": [{"ra", "nome"}], "total_alunos": N, "presentes": N}.
    """
    if not isinstance(frequencia, dict):
        return {"faltas": [], "total_alunos": 0, "presentes": 0}
    faltas: list[dict[str, str]] = []
    vistos = set()
    for f in frequencia.get("faltas") or []:
        if isinstance(f, dict):
            ra = str(f.get("ra") or "").strip()
            nome = str(f.get("nome") or "").strip()
        else:
            ra = str(f or "").strip()
            nome = ""
        if not ra and not nome:
            continue
        chave = ra or nome
        if chave in vistos:
            continue
        vistos.add(chave)
        faltas.append({"ra": ra, "nome": nome})
    try:
        total = int(frequencia.get("total_alunos") or 0)
    except (TypeError, ValueError):
        total = 0
    presentes = frequencia.get("presentes")
    try:
        presentes_int = int(presentes) if presentes is not None else max(0, total - len(faltas))
    except (TypeError, ValueError):
        presentes_int = max(0, total - len(faltas))
    return {"faltas": faltas, "total_alunos": total, "presentes": max(0, presentes_int)}


def adicionar_plano(workspace_id: str, *, turma_codigo: str, disciplina: str,
                    numero_aula: Any, data_planejada: str, horario: str = "",
                    conteudo: str = "", estrategia: str = "",
                    status: str = "pendente",
                    frequencia: dict[str, Any] | None = None,
                    detalhes: str = "") -> dict[str, Any]:
    turma_codigo = str(turma_codigo or "").strip()
    disciplina = str(disciplina or "").strip()
    data_planejada = str(data_planejada or "").strip()
    status = str(status or "pendente").strip().lower()
    if not turma_codigo:
        raise ValueError("Informe a turma.")
    if not disciplina:
        raise ValueError("Informe a disciplina.")
    if not data_planejada:
        raise ValueError("Informe a data planejada.")
    if status not in STATUS_VALIDOS:
        raise ValueError("Status inválido.")
    planos = carregar_planos(workspace_id)
    try:
        num_int = int(numero_aula)
    except (TypeError, ValueError):
        raise ValueError("Número da aula inválido.")
    for p in planos:
        if (str(p.get("turma_codigo")) == turma_codigo
                and str(p.get("disciplina")) == disciplina
                and str(p.get("numero_aula")) == str(num_int)
                and p.get("status") != "cancelado"):
            raise ValueError(f"Já existe plano para {turma_codigo} / {disciplina} / aula {num_int}.")
    agora = _agora()
    plano = {
        "id": uuid.uuid4().hex[:12],
        "turma_codigo": turma_codigo,
        "disciplina": disciplina,
        "numero_aula": num_int,
        "data_planejada": data_planejada,
        "horario": str(horario or "").strip(),
        "conteudo": str(conteudo or "").strip(),
        "estrategia": str(estrategia or "").strip(),
        "detalhes": str(detalhes or "").strip(),
        "frequencia": normalizar_frequencia(frequencia or {}),
        "status": status,
        "criado_em": agora,
        "atualizado_em": agora,
    }
    planos.append(plano)
    salvar_planos(workspace_id, planos)
    return plano


def atualizar_status(workspace_id: str, plano_id: str, status: str) -> dict[str, Any]:
    status = str(status or "").strip().lower()
    if status not in STATUS_VALIDOS:
        raise ValueError("Status inválido.")
    planos = carregar_planos(workspace_id)
    alvo = None
    for p in planos:
        if str(p.get("id")) == str(plano_id):
            p["status"] = status
            p["atualizado_em"] = _agora()
            alvo = p
            break
    if alvo is None:
        raise ValueError("Plano não encontrado.")
    salvar_planos(workspace_id, planos)
    return alvo


def atualizar_frequencia(workspace_id: str, plano_id: str,
                         frequencia: dict[str, Any]) -> dict[str, Any]:
    planos = carregar_planos(workspace_id)
    alvo = None
    for p in planos:
        if str(p.get("id")) == str(plano_id):
            p["frequencia"] = normalizar_frequencia(frequencia)
            p["atualizado_em"] = _agora()
            alvo = p
            break
    if alvo is None:
        raise ValueError("Plano não encontrado.")
    salvar_planos(workspace_id, planos)
    return alvo


def marcar_registrado(workspace_id: str, plano_id: str,
                      detalhe: str = "") -> dict[str, Any]:
    """Marca o plano como registrado no portal (utilizado pelo job de registro)."""
    planos = carregar_planos(workspace_id)
    alvo = None
    for p in planos:
        if str(p.get("id")) == str(plano_id):
            p["status"] = "registrado"
            p["registrado_em"] = _agora()
            p["atualizado_em"] = _agora()
            if detalhe:
                p["registro_detalhe"] = str(detalhe)[:500]
            alvo = p
            break
    if alvo is None:
        raise ValueError("Plano não encontrado.")
    salvar_planos(workspace_id, planos)
    return alvo


def remover_plano(workspace_id: str, plano_id: str) -> bool:
    planos = carregar_planos(workspace_id)
    novos = [p for p in planos if str(p.get("id")) != str(plano_id)]
    if len(novos) == len(planos):
        return False
    salvar_planos(workspace_id, novos)
    return True
