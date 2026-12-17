# -*- coding: utf-8 -*-
"""Regras puras para registro de aulas (planos) e notas no portal iSeduc."""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any


def _s(v: Any) -> str:
    return str(v or "").strip()


def norm_txt(s: Any) -> str:
    import unicodedata
    t = unicodedata.normalize("NFD", str(s or ""))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Z0-9]+", " ", t.upper()).strip()


def formatar_data_br(valor: Any) -> str:
    """Converte YYYY-MM-DD ou DD/MM/YYYY em DD/MM/YYYY."""
    txt = _s(valor)
    if not txt:
        return ""
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(txt[:10], fmt).strftime("%d/%m/%Y")
        except ValueError:
            continue
    return ""


def match_horario_portal(horario: Any, disponiveis: list[str]) -> str | None:
    """Encontra o texto do horário do portal correspondente ao planejado."""
    alvo = _s(horario)
    opts = [str(o).strip() for o in (disponiveis or []) if str(o or "").strip()]
    if not alvo or not opts:
        return None
    for opt in opts:
        if alvo == opt:
            return opt
    m_alvo = re.search(r"(\d{1,2}:\d{2})", alvo)
    if m_alvo:
        inicio = m_alvo.group(1).zfill(5) if len(m_alvo.group(1)) == 4 else m_alvo.group(1)
        for opt in opts:
            m_opt = re.search(r"(\d{1,2}:\d{2})", opt)
            if m_opt:
                inicio_opt = m_opt.group(1).zfill(5) if len(m_opt.group(1)) == 4 else m_opt.group(1)
                if inicio_opt == inicio:
                    return opt
    for opt in opts:
        if alvo in opt or opt in alvo:
            return opt
    return None


def faltas_do_plano(plano: dict[str, Any]) -> list[dict[str, str]]:
    freq = plano.get("frequencia") or {}
    if not isinstance(freq, dict):
        return []
    saida = []
    vistos = set()
    for f in freq.get("faltas") or []:
        if isinstance(f, dict):
            ra = _s(f.get("ra"))
            nome = _s(f.get("nome"))
        else:
            ra = ""
            nome = _s(f)
        if not ra and not nome:
            continue
        chave = ra or norm_txt(nome)
        if chave in vistos:
            continue
        vistos.add(chave)
        saida.append({"ra": ra, "nome": nome})
    return saida


