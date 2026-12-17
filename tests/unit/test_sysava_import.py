# -*- coding: utf-8 -*-
import json
import sqlite3
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import paths  # noqa: E402
from core import sysava_import as si  # noqa: E402
from persistence import dados_sysava as ds_store  # noqa: E402
from persistence import grade_horaria as gh  # noqa: E402
from persistence import notas_locais as nl  # noqa: E402
from persistence import recuperacao as rec_store  # noqa: E402
from persistence import workspace_data as wdata  # noqa: E402
from persistence import workspaces as ws_store  # noqa: E402


def _preparar(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(paths, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(paths, "WORKSPACES_DIR", tmp_path / "workspaces")
    monkeypatch.setattr(paths, "LOGS_DIR", tmp_path / "artifacts" / "logs")
    monkeypatch.setattr(paths, "BACKUPS_DIR", tmp_path / "backups")
    monkeypatch.setattr(paths, "TROCA_DIR", tmp_path / "troca_sysava")
    paths.garantir_dirs()


def _workspace():
    return {
        "id": "ws-sys", "nome": "Escola Teste · 2026 · Prof",
        "professor": {"nome": "PROF", "ra": "1"}, "escola": {"nome": "ESC"},
        "ano_letivo": 2026,
        "turmas": [{
            "codigo": "309197", "nome_portal": "Turma I-A",
            "disciplinas": ["PROGRAMACAO ESTRUTURADA"],
            "alunos": [{"ra": "RA1", "nome": "ALUNO UM"}, {"ra": "RA2", "nome": "ALUNO DOIS"}],
        }],
    }


def _criar_sysava(pasta: Path):
    pasta.mkdir(parents=True, exist_ok=True)
    db = pasta / "escola_ativa.db"
    con = sqlite3.connect(str(db))
    con.execute("CREATE TABLE classes (id TEXT, name TEXT, code TEXT, official_name TEXT, portal_name TEXT)")
    con.execute("CREATE TABLE subjects (id TEXT, name TEXT)")
    con.execute("CREATE TABLE class_subjects (id TEXT, class_id TEXT, subject_id TEXT, is_active TEXT)")
    con.execute("INSERT INTO classes VALUES ('1','Turma I-A','309197','EMTPDES I-A','EMTPDES I-A')")
    con.execute("INSERT INTO subjects VALUES ('3','PROGRAMACAO ESTRUTURADA')")
    con.execute("INSERT INTO class_subjects VALUES ('1','1','3','1')")
    con.commit(); con.close()
    (pasta / "student_scores.json").write_text(json.dumps({
        "students_data": {
            "RA1": {"name": "ALUNO UM", "subjects": {
                "3": {"T1": {"N1": 8, "N2": 7, "N3": 9, "RPT": 8.5},
                      "T2": {"N1": 6, "N2": 5, "N3": 4},
                      "T3": {"N1": 10, "N2": 9, "N3": 8}}}},
            "RA2": {"name": "ALUNO DOIS", "subjects": {
                "3": {"T1": {"N1": 5, "N2": 5, "N3": 5}}}},
        }
    }, ensure_ascii=False), encoding="utf-8")
    (pasta / "student_attendance.json").write_text(json.dumps({
        "3": {"2026-03-10": {"RA1": "Falta", "RA2": "Presente"}}
    }), encoding="utf-8")
    (pasta / "aulas_coletadas.json").write_text(json.dumps([
        {"dataAula": "10/03/2026", "horario": "07:10 às 08:10", "turma": "Turma I-A",
         "componenteCurricular": "PROGRAMACAO ESTRUTURADA", "status": "Aula confirmada"},
        {"dataAula": "11/03/2026", "horario": "07:10 às 08:10", "turma": "Outra Turma",
         "componenteCurricular": "X", "status": "Aula confirmada"},
    ]), encoding="utf-8")
    (pasta / "grade_horaria.json").write_text(json.dumps({
        "Turma I-A": {"Segunda": {"07:10": "P.E.", "08:10": "Disc.Tec."},
                      "config_horarios": ["07:10", "08:10", "09:10"]}
    }), encoding="utf-8")


def test_importar_sysava_dry_run_e_aplicar(tmp_path, monkeypatch):
    _preparar(tmp_path, monkeypatch)
    ws = _workspace()
    ws_store.salvar_workspace(ws)
    pasta = tmp_path / "sysava"
    _criar_sysava(pasta)

    prev = si.importar(ws, pasta, aplicar=False)
    assert prev["ok"] and prev["partes"]["notas"]["alunos"] == 2
    assert prev["partes"]["frequencia"]["registros"] == 2
    assert prev["partes"]["aulas"]["novas"] == 1
    assert prev["partes"]["grade"]["slots"] == 2
    assert prev["partes"]["notas"]["recuperacoes"] == 1
    assert nl.obter_notas_local("ws-sys", "309197", "PROGRAMACAO ESTRUTURADA", 1) is None
    assert rec_store.obter_recuperacao_local("ws-sys", "309197", "PROGRAMACAO ESTRUTURADA", 1) is None
    assert wdata.carregar_aulas_registradas("ws-sys")["registros"] == []

    res = si.importar(ws, pasta, aplicar=True)
    assert res["ok"] and res["aplicado"]
    n1 = nl.obter_notas_local("ws-sys", "309197", "PROGRAMACAO ESTRUTURADA", 1)
    assert n1 and n1["rows"][0]["valores"] == {"NM1": "8.0", "NM2": "7.0", "NM3": "9.0"}
    assert nl.obter_notas_local("ws-sys", "309197", "PROGRAMACAO ESTRUTURADA", 2) is not None
    assert nl.obter_notas_local("ws-sys", "309197", "PROGRAMACAO ESTRUTURADA", 3) is not None
    rpt = rec_store.obter_recuperacao_local("ws-sys", "309197", "PROGRAMACAO ESTRUTURADA", 1)
    assert rpt and len(rpt["rows"]) == 1 and rpt["rows"][0]["ra"] == "RA1"
    assert float(rpt["rows"][0]["nota"]) == 8.5
    freq = ds_store.carregar_frequencia("ws-sys")
    assert freq["total"] == 2
    assert any(r["ra"] == "RA1" and r["status"] == "Falta" for r in freq["registros"])
    aulas = wdata.carregar_aulas_registradas("ws-sys")["registros"]
    assert len(aulas) == 1 and aulas[0]["turma_codigo"] == "309197"
    assert aulas[0]["horario"] == "07:10 - 08:10"
    cfg = gh.carregar_config("ws-sys", ws)
    assert cfg["turmas"]["309197"]["grade"]["Segunda"]["07:10"]["rotulo"] == "P.E."
    assert "09:10" in cfg["horarios"]
    assert any(r["nome"] == "P.E." for r in cfg["rotulos"])
    meta = ds_store.carregar_importacao_meta("ws-sys")
    assert meta.get("origem")


def test_localizar_arquivos_prioriza_canonico(tmp_path):
    raiz = tmp_path / "SysAva"
    (raiz / "apps" / "analise_notas" / "html").mkdir(parents=True)
    (raiz / "apps" / "api" / "plugins").mkdir(parents=True)
    (raiz / "data" / "repo" / "plugins").mkdir(parents=True)
    for sub in ("apps/analise_notas/html", "apps/api/plugins", "data/repo/plugins"):
        for nome in ("student_scores.json", "student_attendance.json",
                     "aulas_coletadas.json", "grade_horaria.json"):
            (raiz / sub / nome).write_text(
                json.dumps({"origem": sub if nome == "student_scores.json" else sub}),
                encoding="utf-8",
            )
    (raiz / "apps" / "api" / "plugins" / "escola_ativa.db").write_bytes(b"velho")
    (raiz / "data" / "escola_ativa.db").write_bytes(b"canonico")
    loc = si.localizar_arquivos(raiz)
    arqs = loc["arquivos"]
    assert "data" in str(arqs["scores"]) and "repo" in str(arqs["scores"])
    assert "data" in str(arqs["attendance"]) and "repo" in str(arqs["attendance"])
    assert "data" in str(arqs["aulas"]) and "repo" in str(arqs["aulas"])
    assert "data" in str(arqs["grade"]) and "repo" in str(arqs["grade"])
    assert str(arqs["db"]).endswith("data\\escola_ativa.db") or str(arqs["db"]).endswith("data/escola_ativa.db")


def test_importar_sysava_zip(tmp_path, monkeypatch):
    _preparar(tmp_path, monkeypatch)
    ws = _workspace()
    ws_store.salvar_workspace(ws)
    pasta = tmp_path / "sysava_zip"
    _criar_sysava(pasta)
    zpath = tmp_path / "backup.zip"
    with zipfile.ZipFile(zpath, "w") as zf:
        for f in pasta.iterdir():
            zf.write(f, f"plugins/{f.name}")
    res = si.importar(ws, zpath, aplicar=False)
    assert res["ok"] and res["partes"]["notas"]["alunos"] == 2
    assert res["partes"]["frequencia"]["registros"] == 2
