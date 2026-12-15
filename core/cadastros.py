# -*- coding: utf-8 -*-
"""Pacote de Cadastros prof_iseduc <-> SysAva (escola, turmas, disciplinas, alunos).

Formato canônico (JSON, schema versionado) e empacotamento .zip com CSVs para
conferência. Não inclui notas, aulas ou credenciais.
"""
from __future__ import annotations

import csv
import io
import json
import os
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, BinaryIO

SCHEMA_VERSION = 1
TIPO = "cadastros_prof_iseduc"


def agora_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _s(valor: Any) -> str:
    return str(valor or "").strip()


def _turmas_normalizadas(turmas: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    saida = []
    vistos_cod = set()
    for t in turmas or []:
        if not isinstance(t, dict):
            continue
        codigo = _s(t.get("codigo") or t.get("code"))
        nome_portal = _s(t.get("portal_name") or t.get("nome_portal") or t.get("nome"))
        nome = _s(t.get("nome") or nome_portal)
        if not codigo and not nome_portal:
            continue
        chave = codigo or nome_portal
        if chave in vistos_cod:
            continue
        vistos_cod.add(chave)
        disciplinas = []
        for d in t.get("disciplinas") or []:
            d = _s(d)
            if d and d not in disciplinas:
                disciplinas.append(d)
        disciplinas.sort()
        alunos = []
        vistos_ra = set()
        for a in t.get("alunos") or []:
            if not isinstance(a, dict):
                continue
            ra = _s(a.get("ra"))
            nome_a = _s(a.get("nome") or a.get("name"))
            if not ra or not nome_a or ra in vistos_ra:
                continue
            vistos_ra.add(ra)
            alunos.append({"ra": ra, "nome": nome_a})
        alunos.sort(key=lambda x: (x["nome"], x["ra"]))
        saida.append({
            "codigo": codigo,
            "nome": nome,
            "portal_name": nome_portal or nome,
            "disciplinas": disciplinas,
            "alunos": alunos,
        })
    saida.sort(key=lambda x: (x["portal_name"], x["codigo"]))
    return saida


def resumo_pacote(dados: dict[str, Any]) -> dict[str, int]:
    turmas = dados.get("turmas") or []
    disciplinas = {d for t in turmas for d in (t.get("disciplinas") or [])}
    alunos = {a.get("ra") for t in turmas for a in (t.get("alunos") or []) if a.get("ra")}
    return {
        "turmas": len(turmas),
        "disciplinas": len(disciplinas),
        "alunos": len(alunos),
    }


def montar_pacote(workspace: dict[str, Any]) -> dict[str, Any]:
    """Converte um workspace do prof_iseduc no pacote canônico de cadastros."""
    prof = workspace.get("professor") or {}
    escola = workspace.get("escola") or {}
    turmas = _turmas_normalizadas(
        [dict(t, nome_portal=t.get("nome_portal") or t.get("portal_name") or t.get("nome"))
         for t in (workspace.get("turmas") or [])]
    )
    disciplinas = sorted({d for t in turmas for d in t["disciplinas"]})
    professor = {
        "nome": _s(prof.get("nome")),
        "ra": _s(prof.get("ra")),
        "perfil": _s(prof.get("perfil")) or "Professor(a)",
    }
    escola_norm = {
        "nome": _s(escola.get("nome")),
        "inep": _s(escola.get("inep")),
        "entidade_id": _s(escola.get("entidade_id")),
        "gre": _s(escola.get("gre")),
        "telefone": _s(escola.get("telefone")),
        "email": _s(escola.get("email")),
        "endereco": _s(escola.get("endereco")),
    }
    pacote = {
        "schema_version": SCHEMA_VERSION,
        "tipo": TIPO,
        "gerado_em": agora_iso(),
        "gerado_por": "prof_iseduc",
        "workspace_id": _s(workspace.get("id")),
        "ano_letivo": workspace.get("ano_letivo"),
        "professor": professor,
        "escola": escola_norm,
        "portal": dict(workspace.get("portal") or {}),
        "disciplinas": disciplinas,
        "turmas": turmas,
    }
    pacote["resumo"] = resumo_pacote(pacote)
    return pacote


def validar_pacote(dados: Any) -> list[str]:
    """Valida o pacote canônico e devolve lista de erros (vazia = válido)."""
    erros: list[str] = []
    if not isinstance(dados, dict):
        return ["Pacote não é um objeto JSON."]
    if str(dados.get("tipo") or "") != TIPO:
        erros.append(f"tipo inválido (esperado '{TIPO}').")
    try:
        versao = int(dados.get("schema_version") or 0)
    except (TypeError, ValueError):
        versao = 0
    if versao < 1 or versao > SCHEMA_VERSION:
        erros.append(f"schema_version não suportado: {dados.get('schema_version')!r}.")
    escola = dados.get("escola")
    if not isinstance(escola, dict) or not _s(escola.get("nome")):
        erros.append("escola.nome é obrigatório.")
    turmas = dados.get("turmas")
    if not isinstance(turmas, list) or not turmas:
        erros.append("turmas deve ser uma lista não vazia.")
        return erros
    codigos = set()
    for i, t in enumerate(turmas):
        if not isinstance(t, dict):
            erros.append(f"turmas[{i}] não é um objeto.")
            continue
        codigo = _s(t.get("codigo"))
        nome = _s(t.get("nome") or t.get("portal_name"))
        if not codigo:
            erros.append(f"turmas[{i}].codigo é obrigatório.")
        elif codigo in codigos:
            erros.append(f"turma duplicada no pacote: {codigo}.")
        codigos.add(codigo)
        if not nome:
            erros.append(f"turmas[{i}].nome/portal_name é obrigatório.")
        if not isinstance(t.get("disciplinas") or [], list):
            erros.append(f"turmas[{i}].disciplinas deve ser uma lista.")
        if not isinstance(t.get("alunos") or [], list):
            erros.append(f"turmas[{i}].alunos deve ser uma lista.")
            continue
        ras = set()
        for j, a in enumerate(t.get("alunos") or []):
            if not isinstance(a, dict) or not _s(a.get("ra")) or not _s(a.get("nome")):
                erros.append(f"turmas[{i}].alunos[{j}] precisa de ra e nome.")
                continue
            ra = _s(a.get("ra"))
            if ra in ras:
                erros.append(f"RA duplicado na turma {codigo}: {ra}.")
            ras.add(ra)
    return erros


def _csv_text(header: list[str], rows: list[list[Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";", lineterminator="\n")
    writer.writerow(header)
    for row in rows:
        writer.writerow(["" if v is None else v for v in row])
    return buf.getvalue().encode("utf-8-sig")


def gerar_csvs(dados: dict[str, Any]) -> dict[str, bytes]:
    escola = dados.get("escola") or {}
    turmas = dados.get("turmas") or []
    prof = dados.get("professor") or {}
    escola_csv = _csv_text(
        ["nome", "inep", "entidade_id", "gre", "telefone", "email", "endereco"],
        [[escola.get("nome"), escola.get("inep"), escola.get("entidade_id"),
          escola.get("gre"), escola.get("telefone"), escola.get("email"), escola.get("endereco")]],
    )
    professores_csv = _csv_text(
        ["nome", "ra", "perfil"],
        [[prof.get("nome"), prof.get("ra"), prof.get("perfil")]],
    )
    turmas_csv = _csv_text(
        ["codigo", "nome", "portal_name", "ano_letivo"],
        [[t.get("codigo"), t.get("nome"), t.get("portal_name"), dados.get("ano_letivo")]
         for t in turmas],
    )
    disciplinas_csv = _csv_text(
        ["turma_codigo", "disciplina"],
        [[t.get("codigo"), d] for t in turmas for d in (t.get("disciplinas") or [])],
    )
    alunos_csv = _csv_text(
        ["ra", "nome"],
        [[a.get("ra"), a.get("nome")]
         for t in turmas for a in (t.get("alunos") or [])],
    )
    matriculas_csv = _csv_text(
        ["turma_codigo", "ra", "nome"],
        [[t.get("codigo"), a.get("ra"), a.get("nome")]
         for t in turmas for a in (t.get("alunos") or [])],
    )
    return {
        "escola.csv": escola_csv,
        "professor.csv": professores_csv,
        "turmas.csv": turmas_csv,
        "disciplinas.csv": disciplinas_csv,
        "alunos.csv": alunos_csv,
        "matriculas.csv": matriculas_csv,
    }


def exportar_pacote_zip(workspace: dict[str, Any], caminho: str | Path | None = None) -> bytes:
    """Gera o .zip do pacote de cadastros e, opcionalmente, grava em disco."""
    dados = montar_pacote(workspace)
    erros = validar_pacote(dados)
    if erros:
        raise ValueError("Workspace inválido para exportação: " + "; ".join(erros))
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "tipo": TIPO,
        "gerado_em": dados["gerado_em"],
        "gerado_por": "prof_iseduc",
        "workspace_id": dados.get("workspace_id"),
        "ano_letivo": dados.get("ano_letivo"),
        "professor": dados.get("professor"),
        "escola": {"nome": (dados.get("escola") or {}).get("nome")},
        "resumo": dados.get("resumo"),
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        zf.writestr("cadastros.json", json.dumps(dados, ensure_ascii=False, indent=2))
        for nome, conteudo in gerar_csvs(dados).items():
            zf.writestr(nome, conteudo)
    data = buf.getvalue()
    if caminho:
        destino = Path(caminho)
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(data)
    return data


def ler_pacote(origem: str | Path | bytes | BinaryIO) -> dict[str, Any]:
    """Lê um .zip (cadastros.json) ou .json e valida o schema."""
    bruto: bytes
    if isinstance(origem, (bytes, bytearray)):
        bruto = bytes(origem)
    elif hasattr(origem, "read"):
        bruto = origem.read()
    else:
        bruto = Path(origem).read_bytes()

    if bruto[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(bruto)) as zf:
            nomes = zf.namelist()
            if "cadastros.json" not in nomes:
                raise ValueError("ZIP sem 'cadastros.json'.")
            dados = json.loads(zf.read("cadastros.json").decode("utf-8"))
    else:
        try:
            dados = json.loads(bruto.decode("utf-8-sig"))
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"Pacote ilegível: {exc}") from exc

    erros = validar_pacote(dados)
    if erros:
        raise ValueError("Pacote inválido: " + "; ".join(erros))
    return dados


def fundir_pacote_no_workspace(workspace: dict[str, Any], pacote: dict[str, Any]) -> dict[str, Any]:
    """Funde um pacote de cadastros num documento de workspace existente/novo.

    Regra: turmas existentes são atualizadas por código; disciplinas e alunos são
    unidos (aluno existente mantém o nome do pacote apenas se o nome atual vazio).
    Campos não presentes no pacote são preservados.
    """
    saida = json.loads(json.dumps(workspace))  # cópia profunda simples
    prof_in = pacote.get("professor") or {}
    prof = saida.setdefault("professor", {})
    if _s(prof_in.get("nome")):
        prof["nome"] = _s(prof_in.get("nome"))
    if _s(prof_in.get("ra")):
        prof["ra"] = _s(prof_in.get("ra"))
    if _s(prof_in.get("perfil")):
        prof["perfil"] = _s(prof_in.get("perfil"))

    escola_in = pacote.get("escola") or {}
    escola = saida.setdefault("escola", {})
    for campo in ("nome", "inep", "entidade_id", "gre", "telefone", "email", "endereco"):
        if _s(escola_in.get(campo)):
            escola[campo] = _s(escola_in.get(campo))

    if pacote.get("ano_letivo") not in (None, ""):
        saida["ano_letivo"] = pacote.get("ano_letivo")
    if pacote.get("portal"):
        portal = saida.setdefault("portal", {})
        portal.update({k: v for k, v in pacote["portal"].items() if v not in (None, "")})

    turmas_atuais = {str(t.get("codigo") or t.get("nome_portal") or ""): t
                     for t in (saida.get("turmas") or [])}
    for t_in in _turmas_normalizadas(pacote.get("turmas")):
        chave = str(t_in.get("codigo") or t_in.get("nome_portal"))
        t = turmas_atuais.get(chave)
        if t is None:
            t = {
                "codigo": t_in["codigo"],
                "nome_portal": t_in["portal_name"],
                "disciplinas": list(t_in["disciplinas"]),
                "alunos": [dict(a) for a in t_in["alunos"]],
            }
            saida.setdefault("turmas", []).append(t)
            turmas_atuais[chave] = t
            continue
        if t_in.get("portal_name") or t_in.get("nome"):
            t["nome_portal"] = t_in.get("portal_name") or t_in.get("nome")
        discs = []
        for d in list(t.get("disciplinas") or []) + list(t_in.get("disciplinas") or []):
            d = _s(d)
            if d and d not in discs:
                discs.append(d)
        t["disciplinas"] = sorted(discs)
        alunos = {str(a.get("ra")): a for a in (t.get("alunos") or [])}
        for a_in in t_in.get("alunos") or []:
            ra = str(a_in.get("ra"))
            if ra not in alunos or not _s((alunos[ra] or {}).get("nome")):
                alunos[ra] = {"ra": ra, "nome": a_in.get("nome")}
        t["alunos"] = sorted(alunos.values(), key=lambda a: (a.get("nome") or "", a.get("ra") or ""))

    saida["disciplinas"] = sorted({
        d for t in (saida.get("turmas") or []) for d in (t.get("disciplinas") or [])
    })
    saida["origem"] = _s(saida.get("origem")) or "importacao_pacote"
    saida["atualizado_em"] = agora_iso()
    return saida
