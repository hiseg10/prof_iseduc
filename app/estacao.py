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
from persistence import notas_locais as nl_mod  # noqa: E402
from persistence import recuperacao as rec_mod  # noqa: E402
from persistence import dados_sysava as ds_sys_store  # noqa: E402
from persistence import planejamento as plan_mod  # noqa: E402
from app import auth_ui  # noqa: E402

paths.garantir_dirs()
STATUS_COLETA = paths.DATA_DIR / "coleta_status.json"
STATUS_REGISTRO = paths.DATA_DIR / "registro_status.json"
ESTADOS_ATIVOS = {"iniciando", "aguardando_login", "coletando"}
ESTADOS_REGISTRO = {"iniciando", "aguardando_login", "registrando"}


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


def _render_andamento_coleta(status: dict) -> None:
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


@st.fragment(run_every="1s")
def _acompanhar_coleta_ativa(run_esperado: str = "") -> None:
    status = _ler_status()
    if not status or status.get("estado") not in ESTADOS_ATIVOS:
        st.rerun(scope="app")
        return
    if run_esperado and status.get("run_id") != run_esperado:
        st.rerun(scope="app")
        return
    _render_andamento_coleta(status)


def _mostrar_andamento():
    status = _ler_status()
    run_id = st.session_state.get("coleta_run_id")
    if not status:
        return
    if run_id and status.get("run_id") != run_id:
        return
    estado = status.get("estado")
    if estado in ESTADOS_ATIVOS:
        _acompanhar_coleta_ativa(str(status.get("run_id") or ""))
    else:
        _render_andamento_coleta(status)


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


