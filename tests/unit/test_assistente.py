# -*- coding: utf-8 -*-
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import assistente as core_ass  # noqa: E402
from core import paths  # noqa: E402
from persistence import agenda as agenda_mod  # noqa: E402
from persistence import assistente as ia_mod  # noqa: E402
from persistence import cofre  # noqa: E402


def _fake_requests_post(monkeypatch, resposta: dict, captura: list):
    class Resp:
        status_code = 200

        def json(self):
            return resposta

    def fake_post(url, headers=None, json=None, timeout=None, **kwargs):
        captura.append({"url": url, "headers": headers or {}, "json": json, "timeout": timeout})
        return Resp()

    monkeypatch.setattr(ia_mod.requests, "post", fake_post)


def test_agenda_crud_e_proximos(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    uk = "prof-teste"
    assert agenda_mod.carregar_compromissos(uk) == []
    c1 = agenda_mod.adicionar_compromisso(uk, titulo="Reunião coordenação",
                                          data="2026-12-20", hora="14:00")
    agenda_mod.adicionar_compromisso(uk, titulo="Conselho de classe",
                                     data="2026-12-10", hora="08:00")
    assert len(agenda_mod.carregar_compromissos(uk)) == 2
    prox = agenda_mod.listar_proximos(uk, hoje="2026-12-15")
    assert [c["titulo"] for c in prox] == ["Reunião coordenação"]
    assert "Reunião coordenação" in agenda_mod.texto_agenda(prox)
    agenda_mod.atualizar_status(uk, c1["id"], True)
    assert agenda_mod.listar_proximos(uk, hoje="2026-12-15") == []
    assert agenda_mod.listar_ordenados(uk)[0]["data"] == "2026-12-10"
    assert agenda_mod.remover_compromisso(uk, c1["id"]) is True
    assert len(agenda_mod.carregar_compromissos(uk)) == 1
    with pytest.raises(ValueError):
        agenda_mod.adicionar_compromisso(uk, titulo="", data="2026-12-20")


def test_interpretar_comando_agenda():
    hoje = date(2026, 12, 15)
    cmd = core_ass.extrair_comando_agenda(
        "Agendar reunião com coordenação dia 20/12 às 14h", hoje=hoje)
    assert cmd["data"] == "2026-12-20"
    assert cmd["hora"] == "14:00"
    assert "reunião com coordenação" in cmd["titulo"].lower()
    assert "20/12" not in cmd["titulo"]
    cmd2 = core_ass.extrair_comando_agenda("marque conselho amanhã 8:30", hoje=hoje)
    assert cmd2["data"] == "2026-12-16" and cmd2["hora"] == "08:30"
    assert cmd2["titulo"].lower() == "conselho"
    assert core_ass.extrair_comando_agenda("quais meus compromissos?", hoje=hoje) is None
    assert core_ass.parece_consulta_agenda("Ver minha agenda por favor") is True
    assert core_ass.parece_consulta_agenda("Agendar reunião dia 20/12 às 14h") is False


def test_navegacao_e_prompt_plano():
    resp = core_ass.responder_navegacao("onde importo as ementas em PDF?")
    assert resp and "Ementas" in resp
    resp2 = core_ass.responder_navegacao("como configurar o token da OpenAI?")
    assert resp2 and "IA" in resp2
    assert core_ass.responder_navegacao("qual a capital da França?") is None
    prompt = core_ass.prompt_plano_aula(
        disciplina="LÓGICA DE PROGRAMAÇÃO", turma="3º A", tema="Variáveis",
        data="2026-03-10", numero_aula=2, trimestre=1,
        ementa={"resumo": "Variáveis e atribuições", "objetivos": "Compreender variáveis"})
    assert "LÓGICA DE PROGRAMAÇÃO" in prompt and "Variáveis" in prompt
    modelo = core_ass.modelo_plano_aula(disciplina="LÓGICA", tema="Variáveis")
    assert "PLANO DE AULA" in modelo and "Variáveis" in modelo


def test_preferencias_tokens_e_chamada_openai(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    store = {}

    def fake_salvar(chave, payload):
        store[chave] = payload
        arq = cofre._dpapi_file(chave)
        arq.write_text(__import__("json").dumps(payload), encoding="utf-8")

    def fake_ler(chave):
        arq = cofre._dpapi_file(chave)
        if not arq.exists():
            return None
        return __import__("json").loads(arq.read_text(encoding="utf-8"))

    monkeypatch.setattr(cofre, "_keyring", lambda: None)
    monkeypatch.setattr(cofre, "_dpapi_salvar", fake_salvar)
    monkeypatch.setattr(cofre, "_dpapi_ler", fake_ler)

    user = {"username": "prof1", "nome": "Prof"}
    prefs = ia_mod.carregar_preferencias(user)
    assert prefs["provedor"] == "openai"
    ia_mod.salvar_preferencias(user, provedor="deepseek", modelo="deepseek-chat")
    assert ia_mod.carregar_preferencias(user)["provedor"] == "deepseek"
    with pytest.raises(ia_mod.AssistenteSemTokenError):
        ia_mod.chamar_assistente(user, [{"role": "user", "content": "oi"}])
    backend = ia_mod.salvar_token(user, "openai", "sk-teste")
    assert backend == "dpapi"
    assert ia_mod.resumo_token(user, "openai")["salvo"] is True
    captura = []
    _fake_requests_post(monkeypatch, {"choices": [{"message": {"content": "Olá!"}}]}, captura)
    resp = ia_mod.chamar_assistente(
        user, [{"role": "system", "content": "sys"}, {"role": "user", "content": "oi"}],
        provedor="openai", modelo="gpt-4o-mini")
    assert resp == "Olá!"
    assert captura[0]["headers"]["Authorization"] == "Bearer sk-teste"
    assert captura[0]["json"]["model"] == "gpt-4o-mini"
    ia_mod.remover_token(user, "openai")
    assert ia_mod.resumo_token(user, "openai")["salvo"] is False


def test_chamada_gemini(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(cofre, "_keyring", lambda: None)
    store = {}

    def fake_salvar(chave, payload):
        store[chave] = payload

    def fake_ler(chave):
        return store.get(chave)

    monkeypatch.setattr(cofre, "_dpapi_salvar", fake_salvar)
    monkeypatch.setattr(cofre, "_dpapi_ler", fake_ler)
    user = {"username": "prof2"}
    ia_mod.salvar_token(user, "gemini", "gem-teste")
    captura = []
    _fake_requests_post(monkeypatch, {
        "candidates": [{"content": {"parts": [{"text": "Resposta Gemini"}]}}]
    }, captura)
    resp = ia_mod.chamar_assistente(
        user, [{"role": "system", "content": "sys"}, {"role": "user", "content": "oi"}],
        provedor="gemini", modelo="gemini-2.0-flash")
    assert resp == "Resposta Gemini"
    assert "gemini-2.0-flash:generateContent" in captura[0]["url"]
    assert captura[0]["headers"]["x-goog-api-key"] == "gem-teste"
    assert "key=" not in captura[0]["url"]
    assert captura[0]["json"]["systemInstruction"]["parts"][0]["text"] == "sys"
