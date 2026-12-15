# -*- coding: utf-8 -*-
import io
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import cadastros as cad  # noqa: E402


def _workspace():
    return {
        "id": "2026-22139923-89776542387",
        "ano_letivo": 2026,
        "professor": {"nome": "PROFESSOR TESTE", "ra": "89776542387", "perfil": "Professor(a)"},
        "escola": {"nome": "ESCOLA TESTE", "inep": "22139923", "entidade_id": "541",
                   "gre": "21", "telefone": "", "email": "", "endereco": ""},
        "portal": {"idEntidade": "541"},
        "turmas": [
            {
                "codigo": "309197",
                "nome_portal": "TURMA A",
                "disciplinas": ["DISC B", "DISC A", "DISC A"],
                "alunos": [
                    {"ra": "2", "nome": "ALUNO B"},
                    {"ra": "1", "nome": "ALUNO A"},
                ],
            }
        ],
    }


def test_montar_e_validar_pacote():
    pacote = cad.montar_pacote(_workspace())
    assert pacote["tipo"] == cad.TIPO
    assert pacote["schema_version"] == 1
    assert pacote["escola"]["nome"] == "ESCOLA TESTE"
    assert pacote["professor"]["ra"] == "89776542387"
    assert pacote["disciplinas"] == ["DISC A", "DISC B"]
    assert pacote["resumo"] == {"turmas": 1, "disciplinas": 2, "alunos": 2}
    assert cad.validar_pacote(pacote) == []


def test_validar_pacote_erros():
    assert cad.validar_pacote({})
    erros = cad.validar_pacote({
        "tipo": cad.TIPO, "schema_version": 1,
        "escola": {"nome": ""}, "turmas": [],
    })
    assert any("escola.nome" in e for e in erros)
    assert any("turmas" in e for e in erros)


def test_zip_roundtrip_e_csvs():
    pacote = cad.montar_pacote(_workspace())
    data = cad.exportar_pacote_zip(_workspace())
    assert data[:2] == b"PK"
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        nomes = set(zf.namelist())
        assert {"manifest.json", "cadastros.json", "escola.csv", "turmas.csv",
                "disciplinas.csv", "alunos.csv", "matriculas.csv"} <= nomes
    lido = cad.ler_pacote(data)
    assert lido["turmas"][0]["codigo"] == "309197"
    assert cad.ler_pacote(json.dumps(pacote).encode("utf-8"))["resumo"]["alunos"] == 2


def test_fundir_pacote_no_workspace():
    ws = _workspace()
    pacote = {
        "tipo": cad.TIPO, "schema_version": 1, "ano_letivo": 2026,
        "professor": {"nome": "PROFESSOR TESTE", "ra": "89776542387"},
        "escola": {"nome": "ESCOLA TESTE", "inep": "22139923", "gre": "99"},
        "turmas": [
            {
                "codigo": "309197", "nome": "TURMA A", "portal_name": "TURMA A",
                "disciplinas": ["DISC C"],
                "alunos": [{"ra": "1", "nome": "ALUNO A"}, {"ra": "3", "nome": "ALUNO C"}],
            },
            {
                "codigo": "314114", "nome": "TURMA B", "portal_name": "TURMA B",
                "disciplinas": ["DISC D"],
                "alunos": [{"ra": "4", "nome": "ALUNO D"}],
            },
        ],
    }
    res = cad.fundir_pacote_no_workspace(ws, pacote)
    assert res["escola"]["gre"] == "99"
    assert len(res["turmas"]) == 2
    t = next(t for t in res["turmas"] if t["codigo"] == "309197")
    assert t["disciplinas"] == ["DISC A", "DISC B", "DISC C"]
    assert sorted(a["ra"] for a in t["alunos"]) == ["1", "2", "3"]