def _ler_status_registro() -> dict:
    try:
        if STATUS_REGISTRO.exists():
            return json.loads(STATUS_REGISTRO.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def _iniciar_registro(tipo: str, workspace_id: str, *, plano_ids: list[str] | None = None,
                      turma_codigo: str = "", disciplina: str = "", trimestre: int = 1,
                      alvos: list[str] | None = None, dry_run: bool = False) -> None:
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = paths.LOGS_DIR / f"registro_{tipo}_{run_id}.log"
    status = {
        "run_id": run_id, "tipo": tipo, "workspace_id": workspace_id,
        "estado": "iniciando", "mensagem": "Iniciando registro no portal...",
        "iniciado_em": datetime.now().astimezone().isoformat(timespec="seconds"),
        "log_file": str(log_file), "resultado": None, "erro": None,
    }
    STATUS_REGISTRO.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
    modulo = "jobs.portal_registro"
    if getattr(sys, "frozen", False):
        cmd = [sys.executable, "--run-module", modulo, "--tipo", tipo, "--workspace-id", workspace_id]
    else:
        cmd = [sys.executable, "-m", modulo, "--tipo", tipo, "--workspace-id", workspace_id]
    cmd += ["--run-id", run_id, "--status-file", str(STATUS_REGISTRO),
            "--log-file", str(log_file)]
    if tipo == "aulas":
        if plano_ids:
            cmd += ["--plano-ids", ",".join(str(x) for x in plano_ids)]
    else:
        cmd += ["--turma-codigo", turma_codigo, "--disciplina", disciplina,
                "--trimestre", str(int(trimestre)),
                "--alvos", ",".join(alvos or ["NM1", "NM2", "NM3"])]
    if dry_run:
        cmd.append("--dry-run")
    kwargs = {"cwd": str(paths.PROJECT_ROOT)}
    if sys.platform == "win32":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen(cmd, **kwargs)
    st.session_state["registro_run_id"] = run_id


def _render_andamento_registro(status: dict) -> None:
    estado = status.get("estado")
    if estado in ESTADOS_REGISTRO:
        st.warning(f"Registro em andamento — {status.get('mensagem') or estado}")
    elif estado == "concluido":
        res = status.get("resultado") or {}
        if res.get("ok"):
            st.success(f"Registro concluído — {status.get('mensagem') or ''}")
        else:
            st.warning(f"Registro concluído com pendências — {status.get('mensagem') or ''}")
        if status.get("tipo") == "aulas":
            st.caption(f"Registradas: {len(res.get('registrados') or [])} · falhas: {len(res.get('falhas') or [])}")
        else:
            st.caption(
                f"Alunos: {res.get('alunos_processados', 0)} · células: {res.get('celulas_digitadas', 0)} "
                f"· divergências: {res.get('total_divergentes', 0)}"
            )
    elif estado == "erro":
        st.error(f"Falha no registro: {status.get('erro') or status.get('mensagem')}")
    log_file = Path(status.get("log_file") or "")
    if log_file.exists():
        linhas = log_file.read_text(encoding="utf-8", errors="replace").splitlines()
        with st.expander("Log do registro", expanded=estado in ESTADOS_REGISTRO or estado == "erro"):
            st.code("\n".join(linhas[-80:]) or "(sem log ainda)", language="text")


@st.fragment(run_every="1s")
def _acompanhar_registro_ativo(run_esperado: str = "") -> None:
    status = _ler_status_registro()
    if not status or status.get("estado") not in ESTADOS_REGISTRO:
        st.rerun(scope="app")
        return
    if run_esperado and status.get("run_id") != run_esperado:
        st.rerun(scope="app")
        return
    _render_andamento_registro(status)


def _mostrar_andamento_registro() -> None:
    status = _ler_status_registro()
    if not status:
        return
    run_id = st.session_state.get("registro_run_id")
    if run_id and status.get("run_id") != run_id:
        return
    estado = status.get("estado")
    if estado in ESTADOS_REGISTRO:
        _acompanhar_registro_ativo(str(status.get("run_id") or ""))
    else:
        _render_andamento_registro(status)


def _registro_em_andamento(workspace_id: str, tipo: str) -> bool:
    status = _ler_status_registro()
    return bool(status and status.get("estado") in ESTADOS_REGISTRO
                and status.get("workspace_id") == workspace_id
                and status.get("tipo") == tipo)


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
    st.divider()
    st.markdown("### 🗓️ Registrar planos de aula no portal")
    planos_fila = plan_mod.carregar_planos(wid)
    elegiveis = [p for p in planos_fila
                 if str(p.get("status") or "").lower() in ("pronto", "pendente")]
    if not elegiveis:
        st.info(
            "Nenhum plano pendente/pronto na fila. Cadastre em **Planejamento → Aula individual** "
            "e marque como **Pronto** (ou use os planos pendentes)."
        )
    else:
        st.caption(
            "Os planos com status **Pronto** aparecem marcados por padrão. Pendentes também podem ser "
            "selecionados. O registro preenche Tipo de Aula, Data, Horário, Conteúdo, Estratégia e a "
            "lista de faltas, e marca o plano como **Registrado** ao concluir."
        )
        opcoes_pl = {}
        for p in elegiveis:
            faltas_n = len((p.get("frequencia") or {}).get("faltas") or [])
            rotulo = (f"{p.get('id')} · {p.get('turma_codigo')} · {p.get('disciplina')} · "
                      f"aula {p.get('numero_aula')} · {p.get('data_planejada')} {p.get('horario') or ''} "
                      f"[{p.get('status')}] · faltas: {faltas_n}")
            opcoes_pl[rotulo] = str(p.get("id"))
        padrao_pl = [rot for rot, pid in opcoes_pl.items()
                     if str(next((p.get("status") for p in elegiveis if str(p.get("id")) == pid), "")).lower() == "pronto"]
        if not padrao_pl:
            padrao_pl = list(opcoes_pl.keys())
        sel_planos = st.multiselect("Planos para registrar no portal", list(opcoes_pl.keys()),
                                    default=padrao_pl, key="est_aulas_reg_planos")
        simular_aulas = st.checkbox("Simulação (não grava no portal)", key="est_aulas_reg_sim")
        ativo_reg = _registro_em_andamento(wid, "aulas")
        if st.button("Registrar planos selecionados no portal", type="primary",
                     disabled=ativo_reg or cloud or not sel_planos, key="est_aulas_registrar"):
            ids_sel = [opcoes_pl[x] for x in sel_planos]
            _iniciar_registro("aulas", wid, plano_ids=ids_sel, dry_run=simular_aulas)
            st.rerun()
    _mostrar_andamento_registro()
    st.divider()
    freq_sys = ds_sys_store.carregar_frequencia(wid)
    freq_regs = freq_sys.get("registros") or []
    if freq_regs:
        with st.expander(f"📋 Frequência importada do SysAva ({len(freq_regs)} registro(s))", expanded=False):
            df_freq = pd.DataFrame(freq_regs)
            ft1, ft2 = st.columns(2)
            op_t = ["Todas"] + sorted(df_freq.get("turma_codigo", pd.Series(dtype=str)).dropna().astype(str).unique())
            op_d = ["Todas"] + sorted(df_freq.get("disciplina", pd.Series(dtype=str)).dropna().astype(str).unique())
            sel_ft = ft1.selectbox("Turma (frequência SysAva)", op_t, key="est_freq_sys_turma")
            sel_fd = ft2.selectbox("Disciplina (frequência SysAva)", op_d, key="est_freq_sys_disc")
            if sel_ft != "Todas":
                df_freq = df_freq[df_freq.get("turma_codigo").astype(str) == sel_ft]
            if sel_fd != "Todas":
                df_freq = df_freq[df_freq.get("disciplina").astype(str) == sel_fd]
            st.caption(f"{len(df_freq)} registro(s) · importado em {freq_sys.get('importado_em', '')[:19].replace('T', ' ')}")
            cols_f = [c for c in ["data", "turma_codigo", "disciplina", "ra", "nome", "status"] if c in df_freq.columns]
            st.dataframe(df_freq[cols_f] if cols_f else df_freq, use_container_width=True, hide_index=True)
    st.divider()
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
    st.divider()
    with st.expander("✍️ Lançar / atualizar notas no portal", expanded=False):
        st.caption(
            "Edite as notas (0 a 10) na tabela, salve localmente se quiser e use "
            "**Registrar/atualizar notas no portal** para gravar as colunas NM1/NM2/NM3 no iSeduc. "
            "Ao final o robô clica em Recalcular Média, recarrega a página e confere as notas."
        )
        map_edit = {f"{t.get('nome_portal')} ({t.get('codigo')})": t for t in turmas}
        c_e1, c_e2, c_e3 = st.columns(3)
        sel_te = c_e1.selectbox("Turma (lançamento)", list(map_edit.keys()), key="est_notas_edit_turma")
        turma_e = map_edit[sel_te]
        code_e = str(turma_e.get("codigo") or "")
        discs_e = list(turma_e.get("disciplinas") or [])
        if not discs_e:
            st.info("Turma sem disciplinas.")
        else:
            sel_de = c_e2.selectbox("Disciplina (lançamento)", discs_e, key="est_notas_edit_disc")
            tri_e = c_e3.selectbox("Trimestre (lançamento)", [1, 2, 3],
                                   format_func=lambda x: f"{x}º trimestre",
                                   key="est_notas_edit_tri")
            cols_notas = ["NM1", "NM2", "NM3"]
            local_notas = nl_mod.obter_notas_local(wid, code_e, sel_de, tri_e)
            linhas_notas = []
            if local_notas and local_notas.get("rows"):
                for r in local_notas.get("rows") or []:
                    vals = r.get("valores") or {}
                    linhas_notas.append({
                        "RA": str(r.get("ra") or ""), "Aluno": r.get("nome") or "",
                        **{c: vals.get(c, "") for c in cols_notas},
                    })
            else:
                snap_e = wdata.obter_notas_portal(wid, code_e, sel_de, tri_e)
                snap_rows = ((snap_e or {}).get("dados") or {}).get("rows") or []
                if snap_rows:
                    for r in snap_rows:
                        vals = r.get("valores") or {}
                        linhas_notas.append({
                            "RA": str(r.get("ra") or ""), "Aluno": r.get("nome") or "",
                            **{c: vals.get(c, "") for c in cols_notas},
                        })
                else:
                    for a in turma_e.get("alunos") or []:
                        linhas_notas.append({
                            "RA": str(a.get("ra") or ""), "Aluno": a.get("nome") or "",
                            **{c: "" for c in cols_notas},
                        })
            df_notas = pd.DataFrame(linhas_notas, columns=["RA", "Aluno"] + cols_notas)
            edit_notas = st.data_editor(
                df_notas,
                column_config={
                    "RA": st.column_config.TextColumn(disabled=True),
                    "Aluno": st.column_config.TextColumn(disabled=True),
                    "NM1": st.column_config.TextColumn(help="Nota de 0 a 10"),
                    "NM2": st.column_config.TextColumn(help="Nota de 0 a 10"),
                    "NM3": st.column_config.TextColumn(help="Nota de 0 a 10"),
                },
                hide_index=True,
                use_container_width=True,
                key=f"est_notas_editor_{wid}_{code_e}_{sel_de}_{tri_e}",
            )
            ativo_reg_n = _registro_em_andamento(wid, "notas")

            def _rows_para_salvar(df) -> list[dict]:
                saida = []
                for _, r in df.iterrows():
                    ra = str(r.get("RA") or "").strip()
                    if not ra:
                        continue
                    saida.append({
                        "ra": ra, "nome": str(r.get("Aluno") or "").strip(),
                        "valores": {c: ("" if pd.isna(r.get(c)) else str(r.get(c)).strip())
                                    for c in cols_notas},
                    })
                return saida

            b_e1, b_e2 = st.columns(2)
            if b_e1.button("Salvar notas localmente", key="est_notas_salvar_local"):
                rows_save = _rows_para_salvar(edit_notas)
                nl_mod.salvar_notas_local(wid, code_e, sel_de, tri_e, rows_save, cols_notas)
                st.success(f"{len(rows_save)} aluno(s) salvos no caderno local.")
                st.rerun()
            simular_notas = st.checkbox("Simulação (não grava no portal)", key="est_notas_reg_sim")
            if b_e2.button("Registrar/atualizar notas no portal", type="primary",
                           disabled=ativo_reg_n or cloud, key="est_notas_registrar"):
                rows_save = _rows_para_salvar(edit_notas)
                nl_mod.salvar_notas_local(wid, code_e, sel_de, tri_e, rows_save, cols_notas)
                _iniciar_registro("notas", wid, turma_codigo=code_e, disciplina=sel_de,
                                  trimestre=tri_e, alvos=cols_notas, dry_run=simular_notas)
                st.rerun()

    with st.expander("♻️ Lançar recuperação (RPT) no portal", expanded=False):
        st.caption(
            "Preencha a nota de recuperação do trimestre (coluna 1RPT/2RPT/3RPT na aba "
            "**RESULTADO DO TRIMESTRE** do portal). O robô grava a RPT, recalcula a média, "
            "recarrega a página e confere a nota relida. "
            "**Notas abaixo de 6,0 são descartadas** (o aluno deve repetir a recuperação). "
            "Só envia para aluno com média > 0 no portal (que já tem notas); média zero é ignorada."
        )
        map_rec = {f"{t.get('nome_portal')} ({t.get('codigo')})": t for t in turmas}
        c_r1, c_r2, c_r3 = st.columns(3)
        sel_tr = c_r1.selectbox("Turma (recuperação)", list(map_rec.keys()), key="est_rec_turma")
        turma_r = map_rec[sel_tr]
        code_r = str(turma_r.get("codigo") or "")
        discs_r = list(turma_r.get("disciplinas") or [])
        if not discs_r:
            st.info("Turma sem disciplinas.")
        else:
            sel_dr = c_r2.selectbox("Disciplina (recuperação)", discs_r, key="est_rec_disc")
            tri_r = c_r3.selectbox(
                "Trimestre (recuperação)", [1, 2, 3],
                format_func=lambda x: f"{x}º trimestre — {x}RPT", key="est_rec_tri")
            local_rec = rec_mod.obter_recuperacao_local(wid, code_r, sel_dr, tri_r)
            linhas_rec = []
            if local_rec and local_rec.get("rows"):
                for r in local_rec.get("rows") or []:
                    linhas_rec.append({
                        "RA": str(r.get("ra") or ""),
                        "Aluno": r.get("nome") or "",
                        "RPT": r.get("nota", ""),
                    })
            else:
                for a in turma_r.get("alunos") or []:
                    linhas_rec.append({
                        "RA": str(a.get("ra") or ""),
                        "Aluno": a.get("nome") or "",
                        "RPT": "",
                    })
            df_rec = pd.DataFrame(linhas_rec, columns=["RA", "Aluno", "RPT"])
            edit_rec = st.data_editor(
                df_rec,
                column_config={
                    "RA": st.column_config.TextColumn(disabled=True),
                    "Aluno": st.column_config.TextColumn(disabled=True),
                    "RPT": st.column_config.TextColumn(
                        help=f"Nota de recuperação (0 a 10) — coluna {tri_r}RPT"),
                },
                hide_index=True, use_container_width=True,
                key=f"est_rec_editor_{wid}_{code_r}_{sel_dr}_{tri_r}",
            )
            ativo_rec = _registro_em_andamento(wid, "recuperacao")

            def _rows_rec(df) -> list[dict]:
                saida = []
                for _, r in df.iterrows():
                    ra = str(r.get("RA") or "").strip()
                    if not ra:
                        continue
                    valor = r.get("RPT")
                    saida.append({
                        "ra": ra, "nome": str(r.get("Aluno") or "").strip(),
                        "nota": "" if pd.isna(valor) else str(valor).strip(),
                    })
                return saida

            br1, br2 = st.columns(2)
            if br1.button("Salvar recuperação localmente", key="est_rec_salvar_local"):
                rows_r = _rows_rec(edit_rec)
                rec_mod.salvar_recuperacao_local(wid, code_r, sel_dr, tri_r, rows_r)
                st.success(f"{len(rows_r)} aluno(s) salvos na recuperação local.")
                st.rerun()
            simular_rec = st.checkbox("Simulação (não grava no portal)", key="est_rec_sim")
            if br2.button("Registrar recuperação (RPT) no portal", type="primary",
                          disabled=ativo_rec or cloud, key="est_rec_registrar"):
                rows_r = _rows_rec(edit_rec)
                rec_mod.salvar_recuperacao_local(wid, code_r, sel_dr, tri_r, rows_r)
                _iniciar_registro("recuperacao", wid, turma_codigo=code_r,
                                  disciplina=sel_dr, trimestre=tri_r, dry_run=simular_rec)
                st.rerun()
    _mostrar_andamento_registro()
    st.divider()

    tab_oficial, tab_importadas = st.tabs([
        "📡 Coletas oficiais do portal",
        "📥 Notas/RPT importadas do SysAva (não oficiais)",
    ])
    with tab_oficial:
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
        else:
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
            else:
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

    with tab_importadas:
        meta_imp = ds_sys_store.carregar_importacao_meta(wid)
        data_imp = (meta_imp.get("importado_em") or "")[:19].replace("T", " ")
        st.info(
            "⚠️ **Estas NÃO são as notas oficiais do iSeduc.** São cópias importadas do SysAva"
            + (f" em {data_imp}" if data_imp else "")
            + ". O portal iSeduc é a fonte oficial; use os dados abaixo para conferir/sugerir lançamento."
        )
        locais = nl_mod.carregar_todos(wid)
        recs = rec_mod.carregar_todos(wid)
        itens_notas = []
        for chave, reg in locais.items():
            if turma_codigo and str(reg.get("turma_codigo")) != turma_codigo:
                continue
            if disciplina and str(reg.get("disciplina")) != disciplina:
                continue
            if int(reg.get("trimestre") or 0) not in trimestres:
                continue
            itens_notas.append((chave, reg))
        itens_rec = []
        for chave, reg in recs.items():
            if turma_codigo and str(reg.get("turma_codigo")) != turma_codigo:
                continue
            if disciplina and str(reg.get("disciplina")) != disciplina:
                continue
            if int(reg.get("trimestre") or 0) not in trimestres:
                continue
            itens_rec.append((chave, reg))
        st.markdown("**Notas NM importadas (caderno local)**")
        if not itens_notas:
            st.caption("Nenhuma nota importada do SysAva para os filtros atuais.")
        else:
            resumo_imp = [{
                "Turma": reg.get("turma_codigo"),
                "Disciplina": reg.get("disciplina"),
                "Trimestre": f"{reg.get('trimestre')}º",
                "Alunos": len(reg.get("rows") or []),
                "Atualizado em": (reg.get("atualizado_em") or "")[:19].replace("T", " "),
            } for _, reg in itens_notas]
            st.caption(f"{len(itens_notas)} tabela(s) importada(s).")
            st.dataframe(pd.DataFrame(resumo_imp), use_container_width=True, hide_index=True)
            chaves_n = sorted(k for k, _ in itens_notas)
            chave_n = st.selectbox("Ver notas importadas", chaves_n, key="est_notas_imp_ver")
            reg_n = locais[chave_n]
            tab_n = []
            for r in reg_n.get("rows") or []:
                tab_n.append({
                    "RA": r.get("ra"), "Aluno": r.get("nome"),
                    **{c: (r.get("valores") or {}).get(c, "") for c in ["NM1", "NM2", "NM3"]},
                })
            st.caption(
                f"Turma {reg_n.get('turma_codigo')} · {reg_n.get('disciplina')} · "
                f"{reg_n.get('trimestre')}º trimestre · atualizado em {reg_n.get('atualizado_em')}"
            )
            st.dataframe(pd.DataFrame(tab_n), use_container_width=True, hide_index=True)
        st.markdown("**Recuperações (RPT) importadas**")
        if not itens_rec:
            st.caption("Nenhuma recuperação (RPT) importada para os filtros atuais.")
        else:
            linhas_rec = []
            for _ch, reg in itens_rec:
                for r in reg.get("rows") or []:
                    linhas_rec.append({
                        "Turma": reg.get("turma_codigo"),
                        "Disciplina": reg.get("disciplina"),
                        "Trimestre": f"{reg.get('trimestre')}º",
                        "RA": r.get("ra"), "Aluno": r.get("nome"),
                        "RPT": r.get("nota", ""),
                        "Atualizado em": (reg.get("atualizado_em") or "")[:19].replace("T", " "),
                    })
            st.caption(f"{len(linhas_rec)} aluno(s) com RPT importada.")
            st.dataframe(pd.DataFrame(linhas_rec), use_container_width=True, hide_index=True)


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
