# -*- coding: utf-8 -*-
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import paths  # noqa: E402
from persistence import workspaces as ws  # noqa: E402


def test_gerar_workspace_id_estavel():
    a = ws.gerar_workspace_id(2026, "22139923", "541", "89776542387")
    b = ws.gerar_workspace_id("2026", "22139923", "541", "89776542387")
    assert a == b
    assert a == "2026-22139923-89776542387"


def test_gerar_workspace_id_fallback_entidade():
    assert ws.gerar_workspace_id(2026, "", "541", "123") == "2026-541-123"


def test_montar_e_salvar_workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(paths, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(paths, "WORKSPACES_DIR", tmp_path / "workspaces")
    monkeypatch.setattr(paths, "LOGS_DIR", tmp_path / "artifacts" / "logs")

    doc = ws.montar_workspace(
        professor={"nome": "PROFESSOR TESTE", "ra": "12345678901", "perfil": "Professor(a)"},
        escola={"nome": "ESCOLA TESTE", "inep": "22139923", "entidade_id": "541"},
        ano_letivo=2026,
        portal={"idEntidade": "541"},
        turmas=[
            {
                "codigo": "309197",
                "nome_portal": "TURMA A",
                "disciplinas": ["DISC B", "DISC A", "DISC A"],
                "alunos": [
                    {"ra": "2", "nome": "ALUNO B"},
                    {"ra": "1", "nome": "ALUNO A"},
                    {"ra": "1", "nome": "ALUNO A"},
                ],
            }
        ],
    )
    salvo = ws.salvar_workspace(doc)
    assert salvo["id"] == "2026-22139923-12345678901"
    assert salvo["disciplinas"] == ["DISC A", "DISC B"]
    assert [a["ra"] for a in salvo["turmas"][0]["alunos"]] == ["1", "2"]

    lista = ws.listar_workspaces()
    assert len(lista) == 1
    assert lista[0]["escola"]["nome"] == "ESCOLA TESTE"
    assert ws.carregar_workspace(salvo["id"])["professor"]["nome"] == "PROFESSOR TESTE"
    assert ws.remover_workspace(salvo["id"]) is True
    assert ws.listar_workspaces() == []
