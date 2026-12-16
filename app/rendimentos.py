# -*- coding: utf-8 -*-
"""Página Rendimentos: baixar fichas do portal e gerar rendimento_situacao."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st
from streamlit.components.v1 import html as st_html

from core import paths
from core import rendimentos as rend_core
from persistence import workspace_data as wdata

STATUS_FICHAS = paths.DATA_DIR / "fichas_status.json"
ESTADOS_ATIVOS = {"iniciando", "aguardando_login", "baixando"}


def _ler_status() -> dict:
    try:
        if STATUS_FICHAS.exists():
            return json.loads(STATUS_FICHAS.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def fichas_em_andamento(workspace_id: str) -> bool:
    stt = _ler_status()
    return bool(stt and stt.get("estado") in ESTADOS_ATIVOS
                and stt.get("workspace_id") == workspace_id)


def iniciar_download_fichas(ws: dict, turma_codigo: str = "", disciplina: str = "") -> str:
    wid = str(ws.get("id"))
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = paths.LOGS_DIR / f"fichas_{run_id}.log"
    status = {
        "run_id": run_id, "tipo": "fichas", "workspace_id": wid,
        "estado": "iniciando", "mensagem": "Iniciando download das fichas...",
        "iniciado_em": datetime.now().astimezone().isoformat(timespec="seconds"),
        "log_file": str(log_file), "resultado": None, "erro": None,
    }
    STATUS_FICHAS.parent.mkdir(parents=True, exist_ok=True)
    STATUS_FICHAS.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
    modulo = "jobs.portal_fichas"
    if getattr(sys, "frozen", False):
        cmd = [sys.executable, "--run-module", modulo]
    else:
        cmd = [sys.executable, "-m", modulo]
    cmd += ["--workspace-id", wid, "--run-id", run_id,
            "--status-file", str(STATUS_FICHAS), "--log-file", str(log_file)]
    if turma_codigo:
        cmd += ["--turma-codigo", turma_codigo]
    if disciplina:
        cmd += ["--disciplina", disciplina]
    kwargs = {"cwd": str(paths.PROJECT_ROOT)}
    if sys.platform == "win32":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen(cmd, **kwargs)
    st.session_state["fichas_run_id"] = run_id
    return run_id


def mostrar_andamento_fichas() -> None:
    status = _ler_status()
    if not status:
        return
    run_id = st.session_state.get("fichas_run_id")
    if run_id and status.get("run_id") != run_id:
        return
    estado = status.get("estado")
    if estado in ESTADOS_ATIVOS:
        st.warning(f"Download de fichas em andamento — {status.get('mensagem') or estado}")
    elif estado == "concluido":
        res = status.get("resultado") or {}
        st.success(
            f"Download concluído: {len(res.get('baixadas') or [])} ficha(s), "
            f"{len(res.get('falhas') or [])} falha(s)."
        )
    elif estado == "erro":
        st.error(f"Falha no download das fichas: {status.get('erro') or status.get('mensagem')}")
    log_file = Path(status.get("log_file") or "")
    if log_file.exists():
        linhas = log_file.read_text(encoding="utf-8", errors="replace").splitlines()
        with st.expander("Log do download de fichas",
                         expanded=estado in ESTADOS_ATIVOS or estado == "erro"):
            st.code("\n".join(linhas[-80:]) or "(sem log ainda)", language="text")


def render(user: dict | None, ws: dict | None = None) -> None:
    st.title("📊 Rendimentos — Fichas e Situação das Turmas")
    st.caption(
        "Baixe as Fichas de Rendimento (PDF) do portal iSeduc e gere a página "
        "**rendimento_situacao.html** (mesmo painel do SysAva: visão geral, detalhe por "
        "disciplina, aprovados, pendentes e recuperações RPT)."
    )
    if not ws:
        st.info("Selecione um workspace na barra lateral.")
        return
    wid = str(ws.get("id"))
    turmas = ws.get("turmas") or []
    if not turmas:
        st.warning("Workspace sem turmas.")
        return
    cloud = paths.modo_cloud()
    rodando = fichas_em_andamento(wid)
    if cloud:
        st.info("Modo nuvem: o download de fichas no portal está disponível apenas na versão desktop.")

    c1, c2, c3 = st.columns([2, 2, 2])
    map_t = {"Todas as turmas": None}
    map_t.update({f"{t.get('nome_portal')} ({t.get('codigo')})": t for t in turmas})
    sel_t = c1.selectbox("Turma para baixar", list(map_t.keys()), key="rend_sel_turma")
    turma = map_t[sel_t]
    if turma is None:
        disciplinas = sorted({d for t in turmas for d in (t.get("disciplinas") or [])})
        code_sel = ""
    else:
        disciplinas = list(turma.get("disciplinas") or [])
        code_sel = str(turma.get("codigo") or "")
    sel_d = c2.selectbox("Disciplina para baixar", ["Todas as disciplinas"] + disciplinas,
                         key="rend_sel_disc")
    disc_sel = "" if sel_d == "Todas as disciplinas" else sel_d
    if c3.button("📥 Baixar fichas de rendimento do portal", type="primary",
                 disabled=rodando or cloud, key="rend_btn_baixar"):
        iniciar_download_fichas(ws, code_sel, disc_sel)
        st.rerun()
    st.caption(
        "Abre o portal na tela de Notas de cada turma/disciplina, clica em "
        "**Ficha de Rendimento** e salva o PDF na pasta do workspace."
    )
    mostrar_andamento_fichas()
    st.divider()

    pasta = rend_core.pasta_fichas_workspace(wid)
    pdfs = sorted(pasta.glob("*.pdf"))
    st.markdown(f"### 📄 Fichas baixadas ({len(pdfs)})")
    if pdfs:
        df_pdfs = pd.DataFrame([
            {"Arquivo": p.name,
             "Tamanho (KB)": round(p.stat().st_size / 1024.0, 1),
             "Modificado em": datetime.fromtimestamp(p.stat().st_mtime).strftime("%d/%m/%Y %H:%M")}
            for p in pdfs
        ])
        st.dataframe(df_pdfs, use_container_width=True, hide_index=True)
        st.caption(f"Pasta: `{pasta}`")
        if st.button("🔄 Gerar / atualizar página rendimento_situacao", type="primary",
                     key="rend_btn_gerar"):
            try:
                res = rend_core.gerar_rendimento_workspace(wid)
                if res.get("ok"):
                    st.success(
                        f"Página gerada: {res['total_turmas']} turma(s), "
                        f"{res['total_pdfs']} PDF(s)."
                    )
                else:
                    st.warning("Não foi possível extrair dados das fichas. Confira os PDFs.")
                st.rerun()
            except Exception as exc:  # noqa: BLE001
                st.error(str(exc))
    else:
        st.info("Nenhuma ficha baixada ainda. Use o botão acima para baixar do portal.")
        return
    html_path = pasta / "rendimento_situacao.html"
    json_path = pasta / "rendimento_consolidado.json"
    if html_path.exists():
        st.divider()
        st.markdown("### 🖥️ Página rendimento_situacao")
        st.caption(f"Arquivo: `{html_path}`")
        try:
            html_txt = html_path.read_text(encoding="utf-8")
            dados = json.loads(json_path.read_text(encoding="utf-8")) if json_path.exists() else {}
            dturmas = dados.get("turmas") or {}
            n_disc = sum(len((t or {}).get("disciplinas") or {}) for t in dturmas.values())
            n_alunos = len({a.get("nome") for t in dturmas.values()
                            for d in ((t or {}).get("disciplinas") or {}).values()
                            for a in (d.get("alunos") or [])})
            m1, m2, m3 = st.columns(3)
            m1.metric("Turmas", len(dturmas))
            m2.metric("Disciplinas com ficha", n_disc)
            m3.metric("Alunos", n_alunos)
            b1, b2 = st.columns(2)
            b1.download_button(
                "⬇️ Baixar rendimento_situacao.html",
                data=html_txt.encode("utf-8"),
                file_name="rendimento_situacao.html",
                mime="text/html",
                key="rend_dl_html",
            )
            if json_path.exists():
                b2.download_button(
                    "⬇️ Baixar rendimento_consolidado.json",
                    data=json_path.read_text(encoding="utf-8").encode("utf-8"),
                    file_name="rendimento_consolidado.json",
                    mime="application/json",
                    key="rend_dl_json",
                )
            with st.expander("Pré-visualizar rendimento_situacao", expanded=True):
                st_html(html_txt, height=760, scrolling=True)
        except Exception as exc:  # noqa: BLE001
            st.error(f"Erro ao carregar a página gerada: {exc}")
    else:
        st.caption("Clique em **Gerar / atualizar página rendimento_situacao** para criar a página.")
