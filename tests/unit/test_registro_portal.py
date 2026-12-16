# -*- coding: utf-8 -*-
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import paths  # noqa: E402
from core import registro as regras  # noqa: E402
from persistence import notas_locais as nl  # noqa: E402
from persistence import planejamento as plan  # noqa: E402
from persistence import workspaces as ws_store  # noqa: E402
from portal import registro as portal_reg  # noqa: E402


def _preparar(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(paths, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(paths, "WORKSPACES_DIR", tmp_path / "workspaces")
    monkeypatch.setattr(paths, "LOGS_DIR", tmp_path / "artifacts" / "logs")
    monkeypatch.setattr(paths, "BACKUPS_DIR", tmp_path / "backups")
    monkeypatch.setattr(paths, "TROCA_DIR", tmp_path / "troca_sysava")
    paths.garantir_dirs()


def _workspace(tmp_path, monkeypatch, wid="ws-reg"):
    _preparar(tmp_path, monkeypatch)
    doc = {
        "id": wid, "nome": "Escola Teste · 2026 · Prof",
        "professor": {"nome": "PROF TESTE", "ra": "123"},
        "escola": {"nome": "ESCOLA TESTE"}, "ano_letivo": 2026,
        "turmas": [{
            "codigo": "309197", "nome_portal": "3º ANO A",
            "disciplinas": ["LÓGICA DE PROGRAMAÇÃO"],
            "alunos": [{"ra": "111", "nome": "ALUNO A"}, {"ra": "222", "nome": "ALUNO B"}],
        }],
    }
    ws_store.salvar_workspace(doc)
    return doc


def test_match_horario_e_normalizacao_nota():
    opts = ["07:10 - 08:00", "08:00 - 08:50", "09:00 - 09:50"]
    assert regras.match_horario_portal("07:10 - 08:10", opts) == "07:10 - 08:00"
    assert regras.match_horario_portal("09:00", opts) == "09:00 - 09:50"
    assert regras.match_horario_portal("10:00 - 11:00", opts) is None
    assert regras.normalizar_nota("8,5") == 8.5
    assert regras.normalizar_nota(0) == 0.0
    assert regras.normalizar_nota("11") is None
    assert regras.normalizar_nota("abc") is None
    assert regras.formatar_data_br("2026-03-10") == "10/03/2026"
    assert regras.formatar_data_br("10/03/2026") == "10/03/2026"


def test_selecionar_planos_e_payload_notas():
    planos = [
        {"id": "p1", "status": "pronto", "turma_codigo": "309197",
         "disciplina": "DISC", "numero_aula": 1, "data_planejada": "2026-03-10",
         "horario": "07:10 - 08:10", "conteudo": "Tema 1", "estrategia": "",
         "frequencia": {"faltas": [{"ra": "111", "nome": "ALUNO A"}]}},
        {"id": "p2", "status": "registrado", "turma_codigo": "309197",
         "disciplina": "DISC", "data_planejada": "2026-03-11",
         "horario": "07:10 - 08:10", "conteudo": "Tema 2"},
        {"id": "p3", "status": "pendente", "turma_codigo": "309197",
         "disciplina": "DISC", "data_planejada": "2026-03-12",
         "horario": "07:10 - 08:10", "conteudo": ""},
    ]
    eleg, ign = regras.selecionar_planos_para_registro(planos)
    assert [p["plano_id"] for p in eleg] == ["p1"]
    assert eleg[0]["estrategia"] == "Aula expositiva e dialogada"
    assert eleg[0]["faltas"][0]["ra"] == "111"
    assert any(i["id"] == "p2" for i in ign)
    assert any(i["id"] == "p3" and "conteúdo" in i["motivo"] for i in ign)

    payload, avisos = regras.preparar_payload_notas([
        {"ra": "111", "valores": {"NM1": "8,5", "NM2": "", "NM3": "0"}},
        {"ra": "222", "valores": {"NM1": "12", "NM2": "7"}},
    ], ["NM1", "NM2", "NM3"])
    assert payload["111"] == {"NM1": 8.5, "NM3": 0.0}
    assert payload["222"] == {"NM2": 7.0}
    assert any(a["ra"] == "222" and a["coluna"] == "NM1" for a in avisos)

    div, total = regras.comparar_notas(
        {"111": {"NM1": 8.5, "NM2": 7.0}},
        {"111": {"NM1": 8.5, "NM2": 6.0}}, ["NM1", "NM2"])
    assert total == 1 and "NM2" in div["111"]


def test_notas_locais_crud(tmp_path, monkeypatch):
    _preparar(tmp_path, monkeypatch)
    wid = "ws-local"
    assert nl.obter_notas_local(wid, "309197", "DISC", 1) is None
    saved = nl.salvar_notas_local(wid, "309197", "DISC", 1, [
        {"ra": "111", "nome": "A", "valores": {"NM1": "8,5", "NM2": "", "NM3": 0}},
    ], ["NM1", "NM2", "NM3"])
    assert saved["rows"][0]["valores"]["NM1"] == "8,5"
    lido = nl.obter_notas_local(wid, "309197", "DISC", 1)
    assert lido["rows"][0]["ra"] == "111"


def test_registro_dry_run_aulas_e_notas(tmp_path, monkeypatch):
    wid = "ws-reg"
    _workspace(tmp_path, monkeypatch, wid)
    plan.adicionar_plano(
        wid, turma_codigo="309197", disciplina="LÓGICA DE PROGRAMAÇÃO",
        numero_aula=1, data_planejada="2026-03-10", horario="07:10 - 08:10",
        conteudo="Variáveis", estrategia="Aula prática", status="pronto",
        frequencia={"faltas": [{"ra": "111", "nome": "ALUNO A"}],
                    "total_alunos": 2, "presentes": 1})
    logs = []
    res = portal_reg.executar_registro_aulas(wid, dry_run=True, log=logs.append)
    assert res["ok"] and res["simulados"] == 1
    assert any("SIMULAÇÃO" in ln for ln in logs)
    assert plan.carregar_planos(wid)[0]["status"] == "pronto"
    assert plan.marcar_registrado(wid, plan.carregar_planos(wid)[0]["id"], "teste")["status"] == "registrado"

    nl.salvar_notas_local(wid, "309197", "LÓGICA DE PROGRAMAÇÃO", 1, [
        {"ra": "111", "nome": "ALUNO A", "valores": {"NM1": "8,5", "NM2": "7", "NM3": ""}},
        {"ra": "222", "nome": "ALUNO B", "valores": {"NM1": "0", "NM2": "6,0", "NM3": "9"}},
    ], ["NM1", "NM2", "NM3"])
    logs2 = []
    res2 = portal_reg.executar_registro_notas(
        wid, "309197", "LÓGICA DE PROGRAMAÇÃO", 1, ["NM1", "NM2", "NM3"],
        dry_run=True, log=logs2.append)
    assert res2["ok"] and res2["total_alunos"] == 2
    assert res2["celulas"] == 5
    assert any("SIMULAÇÃO" in ln for ln in logs2)
