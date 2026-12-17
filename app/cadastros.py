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
from core import sysava_import as sysava_imp  # noqa: E402
from persistence import dados_sysava as ds_store  # noqa: E402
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
    tab_exp, tab_imp, tab_sys = st.tabs([
        "⬆️ Exportar para SysAva", "⬇️ Importar pacote",
        "🔄 Importar notas/frequência/aulas/grade do SysAva",
    ])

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

    with tab_sys:
        st.markdown("### 🔄 Importar dados pedagógicos do SysAva")
        st.caption(
            "Importa **notas** (`student_scores.json`), **frequência** (`student_attendance.json`), "
            "**aulas** (`aulas_coletadas.json`/`historico_aulas`) e **grade horária** "
            "(`grade_horaria.json`/`weekly_schedule`) do SysAva para o workspace ativo. "
            "Aceita a pasta do SysAva (raiz, `data/` ou pasta de backup) ou um `.zip` de backup "
            "com `plugins/` e `banco/` (ex.: gerado por `backup_ano_2026.py`)."
        )
        if not ws:
            st.warning("Selecione um workspace ativo na barra lateral antes de importar.")
        else:
            wid = str(ws.get("id"))
            meta_imp = ds_store.carregar_importacao_meta(wid)
            if meta_imp:
                st.caption(
                    f"Última importação do SysAva: {meta_imp.get('importado_em', '')[:19].replace('T', ' ')} · "
                    f"origem: `{meta_imp.get('origem', '')}`"
                )
            pasta_sys = st.text_input(
                "Pasta do SysAva (raiz do projeto ou pasta de backup)",
                value=st.session_state.get("cad_sys_pasta", r"D:\Florestan\Apps\SysAva"),
                placeholder=r"Ex.: D:\Florestan\Apps\SysAva",
                key="cad_sys_pasta",
            )
            zip_sys = st.file_uploader(
                "Ou envie um .zip do SysAva (backup com plugins/ e banco/)",
                type=["zip"], key="cad_sys_zip",
            )
            c_p1, c_p2, c_p3, c_p4 = st.columns(4)
            p_notas = c_p1.checkbox("Notas", value=True, key="cad_sys_p_notas")
            p_freq = c_p2.checkbox("Frequência", value=True, key="cad_sys_p_freq")
            p_aulas = c_p3.checkbox("Aulas", value=True, key="cad_sys_p_aulas")
            p_grade = c_p4.checkbox("Grade horária", value=True, key="cad_sys_p_grade")
            simular_sys = st.checkbox("Apenas analisar (simulação — não grava)",
                                      key="cad_sys_simular")
            if st.button("Analisar / Importar dados do SysAva", type="primary",
                         key="cad_sys_btn_importar"):
                origem = None
                if zip_sys is not None:
                    origem = zip_sys.getvalue()
                elif pasta_sys and Path(pasta_sys).expanduser().exists():
                    origem = Path(pasta_sys).expanduser()
                if origem is None:
                    st.error("Informe uma pasta existente do SysAva ou envie um arquivo .zip.")
                else:
                    try:
                        res = sysava_imp.importar(
                            ws, origem, aplicar=not simular_sys,
                            partes={"notas": p_notas, "frequencia": p_freq,
                                    "aulas": p_aulas, "grade": p_grade},
                        )
                        st.session_state["cad_sys_result"] = res
                        if not simular_sys:
                            st.success("Dados do SysAva importados para o workspace ativo.")
                        else:
                            st.info("Simulação concluída — nada foi gravado.")
                    except Exception as exc:  # noqa: BLE001
                        st.error(f"Falha ao importar do SysAva: {exc}")
            res = st.session_state.get("cad_sys_result")
            if res:
                st.json({k: res.get(k) for k in ("ok", "aplicado", "origem", "arquivos", "avisos")})
                partes = res.get("partes") or {}
                if "notas" in partes:
                    n = partes["notas"]
                    st.markdown(
                        f"- **Notas:** {n.get('turmas', 0)} turma(s) · {n.get('disciplinas', 0)} "
                        f"disciplina(s)/turma · {n.get('trimestres', 0)} trimestre(s) · "
                        f"{n.get('alunos', 0)} aluno(s) — salvas em Notas (caderno local)."
                        + (f" RPT importadas: {n.get('recuperacoes')}." if n.get("recuperacoes") else "")
                    )
                if "frequencia" in partes:
                    fq = partes["frequencia"]
                    st.markdown(
                        f"- **Frequência:** {fq.get('registros', 0)} registro(s) · "
                        f"{fq.get('turmas', 0)} turma(s) · {fq.get('disciplinas', 0)} disciplina(s) · "
                        f"{fq.get('alunos', 0)} aluno(s) · {fq.get('datas', 0)} data(s)."
                    )
                if "aulas" in partes:
                    au = partes["aulas"]
                    st.markdown(
                        f"- **Aulas:** {au.get('novas', 0)} nova(s) de {au.get('encontradas', 0)} "
                        f"encontrada(s) · total no workspace: {au.get('total', 0)}."
                    )
                if "grade" in partes:
                    gr = partes["grade"]
                    st.markdown(
                        f"- **Grade horária:** {gr.get('turmas', 0)} turma(s) · {gr.get('slots', 0)} "
                        f"aula(s) · {gr.get('rotulos', 0)} rótulo(s) — veja em Configurações → Grade semanal."
                    )
                for av in res.get("avisos") or []:
                    st.warning(av)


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
