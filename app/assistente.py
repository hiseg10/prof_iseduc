# -*- coding: utf-8 -*-
"""Página do assistente virtual do professor (não invasivo: só age quando chamado)."""
from __future__ import annotations

import re
from datetime import date, time

import streamlit as st

from app import auth_ui  # noqa: F401
from app import estacao as estacao_mod
from app import rendimentos as rend_page
from core import assistente as core_ass
from core import horario as horario_mod
from core import paths
from core import rendimentos as rend_core
from persistence import agenda as agenda_mod
from persistence import assistente as ia_mod
from persistence import config_anual
from persistence import notas_locais as nl_mod
from persistence import planejamento as plan_mod
from persistence import recuperacao as rec_mod
from persistence import workspace_data as wdata


def _uk(user: dict) -> str:
    return ia_mod.user_key(user)


def _contexto(user: dict, ws: dict | None) -> str:
    linhas = [f"Data de hoje: {date.today().isoformat()}"]
    if user:
        linhas.append(f"Professor(a): {user.get('nome') or user.get('username') or '-'}")
    if ws:
        prof = (ws.get("professor") or {}).get("nome") or "-"
        escola = (ws.get("escola") or {}).get("nome") or "-"
        linhas.append(f"Workspace ativo: {ws.get('nome') or '-'} · Escola: {escola} · Professor: {prof} · Ano: {ws.get('ano_letivo') or '-'}")
        turmas = [f"{t.get('nome_portal') or t.get('nome') or t.get('codigo')} [{t.get('codigo')}]" for t in ws.get("turmas") or []]
        if turmas:
            linhas.append("Turmas: " + "; ".join(turmas[:12]))
        wid = str(ws.get("id"))
        ementas = config_anual.carregar_ementas(wid).get("disciplinas") or {}
        if ementas:
            linhas.append("Ementas disponíveis: " + ", ".join(sorted(ementas.keys())[:40]))
        cal = config_anual.carregar_calendario(wid)
        tri = (cal.get("trimestres") or {})
        if tri:
            resumo = []
            for k in ("1", "2", "3"):
                t = tri.get(k) or {}
                if t.get("inicio") or t.get("fim"):
                    resumo.append(f"{k}º: {t.get('inicio')} a {t.get('fim')}")
            if resumo:
                linhas.append("Calendário (trimestres): " + "; ".join(resumo))
    comp = agenda_mod.listar_proximos(_uk(user), limite=10)
    linhas.append("Próximos compromissos:\n" + agenda_mod.texto_agenda(comp))
    return "\n".join(linhas)


def _extrair_comando_notas(texto: str, ws: dict) -> dict | None:
    """Extrai turma/disciplina/trimestre de uma frase do professor (pesquisa no workspace)."""
    alvo = core_ass.norm(texto)
    m = re.search(r"(?:TRIMESTRE|TRI)\s*([123])", alvo)
    if not m:
        m = re.search(r"\b([123])\s*[ºo°]?\s*TRIMESTRE\b", alvo)
    tri = int(m.group(1)) if m else 1
    disc_encontrada = ""
    for t in ws.get("turmas") or []:
        for d in t.get("disciplinas") or []:
            nd = core_ass.norm(d)
            if nd and f" {nd} " in f" {alvo} " and len(nd) > len(core_ass.norm(disc_encontrada)):
                disc_encontrada = str(d)
    if not disc_encontrada:
        return None
    candidatas = []
    for t in ws.get("turmas") or []:
        code = str(t.get("codigo") or "")
        if any(core_ass.norm(d) == core_ass.norm(disc_encontrada) for d in (t.get("disciplinas") or [])):
            if code and code in str(texto):
                return {"turma_codigo": code, "disciplina": disc_encontrada, "trimestre": tri}
            candidatas.append({"turma_codigo": code, "disciplina": disc_encontrada, "trimestre": tri})
    if len(candidatas) == 1:
        return candidatas[0]
    if candidatas:
        # se houver só uma turma com a disciplina ou o professor citou nome/código
        for c in candidatas:
            if c["turma_codigo"] and c["turma_codigo"] in str(texto):
                return c
    return None


