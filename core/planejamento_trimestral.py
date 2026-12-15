# -*- coding: utf-8 -*-
"""Montagem e impressão do planejamento trimestral (dados do calendário/ementas)."""
from __future__ import annotations

from html import escape
from typing import Any


def _s(v: Any) -> str:
    return str(v or "").strip()


def _linhas_multilinha(texto: Any) -> str:
    txt = escape(_s(texto))
    return txt.replace("\n", "<br>")


def _periodo_trimestre(calendario: dict[str, Any], trimestre: Any) -> dict[str, Any]:
    tri = str(int(trimestre))
    t = ((calendario or {}).get("trimestres") or {}).get(tri) or {}
    return {
        "trimestre": int(trimestre),
        "inicio": _s(t.get("inicio")),
        "fim": _s(t.get("fim")),
        "limite_iseduc": _s(t.get("limite_iseduc")),
        "dias_letivos": t.get("dias_letivos"),
    }


def _eventos_no_periodo(eventos: list[dict[str, Any]], inicio: str, fim: str) -> list[dict[str, Any]]:
    if not inicio or not fim:
        return [e for e in (eventos or []) if isinstance(e, dict)]
    saida = []
    for e in eventos or []:
        if not isinstance(e, dict):
            continue
        d = _s(e.get("data"))
        if d and inicio <= d <= fim:
            saida.append(e)
    return saida


def _planos_no_periodo(planos: list[dict[str, Any]], turma_codigo: str,
                       disciplina: str, inicio: str, fim: str) -> list[dict[str, Any]]:
    saida = []
    for p in planos or []:
        if str(p.get("turma_codigo")) != str(turma_codigo):
            continue
        if str(p.get("disciplina")) != str(disciplina):
            continue
        d = _s(p.get("data_planejada"))
        if inicio and fim and d and not (inicio <= d <= fim):
            continue
        saida.append(p)
    saida.sort(key=lambda x: (_s(x.get("data_planejada")), str(x.get("horario") or ""),
                              int(x.get("numero_aula") or 0)))
    return saida


def montar_dados(*, workspace: dict[str, Any], turma: dict[str, Any], disciplina: str,
                 trimestre: Any, calendario: dict[str, Any], ementa: dict[str, Any],
                 planos: list[dict[str, Any]], extras: dict[str, Any] | None = None) -> dict[str, Any]:
    """Combina dados do workspace, calendário SEDUC, ementa e planos de aula."""
    extras = extras or {}
    periodo = _periodo_trimestre(calendario, trimestre)
    feriados = _eventos_no_periodo((calendario or {}).get("feriados") or [],
                                   periodo["inicio"], periodo["fim"])
    sabados = _eventos_no_periodo((calendario or {}).get("sabados_letivos") or [],
                                  periodo["inicio"], periodo["fim"])
    planos_tri = _planos_no_periodo(planos or [], str(turma.get("codigo") or ""),
                                    disciplina, periodo["inicio"], periodo["fim"])
    ementa = ementa or {}

    def escolher(campo: str, padrao: str) -> str:
        if campo in extras:
            return _s(extras.get(campo))
        return _s(padrao)

    objetivos_padrao = _s(ementa.get("objetivos")) or "\n".join(
        x for x in (_s(ementa.get("competencias")), _s(ementa.get("habilidades"))) if x)
    conteudos_padrao = _s(ementa.get("resumo")) or _s(ementa.get("conteudos"))
    return {
        "workspace": workspace or {},
        "turma": turma or {},
        "professor": (workspace or {}).get("professor") or {},
        "escola": (workspace or {}).get("escola") or {},
        "disciplina": _s(disciplina),
        "trimestre": int(trimestre),
        "periodo": periodo,
        "calendario": calendario or {},
        "ementa": ementa,
        "feriados": feriados,
        "sabados_letivos": sabados,
        "planos": planos_tri,
        "textos": {
            "objetivos": escolher("objetivos", objetivos_padrao),
            "conteudos": escolher("conteudos", conteudos_padrao),
            "metodologia": escolher("metodologia", ""),
            "recursos": escolher("recursos", ""),
            "avaliacao": escolher("avaliacao", _s(ementa.get("avaliacao"))),
            "observacoes": escolher("observacoes", ""),
        },
    }


