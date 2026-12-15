# -*- coding: utf-8 -*-
"""Estação de trabalho: telas de Aulas (coleta/registros), Notas e Backup anual."""
from __future__ import annotations

import json
import re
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
from persistence import cofre as cofre_mod  # noqa: E402
from persistence import sessoes as sessoes_mod  # noqa: E402
from app import auth_ui  # noqa: E402

paths.garantir_dirs()
STATUS_COLETA = paths.DATA_DIR / "coleta_status.json"
ESTADOS_ATIVOS = {"iniciando", "aguardando_login", "coletando"}


def _ler_status() -> dict:
    try:
        if STATUS_COLETA.exists():
            return json.loads(STATUS_COLETA.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def _iniciar_coleta(tipo: str, workspace_id: str, turma_codigo: str = "",
                    disciplina: str = "", trimestre: int = 1,
                    trimestres: list[int] | None = None) -> None:
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = paths.LOGS_DIR / f"coleta_{tipo}_{run_id}.log"
    status = {
        "run_id": run_id, "tipo": tipo, "workspace_id": workspace_id,
        "estado": "iniciando", "mensagem": "Iniciando coleta...",
        "iniciado_em": datetime.now().astimezone().isoformat(timespec="seconds"),
        "log_file": str(log_file), "resultado": None, "erro": None,
    }
    STATUS_COLETA.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
    if getattr(sys, "frozen", False):
        cmd = [sys.executable, "--run-module", "jobs.portal_coleta",
               "--tipo", tipo, "--workspace-id", workspace_id,
               "--run-id", run_id, "--status-file", str(STATUS_COLETA),
               "--log-file", str(log_file)]
    else:
        cmd = [sys.executable, "-m", "jobs.portal_coleta",
               "--tipo", tipo, "--workspace-id", workspace_id,
               "--run-id", run_id, "--status-file", str(STATUS_COLETA),
               "--log-file", str(log_file)]
    if tipo == "notas":
        trims = trimestres or [int(trimestre)]
        cmd += ["--turma-codigo", turma_codigo, "--disciplina", disciplina,
                "--trimestres", ",".join(str(int(t)) for t in trims)]
    kwargs = {"cwd": str(paths.PROJECT_ROOT)}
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


def _ws_ativo(ws: dict | None) -> dict | None:
    if not ws:
        st.info("Selecione um workspace na barra lateral (ou crie um no bootloader).")
        return None
    return ws


def _secao_credenciais_portal(ws: dict | None) -> None:
    if not ws:
        return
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


def pagina_aulas(ws: dict | None):
    st.subheader("📚 Aulas — registros e coleta no portal")
    ws = _ws_ativo(ws)
    if not ws:
        return
    prof_ws = ws.get("professor") or {}
    st.caption(
        f"Professor(a) do workspace: {prof_ws.get('nome') or '—'} "
        f"(RA {prof_ws.get('ra') or '—'}). Na coleta, faça login no portal com as "
        "credenciais individuais deste professor."
    )
    wid = str(ws.get("id"))
    dados = wdata.carregar_aulas_registradas(wid)
    c1, c2, c3 = st.columns(3)
    c1.metric("Registros coletados", dados.get("total", len(dados.get("registros") or [])))
    c2.metric("Turmas no workspace", len(ws.get("turmas") or []))
    c3.metric("Última coleta", (dados.get("coletado_em") or "—")[:19].replace("T", " "))
    ativo = _coleta_em_andamento(wid, "aulas")
    cloud = paths.modo_cloud()
    if cloud:
        st.info("Modo nuvem: a coleta no portal está disponível apenas na versão desktop.")
    if st.button("Coletar registros de aulas no portal iSeduc", type="primary",
                 disabled=ativo or cloud, key="est_aulas_coletar"):
        _iniciar_coleta("aulas", wid)
        st.rerun()
    st.caption("Abre o portal e lê a tela 'Registro de aulas' de cada turma/disciplina do workspace. Se houver sessão/credenciais salvas no Windows, tenta entrar automaticamente; senão aguarda login manual.")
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


def pagina_notas(ws: dict | None):
    st.subheader("📝 Notas — coleta e consulta no portal")
    ws = _ws_ativo(ws)
    if not ws:
        return
    prof_ws = ws.get("professor") or {}
    st.caption(
        f"Professor(a) do workspace: {prof_ws.get('nome') or '—'} "
        f"(RA {prof_ws.get('ra') or '—'}). Na coleta, faça login no portal com as "
        "credenciais individuais deste professor."
    )
    wid = str(ws.get("id"))
    turmas = ws.get("turmas") or []
    if not turmas:
        st.warning("Workspace sem turmas.")
        return
    map_t = {"Todas as turmas": None}
    map_t.update({f"{t.get('nome_portal')} ({t.get('codigo')})": t for t in turmas})
    sel_t_key = st.selectbox("Turma", list(map_t.keys()), key="est_notas_turma")
    turma = map_t[sel_t_key]
    if turma is None:
        disciplinas = sorted({d for t in turmas for d in (t.get("disciplinas") or [])})
        turma_codigo = ""
    else:
        disciplinas = list(turma.get("disciplinas") or [])
        turma_codigo = str(turma.get("codigo") or "")
    if not disciplinas:
        st.warning("Sem disciplinas no workspace.")
        return
    disc_opcoes = ["Todas as disciplinas"] + disciplinas
    sel_disc = st.selectbox("Disciplina", disc_opcoes, key="est_notas_disc")
    disciplina = "" if sel_disc == "Todas as disciplinas" else sel_disc
    tri_opcoes = {"Todos os trimestres (1, 2, 3)": [1, 2, 3],
                  "1º trimestre": [1], "2º trimestre": [2], "3º trimestre": [3]}
    sel_tri = st.selectbox("Trimestre", list(tri_opcoes.keys()), key="est_notas_tri")
    trimestres = tri_opcoes[sel_tri]
    ativo = _coleta_em_andamento(wid, "notas")
    cloud = paths.modo_cloud()
    if cloud:
        st.info("Modo nuvem: a coleta no portal está disponível apenas na versão desktop.")
    if st.button("Coletar notas no portal iSeduc", type="primary", disabled=ativo or cloud,
                 key="est_notas_coletar"):
        _iniciar_coleta("notas", wid, turma_codigo, disciplina, trimestres=trimestres)
        st.rerun()
    st.caption(
        "Coleta as notas no portal. Se houver sessão/credenciais salvas no Windows, tenta entrar automaticamente; senão aguarda login manual. "
        "Use 'Todas as disciplinas' e 'Todos os trimestres' para o backup completo de notas."
    )
    _mostrar_andamento()

    snapshots = wdata.carregar_notas_portal(wid)
    filtrados = {}
    for chave, reg in snapshots.items():
        if turma_codigo and str(reg.get("turma_codigo")) != turma_codigo:
            continue
        if disciplina and str(reg.get("disciplina")) != disciplina:
            continue
        if int(reg.get("trimestre") or 0) not in trimestres:
            continue
        filtrados[chave] = reg
    if not filtrados:
        st.info("Nenhuma coleta de notas para os filtros escolhidos ainda.")
        return
    resumo = []
    for reg in filtrados.values():
        rows = (reg.get("dados") or {}).get("rows") or []
        resumo.append({
            "Turma": reg.get("turma_codigo"),
            "Disciplina": reg.get("disciplina"),
            "Trimestre": f"{reg.get('trimestre')}º",
            "Alunos": len(rows),
            "Coletado em": (reg.get("coletado_em") or "")[:19].replace("T", " "),
        })
    st.caption(f"{len(filtrados)} coleta(s) salva(s) para os filtros atuais.")
    st.dataframe(pd.DataFrame(resumo), use_container_width=True, hide_index=True)
    chave_sel = st.selectbox("Ver tabela da coleta", sorted(filtrados.keys()),
                             key="est_notas_ver")
    reg = filtrados[chave_sel]
    st.caption(
        f"Turma {reg.get('turma_codigo')} · {reg.get('disciplina')} · "
        f"{reg.get('trimestre')}º trimestre · coletado em {reg.get('coletado_em')}"
    )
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


def pagina_backup(user: dict):
    st.subheader("💾 Backup de final de ano")
    workspaces = auth_ui.workspaces_do_usuario(user)
    if not workspaces:
        st.info("Nenhum workspace vinculado a este professor.")
        return
    ids_usuario = [str(w.get("id")) for w in workspaces]
    opcoes = ["Todos os meus workspaces"] + [f"{w.get('nome') or w.get('id')}" for w in workspaces]
    sel = st.selectbox("O que incluir no backup", opcoes, key="est_backup_alvo")
    if st.button("Gerar backup de final de ano (.zip)", type="primary", key="est_backup_gerar"):
        try:
            wid = None
            if sel != "Todos os meus workspaces":
                wid = next(str(w.get("id")) for w in workspaces
                           if (w.get("nome") or w.get("id")) == sel)
            res = backup_mod.gerar_backup(wid, workspace_ids=None if wid else ids_usuario)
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
    user = auth_ui.garantir_login()
    st.title("prof_iseduc · Estação do Professor")
    st.caption("Coleta e consulta de aulas, notas e backup de final de ano.")
    with st.sidebar:
        st.markdown("### Navegação")
        pagina = st.radio("Tela", ["Aulas", "Notas", "Backup"], key="est_nav")
    user, ws = auth_ui.sidebar_usuario_e_workspace()
    _secao_credenciais_portal(ws)
    with st.sidebar:
        st.divider()
        st.caption("Cadastros: `run_cadastros.bat` · Bootloader: `run_bootloader.bat`")
    if pagina == "Aulas":
        pagina_aulas(ws)
    elif pagina == "Notas":
        pagina_notas(ws)
    else:
        pagina_backup(user)


if __name__ == "__main__":
    try:
        st.set_page_config(page_title="prof_iseduc · Estação", page_icon="🎓", layout="wide")
    except Exception:
        pass
    main()
