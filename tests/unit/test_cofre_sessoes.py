# -*- coding: utf-8 -*-
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import paths  # noqa: E402
from persistence import cofre, sessoes  # noqa: E402


class _FakeContext:
    def storage_state(self, path):
        Path(path).write_text(json.dumps({"cookies": [], "origins": []}), encoding="utf-8")


def test_chave_sessao_workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    ws = {"id": "2026-1-2", "professor": {"nome": "Prof Teste", "ra": "123456"}}
    chave = sessoes.chave_para_workspace(ws)
    assert chave == "123456"
    assert sessoes.existe_sessao(chave) is False
    assert sessoes.salvar_sessao(_FakeContext(), chave) is True
    assert sessoes.existe_sessao(chave) is True
    assert sessoes.remover_sessao(chave) is True
    assert sessoes.existe_sessao(chave) is False


def test_cofre_resumo_sem_credenciais(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    # Sem credenciais salvas (não grava nada)
    res = cofre.resumo_credenciais("chave-inexistente-teste")
    assert res["salvas"] is False
    assert cofre.obter_credenciais("chave-inexistente-teste") is None
    try:
        cofre.salvar_credenciais("chave-teste", "", "")
        assert False, "deveria exigir usuário/senha"
    except ValueError:
        pass
