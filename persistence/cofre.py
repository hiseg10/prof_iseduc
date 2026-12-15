# -*- coding: utf-8 -*-
"""Cofre de credenciais do portal no Windows.

Prioridade: Windows Credential Manager via `keyring` (recomendado).
Fallback: DPAPI do Windows via PowerShell (ConvertFrom-SecureString), arquivo
criptografado por usuário Windows em `data/cofre_dpapi/`.
Nunca grava senha em texto puro no repositório.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import unicodedata
from pathlib import Path
from typing import Any

from core import paths

SERVICO = "prof_iseduc"


def _slug(texto: Any) -> str:
    s = unicodedata.normalize("NFD", str(texto or ""))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower() or "padrao"


def _keyring():
    try:
        import keyring
        return keyring
    except Exception:
        return None


def keyring_disponivel() -> bool:
    kr = _keyring()
    if kr is None:
        return False
    try:
        back = kr.get_keyring()
        return back is not None
    except Exception:
        return False


def _dpapi_file(chave: str) -> Path:
    d = paths.DATA_DIR / "cofre_dpapi"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{_slug(chave)}.cred"


def _dpapi_salvar(chave: str, payload: dict[str, Any]) -> None:
    if os.name != "nt":
        raise RuntimeError("DPAPI só está disponível no Windows.")
    arquivo = _dpapi_file(chave)
    env = os.environ.copy()
    env["PROFISEDUC_SECRET"] = json.dumps(payload, ensure_ascii=False)
    env["PROFISEDUC_FILE"] = str(arquivo)
    script = (
        "$s = ConvertTo-SecureString $env:PROFISEDUC_SECRET -AsPlainText -Force; "
        "$enc = ConvertFrom-SecureString $s; "
        "Set-Content -LiteralPath $env:PROFISEDUC_FILE -Value $enc -Encoding ASCII"
    )
    res = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
        env=env, capture_output=True, text=True, timeout=60)
    if res.returncode != 0:
        raise RuntimeError(f"Falha ao criptografar com DPAPI: {res.stderr[:200]}")


def _dpapi_ler(chave: str) -> dict[str, Any] | None:
    if os.name != "nt":
        return None
    arquivo = _dpapi_file(chave)
    if not arquivo.exists():
        return None
    env = os.environ.copy()
    env["PROFISEDUC_FILE"] = str(arquivo)
    script = (
        "$enc = Get-Content -LiteralPath $env:PROFISEDUC_FILE -Raw; "
        "$s = ConvertTo-SecureString $enc; "
        "$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s); "
        "[Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)"
    )
    res = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
        env=env, capture_output=True, text=True, timeout=60)
    if res.returncode != 0:
        return None
    try:
        dados = json.loads((res.stdout or "").strip())
        return dados if isinstance(dados, dict) else None
    except ValueError:
        return None


def salvar_credenciais(chave: str, username: str, password: str) -> str:
    """Salva as credenciais do portal para `chave` (RA/nome do professor)."""
    username = str(username or "").strip()
    password = str(password or "")
    if not username or not password:
        raise ValueError("Informe usuário e senha do portal.")
    payload = {"username": username, "password": password}
    kr = _keyring()
    if kr is not None and keyring_disponivel():
        try:
            kr.set_password(SERVICO, f"portal:{chave}", json.dumps(payload, ensure_ascii=False))
            return "keyring"
        except Exception:
            pass
    _dpapi_salvar(chave, payload)
    return "dpapi"


def obter_credenciais(chave: str) -> dict[str, str] | None:
    """Retorna {'username','password'} se houver credencial salva; senão None."""
    kr = _keyring()
    if kr is not None and keyring_disponivel():
        try:
            bruto = kr.get_password(SERVICO, f"portal:{chave}")
            if bruto:
                dados = json.loads(bruto)
                if isinstance(dados, dict) and dados.get("username") and dados.get("password"):
                    return {"username": str(dados["username"]), "password": str(dados["password"])}
        except Exception:
            pass
    dados = _dpapi_ler(chave)
    if isinstance(dados, dict) and dados.get("username") and dados.get("password"):
        return {"username": str(dados["username"]), "password": str(dados["password"])}
    return None


def resumo_credenciais(chave: str) -> dict[str, Any]:
    creds = obter_credenciais(chave)
    return {
        "salvas": bool(creds),
        "username": (creds or {}).get("username") or "",
        "backend": ("keyring" if keyring_disponivel() else "dpapi") if creds else "",
    }


# ---------------- Segredos genéricos (tokens de IA etc.) ----------------

def salvar_segredo(chave: str, valor: str) -> str:
    """Salva um segredo (ex.: token de IA) no Windows; nunca em texto puro."""
    valor = str(valor or "").strip()
    if not valor:
        raise ValueError("Informe o token/segredo.")
    payload = {"valor": valor}
    kr = _keyring()
    if kr is not None and keyring_disponivel():
        try:
            kr.set_password(SERVICO, f"secret:{chave}", json.dumps(payload, ensure_ascii=False))
            return "keyring"
        except Exception:
            pass
    _dpapi_salvar(f"secret-{chave}", payload)
    return "dpapi"


def obter_segredo(chave: str) -> str | None:
    kr = _keyring()
    if kr is not None and keyring_disponivel():
        try:
            bruto = kr.get_password(SERVICO, f"secret:{chave}")
            if bruto:
                dados = json.loads(bruto)
                if isinstance(dados, dict) and dados.get("valor"):
                    return str(dados["valor"])
        except Exception:
            pass
    dados = _dpapi_ler(f"secret-{chave}")
    if isinstance(dados, dict) and dados.get("valor"):
        return str(dados["valor"])
    return None


def resumo_segredo(chave: str) -> dict[str, Any]:
    kr = _keyring()
    if kr is not None and keyring_disponivel():
        try:
            if kr.get_password(SERVICO, f"secret:{chave}"):
                return {"salvo": True, "backend": "keyring"}
        except Exception:
            pass
    if _dpapi_file(f"secret-{chave}").exists():
        return {"salvo": True, "backend": "dpapi"}
    return {"salvo": False, "backend": ""}


def remover_segredo(chave: str) -> None:
    kr = _keyring()
    if kr is not None and keyring_disponivel():
        try:
            kr.delete_password(SERVICO, f"secret:{chave}")
        except Exception:
            pass
    try:
        arquivo = _dpapi_file(f"secret-{chave}")
        if arquivo.exists():
            arquivo.unlink()
    except Exception:
        pass


def remover_credenciais(chave: str) -> None:
    kr = _keyring()
    if kr is not None and keyring_disponivel():
        try:
            kr.delete_password(SERVICO, f"portal:{chave}")
        except Exception:
            pass
    try:
        arquivo = _dpapi_file(chave)
        if arquivo.exists():
            arquivo.unlink()
    except Exception:
        pass
