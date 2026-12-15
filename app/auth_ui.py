# -*- coding: utf-8 -*-
"""Componentes compartilhados de login local e seleção de workspace (Streamlit)."""
from __future__ import annotations

import re
import unicodedata

import streamlit as st

from persistence import usuarios as user_store
from persistence import workspaces as ws_store


def _norm(s) -> str:
    t = unicodedata.normalize("NFD", str(s or ""))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Za-z0-9]+", " ", t).strip().upper()


def usuario_logado() -> dict | None:
    return st.session_state.get("prof_usuario")


def sair() -> None:
    st.session_state.pop("prof_usuario", None)
    st.session_state.pop("prof_workspace_id", None)


def _tela_criar_primeiro():
    st.info(
        "Nenhum professor cadastrado neste computador. Crie a primeira conta local "
        "(administrador) com nome, usuário e senha individuais."
    )
    with st.form("form_primeiro_usuario", clear_on_submit=False):
        nome = st.text_input("Nome do professor", key="first_user_nome")
        username = st.text_input("Usuário de acesso", key="first_user_username")
        ra = st.text_input("RA (opcional)", key="first_user_ra")
        senha = st.text_input("Senha local", type="password", key="first_user_senha")
        senha2 = st.text_input("Confirmar senha", type="password", key="first_user_senha2")
        ok = st.form_submit_button("Criar conta", type="primary")
    if ok:
        try:
            if senha != senha2:
                raise ValueError("As senhas não conferem.")
            user = user_store.criar_usuario(username, nome, ra, senha, role="admin")
            st.session_state["prof_usuario"] = user
            st.success(f"Conta criada. Bem-vindo(a), {user.get('nome')}!")
            st.rerun()
        except Exception as exc:  # noqa: BLE001
            st.error(str(exc))


def _tela_login():
    st.markdown("### Entrar na estação")
    st.caption("Cada professor usa seu próprio usuário e senha locais; os workspaces ficam vinculados ao RA do professor.")
    with st.form("form_login_local"):
        username = st.text_input("Usuário", key="login_username")
        senha = st.text_input("Senha", type="password", key="login_senha")
        ok = st.form_submit_button("Entrar", type="primary")
    if ok:
        user = user_store.autenticar(username, senha)
        if not user:
            st.error("Usuário ou senha inválidos.")
        else:
            st.session_state["prof_usuario"] = user
            st.success(f"Olá, {user.get('nome')}!")
            st.rerun()


def garantir_login() -> dict:
    """Garante um usuário local logado; bloqueia o restante da página até login."""
    user = usuario_logado()
    if user:
        return user
    if not user_store.existe_algum_usuario():
        _tela_criar_primeiro()
    else:
        _tela_login()
    st.stop()


def workspaces_do_usuario(user: dict) -> list[dict]:
    todos = ws_store.listar_workspaces()
    if str(user.get("role") or "") == "admin":
        return todos
    ra_u = str(user.get("ra") or "").strip()
    nome_u = _norm(user.get("nome"))
    saida = []
    for ws in todos:
        prof = ws.get("professor") or {}
        ra_w = str(prof.get("ra") or "").strip()
        nome_w = _norm(prof.get("nome"))
        if (ra_u and ra_w and ra_u == ra_w) or (nome_u and nome_w == nome_u):
            saida.append(ws)
    return saida


