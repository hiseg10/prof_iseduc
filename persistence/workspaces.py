# -*- coding: utf-8 -*-
"""Persistência de workspaces (um diretório/arquivo JSON por escola/ano/professor).

Nesta fase inicial cada workspace guarda um snapshot JSON com professor, escola,
turmas/disciplinas e alunos coletados no portal. A estação de trabalho fica
separada por diretório em ``workspaces/<workspace_id>/`` para suportar duas
escolas ou transferência no meio do ano sem misturar dados.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core import paths

SCHEMA_VERSION = 1


def slug(texto: Any) -> str:
    """Normaliza texto para uso seguro em nomes de arquivo/diretório."""
    s = unicodedata.normalize("NFD", str(texto or ""))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()
    return s or "sem-nome"


def agora_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def gerar_workspace_id(ano_letivo: Any, escola_inep: Any, escola_entidade_id: Any,
                       professor_ra: Any) -> str:
    """ID estável para (ano letivo, escola, professor).

    Prioriza o INEP da escola; usa o id da entidade como fallback. Inclui o RA
    do professor para não sobrescrever a estação se outro docente usar o PC.
    """
    escola_key = str(escola_inep or "").strip() or str(escola_entidade_id or "").strip()
    ano = str(ano_letivo or "").strip() or "sem-ano"
    prof = str(professor_ra or "").strip() or "sem-prof"
    return f"{slug(ano)}-{slug(escola_key)}-{slug(prof)}"


def _workspace_dir(workspace_id: str) -> Path:
    paths.garantir_dirs()
    return paths.WORKSPACES_DIR / workspace_id


def _workspace_file(workspace_id: str) -> Path:
    return _workspace_dir(workspace_id) / "workspace.json"


def _normalizar_turmas(turmas: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    saida: list[dict[str, Any]] = []
    for t in turmas or []:
        alunos = []
        vistos = set()
        for a in t.get("alunos") or []:
            ra = str(a.get("ra") or "").strip()
            nome = str(a.get("nome") or "").strip()
            if not ra or not nome or ra in vistos:
                continue
            vistos.add(ra)
            alunos.append({"ra": ra, "nome": nome})
        alunos.sort(key=lambda x: (x["nome"], x["ra"]))
        disciplinas = []
        for d in t.get("disciplinas") or []:
            d = str(d).strip()
            if d and d not in disciplinas:
                disciplinas.append(d)
        disciplinas.sort()
        codigo = str(t.get("codigo") or "").strip()
        nome = str(t.get("nome_portal") or t.get("nome") or "").strip()
        if not nome and not codigo:
            continue
        saida.append({
            "codigo": codigo,
            "nome_portal": nome,
            "disciplinas": disciplinas,
            "alunos": alunos,
        })
    saida.sort(key=lambda x: (x["nome_portal"], x["codigo"]))
    return saida


def montar_workspace(
    *,
    professor: dict[str, Any],
    escola: dict[str, Any],
    ano_letivo: Any,
    portal: dict[str, Any] | None = None,
    turmas: list[dict[str, Any]] | None = None,
    origem: str = "bootloader",
    existente: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Monta o documento do workspace com estrutura determinística."""
    prof_ra = professor.get("ra") or ""
    escola_inep = escola.get("inep") or ""
    escola_entidade = escola.get("entidade_id") or ""
    ws_id = gerar_workspace_id(ano_letivo, escola_inep, escola_entidade, prof_ra)
    turmas_norm = _normalizar_turmas(turmas)
    disciplinas = sorted({
        d for t in turmas_norm for d in t.get("disciplinas", [])
    })
    agora = agora_iso()
    escola_nome = str(escola.get("nome") or "").strip()
    prof_nome = str(professor.get("nome") or "").strip()
    nome_exibicao = " · ".join(x for x in (
        escola_nome,
        str(ano_letivo or "").strip(),
        prof_nome,
    ) if x) or ws_id
    criado_em = (existente or {}).get("criado_em") or agora
    return {
        "schema_version": SCHEMA_VERSION,
        "id": ws_id,
        "nome": nome_exibicao,
        "professor": {
            "nome": prof_nome,
            "ra": str(prof_ra),
            "perfil": str(professor.get("perfil") or "Professor(a)"),
        },
        "escola": {
            "nome": escola_nome,
            "entidade_id": str(escola_entidade),
            "inep": str(escola_inep),
            "telefone": str(escola.get("telefone") or ""),
            "email": str(escola.get("email") or ""),
            "endereco": str(escola.get("endereco") or ""),
        },
        "ano_letivo": int(ano_letivo) if str(ano_letivo).isdigit() else ano_letivo,
        "portal": dict(portal or {}),
        "disciplinas": disciplinas,
        "turmas": turmas_norm,
        "criado_em": criado_em,
        "atualizado_em": agora,
        "coletado_em": agora,
        "origem": origem,
    }