def _processar_mensagem(pergunta: str, user: dict, ws: dict | None,
                        historico: list[dict]) -> str:
    uk = _uk(user)
    texto = str(pergunta or "").strip()
    if not texto:
        return "Digite sua pergunta."
    p_norm = core_ass.norm(texto)
    # 0) Rendimentos e fichas de rendimento
    if "FICHA" in p_norm and any(k in p_norm for k in ("BAIX", "DOWNLOAD", "BAIXE")):
        if not ws:
            return "Selecione um workspace na barra lateral para baixar as fichas de rendimento."
        try:
            rend_page.iniciar_download_fichas(ws)
            return ("Iniciei o download das **Fichas de Rendimento** no portal. "
                    "Acompanhe o andamento/log na página **Rendimentos** (menu lateral).")
        except Exception as exc:  # noqa: BLE001
            return f"Não consegui iniciar o download das fichas: {exc}"
    if "RENDIMENTO" in p_norm and any(k in p_norm for k in ("GERAR", "GERE", "ATUALIZAR", "PAGINA", "SITUACAO")):
        if not ws:
            return "Selecione um workspace na barra lateral para gerar a página rendimento_situacao."
        try:
            res = rend_core.gerar_rendimento_workspace(str(ws.get("id")))
            if not res.get("ok"):
                return ("Não encontrei fichas de rendimento com dados. Baixe as fichas primeiro "
                        "na página **Rendimentos** ou diga \"baixar fichas de rendimento\".")
            nomes = ", ".join(f"{t['turma']} ({len(t['disciplinas'])} disc.)" for t in res.get("turmas") or [])
            return (f"Página **rendimento_situacao** gerada com {res['total_pdfs']} ficha(s) e "
                    f"{res['total_turmas']} turma(s): {nomes}.\n\n"
                    f"Arquivo: `{res['html']}`\n\nAbra/baixe na página **Rendimentos**.")
        except Exception as exc:  # noqa: BLE001
            return f"Não consegui gerar a página de rendimentos: {exc}"
    # 0.1) Registrar notas / recuperação pelo bot
    if any(k in p_norm for k in ("REGISTRAR", "LANCAR", "ATUALIZAR", "ENVIAR")) and \
            any(k in p_norm for k in ("NOTA", "RECUPERA", "RPT")):
        if not ws:
            return "Selecione um workspace na barra lateral para usar o bot de notas."
        recup = any(k in p_norm for k in ("RECUPERA", "RPT"))
        alvo = _extrair_comando_notas(texto, ws)
        if not alvo:
            return ("Não identifiquei turma/disciplina/trimestre. Diga por exemplo: "
                    "\"registrar notas de LÓGICA DE PROGRAMAÇÃO 1º trimestre\" ou "
                    "\"lançar recuperação de LÓGICA DE PROGRAMAÇÃO 2º trimestre\"; "
                    "se houver mais de uma turma, informe o código da turma. "
                    "Você também pode usar a aba **📊 Notas & Rendimentos**.")
        wid = str(ws.get("id"))
        code, disc, tri = alvo["turma_codigo"], alvo["disciplina"], alvo["trimestre"]
        if recup:
            local = rec_mod.obter_recuperacao_local(wid, code, disc, tri)
            if not local or not local.get("rows"):
                return (f"Não há notas de recuperação salvas para {disc} ({code}) no {tri}º trimestre. "
                        "Preencha primeiro em **Notas → ♻️ Lançar recuperação (RPT) no portal** "
                        "ou pela aba **📊 Notas & Rendimentos**.")
            estacao_mod._iniciar_registro("recuperacao", wid, turma_codigo=code,
                                          disciplina=disc, trimestre=tri)
            return (f"Iniciei o registro da recuperação **{tri}RPT** de {disc} ({code}). "
                    "Acompanhe o andamento/log na página **Notas**.")
        notas_local = nl_mod.obter_notas_local(wid, code, disc, tri)
        snap = wdata.obter_notas_portal(wid, code, disc, tri)
        if not (notas_local and notas_local.get("rows")) and not snap:
            return (f"Não há notas salvas para {disc} ({code}) no {tri}º trimestre. "
                    "Salve as notas primeiro em **Notas → ✍️ Lançar / atualizar notas no portal**.")
        estacao_mod._iniciar_registro("notas", wid, turma_codigo=code, disciplina=disc,
                                      trimestre=tri, alvos=["NM1", "NM2", "NM3"])
        return (f"Iniciei o registro/atualização das notas (NM1/NM2/NM3) de {disc} ({code}) "
                f"no {tri}º trimestre. Acompanhe o andamento/log na página **Notas**.")
    # 1) Agendar compromisso por comando natural
    cmd = core_ass.extrair_comando_agenda(texto)
    if cmd:
        try:
            c = agenda_mod.adicionar_compromisso(
                uk, titulo=cmd["titulo"], data=cmd["data"], hora=cmd["hora"],
                observacoes=cmd.get("observacoes") or "", origem="assistente",
            )
            return (f"Compromisso agendado: **{c['titulo']}** em **{c['data']}** às **{c['hora']}**. "
                    "Você pode ver/editar tudo na página **Agenda**.")
        except Exception as exc:  # noqa: BLE001
            return f"Não consegui agendar: {exc}"
    # 2) Consultar agenda
    if core_ass.parece_consulta_agenda(texto):
        comp = agenda_mod.listar_proximos(uk, limite=15)
        if not comp:
            return "Você não tem compromissos pendentes na agenda."
        linhas = [f"- **{c.get('data')} {c.get('hora')}** — {c.get('titulo')}"
                  + (f" ({c.get('observacoes')})" if c.get("observacoes") else "")
                  for c in comp]
        return "Seus próximos compromissos:\n\n" + "\n".join(linhas)
    # 3) Navegação no app (resposta local objetiva)
    nav = core_ass.responder_navegacao(texto)
    if nav and not any(k in core_ass.norm(texto) for k in ("EXPLIQUE", "DETALHE", "GERE", "RESUMA")):
        return nav
    # 4) IA (se houver token do provedor padrão); senão fallback local
    prefs = ia_mod.carregar_preferencias(user)
    prov = prefs.get("provedor") or "openai"
    if ia_mod.resumo_token(user, prov).get("salvo"):
        try:
            mensagens = [{"role": "system", "content": core_ass.montar_system_prompt(_contexto(user, ws))}]
            for m in (historico or [])[-12:]:
                if m.get("role") in ("user", "assistant") and m.get("content"):
                    mensagens.append({"role": m["role"], "content": str(m["content"])[:6000]})
            mensagens.append({"role": "user", "content": texto})
            return ia_mod.chamar_assistente(user, mensagens, timeout=60)
        except Exception as exc:  # noqa: BLE001
            extra = f"\n\n{nav}" if nav else ""
            return f"Não consegui consultar a IA agora: {exc}{extra}"
    if nav:
        return nav
    return (
        "Ainda não há token de IA configurado. Vá em **Configurações → 🤖 IA / Assistente** "
        "e salve o token da OpenAI, DeepSeek ou Gemini.\n\n"
        "Enquanto isso eu já ajudo com:\n"
        "- **Navegação:** pergunte \"onde fica...\", \"como faço...\".\n"
        "- **Agenda:** pergunte \"ver minha agenda\" ou \"agendar reunião dia 20/12 às 14h\".\n"
        "- **Plano de aula:** use a aba **📝 Gerar plano de aula** (modelo básico disponível offline)."
    )


