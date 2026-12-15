# -*- coding: utf-8 -*-
"""Página Agenda de Compromissos do professor."""
from __future__ import annotations

from datetime import date, time

import pandas as pd
import streamlit as st

from persistence import agenda as agenda_mod
from persistence import assistente as ia_mod


def _ordem_status(c: dict) -> str:
    return "Concluído" if c.get("concluido") else "Pendente"


def render(user: dict | None, ws: dict | None = None) -> None:
    if not user:
        st.warning("Faça login para usar a agenda.")
        return
    uk = ia_mod.user_key(user)
    st.title("📅 Agenda de Compromissos")
    st.caption(
        "Compromissos do professor (reuniões, entregas, conselhos, planejamentos). "
        "O assistente virtual também consulta e marca compromissos pelo chat."
    )
    with st.expander("➕ Novo compromisso", expanded=True):
        with st.form("agenda_novo_form"):
            c1, c2, c3 = st.columns([3, 2, 2])
            titulo = c1.text_input("Título", key="agenda_novo_titulo")
            data_c = c2.date_input("Data", value=date.today(), key="agenda_novo_data")
            hora_c = c3.time_input("Hora", value=time(9, 0), key="agenda_novo_hora")
            obs = st.text_input("Observações (opcional)", key="agenda_novo_obs")
            salvar = st.form_submit_button("Adicionar compromisso", type="primary")
        if salvar:
            try:
                c = agenda_mod.adicionar_compromisso(
                    uk, titulo=titulo, data=data_c.isoformat(),
                    hora=hora_c.strftime("%H:%M"), observacoes=obs,
                )
                st.success(f"Compromisso agendado: {c['titulo']} em {c['data']} às {c['hora']}.")
                st.rerun()
            except Exception as exc:  # noqa: BLE001
                st.error(str(exc))

    st.divider()
    filtro = st.selectbox("Mostrar", ["Pendentes", "Todos", "Concluídos"], key="agenda_filtro")
    todos = agenda_mod.listar_ordenados(uk, incluir_concluidos=True)
    if filtro == "Pendentes":
        itens = [c for c in todos if not c.get("concluido")]
    elif filtro == "Concluídos":
        itens = [c for c in todos if c.get("concluido")]
    else:
        itens = todos
    if not itens:
        st.info("Nenhum compromisso nesta lista.")
        return
    tabela = [{
        "Data": c.get("data"), "Hora": c.get("hora"), "Título": c.get("titulo"),
        "Status": _ordem_status(c), "Observações": c.get("observacoes"),
        "Origem": c.get("origem"),
    } for c in itens]
    st.dataframe(pd.DataFrame(tabela), use_container_width=True, hide_index=True)

    opcoes = {
        f"{c.get('data')} {c.get('hora')} · {c.get('titulo')} [{'OK' if c.get('concluido') else 'pendente'}]": c
        for c in itens
    }
    sel = st.selectbox("Gerenciar compromisso", list(opcoes.keys()), key="agenda_gerenciar")
    c = opcoes[sel]
    b1, b2, b3 = st.columns(3)
    if b1.button("Marcar como concluído" if not c.get("concluido") else "Reabrir (pendente)",
                 key="agenda_btn_status"):
        try:
            agenda_mod.atualizar_status(uk, c["id"], not bool(c.get("concluido")))
            st.success("Compromisso atualizado.")
            st.rerun()
        except Exception as exc:  # noqa: BLE001
            st.error(str(exc))
    if b2.button("Remover compromisso", key="agenda_btn_remover"):
        agenda_mod.remover_compromisso(uk, c["id"])
        st.success("Compromisso removido.")
        st.rerun()