def salvar_workspace(documento: dict[str, Any]) -> dict[str, Any]:
    """Grava ``workspace.json`` de forma atômica e devolve o documento salvo."""
    ws_id = str(documento.get("id") or "").strip()
    if not ws_id:
        raise ValueError("Workspace sem id.")
    ws_dir = _workspace_dir(ws_id)
    os.makedirs(ws_dir, exist_ok=True)
    # Preserva criado_em se já existir.
    existente = carregar_workspace(ws_id)
    if existente and existente.get("criado_em") and not documento.get("criado_em"):
        documento["criado_em"] = existente["criado_em"]
    documento.setdefault("schema_version", SCHEMA_VERSION)
    documento.setdefault("atualizado_em", agora_iso())
    destino = _workspace_file(ws_id)
    tmp = destino.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(documento, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, destino)
    return documento


def carregar_workspace(workspace_id: str) -> dict[str, Any] | None:
    destino = _workspace_file(str(workspace_id))
    if not destino.exists():
        return None
    try:
        with open(destino, "r", encoding="utf-8") as fh:
            dados = json.load(fh)
        return dados if isinstance(dados, dict) else None
    except (OSError, ValueError):
        return None


def listar_workspaces() -> list[dict[str, Any]]:
    """Lista todos os workspaces salvos, do mais recente para o mais antigo."""
    paths.garantir_dirs()
    itens: list[dict[str, Any]] = []
    if not paths.WORKSPACES_DIR.exists():
        return itens
    for pasta in paths.WORKSPACES_DIR.iterdir():
        if not pasta.is_dir():
            continue
        doc = carregar_workspace(pasta.name)
        if doc:
            itens.append(doc)
    itens.sort(key=lambda d: str(d.get("atualizado_em") or ""), reverse=True)
    return itens


def remover_workspace(workspace_id: str) -> bool:
    """Remove o workspace (usado apenas em manutenção/teste)."""
    import shutil
    ws_dir = _workspace_dir(str(workspace_id))
    if not ws_dir.exists():
        return False
    shutil.rmtree(ws_dir)
    return True


def aplicar_pacote_cadastros(pacote: dict[str, Any]) -> dict[str, Any]:
    """Importa um pacote de cadastros (prof_iseduc/SysAva) para um workspace."""
    from core import cadastros as cad

    erros = cad.validar_pacote(pacote)
    if erros:
        raise ValueError("Pacote inválido: " + "; ".join(erros))
    prof = pacote.get("professor") or {}
    escola = pacote.get("escola") or {}
    ws_id = gerar_workspace_id(
        pacote.get("ano_letivo"), escola.get("inep"), escola.get("entidade_id"),
        prof.get("ra"))
    existente = carregar_workspace(ws_id)
    if existente is None:
        base = montar_workspace(
            professor={"nome": prof.get("nome") or "", "ra": prof.get("ra") or "",
                       "perfil": prof.get("perfil") or "Professor(a)"},
            escola=escola,
            ano_letivo=pacote.get("ano_letivo") or "",
            portal=pacote.get("portal") or {},
            turmas=[],
            origem="importacao_pacote",
        )
    else:
        base = existente
    atualizado = cad.fundir_pacote_no_workspace(base, pacote)
    if existente is None:
        atualizado["origem"] = "importacao_pacote"
    return salvar_workspace(atualizado)
