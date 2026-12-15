# -*- coding: utf-8 -*-
"""Agenda de compromissos do professor (JSON local por usuário)."""
from __future__ import annotations

import json
import os
import re
import unicodedata
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from core import paths


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _slug(texto: Any) -> str:
    s = unicodedata.normalize("NFD", str(texto or ""))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower() or "local"


def _arquivo(user_key: str) -> Path:
    d = paths.DATA_DIR / "agenda"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{_slug(user_key)}.json"


def carregar_compromissos(user_key: str) -> list[dict[str, Any]]:
    arq = _arquivo(user_key)
    if not arq.exists():
        return []
    try:
        dados = json.loads(arq.read_text(encoding="utf-8"))
        if isinstance(dados, dict):
            dados = dados.get("compromissos") or []
        return [c for c in dados if isinstance(c, dict)] if isinstance(dados, list) else []
    except Exception:
        return []


def salvar_compromissos(user_key: str, compromissos: list[dict[str, Any]]) -> None:
    arq = _arquivo(user_key)
    tmp = arq.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"compromissos": compromissos}, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    os.replace(tmp, arq)


def _normalizar_hora(hora: Any) -> str:
    h = str(hora or "").strip() or "09:00"
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?h?", h)
    if not m:
        raise ValueError("Hora inválida (use HH:MM).")
    hh, mm = int(m.group(1)), int(m.group(2) or 0)
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        raise ValueError("Hora inválida (use HH:MM).")
    return f"{hh:02d}:{mm:02d}"


def adicionar_compromisso(user_key: str, *, titulo: str, data: str,
                          hora: str = "09:00", observacoes: str = "",
                          origem: str = "manual") -> dict[str, Any]:
    titulo = str(titulo or "").strip()
    data = str(data or "").strip()
    if not titulo:
        raise ValueError("Informe o título do compromisso.")
    try:
        datetime.strptime(data[:10], "%Y-%m-%d")
    except ValueError:
        raise ValueError("Data inválida (use AAAA-MM-DD).")
    compromisso = {
        "id": uuid.uuid4().hex[:12],
        "titulo": titulo,
        "data": data[:10],
        "hora": _normalizar_hora(hora),
        "observacoes": str(observacoes or "").strip(),
        "concluido": False,
        "origem": str(origem or "manual"),
        "criado_em": _agora(),
        "atualizado_em": _agora(),
    }
    todos = carregar_compromissos(user_key)
    todos.append(compromisso)
    salvar_compromissos(user_key, todos)
    return compromisso


def atualizar_status(user_key: str, compromisso_id: str, concluido: bool) -> dict[str, Any]:
    todos = carregar_compromissos(user_key)
    alvo = None
    for c in todos:
        if str(c.get("id")) == str(compromisso_id):
            c["concluido"] = bool(concluido)
            c["atualizado_em"] = _agora()
            alvo = c
            break
    if alvo is None:
        raise ValueError("Compromisso não encontrado.")
    salvar_compromissos(user_key, todos)
    return alvo


def remover_compromisso(user_key: str, compromisso_id: str) -> bool:
    todos = carregar_compromissos(user_key)
    novos = [c for c in todos if str(c.get("id")) != str(compromisso_id)]
    if len(novos) == len(todos):
        return False
    salvar_compromissos(user_key, novos)
    return True


def listar_ordenados(user_key: str, incluir_concluidos: bool = True) -> list[dict[str, Any]]:
    todos = carregar_compromissos(user_key)
    if not incluir_concluidos:
        todos = [c for c in todos if not c.get("concluido")]
    todos.sort(key=lambda c: (str(c.get("data") or ""), str(c.get("hora") or ""), str(c.get("titulo"))))
    return todos


def listar_proximos(user_key: str, hoje: str | None = None,
                    limite: int = 10) -> list[dict[str, Any]]:
    hoje = hoje or date.today().isoformat()
    pendentes = [
        c for c in carregar_compromissos(user_key)
        if not c.get("concluido") and str(c.get("data") or "") >= hoje
    ]
    pendentes.sort(key=lambda c: (str(c.get("data") or ""), str(c.get("hora") or "")))
    return pendentes[:int(limite)]


def texto_agenda(compromissos: list[dict[str, Any]]) -> str:
    if not compromissos:
        return "Nenhum compromisso pendente."
    linhas = []
    for c in compromissos:
        obs = f" — {c.get('observacoes')}" if c.get("observacoes") else ""
        linhas.append(f"{c.get('data')} {c.get('hora')} · {c.get('titulo')}{obs}")
    return "\n".join(linhas)