def _aba_conversar(user: dict, ws: dict | None) -> None:
    uk = _uk(user)
    ws_id = str((ws or {}).get("id") or "sem-workspace")
    chat_key = f"assist_chat_{uk}_{ws_id}"
    hist = st.session_state.setdefault(chat_key, [])
    prefs = ia_mod.carregar_preferencias(user)
    prov = prefs.get("provedor") or "openai"
    nome_prov = ia_mod.PROVEDORES.get(prov, {}).get("nome", prov)
    if ia_mod.resumo_token(user, prov).get("salvo"):
        st.caption(f"IA configurada: **{nome_prov}** · modelo `{prefs['modelos'].get(prov)}`.")
    else:
        st.info(
            "Sem token de IA configurado para o provedor padrão. Você ainda pode usar a navegação, "
            "a agenda e o modelo básico de plano. Configure em **Configurações → 🤖 IA / Assistente**."
        )
    c0, c1, c2, c3 = st.columns([1, 1, 1, 1])
    rapidos = [
        ("🧭 Como navegar?", "Como navegar no app?"),
        ("📅 Ver agenda", "Ver minha agenda"),
        ("📝 Ajuda com plano", "Como gerar um plano de aula?"),
    ]
    clicado = None
    for i, (label, prompt) in enumerate(rapidos):
        if (c0, c1, c2)[i].button(label, key=f"assist_quick_{i}_{uk}"):
            clicado = prompt
    if c3.button("🧹 Limpar conversa", key=f"assist_limpar_{uk}"):
        st.session_state[chat_key] = []
        st.rerun()
    if clicado:
        hist.append({"role": "user", "content": clicado})
        resp = _processar_mensagem(clicado, user, ws, hist[:-1])
        hist.append({"role": "assistant", "content": resp})
        st.session_state[chat_key] = hist
        st.rerun()
    if not hist:
        st.caption(
            "O assistente só responde quando você pede ajuda. Exemplos: "
            "\"como importar as ementas?\", \"agendar reunião dia 20/12 às 14h\", "
            "\"quais meus compromissos?\"."
        )
    for m in hist:
        with st.chat_message(m.get("role") or "assistant"):
            st.markdown(m.get("content") or "")
    pergunta = st.chat_input("Peça ajuda ao assistente...", key=f"assist_input_{uk}_{ws_id}")
    if pergunta:
        hist.append({"role": "user", "content": pergunta})
        resp = _processar_mensagem(pergunta, user, ws, hist[:-1])
        hist.append({"role": "assistant", "content": resp})
        st.session_state[chat_key] = hist
        st.rerun()