def selecionar_planos_para_registro(
    planos: list[dict[str, Any]] | None,
    plano_ids: list[str] | None = None,
    *,
    permitir_pendentes: bool = True,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Separa planos elegíveis e ignorados (com motivo) para registro no portal.

    Retorna (elegiveis, ignorados). Planos já registrados ou cancelados são
    ignorados. Por padrão aceita status 'pronto' e 'pendente'.
    """
    ids = {str(x).strip() for x in (plano_ids or []) if str(x or "").strip()}
    elegiveis: list[dict[str, Any]] = []
    ignorados: list[dict[str, str]] = []
    status_ok = {"pronto", "pendente"} if permitir_pendentes else {"pronto"}
    for p in planos or []:
        if not isinstance(p, dict):
            continue
        pid = _s(p.get("id"))
        if ids and pid not in ids:
            continue
        status = _s(p.get("status")).lower()
        if status not in status_ok:
            ignorados.append({"id": pid, "motivo": f"status '{status or '-'}' não registrável"})
            continue
        data_br = formatar_data_br(p.get("data_planejada"))
        horario = _s(p.get("horario"))
        conteudo = _s(p.get("conteudo"))
        estrategia = _s(p.get("estrategia")) or "Aula expositiva e dialogada"
        turma = _s(p.get("turma_codigo"))
        disciplina = _s(p.get("disciplina"))
        if not (data_br and horario and conteudo and turma and disciplina):
            faltando = []
            if not turma:
                faltando.append("turma")
            if not disciplina:
                faltando.append("disciplina")
            if not data_br:
                faltando.append("data")
            if not horario:
                faltando.append("horário")
            if not conteudo:
                faltando.append("conteúdo")
            ignorados.append({"id": pid, "motivo": "faltando: " + ", ".join(faltando)})
            continue
        try:
            dt = datetime.strptime(data_br, "%d/%m/%Y").date()
        except ValueError:
            ignorados.append({"id": pid, "motivo": "data inválida"})
            continue
        elegiveis.append({
            "plano_id": pid,
            "turma_codigo": turma,
            "disciplina": disciplina,
            "numero_aula": p.get("numero_aula"),
            "data": dt.isoformat(),
            "data_br": data_br,
            "horario": horario,
            "conteudo": conteudo[:2000],
            "estrategia": estrategia[:2000],
            "faltas": faltas_do_plano(p),
            "sabado": dt.weekday() == 5,
        })
    elegiveis.sort(key=lambda x: (x["data"], str(x["horario"] or ""), str(x["disciplina"] or "")))
    return elegiveis, ignorados


def normalizar_nota(valor: Any) -> float | None:
    if valor is None:
        return None
    if isinstance(valor, (int, float)):
        nota = float(valor)
    else:
        txt = str(valor).strip().replace(",", ".")
        if not txt:
            return None
        try:
            nota = float(txt)
        except ValueError:
            return None
    if nota != nota:  # NaN
        return None
    if nota < 0 or nota > 10:
        return None
    return round(nota, 1)


def normalizar_recuperacao(valor: Any, nota_minima: float = 6.0) -> float | None:
    """Recuperação só é válida a partir de 6,0; abaixo disso o aluno deve repetir."""
    nota = normalizar_nota(valor)
    if nota is None or nota < float(nota_minima):
        return None
    return nota


def preparar_payload_notas(
    rows: list[dict[str, Any]] | None,
    alvos: list[str] | tuple[str, ...] = ("NM1", "NM2", "NM3"),
) -> tuple[dict[str, dict[str, float]], list[dict[str, str]]]:
    """Monta {RA: {ALVO: nota}} a partir das linhas locais e lista de avisos."""
    cols = [str(a).strip().upper() for a in (alvos or []) if str(a).strip()]
    payload: dict[str, dict[str, float]] = {}
    avisos: list[dict[str, str]] = []
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        ra = re.sub(r"\D", "", str(r.get("ra") or ""))
        if not ra:
            continue
        valores = r.get("valores") if isinstance(r.get("valores"), dict) else {}
        notas: dict[str, float] = {}
        for col in cols:
            bruto = valores.get(col, valores.get(col.lower(), r.get(col)))
            if bruto is None or str(bruto).strip() == "":
                continue
            nota = normalizar_nota(bruto)
            if nota is None:
                avisos.append({"ra": ra, "coluna": col,
                               "valor": str(bruto), "motivo": "nota inválida (use 0 a 10)"})
                continue
            notas[col] = nota
        if notas:
            payload[ra] = notas
    return payload, avisos


def comparar_notas(
    esperado: dict[str, dict[str, float]],
    relido: dict[str, dict[str, Any]],
    alvos: list[str] | tuple[str, ...],
) -> tuple[dict[str, dict[str, float]], int]:
    """Retorna células divergentes (esperado x relido do portal) e total."""
    cols = [str(a).strip().upper() for a in (alvos or [])]
    divergentes: dict[str, dict[str, float]] = {}
    total = 0
    for ra, valores in (esperado or {}).items():
        atuais = (relido or {}).get(ra) or {}
        faltando: dict[str, float] = {}
        for col in cols:
            if col not in valores:
                continue
            atual = normalizar_nota(atuais.get(col))
            alvo = normalizar_nota(valores.get(col))
            if atual is None or alvo is None or abs(atual - alvo) > 0.05:
                faltando[col] = float(valores[col])
        if faltando:
            divergentes[str(ra)] = faltando
            total += len(faltando)
    return divergentes, total
