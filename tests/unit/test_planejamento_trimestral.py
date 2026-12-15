# -*- coding: utf-8 -*-
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import paths  # noqa: E402
from core import planejamento_trimestral as pt_core  # noqa: E402
from persistence import config_anual as ca  # noqa: E402
from persistence import planejamento as plan  # noqa: E402
from persistence import planejamento_trimestral as pt_store  # noqa: E402


def _ws():
    return {
        "id": "ws-tri",
        "nome": "Escola X · 2026 · PROF",
        "professor": {"nome": "PROF TESTE", "ra": "123"},
        "escola": {"nome": "ESCOLA TESTE"},
        "ano_letivo": 2026,
        "turmas": [{
            "codigo": "309197", "nome_portal": "3º ANO A",
            "disciplinas": ["LÓGICA DE PROGRAMAÇÃO"],
            "alunos": [
                {"ra": "RA1", "nome": "ALUNO A"},
                {"ra": "RA2", "nome": "ALUNO B"},
                {"ra": "RA3", "nome": "ALUNO C"},
            ],
        }],
    }


def _preparar_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(paths, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(paths, "WORKSPACES_DIR", tmp_path / "workspaces")
    monkeypatch.setattr(paths, "LOGS_DIR", tmp_path / "artifacts" / "logs")


def test_plano_frequencia_e_lista_configuravel(tmp_path, monkeypatch):
    _preparar_paths(tmp_path, monkeypatch)
    ws = _ws()
    wid = "ws-freq"
    cp = ca.carregar_config_pedagogica(wid)
    assert cp["frequencia_ativa"] is True
    assert len(ca.alunos_para_frequencia(ws, "309197", cp)) == 3
    cp["alunos_ignorados"] = {"309197": ["RA2"]}
    ca.salvar_config_pedagogica(wid, cp)
    ativos = ca.alunos_para_frequencia(ws, "309197", ca.carregar_config_pedagogica(wid))
    assert [a["ra"] for a in ativos] == ["RA1", "RA3"]

    p = plan.adicionar_plano(
        wid, turma_codigo="309197", disciplina="LÓGICA DE PROGRAMAÇÃO",
        numero_aula=1, data_planejada="2026-03-10", horario="07:10 - 08:10",
        conteudo="Variáveis e atribuições", frequencia={
            "faltas": [{"ra": "RA1", "nome": "ALUNO A"}],
            "total_alunos": 2, "presentes": 1,
        })
    assert p["frequencia"]["faltas"][0]["ra"] == "RA1"
    assert p["frequencia"]["presentes"] == 1
    plan.atualizar_frequencia(wid, p["id"], {
        "faltas": [{"ra": "RA3", "nome": "ALUNO C"}], "total_alunos": 2,
    })
    relido = plan.carregar_planos(wid)[0]
    assert relido["frequencia"]["faltas"][0]["ra"] == "RA3"
    assert relido["frequencia"]["presentes"] == 1


def test_planejamento_trimestral_monta_dados_e_html(tmp_path, monkeypatch):
    _preparar_paths(tmp_path, monkeypatch)
    ws = _ws()
    wid = "ws-tri"
    ementa = ca.obter_ementa(ca.carregar_ementas(wid), "LÓGICA DE PROGRAMAÇÃO")
    assert "Variáveis" in ementa.get("resumo", "")
    cal = ca.carregar_calendario(wid)
    assert cal["trimestres"]["1"]["inicio"] == "2026-02-19"

    plan.adicionar_plano(
        wid, turma_codigo="309197", disciplina="LÓGICA DE PROGRAMAÇÃO",
        numero_aula=1, data_planejada="2026-03-10", horario="07:10 - 08:10",
        conteudo="Variáveis", estrategia="Exposição dialogada",
        frequencia={"faltas": [{"ra": "RA1", "nome": "ALUNO A"}],
                    "total_alunos": 3, "presentes": 2},
    )
    plan.adicionar_plano(
        wid, turma_codigo="309197", disciplina="LÓGICA DE PROGRAMAÇÃO",
        numero_aula=2, data_planejada="2026-06-10", horario="07:10 - 08:10",
        conteudo="Fora do trimestre",
    )
    extras = pt_store.salvar_planejamento(wid, "309197", "LÓGICA DE PROGRAMAÇÃO", 1, {
        "metodologia": "Aulas práticas", "recursos": "Computadores",
    })
    assert pt_store.obter_planejamento(wid, "309197", "LÓGICA DE PROGRAMAÇÃO", 1)["metodologia"] == "Aulas práticas"
    plano_relido = plan.carregar_planos(wid)

    dados = pt_core.montar_dados(
        workspace=ws, turma=ws["turmas"][0], disciplina="LÓGICA DE PROGRAMAÇÃO",
        trimestre=1, calendario=cal, ementa=ementa, planos=plano_relido, extras=extras)
    assert dados["periodo"]["inicio"] == "2026-02-19"
    assert len(dados["planos"]) == 1
    assert dados["planos"][0]["numero_aula"] == 1
    assert dados["textos"]["metodologia"] == "Aulas práticas"
    assert "Variáveis" in dados["textos"]["objetivos"] or "raciocínio" in dados["textos"]["objetivos"].lower()
    html = pt_core.gerar_html_imprimivel(dados)
    assert "PLANEJAMENTO TRIMESTRAL" in html
    assert "LÓGICA DE PROGRAMAÇÃO" in html
    assert "ALUNO A" in html
    assert "window.print()" in html
    assert "Fora do trimestre" not in html