def _aba_gerar_plano(user: dict, ws: dict | None) -> None:
    if not ws:
        st.info("Selecione um workspace na barra lateral para gerar plano com a ementa da turma.")
        return
    wid = str(ws.get("id"))
    turmas = ws.get("turmas") or []
    if not turmas:
        st.warning("Workspace sem turmas.")
        return
    map_t = {f"{t.get('nome_portal')} ({t.get('codigo')})": t for t in turmas}
    c1, c2, c3, c4 = st.columns([2, 2, 1, 1])
    sel_t = c1.selectbox("Turma", list(map_t.keys()), key="assist_pl_turma")
    turma = map_t[sel_t]
    code = str(turma.get("codigo") or "")
    disciplinas = turma.get("disciplinas") or []
    if not disciplinas:
        st.warning("Turma sem disciplinas.")
        return
    sel_d = c2.selectbox("Disciplina", disciplinas, key="assist_pl_disc")
    sel_tri = c3.selectbox("Trimestre", [1, 2, 3], format_func=lambda x: f"{x}º", key="assist_pl_tri")
    data_pl = c4.date_input("Data", key="assist_pl_data")
    planos = plan_mod.carregar_planos(wid)
    nums = [int(p.get("numero_aula") or 0) for p in planos
            if str(p.get("turma_codigo")) == code and str(p.get("disciplina")) == sel_d]
    prox = (max(nums) + 1) if nums else 1
    c5, c6 = st.columns([1, 2])
    num = c5.number_input("Número da aula", min_value=1, max_value=200, value=prox, step=1,
                          key="assist_pl_num")
    horario_sem = wdata.carregar_horario_semanal(wid)
    dia_semana = horario_mod.DIAS[data_pl.weekday()]
    sugeridos = horario_mod.sugerir_horarios(horario_sem, code, sel_d, dia_semana)
    horario = c6.text_input("Horário (opcional)",
                            value=(sugeridos[0] if sugeridos else ""),
                            key="assist_pl_horario")
    tema = st.text_area("Tema/conteúdo da aula", height=80, key="assist_pl_tema",
                        placeholder="Ex.: Estruturas de repetição em Python")
    obs = st.text_input("Orientações extras para a IA (opcional)", key="assist_pl_obs",
                        placeholder="Ex.: turma com dificuldade em lógica; usar laboratório")
    cal = config_anual.carregar_calendario(wid)
    ementa = config_anual.obter_ementa(config_anual.carregar_ementas(wid), sel_d)
    if ementa:
        with st.expander(f"📖 Ementa usada como base para {sel_d}", expanded=False):
            if ementa.get("serie") or ementa.get("carga_horaria"):
                st.caption(f"Série {ementa.get('serie') or '-'} · CH {ementa.get('carga_horaria') or '-'}")
            if ementa.get("resumo"):
                st.markdown("**Ementa**")
                st.write(ementa["resumo"])
            if ementa.get("objetivos"):
                st.markdown("**Objetivos/competências**")
                st.write(ementa["objetivos"])
    else:
        st.caption("Sem ementa importada para esta disciplina; a IA usará apenas o tema informado.")
    b1, b2 = st.columns(2)
    gerar_ia = b1.button("✨ Gerar plano com IA", type="primary", key="assist_pl_btn_ia")
    gerar_basico = b2.button("📄 Usar modelo básico (sem IA)", key="assist_pl_btn_basico")
    result_key = f"assist_pl_result_{wid}_{code}_{sel_d}_{sel_tri}_{int(num)}"
    editor_key = f"assist_pl_editor_{wid}_{code}_{sel_d}_{sel_tri}_{int(num)}"
    alvo = {
        "disciplina": sel_d, "turma": turma.get("nome_portal") or code,
        "tema": tema, "data": data_pl.isoformat(), "numero_aula": int(num),
        "trimestre": int(sel_tri), "ementa": ementa,
        "calendario": cal, "observacoes": obs,
    }
    if gerar_ia:
        if not tema.strip():
            st.warning("Informe o tema/conteúdo da aula.")
        else:
            try:
                prefs = ia_mod.carregar_preferencias(user)
                prov = prefs.get("provedor") or "openai"
                if not ia_mod.resumo_token(user, prov).get("salvo"):
                    raise ia_mod.AssistenteSemTokenError(
                        "Nenhum token salvo. Configure em **Configurações → 🤖 IA / Assistente** "
                        "ou use o modelo básico."
                    )
                prompt = core_ass.prompt_plano_aula(**alvo)
                with st.spinner(f"Gerando plano com {ia_mod.PROVEDORES[prov]['nome']}..."):
                    resposta = ia_mod.chamar_assistente(
                        user,
                        [{"role": "system", "content": core_ass.montar_system_prompt()},
                         {"role": "user", "content": prompt}],
                        temperature=0.5, timeout=90,
                    )
                st.session_state[result_key] = resposta
                st.session_state[editor_key] = resposta
                st.rerun()
            except Exception as exc:  # noqa: BLE001
                st.error(str(exc))
    if gerar_basico:
        if not tema.strip():
            st.warning("Informe o tema/conteúdo da aula.")
        else:
            resposta = core_ass.modelo_plano_aula(**alvo)
            st.session_state[result_key] = resposta
            st.session_state[editor_key] = resposta
            st.rerun()

    resultado = st.session_state.get(result_key) or ""
    if not resultado:
        return
    st.markdown("**Plano gerado (editável)**")
    resultado_edit = st.text_area("Conteúdo do plano", value=resultado, height=420, key=editor_key)
    c7, c8 = st.columns(2)
    if c7.button("💾 Salvar na fila do Planejamento", type="primary", key="assist_pl_salvar"):
        try:
            p = plan_mod.adicionar_plano(
                wid, turma_codigo=code, disciplina=sel_d, numero_aula=int(num),
                data_planejada=data_pl.isoformat(), horario=horario.strip(),
                conteudo=tema.strip() or f"Aula {int(num)}",
                estrategia="Plano gerado pelo assistente", status="pendente",
                detalhes=resultado_edit,
            )
            st.success(f"Plano salvo na fila do Planejamento (ID {p.get('id')}).")
        except Exception as exc:  # noqa: BLE001
            st.error(str(exc))
    c8.download_button(
        "⬇️ Baixar plano (.md)",
        data=resultado_edit.encode("utf-8"),
        file_name=f"plano_aula_{code}_{int(num)}.md",
        mime="text/markdown",
        key="assist_pl_download",
    )


