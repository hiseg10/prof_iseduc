# -*- coding: utf-8 -*-
"""Assistente virtual: preferências de provedor e chamadas OpenAI/DeepSeek/Gemini.

Os tokens são guardados no cofre do Windows (keyring/DPAPI via `persistence.cofre`),
nunca em JSON/texto puro no repositório.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path
from typing import Any

import requests

from core import paths
from persistence import cofre

PROVEDORES: dict[str, dict[str, Any]] = {
    "openai": {
        "nome": "OpenAI",
        "modelos": ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini"],
        "padrao": "gpt-4o-mini",
        "url": "https://api.openai.com/v1/chat/completions",
    },
    "deepseek": {
        "nome": "DeepSeek",
        "modelos": ["deepseek-chat", "deepseek-reasoner"],
        "padrao": "deepseek-chat",
        "url": "https://api.deepseek.com/chat/completions",
    },
    "gemini": {
        "nome": "Gemini",
        "modelos": ["gemini-2.0-flash", "gemini-2.5-flash", "gemini-1.5-flash"],
        "padrao": "gemini-2.0-flash",
        "url": "https://generativelanguage.googleapis.com/v1beta/models",
    },
}


class AssistenteSemTokenError(RuntimeError):
    pass


def _slug(texto: Any) -> str:
    s = unicodedata.normalize("NFD", str(texto or ""))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower() or "local"


def user_key(user: dict[str, Any] | None) -> str:
    u = user or {}
    return str(u.get("username") or u.get("ra") or u.get("nome") or "local").strip() or "local"


def _config_arquivo() -> Path:
    d = paths.DATA_DIR
    d.mkdir(parents=True, exist_ok=True)
    return d / "ia_config.json"


def _ler_config() -> dict[str, Any]:
    arq = _config_arquivo()
    if not arq.exists():
        return {}
    try:
        dados = json.loads(arq.read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) else {}
    except Exception:
        return {}


def _gravar_config(dados: dict[str, Any]) -> None:
    arq = _config_arquivo()
    tmp = arq.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, arq)


def carregar_preferencias(user: dict[str, Any] | None) -> dict[str, Any]:
    config = _ler_config()
    item = config.get(_slug(user_key(user))) or {}
    provedor = str(item.get("provedor") or "openai").lower()
    if provedor not in PROVEDORES:
        provedor = "openai"
    modelos = dict(item.get("modelos") or {}) if isinstance(item.get("modelos"), dict) else {}
    for p, meta in PROVEDORES.items():
        if not str(modelos.get(p) or "").strip():
            modelos[p] = meta["padrao"]
    return {"provedor": provedor, "modelos": modelos}


def salvar_preferencias(user: dict[str, Any] | None, *, provedor: str | None = None,
                        modelo: str | None = None, modelos: dict[str, str] | None = None) -> dict[str, Any]:
    prefs = carregar_preferencias(user)
    if provedor:
        p = str(provedor).lower()
        if p not in PROVEDORES:
            raise ValueError("Provedor inválido.")
        prefs["provedor"] = p
        if modelo:
            prefs["modelos"][p] = str(modelo).strip() or PROVEDORES[p]["padrao"]
    if modelos:
        for p, m in modelos.items():
            if p in PROVEDORES and str(m or "").strip():
                prefs["modelos"][p] = str(m).strip()
    config = _ler_config()
    config[_slug(user_key(user))] = prefs
    _gravar_config(config)
    return prefs


def _chave_token(user: dict[str, Any] | None, provedor: str) -> str:
    return f"ia:{user_key(user)}:{str(provedor).lower()}"


def salvar_token(user: dict[str, Any] | None, provedor: str, token: str) -> str:
    p = str(provedor or "").lower()
    if p not in PROVEDORES:
        raise ValueError("Provedor inválido.")
    token = str(token or "").strip()
    if not token:
        raise ValueError("Informe o token/API key.")
    return cofre.salvar_segredo(_chave_token(user, p), token)


def obter_token(user: dict[str, Any] | None, provedor: str) -> str | None:
    return cofre.obter_segredo(_chave_token(user, provedor))


def remover_token(user: dict[str, Any] | None, provedor: str) -> None:
    cofre.remover_segredo(_chave_token(user, provedor))


def resumo_token(user: dict[str, Any] | None, provedor: str) -> dict[str, Any]:
    return cofre.resumo_segredo(_chave_token(user, provedor))


def _mensagem_erro(resp: Any) -> str:
    try:
        dados = resp.json()
        err = dados.get("error") if isinstance(dados, dict) else None
        if isinstance(err, dict):
            return str(err.get("message") or err.get("status") or "")[:300]
        if err:
            return str(err)[:300]
        return str(dados)[:300]
    except Exception:
        return ""


def _sanitizar_mensagens(messages: list[dict[str, Any]]) -> list[dict[str, str]]:
    saida = []
    for m in messages or []:
        if not isinstance(m, dict):
            continue
        role = str(m.get("role") or "user").strip().lower()
        if role not in ("system", "user", "assistant"):
            role = "user"
        texto = str(m.get("content") or "").strip()
        if texto:
            saida.append({"role": role, "content": texto})
    return saida


def _chamar_openai_compat(provedor: str, modelo: str, token: str,
                          messages: list[dict[str, str]], temperature: float,
                          timeout: int) -> str:
    meta = PROVEDORES[provedor]
    try:
        resp = requests.post(
            meta["url"],
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            json={"model": modelo, "messages": messages, "temperature": float(temperature)},
            timeout=timeout,
        )
    except requests.RequestException as exc:
        raise RuntimeError(f"Falha de conexão com {meta['nome']} ({type(exc).__name__}).") from None
    if resp.status_code >= 400:
        detalhe = _mensagem_erro(resp)
        raise RuntimeError(f"{meta['nome']} retornou HTTP {resp.status_code}: {detalhe}")
    try:
        dados = resp.json()
        conteudo = dados["choices"][0]["message"]["content"]
        if isinstance(conteudo, list):
            conteudo = "\n".join(str(x.get("text") or "") for x in conteudo if isinstance(x, dict))
        texto = str(conteudo or "").strip()
    except Exception:
        raise RuntimeError(f"Resposta inesperada de {meta['nome']}.") from None
    if not texto:
        raise RuntimeError(f"{meta['nome']} retornou resposta vazia.")
    return texto


def _chamar_gemini(modelo: str, token: str, messages: list[dict[str, str]],
                   temperature: float, timeout: int) -> str:
    sistema = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    contents = []
    for m in messages:
        if m["role"] == "system":
            continue
        contents.append({
            "role": "model" if m["role"] == "assistant" else "user",
            "parts": [{"text": m["content"]}],
        })
    corpo: dict[str, Any] = {
        "contents": contents,
        "generationConfig": {"temperature": float(temperature)},
    }
    if sistema:
        corpo["systemInstruction"] = {"parts": [{"text": sistema}]}
    url = f"{PROVEDORES['gemini']['url']}/{modelo}:generateContent"
    try:
        resp = requests.post(
            url,
            headers={"x-goog-api-key": token, "Content-Type": "application/json"},
            json=corpo,
            timeout=timeout,
        )
    except requests.RequestException as exc:
        raise RuntimeError(f"Falha de conexão com Gemini ({type(exc).__name__}).") from None
    if resp.status_code >= 400:
        detalhe = _mensagem_erro(resp)
        raise RuntimeError(f"Gemini retornou HTTP {resp.status_code}: {detalhe}")
    try:
        dados = resp.json()
        partes = dados["candidates"][0]["content"]["parts"]
        texto = "\n".join(str(p.get("text") or "") for p in partes if isinstance(p, dict)).strip()
    except Exception:
        raise RuntimeError("Resposta inesperada do Gemini (verifique o modelo escolhido).") from None
    if not texto:
        raise RuntimeError("Gemini retornou resposta vazia.")
    return texto


def chamar_assistente(user: dict[str, Any] | None, messages: list[dict[str, Any]],
                      *, provedor: str | None = None, modelo: str | None = None,
                      temperature: float = 0.4, timeout: int = 60,
                      token_override: str | None = None) -> str:
    prefs = carregar_preferencias(user)
    prov = str(provedor or prefs["provedor"]).lower()
    if prov not in PROVEDORES:
        raise ValueError("Provedor inválido.")
    mod = str(modelo or prefs["modelos"].get(prov) or PROVEDORES[prov]["padrao"]).strip()
    token = str(token_override or obter_token(user, prov) or "").strip()
    if not token:
        nome = PROVEDORES[prov]["nome"]
        raise AssistenteSemTokenError(
            f"Nenhum token salvo para {nome}. Configure em Configurações → 🤖 IA / Assistente."
        )
    msgs = _sanitizar_mensagens(messages[-20:])
    if not msgs:
        raise ValueError("Mensagem vazia.")
    if prov == "gemini":
        return _chamar_gemini(mod, token, msgs, temperature, timeout)
    return _chamar_openai_compat(prov, mod, token, msgs, temperature, timeout)


def testar_conexao(user: dict[str, Any] | None, provedor: str | None = None,
                   modelo: str | None = None) -> str:
    prefs = carregar_preferencias(user)
    prov = str(provedor or prefs["provedor"]).lower()
    return chamar_assistente(
        user,
        [{"role": "user", "content": "Responda apenas: OK"}],
        provedor=prov, modelo=modelo, temperature=0.0, timeout=45,
    )
