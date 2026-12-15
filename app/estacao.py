# -*- coding: utf-8 -*-
"""Estação de trabalho: telas de Aulas (coleta/registros), Notas e Backup anual."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core import backup as backup_mod  # noqa: E402
from core import paths  # noqa: E402
from persistence import workspace_data as wdata  # noqa: E402
from persistence import workspaces as ws_store  # noqa: E402

paths.garantir_dirs()
STATUS_COLETA = paths.DATA_DIR / "coleta_status.json"
ESTADOS_ATIVOS = {"iniciando", "aguardando_login", "coletando"}

st.set_page_config(page_title="prof_iseduc · Estação", page_icon="🎓", layout="wide")


def _ler_status() -> dict:
    try:
        if STATUS_COLETA.exists():
            return json.loads(STATUS_COLETA.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def _iniciar_coleta(tipo: str, workspace_id: str, turma_codigo: str = "",
                    disciplina: str = "", trimestre: int = 1) -> None:
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = paths.LOGS_DIR / f"coleta_{tipo}_{run_id}.log"
    status = {
        "run_id": run_id, "tipo": tipo, "workspace_id": workspace_id,
        "estado": "iniciando", "mensagem": "Iniciando coleta...",
        "iniciado_em": datetime.now().astimezone().isoformat(timespec="seconds"),
        "log_file": str(log_file), "resultado": None, "erro": None,
    }
    STATUS_COLETA.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
    cmd = [
        sys.executable, "-m", "jobs.portal_coleta",
        "--tipo", tipo, "--workspace-id", workspace_id,
        "--run-id", run_id, "--status-file", str(STATUS_COLETA),
        "--log-file", str(log_file),
    ]
    if tipo == "notas":
        cmd += ["--turma-codigo", turma_codigo, "--disciplina", disciplina,
                "--trimestre", str(int(trimestre))]
    kwargs = {"cwd": str(PROJECT_ROOT)}
    if sys.platform == "win32":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen(cmd, **kwargs)
    st.session_state["coleta_run_id"] = run_id


def _mostrar_andamento():
    status = _ler_status()
    run_id = st.session_state.get("coleta_run_id")
    if not status:
        return
    if run_id and status.get("run_id") != run_id:
        return
    estado = status.get("estado")
    if estado in ESTADOS_ATIVOS:
        st.warning(f"Coleta em andamento — {status.get('mensagem') or estado}")
    elif estado == "concluido":
        st.success(f"Coleta concluída — {status.get('mensagem') or ''}")
    elif estado == "erro":
        st.error(f"Falha na coleta: {status.get('erro') or status.get('mensagem')}")
    log_file = Path(status.get("log_file") or "")
    if log_file.exists():
        linhas = log_file.read_text(encoding="utf-8", errors="replace").splitlines()
        with st.expander("Log da coleta", expanded=estado in ESTADOS_ATIVOS or estado == "erro"):
            st.code("\n".join(linhas[-60:]) or "(sem log ainda)", language="text")


def _coleta_em_andamento(workspace_id: str, tipo: str) -> bool:
    status = _ler_status()
    run_id = st.session_state.get("coleta_run_id")
    return bool(
        status
        and status.get("estado") in ESTADOS_ATIVOS
        and (not run_id or status.get("run_id") == run_id)
        and status.get("workspace_id") == workspace_id
        and status.get("tipo") == tipo
    )


def _selecionar_workspace(key: str) -> dict | None:
    workspaces = ws_store.listar_workspaces()
    if not workspaces:
        st.info("Nenhum workspace criado ainda. Rode o bootloader primeiro (`run_bootloader.bat`).")
        return None
    opcoes = {f"{w.get('nome') or w.get('id')}": w for w in workspaces}
    chave = st.selectbox("Workspace", list(opcoes.keys()), key=key)
    return opcoes[chave]


def pagina_aulas():
    st.subheader("📚 Aulas — registros e coleta no portal")
    ws = _selecionar_workspace("est_aulas_ws")
    if not ws:
        return
    wid = str(ws.get("id"))
    dados = wdata.carregar_aulas_registradas(wid)
    c1, c2, c3 = st.columns(3)
    c1.metric("Registros coletados", dados.get("total", len(dados.get("registros") or [])))
    c2.metric("Turmas no workspace", len(ws.get("turmas") or []))
    c3.metric("Última coleta", (dados.get("coletado_em") or "—")[:19].replace("T", " "))
    ativo = _coleta_em_andamento(wid, "aulas")
    if st.button("Coletar registros de aulas no portal iSeduc", type="primary",
                 disabled=ativo, key="est_aulas_coletar"):
        _iniciar_coleta("aulas", wid)
        st.rerun()
    st.caption("Abre a janela do portal para login manual e lê a tela 'Registro de aulas' de cada turma/disciplina do workspace.")
    _mostrar_andamento()
    registros = dados.get("registros") or []
    if not registros:
        st.info("Nenhum registro de aula coletado ainda.")
        return
    df = pd.DataFrame(registros)
    f1, f2, f3 = st.columns(3)
    turmas = ["Todas"] + sorted(df.get("turma_codigo", pd.Series(dtype=str)).dropna().astype(str).unique())
    disciplinas = ["Todas"] + sorted(df.get("disciplina", pd.Series(dtype=str)).dropna().astype(str).unique())
    status_opts = ["Todos"] + sorted(df.get("status", pd.Series(dtype=str)).dropna().astype(str).unique())
    sel_t = f1.selectbox("Turma", turmas, key="est_aulas_f_turma")
    sel_d = f2.selectbox("Disciplina", disciplinas, key="est_aulas_f_disc")
    sel_s = f3.selectbox("Status", status_opts, key="est_aulas_f_status")
    if sel_t != "Todas":
        df = df[df.get("turma_codigo").astype(str) == sel_t]
    if sel_d != "Todas":
        df = df[df.get("disciplina").astype(str) == sel_d]
    if sel_s != "Todos":
        df = df[df.get("status").astype(str) == sel_s]
    st.caption(f"{len(df)} registro(s) exibido(s).")
    cols = [c for c in ["data", "horario", "turma_codigo", "disciplina", "status",
                        "data_cadastro", "turma", "nome_turma_portal"] if c in df.columns]
    st.dataframe(df[cols] if cols else df, use_container_width=True, hide_index=True)


def pagina_notas():
    st.subheader("📝 Notas — coleta e consulta no portal")
    ws = _selecionar_workspace("est_notas_ws")
    if not ws:
        return
    wid = str(ws.get("id"))
    turmas = ws.get("turmas") or []
    if not turmas:
        st.warning("Workspace sem turmas.")
        return
    map_t = {f"{t.get('nome_portal')} ({t.get('codigo')})": t for t in turmas}
    sel_t_key = st.selectbox("Turma", list(map_t.keys()), key="est_notas_turma")
    turma = map_t[sel_t_key]
    disciplinas = turma.get("disciplinas") or []
    if not disciplinas:
        st.warning("Turma sem disciplinas.")
        return
    disciplina = st.selectbox("Disciplina", disciplinas, key="est_notas_disc")
    trimestre = st.selectbox("Trimestre", [1, 2, 3], format_func=lambda x: f"{x}º trimestre",
                             key="est_notas_tri")
    ativo = _coleta_em_andamento(wid, "notas")
    if st.button("Coletar notas no portal iSeduc", type="primary", disabled=ativo,
                 key="est_notas_coletar"):
        _iniciar_coleta("notas", wid, str(turma.get("codigo") or ""), disciplina, trimestre)
        st.rerun()
    st.caption("Abre a janela do portal para login manual, entra em Notas e lê a aba do trimestre escolhido.")
    _mostrar_andamento()
    reg = wdata.obter_notas_portal(wid, str(turma.get("codigo") or ""), disciplina, trimestre)
    if not reg:
        st.info("Nenhuma coleta de notas para esta turma/disciplina/trimestre ainda.")
        return
    st.caption(f"Coletado em {reg.get('coletado_em')}")
    rows = (reg.get("dados") or {}).get("rows") or []
    if not rows:
        st.warning("Coleta sem alunos/notas.")
        return
    tabela = []
    for r in rows:
        linha = {"RA": r.get("ra"), "Aluno": r.get("nome")}
        for k, v in (r.get("valores") or {}).items():
            if k and k.upper() != "ESTUDANTE":
                linha[k] = v
        tabela.append(linha)
    df = pd.DataFrame(tabela)
    st.caption(f"{len(df)} aluno(s). Colunas: {', '.join((reg.get('dados') or {}).get('headers') or [])}")
    st.dataframe(df, use_container_width=True, hide_index=True)


def pagina_backup():
    st.subheader("💾 Backup de final de ano")
    workspaces = ws_store.listar_workspaces()
    if not workspaces:
        st.info("Nenhum workspace criado ainda.")
    opcoes = ["Todos os workspaces"] + [f"{w.get('nome') or w.get('id')}" for w in workspaces]
    sel = st.selectbox("O que incluir no backup", opcoes, key="est_backup_alvo")
    if st.button("Gerar backup de final de ano (.zip)", type="primary", key="est_backup_gerar"):
        try:
            wid = None
            if sel != "Todos os workspaces":
                wid = next(str(w.get("id")) for w in workspaces
                           if (w.get("nome") or w.get("id")) == sel)
            res = backup_mod.gerar_backup(wid)
            st.session_state["est_backup_bytes"] = res["bytes"]
            st.session_state["est_backup_nome"] = res["nome"]
            st.success(f"Backup gerado: {res['caminho']}")
            m = res["manifesto"]
            st.caption(f"{m.get('total_arquivos')} arquivo(s) · {len(m.get('workspaces') or [])} workspace(s)")
        except Exception as exc:  # noqa: BLE001
            st.error(f"Erro ao gerar backup: {exc}")
    if st.session_state.get("est_backup_bytes"):
        st.download_button(
            "Baixar backup (.zip)",
            data=st.session_state["est_backup_bytes"],
            file_name=st.session_state.get("est_backup_nome") or "backup_prof_iseduc.zip",
            mime="application/zip",
            key="est_backup_download",
        )
    st.divider()
    st.markdown("**Backups já gerados nesta máquina**")
    lista = backup_mod.listar_backups()
    if lista:
        st.dataframe(pd.DataFrame(lista), use_container_width=True, hide_index=True)
    else:
        st.caption("Nenhum backup gerado ainda.")


def main():
    st.title("prof_iseduc · Estação do Professor")
    st.caption("Coleta e consulta de aulas, notas e backup de final de ano.")
    with st.sidebar:
        st.markdown("### Navegação")
        pagina = st.radio("Tela", ["Aulas", "Notas", "Backup"], key="est_nav")
        st.divider()
        st.caption("Cadastros: `run_cadastros.bat` · Bootloader: `run_bootloader.bat`")
    if pagina == "Aulas":
        pagina_aulas()
    elif pagina == "Notas":
        pagina_notas()
    else:
        pagina_backup()


if __name__ == "__main__":
    main()