def gerar_html_imprimivel(dados: dict[str, Any]) -> str:
    """Gera HTML A4 autocontido com botão Imprimir/Salvar PDF."""
    ws = dados.get("workspace") or {}
    turma = dados.get("turma") or {}
    prof = dados.get("professor") or {}
    escola = dados.get("escola") or {}
    periodo = dados.get("periodo") or {}
    ementa = dados.get("ementa") or {}
    textos = dados.get("textos") or {}
    planos = dados.get("planos") or []
    disciplina = _s(dados.get("disciplina"))
    tri = dados.get("trimestre")

    turma_nome = _s(turma.get("nome_portal") or turma.get("nome") or turma.get("codigo"))
    escola_nome = _s(escola.get("nome"))
    prof_nome = _s(prof.get("nome"))
    prof_ra = _s(prof.get("ra"))
    ano = _s(ws.get("ano_letivo") or (dados.get("calendario") or {}).get("ano_letivo"))

    meta = []
    if ementa.get("serie"):
        meta.append(f"Série: {escape(_s(ementa.get('serie')))}")
    if ementa.get("carga_horaria"):
        meta.append(f"Carga horária: {escape(_s(ementa.get('carga_horaria')))}")
    meta_html = (" · ".join(meta)) if meta else ""

    eventos_html = []
    for f in dados.get("feriados") or []:
        eventos_html.append(
            f"<li><b>{escape(_s(f.get('data')))}</b> — {escape(_s(f.get('descricao')))}</li>")
    for s in dados.get("sabados_letivos") or []:
        eventos_html.append(
            f"<li><b>{escape(_s(s.get('data')))}</b> — "
            f"{escape(_s(s.get('descricao')) or 'Sábado letivo')}</li>")
    eventos_html = "".join(eventos_html) or "<li>Sem feriados/sábados letivos no período.</li>"

    refs = _s(ementa.get("referencias"))
    refs_html = f"<h3>Referências bibliográficas</h3><p>{_linhas_multilinha(refs)}</p>" if refs else ""

    linhas_planos = []
    for p in planos:
        freq = p.get("frequencia") or {}
        faltas = freq.get("faltas") or []
        faltas_txt = ", ".join(
            (_s(f.get("nome")) or _s(f.get("ra"))) if isinstance(f, dict) else _s(f)
            for f in faltas
        ) or "Sem faltas"
        linhas_planos.append(
            "<tr>"
            f"<td>{escape(_s(p.get('numero_aula')))}</td>"
            f"<td>{escape(_s(p.get('data_planejada')))}</td>"
            f"<td>{escape(_s(p.get('horario')))}</td>"
            f"<td>{_linhas_multilinha(p.get('conteudo'))}</td>"
            f"<td>{_linhas_multilinha(p.get('estrategia'))}</td>"
            f"<td>{escape(faltas_txt)}</td>"
            "</tr>")
    planos_html = (
        "<table><thead><tr><th>Aula</th><th>Data</th><th>Horário</th>"
        "<th>Conteúdo</th><th>Estratégia</th><th>Faltas</th></tr></thead>"
        f"<tbody>{''.join(linhas_planos)}</tbody></table>"
        if linhas_planos else "<p><i>Nenhum plano de aula cadastrado para este trimestre.</i></p>"
    )

    def bloco(titulo: str, texto: str) -> str:
        if not _s(texto):
            return f"<h3>{escape(titulo)}</h3><p><i>(não informado)</i></p>"
        return f"<h3>{escape(titulo)}</h3><p>{_linhas_multilinha(texto)}</p>"

    ementa_txt = _s(ementa.get("resumo")) or _s(ementa.get("conteudos"))
    periodo_txt = ""
    if periodo.get("inicio") or periodo.get("fim"):
        periodo_txt = (f"{escape(_s(periodo.get('inicio')))} a "
                       f"{escape(_s(periodo.get('fim')))}")
    dias = periodo.get("dias_letivos")
    info_tri = []
    if periodo_txt:
        info_tri.append(f"Período: <b>{periodo_txt}</b>")
    if dias not in (None, ""):
        info_tri.append(f"Dias letivos: <b>{escape(str(dias))}</b>")
    if periodo.get("limite_iseduc"):
        info_tri.append(f"Limite iSeduc: <b>{escape(_s(periodo.get('limite_iseduc')))}</b>")
    info_tri_html = " · ".join(info_tri)

    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<title>Planejamento Trimestral - {escape(disciplina)} - {tri}º Trimestre</title>
