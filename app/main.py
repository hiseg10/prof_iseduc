# -*- coding: utf-8 -*-
"""Aplicação unificada prof_iseduc (uma única navegação Streamlit).

Páginas: Início, Bootloader, Aulas, Notas, Planejamento, Consolidação,
Cadastros e Backup. Login local, workspace ativo e credenciais do portal ficam
na barra lateral compartilhada.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import agenda, assistente, auth_ui, bootloader, cadastros, configuracoes, dashboard, estacao, rendimentos  # noqa: E402
from core import paths  # noqa: E402
from persistence import planejamento as plan_mod  # noqa: E402
from persistence import workspace_data as wdata  # noqa: E402

paths.garantir_dirs()

try:
    from PIL import Image as _PILImage
    _icone_arq = paths.RESOURCES_DIR / "assets" / "prof_iseduc.png"
    if _icone_arq.exists():
        with _PILImage.open(_icone_arq) as _im:
            _page_icon = _im.copy()
    else:
        _page_icon = "🎓"
except Exception:
    _page_icon = "🎓"

try:
    st.set_page_config(page_title="prof_iseduc · Estação do Professor",
                       page_icon=_page_icon, layout="wide")
except Exception:
    pass

user = auth_ui.garantir_login()
user, ws = auth_ui.sidebar_usuario_e_workspace()
auth_ui.secao_credenciais_portal(ws)


def page_inicio() -> None:
    st.title("prof_iseduc · Estação do Professor")
    st.caption("Menu passo a passo — escolha uma página na navegação lateral.")
    if paths.modo_cloud():
        st.info(
            "Modo nuvem: use as abas de consulta/planejamento/cadastros. "
            "A coleta e o registro no portal iSeduc ficam disponíveis na versão desktop."
        )
    if not ws:
        st.warning(
            "Nenhum workspace ativo. Vá em **Bootloader** para abrir o portal iSeduc, "
            "ou peça ao administrador para vincular seu RA a um workspace."
        )
        return
    aulas = wdata.carregar_aulas_registradas(str(ws.get("id")))
    notas = wdata.carregar_notas_portal(str(ws.get("id")))
    planos = plan_mod.carregar_planos(str(ws.get("id")))
    horario = wdata.carregar_horario_semanal(str(ws.get("id")))
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Turmas", len(ws.get("turmas") or []))
    m2.metric("Aulas coletadas", aulas.get("total", 0))
    m3.metric("Coletas de notas", len(notas))
    m4.metric("Planos de aula", len(planos))
    st.caption(
        f"Workspace ativo: **{ws.get('nome')}** · Escola: "
        f"{(ws.get('escola') or {}).get('nome') or '—'} · Ano letivo {ws.get('ano_letivo') or '—'}"
    )
    st.divider()
    st.subheader("Passo a passo")
    passos = [
        ("1. 🚀 Bootloader", "Conecte ao portal iSeduc, colete professor/escola/turmas/disciplinas/alunos e crie a conta local do professor."),
        ("2. 📚 Aulas", "Na página Aulas, colete os registros de aula do portal; o horário semanal é derivado automaticamente."),
        ("3. 📝 Notas", "Na página Notas, colete/atualize notas e recuperações (RPT); na página Rendimentos baixe as fichas e gere a página rendimento_situacao."),
        ("4. 🗓️ Planejamento", "Abas Aula individual (plano + frequência/lista de faltas) e Planejamento trimestral (calendário + ementas dos PDFs, pronto para imprimir)."),
        ("5. 📊 Consolidação", "Acompanhe carga × registradas × prontas × pendentes × faltantes por turma/disciplina."),
        ("6. 📦 Cadastros", "Exporte/importe cadastros entre prof_iseduc e SysAva (o SysAva pode começar zerado)."),
        ("7. 💾 Backup", "Gere o backup de final de ano dos seus workspaces (zip com manifesto, sem segredos)."),
        ("8. 🤖 Assistente e Agenda", "Use o Assistente para navegar no app, gerar planos de aula e organizar a Agenda de compromissos. Configure os tokens de IA em Configurações."),
    ]
    cols = st.columns(2)
    for i, (titulo, desc) in enumerate(passos):
        with cols[i % 2]:
            with st.container(border=True):
                st.markdown(f"**{titulo}**")
                st.caption(desc)
    st.divider()
    st.subheader("🗓️ Grade / horário semanal")
    itens_horario = horario.get("itens") or []
    if itens_horario:
        mapa_turmas = {str(t.get("codigo") or ""): (t.get("nome_portal") or t.get("nome") or t.get("codigo"))
                       for t in (ws.get("turmas") or [])}
        linhas_grade = []
        for it in itens_horario:
            linhas_grade.append({
                "Dia": it.get("dia_semana") or "",
                "Horário": it.get("horario") or "",
                "Turma": mapa_turmas.get(str(it.get("turma_codigo") or ""), it.get("turma_codigo") or ""),
                "Disciplina": it.get("disciplina") or "",
                "Rótulo": it.get("rotulo") or "",
                "Tipo de carga": it.get("tipo_carga") or "",
            })
        st.caption(f"{len(itens_horario)} aula(s)/combinação(ões) na grade. "
                   "Para editar, use Configurações → Grade semanal.")
        st.dataframe(pd.DataFrame(linhas_grade), use_container_width=True, hide_index=True)
    else:
        st.info("Nenhuma grade/horário semanal configurado ainda. "
                "Importe a grade do SysAva em Cadastros ou monte em Configurações → Grade semanal.")
    st.caption("Use a navegação na barra lateral para abrir cada página.")


def page_bootloader() -> None:
    if paths.modo_cloud():
        st.warning("O Bootloader precisa do navegador local; use a versão desktop do prof_iseduc.")
        return
    bootloader.main()


def page_aulas() -> None:
    estacao.pagina_aulas(ws)


def page_notas() -> None:
    estacao.pagina_notas(ws)


def page_planejamento() -> None:
    dashboard.aba_planejamento(ws)


def page_consolidacao() -> None:
    dashboard.aba_consolidacao(ws)


def page_configuracoes() -> None:
    configuracoes.render(user, ws)


def page_cadastros() -> None:
    cadastros.render(user, ws)


def page_backup() -> None:
    estacao.pagina_backup(user)


def page_assistente() -> None:
    assistente.render(user, ws)


def page_agenda() -> None:
    agenda.render(user, ws)


def page_rendimentos() -> None:
    rendimentos.render(user, ws)


paginas = [
    st.Page(page_inicio, title="Início", icon="🏠", default=True),
    st.Page(page_bootloader, title="Bootloader", icon="🚀"),
    st.Page(page_aulas, title="Aulas", icon="📚"),
    st.Page(page_notas, title="Notas", icon="📊"),
    st.Page(page_rendimentos, title="Rendimentos", icon="📈"),
    st.Page(page_planejamento, title="Planejamento", icon="🗓️"),
    st.Page(page_consolidacao, title="Consolidação", icon="📈"),
    st.Page(page_assistente, title="Assistente", icon="🤖"),
    st.Page(page_agenda, title="Agenda", icon="📅"),
    st.Page(page_configuracoes, title="Configurações", icon="⚙️"),
    st.Page(page_cadastros, title="Cadastros", icon="👥"),
    st.Page(page_backup, title="Backup", icon="🗂️"),
]
nav = st.navigation(paginas, position="sidebar")
nav.run()
