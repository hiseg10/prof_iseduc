# -*- coding: utf-8 -*-
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import backup as backup_mod  # noqa: E402
from core import paths  # noqa: E402
from persistence import workspace_data as wdata  # noqa: E402
from persistence import workspaces as ws_store  # noqa: E402


def _preparar_ws(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(paths, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(paths, "WORKSPACES_DIR", tmp_path / "workspaces")
    monkeypatch.setattr(paths, "LOGS_DIR", tmp_path / "artifacts" / "logs")
    monkeypatch.setattr(paths, "PROJECT_ROOT", tmp_path)
    doc = ws_store.montar_workspace(
        professor={"nome": "PROF", "ra": "123"},
        escola={"nome": "ESCOLA", "inep": "22139923", "entidade_id": "541"},
        ano_letivo=2026,
        turmas=[{"codigo": "309197", "nome_portal": "TURMA A",
                 "disciplinas": ["DISC A"],
                 "alunos": [{"ra": "1", "nome": "ALUNO A"}]}],
    )
    ws_store.salvar_workspace(doc)
    return doc


def test_salvar_carregar_aulas_e_notas(tmp_path, monkeypatch):
    doc = _preparar_ws(tmp_path, monkeypatch)
    wid = doc["id"]
    wdata.salvar_aulas_registradas(wid, [
        {"data": "07/12/2026", "horario": "07:10 às 08:10", "status": "Aula confirmada",
         "turma_codigo": "309197", "disciplina": "DISC A"}
    ], {"cards": 1})
    a = wdata.carregar_aulas_registradas(wid)
    assert a["total"] == 1
    assert a["registros"][0]["status"] == "Aula confirmada"

    wdata.salvar_notas_portal(wid, "309197", "DISC A", 3,
                              {"headers": ["ESTUDANTE", "NM1"],
                               "rows": [{"ra": "1", "nome": "ALUNO A", "valores": {"NM1": "8"}}]})
    n = wdata.obter_notas_portal(wid, "309197", "DISC A", 3)
    assert n["dados"]["rows"][0]["valores"]["NM1"] == "8"
    assert wdata.listar_resumo_dados(wid)["aulas_coletadas"] == 1
    assert wdata.listar_resumo_dados(wid)["notas_coletas"] == 1


def test_backup_final_ano(tmp_path, monkeypatch):
    doc = _preparar_ws(tmp_path, monkeypatch)
    wid = doc["id"]
    wdata.salvar_aulas_registradas(wid, [{"data": "x"}], {})
    # cria segredo que nunca deve entrar no backup
    (paths.WORKSPACES_DIR / wid / ".env").write_text("SEGREDO=1", encoding="utf-8")
    res = backup_mod.gerar_backup(wid)
    assert res["nome"].startswith("backup_prof_iseduc_")
    assert Path(res["caminho"]).exists()
    with zipfile.ZipFile(__import__("io").BytesIO(res["bytes"])) as zf:
        nomes = zf.namelist()
        assert "manifest.json" in nomes
        assert any(n.endswith("workspace.json") for n in nomes)
        assert any(n.endswith("aulas_registradas.json") for n in nomes)
        assert not any(n.endswith(".env") for n in nomes)
    assert backup_mod.listar_backups()