def _aba_agenda(user: dict) -> None:
    uk = _uk(user)
    st.markdown("**Próximos compromissos**")
    comp = agenda_mod.listar_proximos(uk, limite=15)
    if comp:
        st.dataframe(
            [{"Data": c.get("data"), "Hora": c.get("hora"), "Título": c.get("titulo"),
              "Observações": c.get("observacoes")} for c in comp],
            use_container_width=True, hide_index=True,
        )
    else:
        st.info("Nenhum compromisso pendente. Use o formulário ou diga no chat: "
                "\"agendar reunião dia 20/12 às 14h\".")
    with st.expander("➕ Agendar compromisso rápido", expanded=False):
        with st.form("assist_agenda_form"):
            c1, c2, c3 = st.columns([3, 2, 2])
            titulo = c1.text_input("Título", key="assist_ag_titulo")
            data_c = c2.date_input("Data", value=date.today(), key="assist_ag_data")
            hora_c = c3.time_input("Hora", value=time(9, 0), key="assist_ag_hora")
            obs = st.text_input("Observações (opcional)", key="assist_ag_obs")
            ok = st.form_submit_button("Adicionar à agenda", type="primary")
        if ok:
            try:
                agenda_mod.adicionar_compromisso(
                    uk, titulo=titulo, data=data_c.isoformat(),
                    hora=hora_c.strftime("%H:%M"), observacoes=obs,
                )
                st.success("Compromisso adicionado.")
                st.rerun()
            except Exception as exc:  # noqa: BLE001
                st.error(str(exc))
    st.caption("Para concluir, reabrir ou remover compromissos, use a página **Agenda** na navegação lateral.")


