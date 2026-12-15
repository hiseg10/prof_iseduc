# -*- coding: utf-8 -*-
"""Dashboard da estação: abas de Aulas, Notas, Planejamento, Consolidação e Backup."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from streamlit.components.v1 import html as st_html

from app import auth_ui  # noqa: E402
from core import backup as backup_mod  # noqa: E402
from core import consolidacao as cons_mod  # noqa: E402
from core import horario as horario_mod  # noqa: E402
from core import planejamento_trimestral as pt_core  # noqa: E402
from persistence import config_anual  # noqa: E402
from persistence import planejamento as plan_mod  # noqa: E402
from persistence import planejamento_trimestral as pt_mod  # noqa: E402
from persistence import workspace_data as wdata  # noqa: E402


def _vazio(msg: str):
    st.info(msg)


def _status_counts(registros: list[dict]) -> dict[str, int]:
    out = {"confirmadas": 0, "aguardando": 0, "excluidas": 0, "outras": 0}
    for r in registros:
        stt = str(r.get("status") or "").strip().lower()
        if "exclu" in stt:
            out["excluidas"] += 1
        elif "aguardando" in stt:
            out["aguardando"] += 1
        elif "confirmada" in stt:
            out["confirmadas"] += 1
        elif stt:
            out["outras"] += 1
    return out


def aba_aulas(ws: dict | None):
    if not ws:
        _vazio("Selecione um workspace na barra lateral.")
        return
    wid = str(ws.get("id"))
    dados = wdata.carregar_aulas_registradas(wid)
    registros = dados.get("registros") or []
    cnt = _status_counts(registros)
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Registros coletados", len(registros))
    c2.metric("Aula confirmada", cnt["confirmadas"])
    c3.metric("Aguardando confirmação", cnt["aguardando"])
    c4.metric("Excluídas", cnt["excluidas"])
    c5.metric("Última coleta", (dados.get("coletado_em") or "—")[:10])
    st.caption(
        "Os dados vêm da coleta feita na tela **Estação** (`run_estacao.bat` → Aulas → "
        "Coletar registros de aulas no portal)."
    )
    if not registros:
        _vazio("Nenhum registro de aula coletado ainda para este workspace.")
        return
    df = pd.DataFrame(registros)
    f1, f2, f3 = st.columns(3)
    turmas = ["Todas"] + sorted(df.get("turma_codigo", pd.Series(dtype=str)).dropna().astype(str).unique())
    disciplinas = ["Todas"] + sorted(df.get("disciplina", pd.Series(dtype=str)).dropna().astype(str).unique())
    status_opts = ["Todos"] + sorted(df.get("status", pd.Series(dtype=str)).dropna().astype(str).unique())
    sel_t = f1.selectbox("Turma", turmas, key="dash_aulas_turma")
    sel_d = f2.selectbox("Disciplina", disciplinas, key="dash_aulas_disc")
    sel_s = f3.selectbox("Situação", status_opts, key="dash_aulas_status")
    filt = df.copy()
    if sel_t != "Todas":
        filt = filt[filt.get("turma_codigo").astype(str) == sel_t]
    if sel_d != "Todas":
        filt = filt[filt.get("disciplina").astype(str) == sel_d]
    if sel_s != "Todos":
        filt = filt[filt.get("status").astype(str) == sel_s]
    cols = [c for c in ["data", "horario", "turma_codigo", "disciplina", "status",
                        "data_cadastro", "nome_turma_portal"] if c in filt.columns]
    st.caption(f"{len(filt)} registro(s).")
    st.dataframe(filt[cols] if cols else filt, use_container_width=True, hide_index=True)


def aba_notas(ws: dict | None):
    if not ws:
        _vazio("Selecione um workspace na barra lateral.")
        return
    wid = str(ws.get("id"))
    snapshots = wdata.carregar_notas_portal(wid)
    st.caption(
        "Snapshots coletados na tela **Estação** (`run_estacao.bat` → Notas → Coletar notas no portal). "
        "Use 'Todas as disciplinas' + 'Todos os trimestres' para o backup completo."
    )
    if not snapshots:
        _vazio("Nenhuma nota coletada ainda para este workspace.")
        return
    resumo = []
    total_alunos = 0
    for reg in snapshots.values():
        rows = (reg.get("dados") or {}).get("rows") or []
        total_alunos += len(rows)
        resumo.append({
            "Turma": reg.get("turma_codigo"),
            "Disciplina": reg.get("disciplina"),
            "Trimestre": f"{reg.get('trimestre')}º",
            "Alunos": len(rows),
            "Coletado em": (reg.get("coletado_em") or "")[:19].replace("T", " "),
        })
    c1, c2, c3 = st.columns(3)
    c1.metric("Coletas de notas", len(snapshots))
    c2.metric("Alunos (soma snapshots)", total_alunos)
    c3.metric("Disciplinas coletadas", len({str(r["Disciplina"]) for r in resumo}))
    st.dataframe(pd.DataFrame(resumo), use_container_width=True, hide_index=True)
    chave = st.selectbox("Ver tabela da coleta", sorted(snapshots.keys()), key="dash_notas_ver")
    reg = snapshots[chave]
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
    st.caption(
        f"Turma {reg.get('turma_codigo')} · {reg.get('disciplina')} · "
        f"{reg.get('trimestre')}º trimestre · {len(tabela)} aluno(s)"
    )
    st.dataframe(pd.DataFrame(tabela), use_container_width=True, hide_index=True)


def aba_planejamento(ws: dict | None):
    if not ws:
        _vazio("Selecione um workspace na barra lateral.")
        return
    tab_aula, tab_tri = st.tabs(["📝 Aula individual", "📅 Planejamento trimestral"])
    with tab_aula:
        _aba_planejamento_aula(ws)
    with tab_tri:
        aba_planejamento_trimestral(ws)


def _aba_planejamento_aula(ws: dict | None):
    if not ws:
        _vazio("Selecione um workspace na barra lateral.")
        return
    wid = str(ws.get("id"))
    cfg_ped = config_anual.carregar_config_pedagogica(wid)
    planos = plan_mod.carregar_planos(wid)
    pend = sum(1 for p in planos if p.get("status") == "pendente")
    pront = sum(1 for p in planos if p.get("status") == "pronto")
    reg = sum(1 for p in planos if p.get("status") == "registrado")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Planos", len(planos))
    c2.metric("Pendentes", pend)
    c3.metric("Prontos p/ registrar", pront)
    c4.metric("Registrados", reg)

    turmas = ws.get("turmas") or []
    if not turmas:
        _vazio("Workspace sem turmas.")
        return
    map_t = {f"{t.get('nome_portal')} ({t.get('codigo')})": t for t in turmas}
    horario_sem = wdata.carregar_horario_semanal(wid)
    itens_h = horario_sem.get("itens") or []
    with st.expander(f"🕒 Horário semanal derivado das aulas coletadas ({len(itens_h)})", expanded=False):
        if itens_h:
            st.dataframe(pd.DataFrame(itens_h), use_container_width=True, hide_index=True)
            st.caption("Ao adicionar um plano, os horários desta grade aparecem como sugestão para o dia da semana escolhido.")
        else:
            st.info(
                "Ainda sem horário semanal. Colete os registros de aulas na Estação "
                "(`run_estacao.bat` → Aulas) para derivar o horário; você ainda pode digitar o horário manualmente."
            )
    with st.expander("➕ Adicionar plano de aula", expanded=not bool(planos)):
        c1, c2, c3 = st.columns(3)
        sel_t = c1.selectbox("Turma", list(map_t.keys()), key="dash_pl_turma")
        turma = map_t[sel_t]
        disciplinas = turma.get("disciplinas") or []
        sel_d = c2.selectbox("Disciplina", disciplinas, key="dash_pl_disc")
        _ementas = (config_anual.carregar_ementas(wid).get("disciplinas") or {})
        _em = _ementas.get(sel_d) or {}
        if _em:
            with st.expander(f"📖 Ementa de {sel_d}", expanded=False):
                if _em.get("resumo"):
                    st.markdown("**Ementa / resumo**")
                    st.write(_em.get("resumo"))
                if _em.get("objetivos"):
                    st.markdown("**Objetivos**")
                    st.write(_em.get("objetivos"))
                if _em.get("conteudos"):
                    st.markdown("**Conteúdos**")
                    st.write(_em.get("conteudos"))
                for t in ("1", "2", "3"):
                    txt = (_em.get("trimestres") or {}).get(t)
                    if txt:
                        st.markdown(f"**{t}º trimestre**")
                        st.write(txt)
        num = c3.number_input("Número da aula", min_value=1, max_value=200, value=1,
                              step=1, key="dash_pl_num")
        c4, c5 = st.columns(2)
        data_pl = c4.date_input("Data planejada", key="dash_pl_data")
        dia_semana = horario_mod.DIAS[data_pl.weekday()]
        sugestoes = horario_mod.sugerir_horarios(
            horario_sem, str(turma.get("codigo") or ""), sel_d, dia_semana)
        opcoes_h = (sugestoes + ["Outro (digitar horário)"]) if sugestoes else ["Digitar horário"]
        sel_h = c5.selectbox("Horário", opcoes_h, key="dash_pl_hora_sel")
        horario = c5.text_input("Horário manual (ex.: 07:10 - 08:10)", key="dash_pl_hora") \
            if sel_h in ("Outro (digitar horário)", "Digitar horário") else sel_h
        if sugestoes:
            st.caption(f"Horário semanal ({dia_semana}) para {sel_d}: {', '.join(sugestoes)}")
        else:
            st.caption(f"{dia_semana}: sem horário derivado para {sel_d} — digite o horário se precisar.")
        conteudo = st.text_area("Conteúdo / título da aula", key="dash_pl_conteudo")
        estrategia = st.text_input("Estratégia", key="dash_pl_estrat")
        frequencia = {"faltas": [], "total_alunos": 0, "presentes": 0}
        if cfg_ped.get("frequencia_ativa", True):
            alunos_freq = config_anual.alunos_para_frequencia(
                ws, str(turma.get("codigo") or ""), cfg_ped)
            if alunos_freq:
                st.markdown("**Frequência — lista de faltas**")
                opcoes_falta = {f"{a['nome']} — {a['ra']}": a for a in alunos_freq}
                sel_falta = st.multiselect(
                    "Alunos com falta (deixe vazio se ninguém faltou)",
                    list(opcoes_falta.keys()),
                    key=f"dash_pl_faltas_{turma.get('codigo')}",
                )
                faltas_sel = [opcoes_falta[x] for x in sel_falta]
                frequencia = {
                    "faltas": faltas_sel,
                    "total_alunos": len(alunos_freq),
                    "presentes": max(0, len(alunos_freq) - len(faltas_sel)),
                }
                nomes_falta = ", ".join(f"{a['nome']} ({a['ra']})" for a in faltas_sel) or "nenhuma"
                st.caption(
                    f"Presentes: {frequencia['presentes']} de {len(alunos_freq)} · Faltas: {nomes_falta}"
                )
            else:
                st.info(
                    "Turma sem alunos na lista de frequência. Colete no Bootloader/Cadastros "
                    "ou habilite alunos em Configurações → Frequência."
                )
        else:
            st.caption("Frequência desabilitada em Configurações → Frequência.")
        status = st.selectbox("Status", list(plan_mod.STATUS_VALIDOS),
                              format_func=lambda x: plan_mod.STATUS_LABEL.get(x, x),
                              key="dash_pl_status")
        salvar = st.button("Salvar plano", type="primary", key="dash_pl_salvar")
        if salvar:
            try:
                p = plan_mod.adicionar_plano(
                    wid,
                    turma_codigo=str(turma.get("codigo") or ""),
                    disciplina=sel_d,
                    numero_aula=int(num),
                    data_planejada=data_pl.isoformat(),
                    horario=horario,
                    conteudo=conteudo,
                    estrategia=estrategia,
                    status=status,
                    frequencia=frequencia,
                )
                st.success(f"Plano criado: {p.get('id')}.")
                st.rerun()
            except Exception as exc:  # noqa: BLE001
                st.error(str(exc))

    if not planos:
        _vazio("Nenhum plano de aula cadastrado ainda.")
        return
    f1, f2, f3 = st.columns(3)
    filtro_t = f1.selectbox("Filtrar turma", ["Todas"] + sorted({str(p.get("turma_codigo")) for p in planos}),
                            key="dash_pl_f_t")
    filtro_d = f2.selectbox("Filtrar disciplina", ["Todas"] + sorted({str(p.get("disciplina")) for p in planos}),
                            key="dash_pl_f_d")
    filtro_s = f3.selectbox("Filtrar status", ["Todos"] + list(plan_mod.STATUS_VALIDOS),
                            format_func=lambda x: "Todos" if x == "Todos" else plan_mod.STATUS_LABEL.get(x, x),
                            key="dash_pl_f_s")
    filtrados = [
        p for p in planos
        if (filtro_t == "Todas" or str(p.get("turma_codigo")) == filtro_t)
        and (filtro_d == "Todas" or str(p.get("disciplina")) == filtro_d)
        and (filtro_s == "Todos" or str(p.get("status")) == filtro_s)
    ]
    tabela = [{
        "ID": p.get("id"), "Turma": p.get("turma_codigo"), "Disciplina": p.get("disciplina"),
        "Aula": p.get("numero_aula"), "Data": p.get("data_planejada"),
        "Horário": p.get("horario"), "Status": plan_mod.STATUS_LABEL.get(p.get("status"), p.get("status")),
        "Conteúdo": p.get("conteudo"),
        "Faltas": len((p.get("frequencia") or {}).get("faltas") or []),
    } for p in sorted(filtrados, key=lambda x: (str(x.get("data_planejada")), str(x.get("disciplina")), int(x.get("numero_aula") or 0)))]
    st.caption(f"{len(tabela)} plano(s) exibido(s).")
    if tabela:
        st.dataframe(pd.DataFrame(tabela), use_container_width=True, hide_index=True)
    if filtrados:
        opcoes = {f"{p.get('id')} · {p.get('turma_codigo')} · {p.get('disciplina')} · aula {p.get('numero_aula')} [{p.get('status')}]": p
                  for p in filtrados}
        sel = st.selectbox("Gerenciar plano", list(opcoes.keys()), key="dash_pl_ger")
        plano = opcoes[sel]
        cc1, cc2, cc3 = st.columns(3)
        novo_st = cc1.selectbox("Novo status", list(plan_mod.STATUS_VALIDOS),
                                index=list(plan_mod.STATUS_VALIDOS).index(plano.get("status"))
                                if plano.get("status") in plan_mod.STATUS_VALIDOS else 0,
                                format_func=lambda x: plan_mod.STATUS_LABEL.get(x, x),
                                key="dash_pl_novo_st")
        if cc2.button("Atualizar status", key="dash_pl_btn_st"):
            try:
                plan_mod.atualizar_status(wid, plano["id"], novo_st)
                st.success("Status atualizado.")
                st.rerun()
            except Exception as exc:  # noqa: BLE001
                st.error(str(exc))
        if cc3.button("Remover plano", key="dash_pl_btn_rm"):
            plan_mod.remover_plano(wid, plano["id"])
            st.success("Plano removido.")
            st.rerun()

        if plano.get("detalhes"):
            with st.expander("📄 Plano detalhado (assistente/IA)", expanded=False):
                st.text_area(
                    "Plano gerado", value=str(plano.get("detalhes") or ""),
                    height=260, disabled=True, key=f"dash_pl_detalhes_{plano['id']}",
                )

        turma_pl = next((t for t in turmas if str(t.get("codigo")) == str(plano.get("turma_codigo"))), None)
        alunos_freq = config_anual.alunos_para_frequencia(
            ws, str(plano.get("turma_codigo") or ""), cfg_ped) if turma_pl else []
        if alunos_freq:
            with st.expander("📋 Frequência / lista de faltas deste plano", expanded=False):
                opcoes_edit = {f"{a['nome']} — {a['ra']}": a for a in alunos_freq}
                atuais_ra = {str(f.get("ra")) for f in ((plano.get("frequencia") or {}).get("faltas") or [])
                             if isinstance(f, dict)}
                default_edit = [k for k, a in opcoes_edit.items() if a["ra"] in atuais_ra]
                sel_edit = st.multiselect(
                    "Alunos com falta",
                    list(opcoes_edit.keys()),
                    default=default_edit,
                    key=f"dash_pl_edit_freq_{plano['id']}",
                )
                if st.button("Salvar frequência", key=f"dash_pl_btn_freq_{plano['id']}"):
                    faltas_edit = [opcoes_edit[x] for x in sel_edit]
                    plan_mod.atualizar_frequencia(wid, plano["id"], {
                        "faltas": faltas_edit,
                        "total_alunos": len(alunos_freq),
                        "presentes": max(0, len(alunos_freq) - len(faltas_edit)),
                    })
                    st.success("Frequência atualizada.")
                    st.rerun()


def aba_planejamento_trimestral(ws: dict | None):
    if not ws:
        _vazio("Selecione um workspace na barra lateral.")
        return
    wid = str(ws.get("id"))
    turmas = ws.get("turmas") or []
    if not turmas:
        _vazio("Workspace sem turmas.")
        return
    map_t = {f"{t.get('nome_portal')} ({t.get('codigo')})": t for t in turmas}
    c1, c2, c3 = st.columns(3)
    sel_t = c1.selectbox("Turma", list(map_t.keys()), key="dash_tri_turma")
    turma = map_t[sel_t]
    disciplinas = turma.get("disciplinas") or []
    if not disciplinas:
        st.warning("Turma sem disciplinas cadastradas.")
        return
    sel_d = c2.selectbox("Disciplina", disciplinas, key="dash_tri_disc")
    sel_tri = c3.selectbox("Trimestre", [1, 2, 3],
                           format_func=lambda x: f"{x}º trimestre", key="dash_tri_tri")
    code = str(turma.get("codigo") or "")
    cal = config_anual.carregar_calendario(wid)
    ementas = config_anual.carregar_ementas(wid)
    ementa = config_anual.obter_ementa(ementas, sel_d)
    planos = plan_mod.carregar_planos(wid)
    extras = pt_mod.obter_planejamento(wid, code, sel_d, sel_tri)
    dados = pt_core.montar_dados(
        workspace=ws, turma=turma, disciplina=sel_d, trimestre=sel_tri,
        calendario=cal, ementa=ementa, planos=planos, extras=extras)
    periodo = dados["periodo"]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Início do trimestre", periodo.get("inicio") or "—")
    m2.metric("Fim do trimestre", periodo.get("fim") or "—")
    m3.metric("Dias letivos", periodo.get("dias_letivos") if periodo.get("dias_letivos") is not None else "—")
    m4.metric("Planos no trimestre", len(dados["planos"]))
    if periodo.get("limite_iseduc"):
        st.caption(f"Limite de lançamento no iSeduc: **{periodo['limite_iseduc']}**")
    if not ementa:
        st.warning(
            "Sem ementa para esta disciplina. Importe o PDF da ementa em Configurações → Ementas; "
            "os campos abaixo continuam editáveis."
        )
    else:
        meta = []
        if ementa.get("serie"):
            meta.append(f"Série {ementa['serie']}")
        if ementa.get("carga_horaria"):
            meta.append(f"Carga horária {ementa['carga_horaria']}")
        if meta:
            st.caption("Ementa carregada dos PDFs · " + " · ".join(meta))

    chave_widget = f"dash_tri_{wid}_{code}_{sel_tri}_{sel_d}"
    textos = dados["textos"]
    with st.form(f"dash_tri_form_{chave_widget}"):
        objetivos = st.text_area("Objetivos / competências e habilidades",
                                 value=textos.get("objetivos") or "",
                                 height=120, key=f"{chave_widget}_obj")
        conteudos = st.text_area("Conteúdos", value=textos.get("conteudos") or "",
                                 height=130, key=f"{chave_widget}_cont")
        metodologia = st.text_area("Metodologia / desenvolvimento",
                                   value=textos.get("metodologia") or "",
                                   height=90, key=f"{chave_widget}_met")
        recursos = st.text_area("Recursos", value=textos.get("recursos") or "",
                                height=70, key=f"{chave_widget}_rec")
        avaliacao = st.text_area("Avaliação", value=textos.get("avaliacao") or "",
                                 height=80, key=f"{chave_widget}_aval")
        observacoes = st.text_area("Observações", value=textos.get("observacoes") or "",
                                   height=70, key=f"{chave_widget}_obs")
        salvar_tri = st.form_submit_button("Salvar planejamento trimestral")
    if salvar_tri:
        pt_mod.salvar_planejamento(wid, code, sel_d, sel_tri, {
            "objetivos": objetivos, "conteudos": conteudos,
            "metodologia": metodologia, "recursos": recursos,
            "avaliacao": avaliacao, "observacoes": observacoes,
        })
        st.success("Planejamento trimestral salvo.")
        st.rerun()

    dados_atuais = pt_core.montar_dados(
        workspace=ws, turma=turma, disciplina=sel_d, trimestre=sel_tri,
        calendario=cal, ementa=ementa, planos=planos,
        extras={
            "objetivos": objetivos, "conteudos": conteudos,
            "metodologia": metodologia, "recursos": recursos,
            "avaliacao": avaliacao, "observacoes": observacoes,
        })
    html_impressao = pt_core.gerar_html_imprimivel(dados_atuais)
    nome_arq = f"planejamento_trimestral_{code}_{sel_tri}.html"
    st.download_button(
        "🖨️ Baixar planejamento trimestral para imprimir (HTML/PDF)",
        data=html_impressao.encode("utf-8"),
        file_name=nome_arq,
        mime="text/html",
        type="primary",
        key=f"{chave_widget}_download",
    )
    with st.expander("Pré-visualizar planejamento trimestral", expanded=False):
        st_html(html_impressao, height=720, scrolling=True)

    if dados["planos"]:
        st.markdown("**Planos de aula do trimestre**")
        tab_planos = [{
            "Aula": p.get("numero_aula"), "Data": p.get("data_planejada"),
            "Horário": p.get("horario"), "Conteúdo": p.get("conteudo"),
            "Estratégia": p.get("estrategia"),
            "Faltas": len((p.get("frequencia") or {}).get("faltas") or []),
        } for p in dados["planos"]]
        st.dataframe(pd.DataFrame(tab_planos), use_container_width=True, hide_index=True)
    else:
        st.caption("Nenhum plano de aula cadastrado dentro deste trimestre/disciplina ainda.")


def aba_consolidacao(ws: dict | None):
    if not ws:
        _vazio("Selecione um workspace na barra lateral.")
        return
    wid = str(ws.get("id"))
    aulas = (wdata.carregar_aulas_registradas(wid).get("registros") or [])
    planos = plan_mod.carregar_planos(wid)
    carga_padrao = st.number_input("Carga padrão por disciplina (aulas)", min_value=1,
                                   max_value=200, value=40, step=1, key="dash_cons_carga")
    linhas = cons_mod.calcular_consolidacao(ws, aulas, planos, carga_padrao=int(carga_padrao))
    if not linhas:
        _vazio("Workspace sem turmas/disciplinas.")
        return
    df = pd.DataFrame(linhas)
    tot_carga = int(df["Carga"].sum())
    tot_reg = int(df["Registradas"].sum())
    tot_pront = int(df["Prontas"].sum())
    tot_pend = int(df["Pendentes"].sum())
    tot_falt = int(df["Faltantes"].sum())
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Carga total", tot_carga)
    m2.metric("Registradas (portal)", tot_reg)
    m3.metric("Prontas + pendentes", tot_pront + tot_pend)
    m4.metric("Faltantes", tot_falt)
    m5.metric("Avanço", f"{round(100 * tot_reg / tot_carga) if tot_carga else 0}%")
    st.progress(min(100, round(100 * tot_reg / tot_carga)) if tot_carga else 0)
    st.dataframe(df, use_container_width=True, hide_index=True)
    if tot_reg or tot_falt:
        grafico = df.copy()
        grafico["Disciplina/Turma"] = grafico["Codigo"].astype(str) + " · " + grafico["Disciplina"].astype(str)
        try:
            st.bar_chart(grafico.set_index("Disciplina/Turma")[["Registradas", "Prontas", "Pendentes", "Faltantes"]])
        except Exception:
            pass


def aba_backup(user: dict):
    workspaces = auth_ui.workspaces_do_usuario(user)
    if not workspaces:
        _vazio("Nenhum workspace vinculado a este professor.")
        return
    ids = [str(w.get("id")) for w in workspaces]
    opcoes = ["Todos os meus workspaces"] + [f"{w.get('nome') or w.get('id')}" for w in workspaces]
    sel = st.selectbox("O que incluir no backup", opcoes, key="dash_bkp_alvo")
    if st.button("Gerar backup de final de ano (.zip)", type="primary", key="dash_bkp_gerar"):
        try:
            wid = None
            if sel != "Todos os meus workspaces":
                wid = next(str(w.get("id")) for w in workspaces
                           if (w.get("nome") or w.get("id")) == sel)
            res = backup_mod.gerar_backup(wid, workspace_ids=None if wid else ids)
            st.session_state["dash_bkp_bytes"] = res["bytes"]
            st.session_state["dash_bkp_nome"] = res["nome"]
            st.success(f"Backup gerado: {res['caminho']}")
        except Exception as exc:  # noqa: BLE001
            st.error(str(exc))
    if st.session_state.get("dash_bkp_bytes"):
        st.download_button("Baixar backup (.zip)",
                           data=st.session_state["dash_bkp_bytes"],
                           file_name=st.session_state.get("dash_bkp_nome") or "backup_prof_iseduc.zip",
                           mime="application/zip", key="dash_bkp_download")
    st.divider()
    lista = backup_mod.listar_backups()
    if lista:
        st.dataframe(pd.DataFrame(lista), use_container_width=True, hide_index=True)
    else:
        st.caption("Nenhum backup gerado ainda.")


def main():
    user = auth_ui.garantir_login()
    st.title("prof_iseduc · Dashboard")
    st.caption("Aulas, notas, planejamento de registro no portal, consolidação e backup.")
    with st.sidebar:
        st.markdown("### Navegação")
        st.caption("Use as abas principais na área da tela.")
    user, ws = auth_ui.sidebar_usuario_e_workspace()
    auth_ui.secao_credenciais_portal(ws)
    with st.sidebar:
        st.divider()
        st.caption("Coleta: `run_estacao.bat` · Cadastros: `run_cadastros.bat` · Bootloader: `run_bootloader.bat`")

    abas = st.tabs(["📚 Aulas", "📝 Notas", "🗓️ Planejamento", "📊 Consolidação", "💾 Backup"])
    with abas[0]:
        aba_aulas(ws)
    with abas[1]:
        aba_notas(ws)
    with abas[2]:
        aba_planejamento(ws)
    with abas[3]:
        aba_consolidacao(ws)
    with abas[4]:
        aba_backup(user)


if __name__ == "__main__":
    try:
        st.set_page_config(page_title="prof_iseduc · Dashboard", page_icon="📊", layout="wide")
    except Exception:
        pass
    main()
