# -*- coding: utf-8 -*-
"""Bootloader / estação de trabalho do professor (Streamlit).

Estado inicial zerado: sem workspaces, o professor aperta o botão e uma janela
do portal iSeduc abre para ele digitar as credenciais. O robô roda em
subprocesso e coleta professor, escola(s), disciplinas, turmas e alunos,
criando um workspace separado por escola/ano/professor.
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core import paths  # noqa: E402
from persistence import workspaces as ws_store  # noqa: E402
from persistence import usuarios as user_store  # noqa: E402

paths.garantir_dirs()

ESTADOS_ATIVOS = {"iniciando", "aguardando_login", "coletando"}


def _ler_status() -> dict:
    try:
        if paths.STATUS_FILE.exists():
            return json.loads(paths.STATUS_FILE.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def _iniciar_bootloader() -> None:
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = paths.LOGS_DIR / f"bootloader_{run_id}.log"
    status = {
        "run_id": run_id,
        "estado": "iniciando",
        "mensagem": "Iniciando o bootloader...",
        "iniciado_em": datetime.now().astimezone().isoformat(timespec="seconds"),
        "log_file": str(log_file),
        "workspaces": [],
        "erro": None,
    }
    paths.STATUS_FILE.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
    if getattr(sys, "frozen", False):
        cmd = [sys.executable, "--run-module", "jobs.portal_bootstrap",
               "--run-id", run_id,
               "--status-file", str(paths.STATUS_FILE),
               "--log-file", str(log_file)]
    else:
        cmd = [sys.executable, "-m", "jobs.portal_bootstrap",
               "--run-id", run_id,
               "--status-file", str(paths.STATUS_FILE),
               "--log-file", str(log_file)]
    kwargs = {"cwd": str(paths.PROJECT_ROOT)}
    if sys.platform == "win32":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen(cmd, **kwargs)
    st.session_state["bootloader_run_id"] = run_id


def _render_workspace(doc: dict) -> None:
    prof = doc.get("professor") or {}
    esc = doc.get("escola") or {}
    turmas = doc.get("turmas") or []
    total_alunos = sum(len(t.get("alunos") or []) for t in turmas)
    with st.container(border=True):
        st.markdown(f"### {esc.get('nome') or 'Escola sem nome'}")
        st.caption(
            f"Workspace `{doc.get('id')}` · Ano letivo {doc.get('ano_letivo')} · "
            f"Professor(a): {prof.get('nome') or '-'} (RA {prof.get('ra') or '-'})"
        )
        c1, c2, c3 = st.columns(3)
        c1.metric("Turmas", len(turmas))
        c2.metric("Disciplinas", len(doc.get("disciplinas") or []))
        c3.metric("Alunos", total_alunos)
        for turma in turmas:
            with st.expander(
                f"{turma.get('nome_portal') or turma.get('codigo')} — "
                f"{turma.get('codigo')} · {len(turma.get('alunos') or [])} aluno(s)"
            ):
                st.write("**Disciplinas:** " + (", ".join(turma.get("disciplinas") or []) or "—"))
                alunos = turma.get("alunos") or []
                if alunos:
                    st.dataframe(alunos, use_container_width=True, hide_index=True)
                else:
                    st.info("Nenhum aluno coletado para esta turma.")


def _acesso_local_do_workspace(workspace: dict) -> None:
    """Cria a conta local individual do professor desse workspace (se ainda não existir)."""
    import re
    import streamlit as _st
    prof = workspace.get("professor") or {}
    nome = str(prof.get("nome") or "").strip()
    ra = str(prof.get("ra") or "").strip()
    if not nome:
        return
    existentes = user_store.listar_usuarios()
    usuario_existente = next(
        (u for u in existentes
         if (ra and str(u.get("ra") or "") == ra)
         or str(u.get("nome") or "").strip().upper() == nome.upper()),
        None,
    )
    if usuario_existente:
        _st.caption(
            f"Conta local deste professor já existe: "
            f"`{usuario_existente.get('username')}` ({usuario_existente.get('nome')})."
        )
        return
    default_user = ra.lower() if ra else re.sub(r"[^a-z0-9]+", ".", nome.lower()).strip(".")
    with _st.expander("🔐 Criar acesso local individual deste professor", expanded=True):
        _st.caption(
            "Crie o usuário e senha locais deste professor para entrar na Estação "
            "(`run_estacao.bat`) e alternar entre os workspaces dele."
        )
        with _st.form(f"form_acesso_local_{default_user}"):
            u_nome = _st.text_input("Nome", value=nome, key="boot_local_nome")
            u_user = _st.text_input("Usuário local", value=default_user, key="boot_local_user")
            u_ra = _st.text_input("RA", value=ra, key="boot_local_ra")
            u_senha = _st.text_input("Senha local", type="password", key="boot_local_senha")
            u_senha2 = _st.text_input("Confirmar senha", type="password", key="boot_local_senha2")
            criar = _st.form_submit_button("Criar conta local", type="primary")
        if criar:
            try:
                if u_senha != u_senha2:
                    raise ValueError("As senhas não conferem.")
                role = "admin" if not existentes else "professor"
                user = user_store.criar_usuario(u_user, u_nome, u_ra, u_senha, role=role)
                _st.success(f"Conta local criada: {user.get('username')} ({user.get('role')}).")
                _st.rerun()
            except Exception as exc:  # noqa: BLE001
                _st.error(str(exc))


def main() -> None:
    st.title("prof_iseduc · Estação do Professor")
    st.caption(
        "Configure sua estação coletando os dados do portal iSeduc. "
        "Cada escola/ano letivo fica em um workspace separado."
    )

    status = _ler_status()
    estado = status.get("estado")
    run_id = st.session_state.get("bootloader_run_id")
    em_andamento = estado in ESTADOS_ATIVOS and (not run_id or status.get("run_id") == run_id)

    if not status:
        st.info("Estação zerada: nenhum workspace criado ainda.")
    elif em_andamento:
        st.warning(f"Bootloader em andamento — {status.get('mensagem') or estado}")

    col_btn, col_hint = st.columns([1, 2])
    with col_btn:
        if st.button("Conectar ao portal iSeduc", type="primary", disabled=em_andamento,
                     use_container_width=True):
            _iniciar_bootloader()
            st.rerun()
    with col_hint:
        st.caption(
            "Ao clicar, uma janela do portal será aberta. Digite usuário e senha do iSeduc; "
            "o robô faz o resto e fecha a janela ao terminar."
        )

    if em_andamento or status:
        @st.fragment(run_every="1s")
        def _acompanhar():
            stt = _ler_status()
            est = stt.get("estado") or "—"
            st.write(f"**Status:** {est} · {stt.get('mensagem') or ''}")
            if stt.get("erro"):
                st.error(stt["erro"])
            log_file = Path(stt.get("log_file") or "")
            if log_file.exists():
                linhas = log_file.read_text(encoding="utf-8", errors="replace").splitlines()
                st.code("\n".join(linhas[-40:]) or "(sem log ainda)", language="text")
            if est == "concluido":
                st.success("Coleta concluída. Workspaces disponíveis abaixo.")
                if stt.get("run_id") and st.session_state.get("_boot_ws_refresh") != stt.get("run_id"):
                    st.session_state["_boot_ws_refresh"] = stt.get("run_id")
                    st.rerun()
            elif est == "erro":
                st.error("Falha no bootloader. Veja o log acima.")

        _acompanhar()

    st.divider()
    st.subheader("Workspaces desta estação")
    workspaces = ws_store.listar_workspaces()
    if not workspaces:
        st.info("Nenhum workspace criado ainda. Clique em **Conectar ao portal iSeduc** para começar.")
        return
    for doc in workspaces:
        _render_workspace(doc)
    _acesso_local_do_workspace(workspaces[0])


if __name__ == "__main__":
    try:
        st.set_page_config(page_title="prof_iseduc · Estação do Professor", page_icon="🎓", layout="wide")
    except Exception:
        pass
    main()
