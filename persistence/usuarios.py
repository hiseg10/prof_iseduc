# -*- coding: utf-8 -*-
"""Usuários locais do prof_iseduc (múltiplos professores, credenciais individuais).

Senhas nunca são guardadas em texto puro: PBKDF2-HMAC-SHA256 com salt aleatório.
Arquivo local: data/usuarios.json (fora do Git).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
from datetime import datetime, timezone
from typing import Any

from core import paths

ITERACOES = 200_000


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _arquivo():
    paths.garantir_dirs()
    return paths.DATA_DIR / "usuarios.json"


def _carregar() -> dict[str, Any]:
    arq = _arquivo()
    if not arq.exists():
        return {"usuarios": {}}
    try:
        dados = json.loads(arq.read_text(encoding="utf-8"))
        if isinstance(dados, dict) and isinstance(dados.get("usuarios"), dict):
            return dados
    except Exception:
        pass
    return {"usuarios": {}}


def _salvar(dados: dict[str, Any]) -> None:
    arq = _arquivo()
    tmp = arq.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, arq)


def _hash_senha(senha: str, salt: str) -> str:
    h = hashlib.pbkdf2_hmac("sha256", senha.encode("utf-8"), bytes.fromhex(salt), ITERACOES)
    return h.hex()


def _normalizar_username(username: str) -> str:
    u = str(username or "").strip().lower()
    return re.sub(r"\s+", "", u)


def listar_usuarios() -> list[dict[str, Any]]:
    dados = _carregar().get("usuarios") or {}
    saida = []
    for username, u in dados.items():
        if not isinstance(u, dict):
            continue
        item = dict(u)
        item.setdefault("username", username)
        item.pop("senha_hash", None)
        item.pop("salt", None)
        saida.append(item)
    saida.sort(key=lambda x: (str(x.get("nome") or ""), str(x.get("username") or "")))
    return saida


def obter_usuario(username: str) -> dict[str, Any] | None:
    u = _carregar().get("usuarios", {}).get(_normalizar_username(username))
    return dict(u) if isinstance(u, dict) else None


def existe_algum_usuario() -> bool:
    return bool((_carregar().get("usuarios") or {}))


def criar_usuario(username: str, nome: str, ra: str, senha: str,
                  role: str = "professor") -> dict[str, Any]:
    username = _normalizar_username(username)
    nome = str(nome or "").strip()
    ra = str(ra or "").strip()
    senha = str(senha or "")
    if not username:
        raise ValueError("Informe um nome de usuário.")
    if not nome:
        raise ValueError("Informe o nome do professor.")
    if len(senha) < 4:
        raise ValueError("A senha local deve ter pelo menos 4 caracteres.")
    dados = _carregar()
    usuarios = dados.setdefault("usuarios", {})
    if username in usuarios:
        raise ValueError(f"Já existe um usuário local com login '{username}'.")
    salt = secrets.token_hex(16)
    usuarios[username] = {
        "username": username,
        "nome": nome,
        "ra": ra,
        "role": role if role in ("admin", "professor") else "professor",
        "salt": salt,
        "senha_hash": _hash_senha(senha, salt),
        "criado_em": _agora(),
        "atualizado_em": _agora(),
    }
    _salvar(dados)
    item = dict(usuarios[username])
    item.pop("salt", None)
    item.pop("senha_hash", None)
    return item


def definir_senha(username: str, senha: str) -> None:
    username = _normalizar_username(username)
    senha = str(senha or "")
    if len(senha) < 4:
        raise ValueError("A senha local deve ter pelo menos 4 caracteres.")
    dados = _carregar()
    u = (dados.get("usuarios") or {}).get(username)
    if not u:
        raise ValueError(f"Usuário não encontrado: {username}")
    salt = secrets.token_hex(16)
    u["salt"] = salt
    u["senha_hash"] = _hash_senha(senha, salt)
    u["atualizado_em"] = _agora()
    _salvar(dados)


def autenticar(username: str, senha: str) -> dict[str, Any] | None:
    username = _normalizar_username(username)
    dados = _carregar()
    u = (dados.get("usuarios") or {}).get(username)
    if not isinstance(u, dict):
        return None
    salt = str(u.get("salt") or "")
    esperado = str(u.get("senha_hash") or "")
    if not salt or not esperado:
        return None
    try:
        atual = _hash_senha(str(senha or ""), salt)
    except Exception:
        return None
    if not secrets.compare_digest(atual, esperado):
        return None
    item = dict(u)
    item.pop("salt", None)
    item.pop("senha_hash", None)
    return item


def remover_usuario(username: str) -> bool:
    username = _normalizar_username(username)
    dados = _carregar()
    usuarios = dados.get("usuarios") or {}
    if username not in usuarios:
        return False
    del usuarios[username]
    _salvar(dados)
    return True