def _aba_notas_rendimentos(user: dict, ws: dict | None) -> None:
    if not ws:
        st.info("Selecione um workspace na barra lateral para baixar fichas, gerar rendimentos e usar o bot de notas.")
        return
    wid = str(ws.get("id"))
    cloud = paths.modo_cloud()
    st.markdown("**📈 Fichas de Rendimento e página rendimento_situacao**")
    c1, c2 = st.columns(2)
    rodando = rend_page.fichas_em_andamento(wid)
    if c1.button("📥 Baixar fichas de rendimento do portal", type="primary",
                 disabled=cloud or rodando, key="assist_rend_baixar"):
        rend_page.iniciar_download_fichas(ws)
        st.rerun()
    if c2.button("🖥️ Gerar/atualizar página rendimento_situacao",
                 key="assist_rend_gerar"):
        try:
            res = rend_core.gerar_rendimento_workspace(wid)
            if res.get("ok"):
                st.success(f"Página gerada: {res['total_pdfs']} PDF(s), {res['total_turmas']} turma(s).")
            else:
                st.warning("Nenhuma ficha com dados encontrada. Baixe as fichas primeiro.")
        except Exception as exc:  # noqa: BLE001
            st.error(str(exc))
    rend_page.mostrar_andamento_fichas()
    pasta = rend_core.pasta_fichas_workspace(wid)
    st.caption(f"{len(list(pasta.glob('*.pdf')))} ficha(s) em `{pasta}` · veja/baixe/previsualize na página **Rendimentos**.")
    st.divider()
    st.markdown("**✍️ Bot de registro de notas e recuperações**")
    turmas = ws.get("turmas") or []
    if not turmas:
        st.warning("Workspace sem turmas.")
        return
    map_t = {f"{t.get('nome_portal')} ({t.get('codigo')})": t for t in turmas}
    ce1, ce2, ce3 = st.columns(3)
    sel_t = ce1.selectbox("Turma", list(map_t.keys()), key="assist_notas_turma")
    turma = map_t[sel_t]
    code = str(turma.get("codigo") or "")
    discs = list(turma.get("disciplinas") or [])
    if not discs:
        st.warning("Turma sem disciplinas.")
        return
    sel_d = ce2.selectbox("Disciplina", discs, key="assist_notas_disc")
    tri = ce3.selectbox("Trimestre", [1, 2, 3], format_func=lambda x: f"{x}º trimestre",
                        key="assist_notas_tri")
    simular = st.checkbox("Simulação (não grava no portal)", key="assist_notas_sim")
    local_n = nl_mod.obter_notas_local(wid, code, sel_d, tri)
    snap_n = wdata.obter_notas_portal(wid, code, sel_d, tri)
    local_r = rec_mod.obter_recuperacao_local(wid, code, sel_d, tri)
    st.caption(
        f"Notas locais: {'sim' if (local_n and local_n.get('rows')) else ('coleta do portal' if snap_n else 'não')} · "
        f"Recuperação local: {'sim' if (local_r and local_r.get('rows')) else 'não'}."
    )
    cb1, cb2 = st.columns(2)
    ativo_n = estacao_mod._registro_em_andamento(wid, "notas")
    if cb1.button("Registrar/atualizar notas (NM1–NM3)", type="primary",
                  disabled=cloud or ativo_n, key="assist_notas_registrar"):
        if not (local_n and local_n.get("rows")) and not snap_n:
            st.warning("Salve as notas primeiro na página Notas (tabela NM1/NM2/NM3) ou colete do portal.")
        else:
            estacao_mod._iniciar_registro("notas", wid, turma_codigo=code,
                                          disciplina=sel_d, trimestre=tri,
                                          alvos=["NM1", "NM2", "NM3"], dry_run=simular)
            st.rerun()
    ativo_r = estacao_mod._registro_em_andamento(wid, "recuperacao")
    if cb2.button(f"Registrar recuperação ({tri}RPT)", disabled=cloud or ativo_r,
                  key="assist_rec_registrar"):
        if not (local_r and local_r.get("rows")):
            st.warning(
                f"Salve a recuperação ({tri}RPT) primeiro na página Notas → ♻️ Lançar recuperação (RPT)."
            )
        else:
            estacao_mod._iniciar_registro("recuperacao", wid, turma_codigo=code,
                                          disciplina=sel_d, trimestre=tri, dry_run=simular)
            st.rerun()
    estacao_mod._mostrar_andamento_registro()


def render(user: dict | None, ws: dict | None = None) -> None:
    if not user:
        st.warning("Faça login para usar o assistente.")
        return
    st.title("🤖 Assistente do Professor")
    st.caption(
        "Assistente não invasivo: fica quieto até você pedir ajuda. "
        "Ajuda a navegar no app, gerar planos de aula, organizar a agenda, baixar fichas de "
        "rendimento, gerar rendimento_situacao e acionar o bot de notas/recuperações."
    )
    tab_chat, tab_plano, tab_agenda, tab_notas = st.tabs([
        "💬 Conversar", "📝 Gerar plano de aula", "📅 Agenda", "📊 Notas & Rendimentos",
    ])
    with tab_chat:
        _aba_conversar(user, ws)
    with tab_plano:
        _aba_gerar_plano(user, ws)
    with tab_agenda:
        _aba_agenda(user)
    with tab_notas:
        _aba_notas_rendimentos(user, ws)
