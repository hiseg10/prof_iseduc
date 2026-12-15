# -*- coding: utf-8 -*-
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import paths  # noqa: E402
from core import pdf_planejamento as pp  # noqa: E402
from persistence import config_anual as ca  # noqa: E402


TEXTO_CALENDARIO = """
CALENDÁRIO ESCOLAR 2026
Início do ano letivo: 19/02/2026
Término do ano letivo: 17/12/2026
1º Trimestre: 19/02/2026 a 22/05/2026
2º Trimestre: 25/05/2026 a 04/09/2026
3º Trimestre: 08/09/2026 a 17/12/2026
Feriado: 03/04/2026 Paixão de Cristo
Sábado letivo: 07/03/2026 - horário de segunda-feira
"""

TEXTO_EMENTA = """
PENSAMENTO COMPUTACIONAL II
EMENTA
Estudo de algoritmos, lógica de programação e resolução de problemas.
OBJETIVOS
Compreender algoritmos e estruturas de dados.
CONTEÚDOS
Variáveis, condicionais, repetição, vetores e matrizes.
AVALIAÇÃO
Prova prática e projeto.
1º TRIMESTRE
Introdução e algoritmos básicos.
2º TRIMESTRE
Estruturas de controle e funções.
3º TRIMESTRE
Projeto integrador.
"""


def test_extrair_calendario_do_texto():
    cal = pp.extrair_calendario(TEXTO_CALENDARIO, ano_ref=2026)
    assert cal["inicio"] == "2026-02-19"
    assert cal["fim"] == "2026-12-17"
    assert cal["trimestres"]["1"]["inicio"] == "2026-02-19"
    assert cal["trimestres"]["1"]["fim"] == "2026-05-22"
    assert cal["trimestres"]["2"]["inicio"] == "2026-05-25"
    assert any(f["data"] == "2026-04-03" for f in cal["feriados"])
    assert any(s["data"] == "2026-03-07" for s in cal["sabados_letivos"])


TEXTO_CALENDARIO_SEDUC = """
CALENDÁRIO PEDAGÓGICO 2026 - INÍCIO_19/02
FEVEREIRO FEVEREIRO
Dom Seg Ter Qua Qui Sex Sab 09 a 13 Planejamento Pedagógico
15 16 17 18 19 20 21 16 a 18 Feriados
7 dias letivos
ABRIL ABRIL
Dom Seg Ter Qua Qui Sex Sab 02, 03 e 21 Feriados
11 Sábado Letivo
20 dias letivos
SETEMBRO SETEMBRO
1 2 3 4 5 6 7 7 Feriado
23 dias letivos 12 e 26 Sábados Letivos
1º Trimestre 19/02 a 22/05 67 DIAS LETIVOS Até 27/05
2º Trimestre 25/05 a 04/09 64 DIAS LETIVOS Até 07/09/2026
3º Trimestre 08/09 a 11/12 69 DIAS LETIVOS Até 17/12/2026
"""


def test_extrair_calendario_layout_seduc():
    cal = pp.extrair_calendario(TEXTO_CALENDARIO_SEDUC, 2026)
    assert cal["inicio"] == "2026-02-19"
    assert cal["fim"] == "2026-12-17"
    assert cal["trimestres"]["1"] == {
        "inicio": "2026-02-19", "fim": "2026-05-22",
        "limite_iseduc": "2026-05-27", "dias_letivos": 67,
    }
    assert cal["trimestres"]["2"]["dias_letivos"] == 64
    assert cal["trimestres"]["3"]["limite_iseduc"] == "2026-12-17"
    fer = [f["data"] for f in cal["feriados"]]
    assert fer == ["2026-02-16", "2026-02-17", "2026-02-18",
                   "2026-04-02", "2026-04-03", "2026-04-21", "2026-09-07"]
    sab = [s["data"] for s in cal["sabados_letivos"]]
    assert sab == ["2026-04-11", "2026-09-12", "2026-09-26"]


def test_extrair_campos_ementa():
    campos = pp.extrair_campos_ementa(TEXTO_EMENTA)
    assert "algoritmos" in campos["resumo"].lower()
    assert "Compreender" in campos["objetivos"]
    assert "Variáveis" in campos["conteudos"]
    assert "Prova" in campos["avaliacao"]
    assert set(campos["trimestres"].keys()) == {"1", "2", "3"}
    assert "algoritmos básicos" in campos["trimestres"]["1"]


