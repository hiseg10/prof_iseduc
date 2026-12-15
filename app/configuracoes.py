# -*- coding: utf-8 -*-
"""Configurações: tipos de carga, rótulos da grade e montagem do horário semanal."""
from __future__ import annotations

from datetime import date, timedelta
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

from app import auth_ui
from core import pdf_planejamento
from persistence import assistente as ia_mod
from persistence import config_anual
from persistence import grade_horaria as gh
from persistence import planejamento as plan_mod
from persistence import workspace_data as wdata


def render(user: dict | None = None, ws: dict | None = None) -> None:
    user = user or auth_ui.usuario_logado() or auth_ui.garantir_login()
    st.title("⚙️ Configurações · Carga horária e horário semanal")
    st.caption(
        "Defina o tipo de carga (anual/mensal), os rótulos da grade, monte a semana e "
        "preencha os rótulos com as disciplinas. O Dashboard → Planejamento usa esta grade."
    )
    if not ws:
        st.info("Selecione um workspace na barra lateral.")
        return
    wid = str(ws.get("id"))
    cfg = gh.carregar_config(wid, ws)
    cal = config_anual.carregar_calendario(wid)
    horarios = config_anual.carregar_horarios(wid)
    ementas = config_anual.carregar_ementas(wid)
    turmas = [t for t in (ws.get("turmas") or []) if t.get("codigo")]
    disciplinas_ws = sorted({str(d) for t in turmas for d in (t.get("disciplinas") or [])})

    with st.expander("📄 Importar PDFs de planejamento da SEDUC (calendário + ementas)", expanded=False):
        st.caption(
            "Envie os PDFs anuais da SEDUC (calendário letivo e/ou ementas das disciplinas). "
            "O extrator procura datas/trimestres/feriados/sábados letivos e seções "
            "EMENTA/OBJETIVOS/CONTEÚDOS/UNIDADES/AVALIAÇÃO/CRONOGRAMA. Revise depois."
        )
        ups = st.file_uploader("PDFs de planejamento (.pdf, vários)",
                               type=["pdf"], accept_multiple_files=True,
                               key=f"cfg_pdfs_{wid}")
        if ups and st.button("Extrair e importar PDFs", type="primary", key=f"cfg_import_pdfs_{wid}"):
            with tempfile.TemporaryDirectory() as td:
                caminhos = []
                for up in ups:
                    nome = Path(up.name).name
                    p = Path(td) / nome
                    p.write_bytes(up.getvalue())
                    caminhos.append(str(p))
                res = pdf_planejamento.processar_pdfs(
                    caminhos, disciplinas_conhecidas=disciplinas_ws)
            cal_ext = res.get("calendario") or {}
            em_ext = res.get("ementas") or {}
            if cal_ext:
                config_anual.fundir_calendario(wid, cal_ext)
            if em_ext:
                config_anual.fundir_ementas(wid, em_ext, fontes=res.get("fontes") or [])
            st.success(
                f"PDFs lidos: {len(res.get('fontes') or [])} · "
                f"ementas: {len(em_ext)} · calendário: "
                f"{'encontrado' if (cal_ext.get('inicio') or cal_ext.get('trimestres')) else 'sem datas reconhecidas'}"
            )
            for aviso in res.get("avisos") or []:
                st.warning(aviso)
            if em_ext:
                st.caption("Disciplinas encontradas: " + ", ".join(sorted(em_ext.keys())))
            st.rerun()

    tab_cal, tab_hor, tab_em, tab_tipos, tab_rotulos, tab_grade, tab_freq, tab_ia = st.tabs([
        "📅 Calendário anual", "⏰ Horários das aulas", "📖 Ementas",
        "📚 Tipos de carga", "🏷️ Rótulos", "🗓️ Grade semanal", "📋 Frequência",
        "🤖 IA / Assistente",
    ])

    # ---------------- Calendário anual ----------------
    with tab_cal:
        st.markdown("**Calendário letivo anual** — datas-base, trimestres, feriados e sábados letivos.")
        st.caption("Ano letivo e datas podem ser editados manualmente ou importados dos PDFs da SEDUC.")
        c1, c2, c3 = st.columns(3)
        ano_l = c1.number_input("Ano letivo", min_value=2000, max_value=2100,
                                value=int(cal.get("ano_letivo") or 2026), step=1,
                                key="cfg_cal_ano")
        inicio = c2.text_input("Início do ano letivo (AAAA-MM-DD)",
                               value=str(cal.get("inicio") or ""), key="cfg_cal_inicio")
        fim = c3.text_input("Fim do ano letivo (AAAA-MM-DD)",
                            value=str(cal.get("fim") or ""), key="cfg_cal_fim")

        trim_rows = []
        for t in ("1", "2", "3"):
            tr = (cal.get("trimestres") or {}).get(t) or {}
            trim_rows.append({
                "Trimestre": f"{t}º",
                "Início": tr.get("inicio") or "",
                "Fim": tr.get("fim") or "",
                "Limite iSeduc": tr.get("limite_iseduc") or "",
                "Dias letivos": tr.get("dias_letivos") if tr.get("dias_letivos") is not None else "",
            })
        st.markdown("**Trimestres**")
        df_trim = st.data_editor(
            pd.DataFrame(trim_rows),
            column_config={
                "Trimestre": st.column_config.TextColumn(disabled=True),
                "Início": st.column_config.TextColumn(help="AAAA-MM-DD"),
                "Fim": st.column_config.TextColumn(help="AAAA-MM-DD"),
                "Limite iSeduc": st.column_config.TextColumn(help="AAAA-MM-DD"),
                "Dias letivos": st.column_config.NumberColumn(min_value=0, step=1),
            },
            hide_index=True, use_container_width=True, key=f"cfg_cal_trim_{wid}",
        )
        st.markdown("**Feriados / recessos**")
        fer_rows = cal.get("feriados") or []
        df_fer = st.data_editor(
            pd.DataFrame(fer_rows) if fer_rows else pd.DataFrame(columns=["data", "descricao"]),
            num_rows="dynamic", use_container_width=True, hide_index=True,
            key=f"cfg_cal_fer_{wid}",
        )
        st.markdown("**Sábados letivos / reposições**")
        sab_rows = cal.get("sabados_letivos") or []
        df_sab = st.data_editor(
            pd.DataFrame(sab_rows) if sab_rows else pd.DataFrame(
                columns=["data", "dia_equivalente", "descricao"]),
            num_rows="dynamic", use_container_width=True, hide_index=True,
            key=f"cfg_cal_sab_{wid}",
        )
        obs = st.text_area("Observações do calendário", value=str(cal.get("observacoes") or ""),
                           key="cfg_cal_obs")
        if st.button("Salvar calendário anual", type="primary", key="cfg_salvar_cal"):
            novo = {
                "ano_letivo": int(ano_l), "inicio": inicio.strip(), "fim": fim.strip(),
                "trimestres": {},
                "feriados": [], "sabados_letivos": [], "observacoes": obs.strip(),
            }
            for _, r in df_trim.iterrows():
                t = str(r.get("Trimestre") or "").replace("º", "").strip()
                if not t:
                    continue
                dias = r.get("Dias letivos")
                try:
                    dias_int = int(dias) if str(dias).strip() != "" else None
                except Exception:
                    dias_int = None
                novo["trimestres"][t] = {
                    "inicio": str(r.get("Início") or "").strip(),
                    "fim": str(r.get("Fim") or "").strip(),
                    "limite_iseduc": str(r.get("Limite iSeduc") or "").strip(),
                    "dias_letivos": dias_int,
                }
            for _, r in df_fer.iterrows():
                d = str(r.get("data") or "").strip()
                if d:
                    novo["feriados"].append({"data": d, "descricao": str(r.get("descricao") or "").strip()})
            for _, r in df_sab.iterrows():
                d = str(r.get("data") or "").strip()
                if d:
                    novo["sabados_letivos"].append({
                        "data": d,
                        "dia_equivalente": str(r.get("dia_equivalente") or "").strip(),
                        "descricao": str(r.get("descricao") or "").strip(),
                    })
            config_anual.salvar_calendario(wid, novo)
            st.success("Calendário anual salvo.")
            st.rerun()

    # ---------------- Horários das aulas ----------------
    with tab_hor:
        st.markdown(
            "**Horários das aulas / intervalos diários fornecidos pela escola.** "
            "A grade semanal usa os horários do tipo **Aula**; linhas de **Intervalo** "
            "(recreio/almoço) ficam registradas e não viram aulas."
        )
        df_hor = pd.DataFrame(horarios) if horarios else pd.DataFrame(
            columns=["inicio", "fim", "tipo", "descricao"])
        df_hor = df_hor.rename(columns={
            "inicio": "Início", "fim": "Fim", "tipo": "Tipo", "descricao": "Descrição"})
        edit_hor = st.data_editor(
            df_hor,
            column_config={
                "Início": st.column_config.TextColumn(help="HH:MM", required=True),
                "Fim": st.column_config.TextColumn(help="HH:MM"),
                "Tipo": st.column_config.SelectboxColumn(options=["Aula", "Intervalo"]),
                "Descrição": st.column_config.TextColumn(),
            },
            num_rows="dynamic", use_container_width=True, hide_index=True,
            key=f"cfg_horarios_{wid}",
        )
        if st.button("Salvar horários das aulas", type="primary", key="cfg_salvar_horarios"):
            lista = []
            for _, r in edit_hor.iterrows():
                if not str(r.get("Início") or "").strip():
                    continue
                lista.append({
                    "inicio": str(r.get("Início") or "").strip(),
                    "fim": str(r.get("Fim") or "").strip(),
                    "tipo": str(r.get("Tipo") or "Aula").strip(),
                    "descricao": str(r.get("Descrição") or "").strip(),
                })
            try:
                salvos = config_anual.salvar_horarios(wid, lista, ws)
                st.success(f"{len(salvos)} horário(s) salvos e grade semanal sincronizada.")
                st.rerun()
            except Exception as exc:  # noqa: BLE001
                st.error(str(exc))

    # ---------------- Ementas ----------------
    with tab_em:
        st.caption(
            f"Ementas extraídas: {len(ementas.get('disciplinas') or {})} disciplina(s) · "
            f"fontes: {', '.join(ementas.get('fontes') or []) or '—'}"
        )
        disciplinas_em = ementas.get("disciplinas") or {}
        todas = sorted(disciplinas_ws) if disciplinas_ws else sorted(disciplinas_em.keys())
        if not todas:
            st.info("Workspace sem disciplinas/ementas. Importe os PDFs acima.")
        for disc in todas:
            dados = config_anual.obter_ementa(ementas, disc) if disciplinas_em else {}
            with st.expander(f"📖 {disc}" + ("" if dados else "  (sem ementa importada)")):
                meta = []
                if dados.get("serie"):
                    meta.append(f"Série: {dados['serie']}")
                if dados.get("carga_horaria"):
                    meta.append(f"Carga horária: {dados['carga_horaria']}")
                if meta:
                    st.caption(" · ".join(meta))
                with st.form(f"cfg_em_form_{wid}_{disc}"):
                    resumo = st.text_area("Ementa / resumo", value=str(dados.get("resumo") or ""),
                                          height=130, key=f"cfg_em_res_{wid}_{disc}")
                    objetivos = st.text_area("Objetivos / competências e habilidades",
                                             value=str(dados.get("objetivos") or ""),
                                             height=110, key=f"cfg_em_obj_{wid}_{disc}")
                    conteudos = st.text_area("Conteúdos", value=str(dados.get("conteudos") or ""),
                                             height=130, key=f"cfg_em_cont_{wid}_{disc}")
                    unidades = st.text_area("Unidades temáticas", value=str(dados.get("unidades") or ""),
                                            height=100, key=f"cfg_em_uni_{wid}_{disc}")
                    avaliacao = st.text_area("Avaliação", value=str(dados.get("avaliacao") or ""),
                                             height=80, key=f"cfg_em_aval_{wid}_{disc}")
                    referencias = st.text_area("Referências bibliográficas",
                                               value=str(dados.get("referencias") or ""),
                                               height=90, key=f"cfg_em_ref_{wid}_{disc}")
                    tri = dados.get("trimestres") or {}
                    t1 = st.text_area("1º trimestre", value=str(tri.get("1") or ""),
                                      height=80, key=f"cfg_em_t1_{wid}_{disc}")
                    t2 = st.text_area("2º trimestre", value=str(tri.get("2") or ""),
                                      height=80, key=f"cfg_em_t2_{wid}_{disc}")
                    t3 = st.text_area("3º trimestre", value=str(tri.get("3") or ""),
                                      height=80, key=f"cfg_em_t3_{wid}_{disc}")
                    salvar_em = st.form_submit_button("Salvar ementa")
                if salvar_em:
                    atuais = config_anual.carregar_ementas(wid)
                    alvo = atuais.setdefault("disciplinas", {}).setdefault(disc, {})
                    alvo.update({
                        "resumo": resumo.strip(), "objetivos": objetivos.strip(),
                        "conteudos": conteudos.strip(), "unidades": unidades.strip(),
                        "avaliacao": avaliacao.strip(), "referencias": referencias.strip(),
                        "trimestres": {"1": t1.strip(), "2": t2.strip(), "3": t3.strip()},
                    })
                    alvo.setdefault("fonte", dados.get("fonte") or "manual")
                    config_anual.salvar_ementas(wid, atuais)
                    st.success(f"Ementa de {disc} salva.")
                    st.rerun()

    # ---------------- Tipos de carga ----------------
    with tab_tipos:
        st.markdown("**Tipo de carga por disciplina** (usado para diferenciar disciplinas anuais e mensais).")
        tipos = cfg.get("tipos_disciplinas") or {}
        linhas = [{"Disciplina": d, "Tipo de carga": tipos.get(d, gh.inferir_tipo_disciplina(d))}
                  for d in sorted(tipos)]
        if not linhas:
            st.info("Workspace sem disciplinas.")
        else:
            df = pd.DataFrame(linhas)
            editado = st.data_editor(
                df,
                column_config={
                    "Disciplina": st.column_config.TextColumn(disabled=True),
                    "Tipo de carga": st.column_config.SelectboxColumn(
                        options=["anual", "mensal"], required=True),
                },
                hide_index=True,
                use_container_width=True,
                key=f"cfg_tipos_{wid}",
            )
            if st.button("Salvar tipos de carga", type="primary", key="cfg_salvar_tipos"):
                cfg["tipos_disciplinas"] = {
                    str(r["Disciplina"]): str(r["Tipo de carga"]) for _, r in editado.iterrows()
                }
                gh.salvar_config(wid, cfg)
                st.success("Tipos de carga salvos.")
                st.rerun()

    # ---------------- Rótulos ----------------
    with tab_rotulos:
        st.markdown(
            "Os **rótulos** são nomes genéricos que podem aparecer na grade (ex.: `Disc.Tec.`, "
            "`P.C.II`, `I.A.`). Cada rótulo tem um tipo de carga (anual/mensal) e depois pode "
            "ser preenchido por uma disciplina da turma."
        )
        rotulos = cfg.get("rotulos") or []
        if rotulos:
            st.dataframe(pd.DataFrame(rotulos), use_container_width=True, hide_index=True)
        else:
            st.info("Nenhum rótulo cadastrado.")
        c1, c2 = st.columns(2)
        with c1:
            with st.form("cfg_form_rotulo"):
                nome_r = st.text_input("Nome do rótulo", key="cfg_rot_nome")
                tipo_r = st.selectbox("Tipo de carga", ["mensal", "anual"], key="cfg_rot_tipo")
                salvar_r = st.form_submit_button("Adicionar / atualizar rótulo")
            if salvar_r:
                try:
                    gh.adicionar_ou_editar_rotulo(cfg, nome_r, tipo_r)
                    gh.salvar_config(wid, cfg)
                    st.success("Rótulo salvo.")
                    st.rerun()
                except Exception as exc:  # noqa: BLE001
                    st.error(str(exc))
        with c2:
            if rotulos:
                remover = st.selectbox("Rótulo para remover",
                                       [r.get("nome") for r in rotulos],
                                       key="cfg_remover_rotulo")
                if st.button("Remover rótulo", key="cfg_btn_remover_rotulo"):
                    gh.remover_rotulo(cfg, remover)
                    gh.salvar_config(wid, cfg)
                    st.success("Rótulo removido.")
                    st.rerun()

    # ---------------- Grade semanal ----------------
    with tab_grade:
        if not turmas:
            st.warning("Workspace sem turmas.")
            return
        map_t = {f"{t.get('nome_portal')} ({t.get('codigo')})": t for t in turmas}
        sel_t = st.selectbox("Turma para editar a grade", list(map_t.keys()), key="cfg_grade_turma")
        turma = map_t[sel_t]
        code = str(turma.get("codigo"))
        nomes_rot = [r.get("nome") for r in (cfg.get("rotulos") or []) if r.get("nome")]
        turma_cfg = (cfg.setdefault("turmas", {}).setdefault(
            code, {"nome": turma.get("nome_portal") or code, "grade": {}}))
        grade = turma_cfg.setdefault("grade", {})

        # Matriz horários x dias com o rótulo atual
        df_grade = pd.DataFrame(index=list(cfg.get("horarios") or gh.HORARIOS_PADRAO), columns=gh.DIAS)
        df_grade.index.name = "Horário"
        for h in df_grade.index:
            for dia in gh.DIAS:
                cel = (grade.get(dia) or {}).get(h) or {}
                df_grade.loc[h, dia] = str(cel.get("rotulo") or "") if isinstance(cel, dict) else str(cel)

        col_opts = [""] + nomes_rot
        col_config = {dia: st.column_config.SelectboxColumn(options=col_opts) for dia in gh.DIAS}
        editado = st.data_editor(
            df_grade,
            column_config=col_config,
            use_container_width=True,
            key=f"cfg_grid_{wid}_{code}",
            height=460,
        )
        st.caption(
            "Escolha um rótulo em cada célula (dia × horário). Depois use o preenchimento abaixo "
            "para atribuir a disciplina da turma aos rótulos selecionados."
        )
        if st.button("Salvar grade semanal", type="primary", key="cfg_salvar_grade"):
            for dia in gh.DIAS:
                dia_grade = grade.setdefault(dia, {})
                for h in df_grade.index:
                    valor = str(editado.loc[h, dia] or "").strip()
                    cel = dia_grade.get(h)
                    if not isinstance(cel, dict):
                        cel = {"rotulo": "", "disciplina": ""}
                    if cel.get("rotulo") != valor:
                        cel["rotulo"] = valor
                        if not valor:
                            cel["disciplina"] = ""
                    dia_grade[h] = cel
            gh.salvar_config(wid, cfg)
            st.success("Grade semanal salva e horário semanal atualizado.")
            st.rerun()

        st.divider()
        st.markdown("**Preencher rótulos selecionados com uma disciplina**")
        rotulos_presentes = sorted({
            str(((dia_grade.get(h) or {}) if isinstance(dia_grade.get(h), dict) else {}).get("rotulo") or "")
            for dia_grade in (grade.get(d) or {} for d in gh.DIAS)
            for h in df_grade.index
            if str(((dia_grade.get(h) or {}) if isinstance(dia_grade.get(h), dict) else {}).get("rotulo") or "").strip()
        })
        if not rotulos_presentes:
            st.info("Salve a grade com pelo menos um rótulo antes de preencher.")
        else:
            c1, c2 = st.columns(2)
            sel_rot = c1.multiselect("Rótulos selecionados", rotulos_presentes, key=f"cfg_sel_rot_{code}")
            disciplinas = list(turma.get("disciplinas") or [])
            sel_disc = c2.selectbox("Disciplina que vai preencher", disciplinas,
                                    key=f"cfg_sel_disc_{code}")
            b1, b2 = st.columns(2)
            if b1.button("Preencher rótulos selecionados", type="primary", key=f"cfg_btn_preencher_{code}"):
                try:
                    n = gh.preencher_rotulos_com_disciplina(cfg, code, sel_rot, sel_disc)
                    gh.salvar_config(wid, cfg)
                    st.success(f"{n} célula(s) preenchida(s) com {sel_disc}.")
                    st.rerun()
                except Exception as exc:  # noqa: BLE001
                    st.error(str(exc))
            if b2.button("Limpar disciplina dos rótulos", key=f"cfg_btn_limpar_{code}"):
                try:
                    n = gh.limpar_disciplina_dos_rotulos(cfg, code, sel_rot)
                    gh.salvar_config(wid, cfg)
                    st.success(f"{n} célula(s) limpa(s).")
                    st.rerun()
                except Exception as exc:  # noqa: BLE001
                    st.error(str(exc))

        st.divider()
        st.markdown("**Horário semanal efetivo (usado no Planejamento)**")
        itens = gh.gerar_itens_horario(cfg)
        if itens:
            st.dataframe(pd.DataFrame(itens), use_container_width=True, hide_index=True)
        else:
            st.info("Nenhuma célula da grade tem rótulo/disciplina ainda.")

        st.divider()
        st.markdown("**Gerar planos pendentes a partir da grade para uma semana**")
        dt_ref = st.date_input("Data de referência (qualquer dia da semana)", key="cfg_week_ref")
        if st.button("Gerar planos da semana na fila de Planejamento", key="cfg_gerar_semana"):
            monday = dt_ref - timedelta(days=dt_ref.weekday())
            planos_existentes = plan_mod.carregar_planos(wid)
            existentes_set = {
                (str(p.get("turma_codigo")), str(p.get("disciplina")),
                 str(p.get("data_planejada")), str(p.get("horario")))
                for p in planos_existentes
            }
            criados = 0
            ignorados = 0
            for i, dia_nome in enumerate(gh.DIAS):
                dt_dia = monday + timedelta(days=i)
                if dt_dia.weekday() >= 6:
                    continue
                for h in cfg.get("horarios") or gh.HORARIOS_PADRAO:
                    cel = (grade.get(dia_nome) or {}).get(h) or {}
                    disc = str(cel.get("disciplina") or "").strip() if isinstance(cel, dict) else ""
                    if not disc:
                        continue
                    horario = h if " - " in str(h) else f"{h} - {gh._somar_hora(h)}"
                    chave = (code, disc, dt_dia.isoformat(), horario)
                    if chave in existentes_set:
                        ignorados += 1
                        continue
                    nums = [int(p.get("numero_aula") or 0) for p in planos_existentes
                            if str(p.get("turma_codigo")) == code and str(p.get("disciplina")) == disc]
                    proximo = (max(nums) + 1) if nums else 1
                    try:
                        novo = plan_mod.adicionar_plano(
                            wid, turma_codigo=code, disciplina=disc,
                            numero_aula=proximo, data_planejada=dt_dia.isoformat(),
                            horario=horario, conteudo="", estrategia="", status="pendente")
                        planos_existentes.append(novo)
                        existentes_set.add(chave)
                        criados += 1
                    except Exception:
                        ignorados += 1
            st.success(f"{criados} plano(s) criado(s); {ignorados} ignorado(s) (já existiam ou duplicados).")
            st.rerun()

    # ---------------- Frequência / lista de faltas ----------------
    with tab_freq:
        st.markdown("**Frequência nas aulas individuais (Planejamento → Aula individual)**")
        st.caption(
            "Ative/desative a lista de faltas e escolha quais alunos da turma aparecem "
            "na lista de frequência. Os demais continuam visíveis no workspace."
        )
        cp = config_anual.carregar_config_pedagogica(wid)
        freq_ativa = st.checkbox(
            "Habilitar frequência (lista de faltas) ao preencher uma aula individual",
            value=bool(cp.get("frequencia_ativa", True)),
            key=f"cfg_freq_ativa_{wid}",
        )
        if st.button("Salvar configuração de frequência", type="primary", key=f"cfg_freq_salvar_{wid}"):
            cp["frequencia_ativa"] = bool(freq_ativa)
            config_anual.salvar_config_pedagogica(wid, cp)
            st.success("Configuração de frequência salva.")
            st.rerun()
        st.divider()
        st.markdown("**Lista de alunos por turma para a lista de faltas**")
        if not turmas:
            st.info("Workspace sem turmas.")
        else:
            cp = config_anual.carregar_config_pedagogica(wid)
            ignorados_map = cp.get("alunos_ignorados") or {}
            for t in turmas:
                code = str(t.get("codigo") or "")
                alunos = t.get("alunos") or []
                if not code:
                    continue
                rotulo = t.get("nome_portal") or t.get("nome") or code
                if not alunos:
                    st.caption(f"{rotulo} ({code}): sem alunos cadastrados no workspace.")
                    continue
                ignorados = {str(x) for x in (ignorados_map.get(code) or [])}
                df_freq = pd.DataFrame([
                    {"Incluir": str(a.get("ra") or "") not in ignorados,
                     "Aluno": a.get("nome") or "", "RA": str(a.get("ra") or "")}
                    for a in sorted(alunos, key=lambda x: (str(x.get("nome") or ""), str(x.get("ra") or "")))
                ])
                with st.expander(f"👥 {rotulo} ({code}) — {len(alunos)} aluno(s)", expanded=False):
                    edit_freq = st.data_editor(
                        df_freq,
                        column_config={
                            "Incluir": st.column_config.CheckboxColumn("Incluir na frequência", default=True),
                            "Aluno": st.column_config.TextColumn(disabled=True),
                            "RA": st.column_config.TextColumn(disabled=True),
                        },
                        hide_index=True,
                        use_container_width=True,
                        key=f"cfg_freq_lista_{wid}_{code}",
                    )
                    if st.button(f"Salvar lista de frequência — {rotulo}", key=f"cfg_freq_salvar_lista_{wid}_{code}"):
                        cp2 = config_anual.carregar_config_pedagogica(wid)
                        ig_map = dict(cp2.get("alunos_ignorados") or {})
                        novos_ig = [
                            str(r["RA"]) for _, r in edit_freq.iterrows()
                            if not bool(r.get("Incluir"))
                        ]
                        if novos_ig:
                            ig_map[code] = novos_ig
                        else:
                            ig_map.pop(code, None)
                        cp2["alunos_ignorados"] = ig_map
                        config_anual.salvar_config_pedagogica(wid, cp2)
                        st.success(f"Lista de frequência de {rotulo} salva.")
                        st.rerun()

    # ---------------- IA / Assistente ----------------
    with tab_ia:
        st.markdown("**Assistente virtual — tokens das ferramentas de IA**")
        st.caption(
            "Configure o provedor/modelo padrão e salve os API tokens da OpenAI, DeepSeek e Gemini. "
            "Os tokens são guardados no Windows (Credential Manager via keyring ou DPAPI), "
            "nunca em texto puro no repositório."
        )
        prefs = ia_mod.carregar_preferencias(user)
        provedores = ia_mod.PROVEDORES
        chaves_p = list(provedores.keys())
        nomes_p = {k: v["nome"] for k, v in provedores.items()}
        prov_atual = prefs.get("provedor") or "openai"
        idx_prov = chaves_p.index(prov_atual) if prov_atual in chaves_p else 0
        c1, c2 = st.columns([2, 3])
        sel_prov = c1.selectbox(
            "Provedor padrão do assistente", chaves_p, index=idx_prov,
            format_func=lambda x: nomes_p.get(x, x), key=f"cfg_ia_provedor_{wid}",
        )
        modelo_atual = (prefs.get("modelos") or {}).get(sel_prov) or provedores[sel_prov]["padrao"]
        modelo_sel = c2.text_input(
            "Modelo padrão (pode digitar outro modelo do provedor)",
            value=modelo_atual, key=f"cfg_ia_modelo_{wid}_{sel_prov}",
        )
        st.caption("Modelos comuns: " + ", ".join(provedores[sel_prov]["modelos"]))
        if st.button("Salvar provedor/modelo padrão", type="primary", key=f"cfg_ia_salvar_prefs_{wid}"):
            try:
                ia_mod.salvar_preferencias(user, provedor=sel_prov, modelo=modelo_sel)
                st.success(f"Provedor padrão salvo: {nomes_p.get(sel_prov, sel_prov)} · modelo {modelo_sel}.")
                st.rerun()
            except Exception as exc:  # noqa: BLE001
                st.error(str(exc))
        st.divider()
        st.markdown("**Tokens / API keys por provedor**")
        for prov, meta in provedores.items():
            resumo = ia_mod.resumo_token(user, prov)
            status = "✅ token salvo" if resumo.get("salvo") else "sem token"
            if resumo.get("salvo") and resumo.get("backend"):
                status += f" ({resumo.get('backend')})"
            with st.expander(f"{meta['nome']} — {status}", expanded=(prov == sel_prov)):
                st.caption(
                    "O token não é exibido depois de salvo. Para trocar, informe um novo token e salve."
                )
                tok = st.text_input(
                    f"API token {meta['nome']}", type="password", value="",
                    key=f"cfg_ia_token_{wid}_{prov}",
                )
                b1, b2, b3 = st.columns(3)
                if b1.button(f"Salvar token {meta['nome']}", key=f"cfg_ia_salvar_token_{wid}_{prov}"):
                    try:
                        backend = ia_mod.salvar_token(user, prov, tok)
                        st.success(f"Token de {meta['nome']} salvo no Windows ({backend}).")
                        st.rerun()
                    except Exception as exc:  # noqa: BLE001
                        st.error(str(exc))
                if b2.button(
                    f"Testar conexão {meta['nome']}",
                    disabled=not bool(resumo.get("salvo")),
                    key=f"cfg_ia_testar_{wid}_{prov}",
                ):
                    with st.spinner(f"Testando {meta['nome']}..."):
                        try:
                            resposta_teste = ia_mod.testar_conexao(user, prov)
                            st.success(f"Conexão OK: {str(resposta_teste)[:120]}")
                        except Exception as exc:  # noqa: BLE001
                            st.error(str(exc))
                if b3.button(
                    f"Remover token {meta['nome']}",
                    disabled=not bool(resumo.get("salvo")),
                    key=f"cfg_ia_remover_token_{wid}_{prov}",
                ):
                    ia_mod.remover_token(user, prov)
                    st.success(f"Token de {meta['nome']} removido.")
                    st.rerun()
