# -*- coding: utf-8 -*-
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import horario  # noqa: E402
from core import paths  # noqa: E402
from persistence import workspace_data as wdata  # noqa: E402


def test_derivar_horario_semanal():
    d1 = date(2026, 12, 7)
    d2 = date(2026, 12, 14)
    dia = horario.DIAS[d1.weekday()]
    ws = {"id": "ws", "turmas": []}
    regs = [
        {"data": d1.strftime("%d/%m/%Y"), "horario": "07:10 às 08:10", "turma_codigo": "309197",
         "disciplina": "DISC A", "status": "Aula confirmada"},
        {"data": d2.strftime("%d/%m/%Y"), "horario": "07:10 às 08:10", "turma_codigo": "309197",
         "disciplina": "DISC A", "status": "Aula confirmada"},
        {"data": d1.strftime("%d/%m/%Y"), "horario": "08:10 às 09:10", "turma_codigo": "309197",
         "disciplina": "DISC B", "status": "Aguarding confirmação"},
        {"data": d1.strftime("%d/%m/%Y"), "horario": "09:10 às 10:10", "turma_codigo": "309197",
         "disciplina": "DISC C", "status": "Aula Excluída Núcleo Gestor"},
    ]
    h = horario.derivar_horario_semanal(ws, regs)
    itens = h["itens"]
    assert len(itens) == 1
    assert itens[0]["dia_semana"] == dia
    assert itens[0]["horario"] == "07:10 - 08:10"
    assert itens[0]["ocorrencias"] == 2
    assert horario.sugerir_horarios(h, "309197", "DISC A", dia) == ["07:10 - 08:10"]
    assert horario.sugerir_horarios(h, "309197", "DISC A", "Domingo") == []


def test_salvar_carregar_horario(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(paths, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(paths, "WORKSPACES_DIR", tmp_path / "workspaces")
    monkeypatch.setattr(paths, "LOGS_DIR", tmp_path / "artifacts" / "logs")
    h = {"itens": [{"turma_codigo": "1", "disciplina": "D", "dia_semana": "Segunda",
                    "horario": "07:10 - 08:10", "ocorrencias": 1}]}
    wdata.salvar_horario_semanal("ws", h)
    lido = wdata.carregar_horario_semanal("ws")
    assert lido["itens"][0]["horario"] == "07:10 - 08:10"
    assert wdata.listar_resumo_dados("ws")["horario_itens"] == 1
