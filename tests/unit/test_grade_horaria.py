# -*- coding: utf-8 -*-
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import paths  # noqa: E402
from persistence import grade_horaria as gh  # noqa: E402
from persistence import workspace_data as wdata  # noqa: E402


def _ws():
    return {
        "id": "2026-0814-111",
        "professor": {"nome": "PROF", "ra": "111"},
        "escola": {"nome": "ESCOLA"},
        "turmas": [
            {"codigo": "309197", "nome_portal": "TURMA A",
             "disciplinas": ["PENSAMENTO COMPUTACIONAL II", "MANUTENÇÃO DE SISTEMAS"],
             "alunos": []}
        ],
    }


def test_tipos_rotulos_grade_e_horario(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(paths, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(paths, "WORKSPACES_DIR", tmp_path / "workspaces")
    monkeypatch.setattr(paths, "LOGS_DIR", tmp_path / "artifacts" / "logs")
    ws = _ws()
    wid = "ws-horario"
    cfg = gh.carregar_config(wid, ws)
    assert cfg["tipos_disciplinas"]["PENSAMENTO COMPUTACIONAL II"] == "anual"
    assert cfg["tipos_disciplinas"]["MANUTENÇÃO DE SISTEMAS"] == "mensal"

    gh.adicionar_ou_editar_rotulo(cfg, "Disc.Tec.", "mensal")
    gh.adicionar_ou_editar_rotulo(cfg, "P.C.II", "anual")
    grade = cfg["turmas"]["309197"]["grade"]
    grade["Segunda"]["07:10"] = {"rotulo": "P.C.II", "disciplina": ""}
    grade["Segunda"]["08:10"] = {"rotulo": "Disc.Tec.", "disciplina": ""}
    grade["Terça"]["07:10"] = {"rotulo": "Disc.Tec.", "disciplina": ""}

    n = gh.preencher_rotulos_com_disciplina(cfg, "309197", ["Disc.Tec."], "MANUTENÇÃO DE SISTEMAS")
    assert n == 2
    itens = gh.gerar_itens_horario(cfg)
    assert len(itens) == 3
    manut = [i for i in itens if i["disciplina"] == "MANUTENÇÃO DE SISTEMAS"]
    assert len(manut) == 2
    assert all(i["tipo_carga"] == "mensal" for i in manut)
    pc = next(i for i in itens if i["disciplina"] == "P.C.II")
    assert pc["tipo_carga"] == "anual"
    assert pc["horario"] == "07:10 - 08:10"

    gh.salvar_config(wid, cfg)
    salvo = wdata.carregar_horario_semanal(wid)
    assert salvo["fonte"] == "settings" and salvo["manual"] is True
    assert len(salvo["itens"]) == 3