TEXTO_EMENTA_CURSO = """
CURRÍCULO 2024: 1ª, 2ª, 3ª(séries)
EMENTA DAS UNIDADES CURRICULARES
Componente curricular: TECNOLOGIAS E AMBIENTES VIRTUAIS DA
APRENDIZAGEM
Série: 1ª Carga Horária: 40h
EMENTA:
1.Origem, conceitos e significados da EAD;
2. Ambiente Virtual de Aprendizagem na Plataforma Moodle.
COMPETÊNCIAS
• Compreender o conceito de EAD como modalidade de ensino;
HABILIDADES
• Conhecer a plataforma Moodle e seus recursos.
Referências Bibliográficas Básica:
SILVA, R. S. Ambientes virtuais online. São Paulo: Novatec, 2015.
Componente curricular: LÓGICA DE PROGRAMAÇÃO
Série: 2ª Carga Horária: 80h
EMENTA:
1. Variáveis e atribuições;
2. Estruturas lógicas.
COMPETÊNCIAS
• Desenvolver o raciocínio lógico.
HABILIDADES
• Empregar operadores aritméticos.
Referências Bibliográficas Complementar
MANZANO, J. A. Algoritmos. São Paulo: Érica, 2011.
"""


def test_extrair_componentes_curriculares_e_ementa_curso():
    comps = pp.extrair_componentes_curriculares(TEXTO_EMENTA_CURSO)
    assert list(comps.keys()) == [
        "TECNOLOGIAS E AMBIENTES VIRTUAIS DA APRENDIZAGEM",
        "LÓGICA DE PROGRAMAÇÃO",
    ]
    seg = pp.segmentar_por_disciplina(TEXTO_EMENTA_CURSO, None, "ementa.pdf")
    assert set(seg.keys()) == set(comps.keys())
    campos = pp.extrair_campos_ementa(seg["TECNOLOGIAS E AMBIENTES VIRTUAIS DA APRENDIZAGEM"])
    assert campos["serie"] == "1ª"
    assert campos["carga_horaria"] == "40h"
    assert "Origem, conceitos" in campos["resumo"]
    assert "Plataforma Moodle" in campos["resumo"]
    assert "COMPETÊNCIAS" in campos["objetivos"]
    assert "HABILIDADES" in campos["objetivos"]
    assert "modalidade de ensino" in campos["competencias"]
    assert "plataforma Moodle" in campos["habilidades"]
    assert "Novatec" in campos["referencias"]
    cam2 = pp.extrair_campos_ementa(seg["LÓGICA DE PROGRAMAÇÃO"])
    assert cam2["serie"] == "2ª" and cam2["carga_horaria"] == "80h"
    assert "Variáveis e atribuições" in cam2["resumo"]
    assert "Érica" in cam2["referencias"]


def test_segmentar_por_disciplina():
    seg = pp.segmentar_por_disciplina(
        TEXTO_EMENTA, ["PENSAMENTO COMPUTACIONAL II", "MANUTENÇÃO DE SISTEMAS"],
        nome_arquivo="ementas.pdf")
    assert "PENSAMENTO COMPUTACIONAL II" in seg
    seg2 = pp.segmentar_por_disciplina(
        TEXTO_EMENTA, ["PENSAMENTO COMPUTACIONAL II"], nome_arquivo="Pensamento Computacional II.pdf")
    assert list(seg2.keys()) == ["PENSAMENTO COMPUTACIONAL II"]


def test_config_anual_calendario_horarios_ementas(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(paths, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(paths, "WORKSPACES_DIR", tmp_path / "workspaces")
    monkeypatch.setattr(paths, "LOGS_DIR", tmp_path / "artifacts" / "logs")
    wid = "ws-config"
    cal = pp.extrair_calendario(TEXTO_CALENDARIO, 2026)
    ca.fundir_calendario(wid, cal)
    lido = ca.carregar_calendario(wid)
    assert lido["inicio"] == "2026-02-19"
    assert lido["trimestres"]["3"]["fim"] == "2026-12-17"

    campos = pp.extrair_campos_ementa(TEXTO_EMENTA)
    ca.fundir_ementas(wid, {"PENSAMENTO COMPUTACIONAL II": campos}, ["e.pdf"])
    em = ca.carregar_ementas(wid)
    assert "PENSAMENTO COMPUTACIONAL II" in em["disciplinas"]
    assert em["fontes"] == ["e.pdf"]

    hor = ca.salvar_horarios(wid, [
        {"inicio": "07:10", "fim": "08:10", "tipo": "Aula", "descricao": "1ª aula"},
        {"inicio": "09:10", "fim": "09:30", "tipo": "Intervalo", "descricao": "Recreio"},
    ], workspace={"id": wid, "turmas": []})
    assert len(hor) == 2
    assert ca.carregar_horarios(wid)[0]["inicio"] == "07:10"
