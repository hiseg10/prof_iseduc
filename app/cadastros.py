# -*- coding: utf-8 -*-
"""Cadastros: importação/exportação do pacote prof_iseduc <-> SysAva."""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core import cadastros as cad  # noqa: E402
from core import paths  # noqa: E402
from persistence import workspaces as ws_store  # noqa: E402
from app import auth_ui  # noqa: E402


def _preview_e_importar(dados: dict) -> None:
    st.success("Pacote válido.")
    resumo = cad.resumo_pacote(dados)
    c1, c2, c3 = st.columns(3)
    c1.metric("Turmas", resumo["turmas"])
    c2.metric("Disciplinas", resumo["disciplinas"])
    c3.metric("Alunos", resumo["alunos"])
    st.write(
        f"**Escola:** {(dados.get('escola') or {}).get('nome') or '-'} · "
        f"**Ano letivo:** {dados.get('ano_letivo') or '-'} · "
        f"**Professor(a):** {(dados.get('professor') or {}).get('nome') or '-'}"
    )
    for t in dados.get("turmas") or []:
        st.markdown(
            f"- **{t.get('nome') or t.get('portal_name')}** ({t.get('codigo') or 's/código'}) - "
            f"{len(t.get('disciplinas') or [])} disciplina(s), "
            f"{len(t.get('alunos') or [])} aluno(s)"
        )
    if st.button("Importar para workspace", type="primary", key="cad_imp_apply"):
        doc = ws_store.aplicar_pacote_cadastros(dados)
        st.success(f"Pacote importado no workspace `{doc.get('id')}`.")
        st.json(doc.get("escola") or {})


def render(user: dict | None = None, ws: dict | None = None) -> None:
    user = user or auth_ui.usuario_logado() or auth_ui.garantir_login()
    st.title("📦 Cadastros · Importar / Exportar")
    st.caption(
        "Exporte os cadastros extraídos do iSeduc (escola, turmas, disciplinas e alunos) "
        "para importar no SysAva, ou importe um pacote de cadastros para um workspace."
    )
    tab_exp, tab_imp = st.tabs(["⬆️ Exportar para SysAva", "⬇️ Importar pacote"])

    with tab_exp:
        if not ws:
            st.info("Selecione um workspace na barra lateral (ou rode o bootloader primeiro).")
        else:
            resumo = cad.resumo_pacote(cad.montar_pacote(ws))
            c1, c2, c3 = st.columns(3)
            c1.metric("Turmas", resumo["turmas"])
            c2.metric("Disciplinas", resumo["disciplinas"])
            c3.metric("Alunos", resumo["alunos"])
            st.caption(
                f"Escola: {(ws.get('escola') or {}).get('nome') or '—'} · "
                f"Ano letivo: {ws.get('ano_letivo') or '—'} · "
                f"Professor(a): {(ws.get('professor') or {}).get('nome') or '—'}"
            )
            try:
                dados_zip = cad.exportar_pacote_zip(ws)
                st.download_button(
                    "Baixar pacote de cadastros (.zip)",
                    data=dados_zip,
                    file_name=f"cadastros_{ws.get('id')}.zip",
                    mime="application/zip",
                    type="primary",
                    key="cad_exp_download",
                )
                st.caption(
                    "O .zip contém `cadastros.json`, `manifest.json` e CSVs. "
                    "No SysAva: Admin → Configuração → Importar Cadastros."
                )
                st.divider()
                st.markdown("**Pasta de troca com o SysAva (em Documentos\\prof_iseduc)**")
                st.caption(f"Pasta: `{paths.TROCA_DIR}`")
                if st.button("Salvar pacote .zip na pasta do app", key="cad_exp_salvar_pasta"):
                    paths.garantir_dirs()
                    destino = paths.TROCA_DIR / f"cadastros_{ws.get('id')}.zip"
                    destino.write_bytes(dados_zip)
                    st.success(f"Pacote salvo em: `{destino}`")
            except Exception as exc:  # noqa: BLE001
                st.error(f"Não foi possível gerar o pacote: {exc}")

    with tab_imp:
        st.markdown(
            "Envie um pacote `.zip` ou `.json` (gerado pelo prof_iseduc ou exportado pelo SysAva), "
            "ou escolha um pacote salvo na pasta de troca (`troca_sysava`) na pasta do app. "
            "A importação cria/atualiza um workspace separado por escola/ano/professor."
        )
        dados_para_importar = None
        up = st.file_uploader("Pacote de cadastros (.zip ou .json)", type=["zip", "json"],
                              key="cad_imp_upload")
        if up is not None:
            try:
                dados_para_importar = cad.ler_pacote(up.getvalue())
            except Exception as exc:  # noqa: BLE001
                st.error(f"Pacote inválido: {exc}")
        if dados_para_importar is None:
            st.divider()
            st.markdown("**Pacotes na pasta de troca com o SysAva**")
            paths.garantir_dirs()
            arquivos = sorted(
                [p for p in paths.TROCA_DIR.iterdir()
                 if p.is_file() and p.suffix.lower() in (".zip", ".json")],
                key=lambda p: p.name, reverse=True,
            )
            if arquivos:
                sel_arq = st.selectbox("Arquivo na pasta de troca", [p.name for p in arquivos],
                                       key="cad_imp_pasta_sel")
                if st.button("Carregar pacote da pasta", key="cad_imp_pasta_btn"):
                    try:
                        caminho = paths.TROCA_DIR / sel_arq
                        st.session_state["cad_imp_pasta_dados"] = cad.ler_pacote(caminho.read_bytes())
                    except Exception as exc:  # noqa: BLE001
                        st.error(f"Pacote inválido: {exc}")
                dados_para_importar = st.session_state.get("cad_imp_pasta_dados")
                st.caption(f"Pasta: `{paths.TROCA_DIR}`")
            else:
                st.caption(
                    f"Nenhum `.zip`/`.json` em `{paths.TROCA_DIR}`. "
                    "Use o botão de salvar na aba Exportar para gravar o pacote aí."
                )
        if dados_para_importar is not None:
            _preview_e_importar(dados_para_importar)


def main() -> None:
    try:
        st.set_page_config(page_title="prof_iseduc · Cadastros", page_icon="📦", layout="wide")
    except Exception:
        pass
    user = auth_ui.garantir_login()
    user, ws = auth_ui.sidebar_usuario_e_workspace()
    render(user, ws)


if __name__ == "__main__":
    main()