<style>
@page {{ size: A4; margin: 14mm; }}
body {{ font-family: Arial, Helvetica, sans-serif; font-size: 11px; color: #111; line-height: 1.4; }}
.print-bar {{ text-align: right; margin-bottom: 10px; }}
.print-bar button {{ padding: 8px 14px; cursor: pointer; }}
h1 {{ font-size: 17px; margin: 0 0 4px 0; text-align: center; }}
h2 {{ font-size: 13px; margin: 0 0 10px 0; text-align: center; font-weight: normal; }}
h3 {{ font-size: 12px; margin: 12px 0 4px 0; border-bottom: 1px solid #999; padding-bottom: 2px; }}
table {{ width: 100%; border-collapse: collapse; margin-top: 6px; }}
th, td {{ border: 1px solid #777; padding: 4px 5px; vertical-align: top; text-align: left; }}
th {{ background: #eee; }}
.info {{ width: 100%; border-collapse: collapse; margin-bottom: 8px; }}
.info td {{ border: none; padding: 2px 4px; }}
ul {{ margin: 4px 0 4px 18px; padding: 0; }}
.assinaturas {{ margin-top: 36px; display: flex; gap: 40px; }}
.assinaturas div {{ flex: 1; border-top: 1px solid #111; padding-top: 4px; text-align: center; }}
@media print {{ .print-bar {{ display: none; }} body {{ print-color-adjust: exact; }} }}
</style></head><body>
<div class="print-bar"><button onclick="window.print()">Imprimir / Salvar em PDF</button></div>
<h1>PLANEJAMENTO TRIMESTRAL</h1>
<h2>{escape(escola_nome or 'Escola')} · Ano letivo {escape(ano)}</h2>
<table class="info">
<tr><td><b>Professor(a):</b> {escape(prof_nome)} {('· RA ' + escape(prof_ra)) if prof_ra else ''}</td>
<td><b>Turma:</b> {escape(turma_nome)}</td><td><b>Trimestre:</b> {escape(str(tri))}º</td></tr>
<tr><td><b>Componente curricular:</b> {escape(disciplina)}</td>
<td colspan="2">{meta_html}</td></tr>
<tr><td colspan="3">{info_tri_html}</td></tr>
</table>
<h3>Ementa do componente</h3>
<p>{_linhas_multilinha(ementa_txt) if ementa_txt else '<i>(não informada)</i>'}</p>
{bloco("Objetivos / competências e habilidades", textos.get("objetivos", ""))}
{bloco("Conteúdos", textos.get("conteudos", ""))}
{bloco("Metodologia / desenvolvimento", textos.get("metodologia", ""))}
{bloco("Recursos", textos.get("recursos", ""))}
{bloco("Avaliação", textos.get("avaliacao", ""))}
{bloco("Observações", textos.get("observacoes", ""))}
<h3>Calendário do trimestre (SEDUC)</h3>
<ul>{eventos_html}</ul>
<h3>Planos de aula do trimestre</h3>
{planos_html}
{refs_html}
<div class="assinaturas"><div>Professor(a)</div><div>Coordenação Pedagógica</div></div>
</body></html>"""