def sidebar_usuario_e_workspace() -> tuple[dict, dict | None]:
    """Renderiza usuário logado, logout, cadastro de outro professor e seletor de workspace."""
    user = usuario_logado()
    if not user:
        return {}, None
    with st.sidebar:
        st.markdown("### 👤 Professor")
        st.write(f"**{user.get('nome') or user.get('username')}**")
        if user.get("ra"):
            st.caption(f"RA {user.get('ra')} · perfil {user.get('role') or 'professor'}")
        if st.button("Sair / trocar professor", key="prof_btn_sair"):
            sair()
            st.rerun()
        if str(user.get("role") or "") == "admin":
            with st.expander("➕ Cadastrar outro professor"):
                with st.form("form_novo_professor"):
                    n_nome = st.text_input("Nome", key="np_nome")
                    n_user = st.text_input("Usuário", key="np_user")
                    n_ra = st.text_input("RA (opcional)", key="np_ra")
                    n_senha = st.text_input("Senha", type="password", key="np_senha")
                    criar = st.form_submit_button("Criar conta")
                if criar:
                    try:
                        user_store.criar_usuario(n_user, n_nome, n_ra, n_senha, role="professor")
                        st.success("Professor cadastrado.")
                        st.rerun()
                    except Exception as exc:  # noqa: BLE001
                        st.error(str(exc))
        st.divider()
        st.markdown("### 🏫 Workspace")
        workspaces = workspaces_do_usuario(user)
        if not workspaces:
            st.warning("Nenhum workspace vinculado a este professor/RA.")
            st.caption("Faça o bootloader com a conta deste professor ou peça ao administrador.")
            return user, None
        mapa = {f"{w.get('nome') or w.get('id')}": w for w in workspaces}
        atual_id = st.session_state.get("prof_workspace_id")
        chaves = list(mapa.keys())
        idx = 0
        if atual_id:
            for i, w in enumerate(workspaces):
                if str(w.get("id")) == str(atual_id):
                    idx = i
                    break
        sel = st.selectbox("Workspace ativo", chaves, index=idx, key="sb_workspace_ativo")
        ws = mapa[sel]
        st.session_state["prof_workspace_id"] = str(ws.get("id"))
        st.caption(f"Escola: {(ws.get('escola') or {}).get('nome') or '—'} · Ano {ws.get('ano_letivo') or '—'}")
        return user, ws


def secao_credenciais_portal(ws: dict | None) -> None:
    """Expander na sidebar para salvar/limpar credenciais e sessão do portal."""
    if not ws:
        return
    from persistence import cofre as cofre_mod
    from persistence import sessoes as sessoes_mod

    chave = sessoes_mod.chave_para_workspace(ws)
    skey = re.sub(r"[^A-Za-z0-9]+", "_", chave)
    resumo = cofre_mod.resumo_credenciais(chave)
    sess_ok = sessoes_mod.existe_sessao(chave)
    with st.sidebar:
        with st.expander("🔐 Credenciais / sessão do portal"):
            st.caption(
                f"Professor: {(ws.get('professor') or {}).get('nome') or '—'} "
                f"(RA {(ws.get('professor') or {}).get('ra') or '—'})"
            )
            if resumo.get("salvas"):
                st.success(
                    f"Credenciais salvas no Windows ({resumo.get('backend')}): "
                    f"usuário `{resumo.get('username')}`"
                )
            else:
                st.info("Nenhuma credencial salva no Windows.")
            st.caption("Sessão do portal salva (cookies)." if sess_ok else "Sem sessão salva (cookies).")
            up = st.text_input("Usuário no portal iSeduc", value=resumo.get("username") or "",
                               key=f"cred_user_{skey}")
            pw = st.text_input("Senha do portal iSeduc", type="password",
                               key=f"cred_pass_{skey}")
            if st.button("Salvar credenciais no Windows", key=f"cred_save_{skey}"):
                try:
                    backend = cofre_mod.salvar_credenciais(chave, up, pw)
                    st.success(f"Credenciais salvas no Windows ({backend}).")
                    st.rerun()
                except Exception as exc:  # noqa: BLE001
                    st.error(str(exc))
            if resumo.get("salvas") and st.button("Esquecer credenciais salvas",
                                                  key=f"cred_del_{skey}"):
                cofre_mod.remover_credenciais(chave)
                st.success("Credenciais removidas do Windows.")
                st.rerun()
            if sess_ok and st.button("Limpar sessão salva do portal", key=f"sess_del_{skey}"):
                sessoes_mod.remover_sessao(chave)
                st.success("Sessão removida.")
                st.rerun()
