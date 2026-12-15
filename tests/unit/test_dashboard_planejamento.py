# -*- coding: utf-8 -*-
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import consolidacao  # noqa: E402
from core import paths  # noqa: E402
from persistence import planejamento as plan  # noqa: E402


def _ws():
    return {
        "id": "2026-0814-111",
        "professor": {"nome": "PROF", "ra": "111"},
        "escola": {"nome": "ESCOLA"},
        "turmas": [
            {"codigo": "309197", "nome_portal": "TURMA A",
             "disciplinas": ["DISC A", "DISC B"], "alunos": []}
        ],
    }


def test_planejamento_crud(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(paths, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(paths, "WORKSPACES_DIR", tmp_path / "workspaces")
    monkeypatch.setattr(paths, "LOGS_DIR", tmp_path / "artifacts" / "logs")
    wid = "ws-teste"
    assert plan.carregar_planos(wid) == []
    p = plan.adicionar_plano(wid, turma_codigo="309197", disciplina="DISC A",
                             numero_aula=1, data_planejada="2026-12-16",
                             horario="07:10 - 08:10", conteudo="Aula 1")
    assert p["status"] == "pendente"
    assert len(plan.carregar_planos(wid)) == 1
    with pytest.raises(ValueError):
        plan.adicionar_plano(wid, turma_codigo="309197", disciplina="DISC A",
                             numero_aula=1, data_planejada="2026-12-17")
    plan.atualizar_status(wid, p["id"], "pronto")
    assert plan.carregar_planos(wid)[0]["status"] == "pronto"
    with pytest.raises(ValueError):
        plan.atualizar_status(wid, p["id"], "invalido")
    assert plan.remover_plano(wid, p["id"]) is True
    assert plan.carregar_planos(wid) == []


def test_consolidacao_calcula_faltantes():
    ws = _ws()
    aulas = [
        {"turma_codigo": "309197", "disciplina": "DISC A", "status": "Aula confirmada"},
        {"turma_codigo": "309197", "disciplina": "DISC A", "status": "Aula confirmada"},
        {"turma_codigo": "309197", "disciplina": "DISC A", "status": "Aguardando confirmação"},
        {"turma_codigo": "309197", "disciplina": "DISC A", "status": "Aula Excluída Núcleo Gestor"},
    ]
    planos = [
        {"turma_codigo": "309197", "disciplina": "DISC A", "numero_aula": 3, "status": "pendente"},
        {"turma_codigo": "309197", "disciplina": "DISC A", "numero_aula": 4, "status": "pronto"},
        {"turma_codigo": "309197", "disciplina": "DISC A", "numero_aula": 5, "status": "registrado"},
        {"turma_codigo": "309197", "disciplina": "DISC B", "numero_aula": 1, "status": "pendente"},
    ]
    linhas = consolidacao.calcular_consolidacao(ws, aulas, planos, carga_padrao=10)
    a = next(x for x in linhas if x["Disciplina"] == "DISC A")
    assert a["Registradas"] == 2
    assert a["Aguardando"] == 1
    assert a["Excluidas"] == 1
    assert a["Pendentes"] == 1
    assert a["Prontas"] == 1
    assert a["Planos registrados"] == 1
    assert a["Faltantes"] == 10 - 2 - 1 - 1
    b = next(x for x in linhas if x["Disciplina"] == "DISC B")
    assert b["Registradas"] == 0 and b["Pendentes"] == 1
    assert b["Faltantes"] == 9
