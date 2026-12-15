# -*- coding: utf-8 -*-
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import paths  # noqa: E402
from persistence import usuarios as us  # noqa: E402


def _tmp_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(paths, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(paths, "WORKSPACES_DIR", tmp_path / "workspaces")
    monkeypatch.setattr(paths, "LOGS_DIR", tmp_path / "artifacts" / "logs")


def test_criar_autenticar_multiplos_professores(tmp_path, monkeypatch):
    _tmp_paths(tmp_path, monkeypatch)
    assert us.existe_algum_usuario() is False
    a = us.criar_usuario("Prof1", "PROFESSOR UM", "111", "senha1", role="admin")
    b = us.criar_usuario("prof2", "PROFESSOR DOIS", "222", "senha2")
    assert a["username"] == "prof1"
    assert b["role"] == "professor"
    assert us.existe_algum_usuario() is True
    assert us.autenticar("prof1", "senha1")["nome"] == "PROFESSOR UM"
    assert us.autenticar("prof2", "senha2")["ra"] == "222"
    assert us.autenticar("prof1", "errada") is None
    assert us.autenticar("naoexiste", "x") is None
    with pytest.raises(ValueError):
        us.criar_usuario("prof1", "Outro", "333", "1234")
    with pytest.raises(ValueError):
        us.criar_usuario("x", "Sem Senha", "1", "12")
    lista = us.listar_usuarios()
    assert all("senha_hash" not in u and "salt" not in u for u in lista)
    us.definir_senha("prof2", "nova123")
    assert us.autenticar("prof2", "senha2") is None
    assert us.autenticar("prof2", "nova123")
    assert us.remover_usuario("prof2") is True
    assert us.obter_usuario("prof2") is None
