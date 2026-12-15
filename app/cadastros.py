# -*- coding: utf-8 -*-
"""Cadastros: sessão de importação/exportação do pacote prof_iseduc <-> SysAva."""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core import cadastros as cad  # noqa: E402
from persistence import workspaces as ws_store  # noqa: E402
from app import auth_ui  # noqa: E402

st.set_page_config(page_title="prof_iseduc · Cadastros", page_icon="📦", layout="wide")
user = auth_ui.garantir_login()
st.title("Cadastros · Importar / Exportar")
st.caption(
    "Exporte os cadastros extraídos do iSeduc (escola, turmas, disciplinas e alunos) "
    "para importar no SysAva, ou importe um pacote de cadastros para um workspace."
)

user, ws_sel = auth_ui.sidebar_usuario_e_workspace()
workspaces = auth_ui.workspaces_do_usuario(user)
tab_exp, tab_imp = st.tabs(["⬆️ Exportar para SysAva", "⬇️ Importar pacote"])

with tab_exp:
    if not workspaces:
        st.info("Nenhum workspace vinculado a este professor. Rode o bootloader primeiro.")
    else:
        opcoes = {f"{w.get('nome') or w.get('id')}": w for w in workspaces}
        chave = st.selectbox("Workspace", list(opcoes.keys()), key="cad_exp_ws")
        doc = opcoes[chave]
        resumo = cad.resumo_pacote(cad.montar_pacote(doc))
        c1, c2, c3 = st.columns(3)
        c1.metric("Turmas", resumo["turmas"])
        c2.metric("Disciplinas", resumo["disciplinas"])
        c3.metric("Alunos", resumo["alunos"])
        st.caption(
            f"Escola: {(doc.get('escola') or {}).get('nome') or '—'} · "
            f"Ano letivo: {doc.get('ano_letivo') or '—'} · "
            f"Professor(a): {(doc.get('professor') or {}).get('nome') or '—'}"
        )
        try:
            dados_zip = cad.exportar_pacote_zip(doc)
            st.download_button(
                "Baixar pacote de cadastros (.zip)",
                data=dados_zip,
                file_name=f"cadastros_{doc.get('id')}.zip",
                mime="application/zip",
                type="primary",
                key="cad_exp_download",
            )
            st.caption(
                "O .zip contém `cadastros.json` (schema canônico), `manifest.json` e CSVs "
                "para conferência. No SysAva: Admin → Configuração → Importar Cadastros."
            )
        except Exception as exc:  # noqa: BLE001
            st.error(f"Não foi possível gerar o pacote: {exc}")

with tab_imp:
    st.markdown(
        "Envie um pacote `.zip` ou `.json` (gerado pelo prof_iseduc ou exportado pelo SysAva). "
        "A importação cria/atualiza um workspace separado por escola/ano/professor."
    )
    up = st.file_uploader("Pacote de cadastros (.zip ou .json)", type=["zip", "json"],
                          key="cad_imp_upload")
    if up is not None:
        try:
            dados = cad.ler_pacote(up.getvalue())
            st.success("Pacote válido.")
            resumo = cad.resumo_pacote(dados)
            c1, c2, c3 = st.columns(3)
            c1.metric("Turmas", resumo["turmas"])
            c2.metric("Disciplinas", resumo["disciplinas"])
            c3.metric("Alunos", resumo["alunos"])
            st.write(
                f"**Escola:** {(dados.get('escola') or {}).get('nome') or '—'} · "
                f"**Ano letivo:** {dados.get('ano_letivo') or '—'} · "
                f"**Professor(a):** {(dados.get('professor') or {}).get('nome') or '—'}"
            )
            for t in dados.get("turmas") or []:
                st.markdown(
                    f"- **{t.get('nome') or t.get('portal_name')}** ({t.get('codigo') or 's/código'}) — "
                    f"{len(t.get('disciplinas') or [])} disciplina(s), "
                    f"{len(t.get('alunos') or [])} aluno(s)"
                )
            if st.button("Importar para workspace", type="primary", key="cad_imp_apply"):
                doc = ws_store.aplicar_pacote_cadastros(dados)
                st.success(f"Pacote importado no workspace `{doc.get('id')}`.")
                st.json(doc.get("escola") or {})
        except Exception as exc:  # noqa: BLE001
            st.error(f"Pacote inválido: {exc}")
