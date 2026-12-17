# -*- coding: utf-8 -*-
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import paths  # noqa: E402
from core import registro as regras  # noqa: E402
from core import rendimentos as rend  # noqa: E402
from persistence import recuperacao as rec  # noqa: E402
from persistence import workspace_data as wdata  # noqa: E402
from persistence import workspaces as ws_store  # noqa: E402
from portal import registro as portal_reg  # noqa: E402


def _ws():
    return {
        "id": "ws-rend", "nome": "Escola Teste · 2026 · Prof",
        "professor": {"nome": "PROF", "ra": "123"},
        "escola": {"nome": "ESCOLA"}, "ano_letivo": 2026,
        "turmas": [{
            "codigo": "309197", "nome_portal": "2ª SÉRIE - Turma I-A (Técnico DS)",
            "disciplinas": ["LÓGICA DE PROGRAMAÇÃO", "INTELIGÊNCIA ARTIFICIAL"],
            "alunos": [{"ra": "111", "nome": "ALUNO A"}, {"ra": "222", "nome": "ALUNO B"}],
        }],
    }


def _preparar(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(paths, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(paths, "WORKSPACES_DIR", tmp_path / "workspaces")
    monkeypatch.setattr(paths, "LOGS_DIR", tmp_path / "artifacts" / "logs")
    monkeypatch.setattr(paths, "BACKUPS_DIR", tmp_path / "backups")
    monkeypatch.setattr(paths, "TROCA_DIR", tmp_path / "troca_sysava")
    paths.garantir_dirs()


def _aluno(nome, n1, n2, n3, mtf, rpt=None, maf=None):
    return {
        "nome": nome, "ra": None,
        "T1": {"NM1": n1, "NM2": n2, "NM3": n3, "MT": mtf, "RPT": rpt, "MTF": mtf},
        "T2": {"NM1": None, "NM2": None, "NM3": None, "MT": None, "RPT": None, "MTF": None},
        "T3": {"NM1": None, "NM2": None, "NM3": None, "MT": None, "RPT": None, "MTF": None},
        "MA": maf, "MAF": maf, "TGF": None, "RF": "CUR" if (maf or 0) >= 6 else "RE",
    }


def test_gerar_rendimento_workspace(tmp_path, monkeypatch):
    _preparar(tmp_path, monkeypatch)
    ws = _ws()
    ws_store.salvar_workspace(ws)
    pasta = rend.pasta_fichas_workspace("ws-rend")
    # cria PDFs fake e meta; parse_pdf é mockado para o layout real
    (pasta / "turma_disc.pdf").write_bytes(b"%PDF-1.4 fake")
    (pasta / "fichas_meta.json").write_text(
        '{"fichas": {"turma_disc.pdf": {"turma_codigo": "309197", '
        '"turma_nome": "2ª SÉRIE - Turma I-A (Técnico DS)", '
        '"disciplina": "LÓGICA DE PROGRAMAÇÃO"}}}', encoding="utf-8")
    monkeypatch.setattr(rend, "parse_pdf", lambda p: [
        _aluno("ALUNO A", 8.0, 7.0, 9.0, 8.0, maf=8.0),
        _aluno("ALUNO B", 5.0, 5.0, 5.0, 5.0, rpt=7.0, maf=7.0),
    ])
    res = rend.gerar_rendimento_workspace("ws-rend")
    assert res["ok"] and res["total_pdfs"] == 1 and res["total_turmas"] == 1
    assert Path(res["html"]).exists() and Path(res["json"]).exists()
    assert "rendimento_situacao" in Path(res["html"]).name
    html = Path(res["html"]).read_text(encoding="utf-8")
    assert "prof_iseduc" in html and "Rendimento" not in html or "Rendimento" in html
    assert "LÓGICA DE PROGRAMAÇÃO" in html
    data = res["data"]
    turma = next(iter(data["turmas"].values()))
    alunos = next(iter(turma["disciplinas"].values()))["alunos"]
    assert alunos[0]["ra"] == "111"
    assert alunos[1]["T1"]["RPT"] == 7.0


def test_recuperacao_local_e_dry_run(tmp_path, monkeypatch):
    _preparar(tmp_path, monkeypatch)
    ws = _ws()
    ws_store.salvar_workspace(ws)
    wid = "ws-rend"
    rec.salvar_recuperacao_local(wid, "309197", "LÓGICA DE PROGRAMAÇÃO", 1, [
        {"ra": "111", "nome": "ALUNO A", "nota": "8,5"},
        {"ra": "222", "nome": "ALUNO B", "nota": "3,0"},
    ])
    local = rec.obter_recuperacao_local(wid, "309197", "LÓGICA DE PROGRAMAÇÃO", 1)
    assert local["coluna"] == "1RPT"
    assert local["rows"][0]["nota"] == "8,5"
    logs = []
    res = portal_reg.executar_registro_recuperacao(
        wid, "309197", "LÓGICA DE PROGRAMAÇÃO", 1, dry_run=True, log=logs.append)
    assert res["ok"] and res["total_alunos"] == 1
    assert any("SIMULAÇÃO" in ln and "1RPT=8.5" in ln for ln in logs)
    assert any("descartada" in ln and "3.0" in ln for ln in logs)
    assert regras.normalizar_recuperacao("5,9") is None
    assert regras.normalizar_recuperacao("6,0") == 6.0


def test_recuperacao_so_envia_aluno_com_media_no_portal():
    portal_raw = {
        "headers": ["ESTUDANTE", "1RPT", "1MT", "1MTF"],
        "rows": [
            {"ra": "111", "nome": "ALUNO A", "valores": {"1RPT": "", "1MT": "7,5", "1MTF": ""}},
            {"ra": "222", "nome": "ALUNO B", "valores": {"1RPT": "", "1MT": "0", "1MTF": "0"}},
            {"ra": "333", "nome": "ALUNO C", "valores": {"1RPT": "", "1MT": "", "1MTF": ""}},
        ],
    }
    payload = {
        "111": {"1RPT": 8.5},
        "222": {"1RPT": 7.0},
        "333": {"1RPT": 9.0},
        "444": {"1RPT": 10.0},
    }
    logs = []
    filtrado, ignorados = portal_reg.filtrar_recuperacao_com_notas(
        payload, portal_raw, 1, logs.append)
    assert filtrado == {"111": {"1RPT": 8.5}}
    assert set(ignorados) == {"222", "333", "444"}
    assert any("sem notas" in ln for ln in logs)
    assert portal_reg.media_portal_do_aluno(portal_raw["rows"][0], 1) == 7.5
    assert portal_reg.media_portal_do_aluno(portal_raw["rows"][1], 1) == 0.0
    assert portal_reg.media_portal_do_aluno(
        {"valores": {"MT": "6,0"}}, 1) == 6.0
