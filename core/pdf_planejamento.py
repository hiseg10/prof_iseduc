# -*- coding: utf-8 -*-
"""Extração heurística dos PDFs de planejamento SEDUC (calendário e ementas).

Não assume um layout fixo: procura datas/trimestres/feriados por palavras-chave
e seções de ementa por títulos usuais (EMENTA, OBJETIVOS, CONTEÚDOS, UNIDADES,
AVALIAÇÃO, CRONOGRAMA). O resultado é uma sugestão para revisão do professor.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any


def norm(s: Any) -> str:
    t = str(s or "")
    t = t.replace("º", "o").replace("ª", "a").replace("°", "o")
    t = unicodedata.normalize("NFD", t)
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^A-Za-z0-9]+", " ", t)
    return " ".join(t.upper().split())


def extrair_texto_pdf(caminho: str | Path) -> str:
    import pdfplumber
    partes = []
    with pdfplumber.open(str(caminho)) as pdf:
        for page in pdf.pages:
            try:
                txt = page.extract_text() or ""
            except Exception:
                txt = ""
            if txt.strip():
                partes.append(txt)
    return "\n".join(partes)


def _parse_data(token: str, ano_ref: int) -> str:
    token = str(token or "").strip()
    for fmt in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(token, fmt).date().isoformat()
        except ValueError:
            continue
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})", token)
    if m:
        try:
            return datetime(int(ano_ref), int(m.group(2)), int(m.group(1))).date().isoformat()
        except ValueError:
            return ""
    return ""


def _datas_da_linha(linha: str, ano_ref: int) -> list[str]:
    tokens = re.findall(r"\b(?:\d{1,2}/\d{1,2}/(?:\d{4}|\d{2})|\d{1,2}/\d{1,2}|20\d{2}-\d{2}-\d{2})\b", linha)
    saida = []
    for t in tokens:
        iso = _parse_data(t, ano_ref)
        if iso and iso not in saida:
            saida.append(iso)
    return saida


def _ano_do_texto(texto: str) -> int:
    anos = re.findall(r"\b(20\d{2})\b", texto or "")
    if anos:
        # ano mais frequente / primeiro
        return int(max(set(anos), key=anos.count))
    return datetime.now().year


_MESES = {
    "JANEIRO": 1, "FEVEREIRO": 2, "MARCO": 3, "ABRIL": 4, "MAIO": 5,
    "JUNHO": 6, "JULHO": 7, "AGOSTO": 8, "SETEMBRO": 9, "OUTUBRO": 10,
    "NOVEMBRO": 11, "DEZEMBRO": 12,
}


def _mes_da_linha(l: str) -> int | None:
    """Detecta cabeçalho de mês (ex.: 'JANEIRO JANEIRO' ou 'MARCO')."""
    partes = l.split()
    if not partes:
        return None
    if partes[0] in _MESES and (len(partes) <= 2 or partes[0] == partes[1]):
        return _MESES[partes[0]]
    return None


def _leve(s: Any) -> str:
    """Minúsculas e sem acentos, mas preservando pontuação (vírgulas)."""
    t = unicodedata.normalize("NFD", str(s or ""))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return t.lower()


def _dias_do_evento(linha: str, termo_pat: str) -> list[int]:
    """Extrai dias (1..31) da expressão imediatamente antes do termo.

    Na extração de texto do PDF a grade do mês e o evento caem na mesma linha
    (ex.: '15 16 17 18 19 20 21 16 a 18 Feriados'); por isso a expressão do
    evento é ancorada no fim do trecho anterior à palavra-chave.
    Aceita listas/ranges: '16 a 18', '7 e 28', '02, 03 e 21', '1'.
    """
    leva = _leve(linha)
    mt = re.search(termo_pat, leva)
    if not mt:
        return []
    prefixo = leva[:mt.start()].rstrip()
    m = re.search(r"(\d{1,2}(?:\s*(?:,|e|a)\s*\d{1,2})*)\s*$", prefixo)
    if not m:
        return []
    trecho = m.group(1)
    dias: list[int] = []
    mr = re.search(r"\b(\d{1,2})\s+a\s+(\d{1,2})\b", trecho)
    if mr:
        ini, fim = int(mr.group(1)), int(mr.group(2))
        if 1 <= ini <= 31 and 1 <= fim <= 31 and ini <= fim:
            dias.extend(range(ini, fim + 1))
        return dias
    for num in re.findall(r"\d{1,2}", trecho):
        d = int(num)
        if 1 <= d <= 31 and d not in dias:
            dias.append(d)
    return dias


def _iso_mes(mes: int, dia: int, ano: int) -> str:
    try:
        return datetime(ano, mes, dia).date().isoformat()
    except ValueError:
        return ""


def extrair_calendario(texto: str, ano_ref: int | None = None) -> dict[str, Any]:
    ano = ano_ref or _ano_do_texto(texto)
    cal: dict[str, Any] = {"ano_letivo": ano, "inicio": "", "fim": "",
                           "trimestres": {}, "feriados": [], "sabados_letivos": [],
                           "observacoes": "Extração automática do PDF; revise as datas."}
    mes_atual: int | None = None
    for linha in (texto or "").splitlines():
        linha = " ".join(linha.split())
        if not linha:
            continue
        l = norm(linha)
        if not l:
            continue
        mes_linha = _mes_da_linha(l)
        if mes_linha:
            mes_atual = mes_linha
            continue
        datas = _datas_da_linha(linha, ano)
        if datas:
            # Trimestres
            for t in (1, 2, 3):
                if re.search(rf"\b{t}\s*o\s+trimestre\b", l, re.I) or re.search(rf"\b{t}\s*o\s+tri\b", l, re.I):
                    tr = cal["trimestres"].setdefault(str(t), {})
                    if len(datas) >= 2:
                        tr.setdefault("inicio", datas[0])
                        tr.setdefault("fim", datas[1])
                    elif len(datas) == 1:
                        tr.setdefault("inicio", datas[0])
                    if any(k in l for k in ("LIMITE", "ISEDUC", "LANCAMENTO")):
                        tr["limite_iseduc"] = datas[-1]
                    if "DIAS LETIVOS" in l or any(k in l for k in ("LIMITE", "ISEDUC", "ATE")):
                        if "ATE" in l and len(datas) >= 3:
                            tr["limite_iseduc"] = datas[-1]
                    if "DIAS LETIVOS" in l:
                        m = re.search(r"(\d+)\s*DIAS", l, re.I)
                        if m:
                            tr["dias_letivos"] = int(m.group(1))
            # Início/fim do ano
            if not cal["inicio"] and any(k in l for k in ("INICIO DO ANO", "INICIO DAS AULAS", "INICIO LETIVO", "INICIO DO ANO LETIVO")):
                cal["inicio"] = datas[0]
            if not cal["fim"] and any(k in l for k in ("TERMINO DO ANO", "FIM DO ANO", "TERMINO DAS AULAS", "TERMINO LETIVO")):
                cal["fim"] = datas[-1]
            # Sábados letivos / feriados (linhas com data completa)
            if "SABADO" in l and any(k in l for k in ("LETIVO", "REPOSICAO", "AULA")):
                equiv = ""
                for dia in ("SEGUNDA", "TERCA", "QUARTA", "QUINTA", "SEXTA"):
                    if dia in l:
                        equiv = dia.title()
                        break
                cal["sabados_letivos"].append({
                    "data": datas[0],
                    "dia_equivalente": equiv,
                    "descricao": linha[:200],
                })
            elif any(k in l for k in ("FERIADO", "PONTO FACULTATIVO", "RECESSO", "CONSELHO")):
                cal["feriados"].append({"data": datas[0], "descricao": linha[:200]})
            continue

        # Datas sem barra (tabelas de calendário): "16 a 18 Feriados",
        # "7 e 28 Sábados Letivos", "1 Feriado"... usam o mês corrente.
        if mes_atual and "SABADO" in l and any(k in l for k in ("LETIVO", "REPOSICAO", "AULA")):
            for d in _dias_do_evento(linha, r"sabados?\s+letivos?"):
                iso = _iso_mes(mes_atual, d, ano)
                if iso and not any(x["data"] == iso for x in cal["sabados_letivos"]):
                    cal["sabados_letivos"].append({
                        "data": iso, "dia_equivalente": "", "descricao": linha[:200]})
        elif mes_atual and "FERIADO" in l:
            for d in _dias_do_evento(linha, r"feriados?"):
                iso = _iso_mes(mes_atual, d, ano)
                if iso and not any(x["data"] == iso for x in cal["feriados"]):
                    cal["feriados"].append({"data": iso, "descricao": linha[:200]})

    # Completa início/fim anuais a partir dos trimestres (ex.: PDF SEDUC)
    t1 = (cal.get("trimestres") or {}).get("1") or {}
    t3 = (cal.get("trimestres") or {}).get("3") or {}
    if not cal["inicio"]:
        cal["inicio"] = t1.get("inicio") or ""
    if not cal["fim"]:
        cal["fim"] = t3.get("limite_iseduc") or t3.get("fim") or ""
    cal["feriados"].sort(key=lambda x: x.get("data") or "")
    cal["sabados_letivos"].sort(key=lambda x: x.get("data") or "")
    return cal


_TITULOS = {
    "resumo": [r"EMENTA"],
    "objetivos": [r"OBJETIVOS?(?:\s+DE\s+APRENDIZAGEM)?", r"OBJETIVO\s+GERAL"],
    "competencias": [r"COMPETENCIAS"],
    "habilidades": [r"HABILIDADES"],
    "conteudos": [r"CONTEUDOS?", r"CONTEUDO\s+PROGRAMATICO"],
    "unidades": [r"UNIDADES?\s+TEMATICAS?", r"UNIDADES?"],
    "avaliacao": [r"AVALIACAO", r"CRITERIOS\s+DE\s+AVALIACAO"],
    "cronograma": [r"CRONOGRAMA", r"PLANEJAMENTO\s+TRIMESTRAL", r"DISTRIBUICAO\s+TRIMESTRAL"],
    "referencias": [
        r"REFERENCIAS(?:\s+BIBLIOGRAFICAS)?(?:\s+(?:BASICA|COMPLEMENTAR))?",
        r"BIBLIOGRAFIA",
    ],
}
_TODOS_TITULOS = [p for lista in _TITULOS.values() for p in lista]


def _linha_e_titulo(linha_norm: str, padroes: list[str]) -> str | None:
    for p in padroes:
        if re.fullmatch(rf"(?:[IVX]+|\d+)?\s*[\.\)]?\s*{p}\s*:?", linha_norm):
            return p
    return None


def extrair_campos_ementa(texto: str) -> dict[str, Any]:
    blocos: dict[str, list[str]] = {k: [] for k in _TITULOS}
    atual = None
    for linha in (texto or "").splitlines():
        l = norm(linha)
        if not l:
            if atual:
                blocos[atual].append("")
            continue
        # Título de trimestre encerra o bloco anterior
        if re.fullmatch(r"[123]\s*O\s+TRIMESTRE\s*:?", l, re.I):
            atual = None
            continue
        trocou = False
        for campo, padroes in _TITULOS.items():
            if _linha_e_titulo(l, padroes):
                atual = campo
                trocou = True
                break
        if trocou:
            continue
        # título com conteúdo na mesma linha: "EMENTA: texto..."
        achou_inline = False
        for campo, padroes in _TITULOS.items():
            for p in padroes:
                m = re.match(rf"^{p}\s*:\s*(.+)$", l)
                if m:
                    atual = campo
                    # tenta recuperar texto original após ':'
                    partes = re.split(r":", linha, maxsplit=1)
                    if len(partes) == 2 and partes[1].strip():
                        blocos[campo].append(partes[1].strip())
                    achou_inline = True
                    break
            if achou_inline:
                break
        if achou_inline:
            continue
        if atual:
            blocos[atual].append(linha.rstrip())
        else:
            blocos.setdefault("_intro", []).append(linha.rstrip())

    def juntar(nome: str) -> str:
        linhas = [ln.strip() for ln in blocos.get(nome, []) if ln.strip()]
        return "\n".join(linhas).strip()

    def limpar(txt: str, limite: int = 4000) -> str:
        return re.sub(r"\n{3,}", "\n\n", txt or "").strip()[:limite]

    campos = {
        "resumo": limpar(juntar("resumo"), 3000),
        "objetivos": limpar(juntar("objetivos"), 2500),
        "competencias": limpar(juntar("competencias"), 2500),
        "habilidades": limpar(juntar("habilidades"), 2500),
        "conteudos": limpar(juntar("conteudos"), 4000),
        "unidades": limpar(juntar("unidades"), 4000),
        "avaliacao": limpar(juntar("avaliacao"), 2000),
        "cronograma": limpar(juntar("cronograma"), 3000),
        "referencias": limpar(juntar("referencias"), 4000),
        "trimestres": {},
        "texto": limpar(texto or "", 12000),
    }
    # Em ementas de curso técnico, competências e habilidades são os objetivos
    if campos["competencias"] or campos["habilidades"]:
        partes_obj = []
        if campos["objetivos"]:
            partes_obj.append(campos["objetivos"])
        if campos["competencias"]:
            partes_obj.append("COMPETÊNCIAS:\n" + campos["competencias"])
        if campos["habilidades"]:
            partes_obj.append("HABILIDADES:\n" + campos["habilidades"])
        campos["objetivos"] = limpar("\n\n".join(partes_obj), 4000)
    m_serie = re.search(r"S[eé]rie\s*:\s*([^\n]+?)(?:\s+Carga\s+Hor|\s*$)", texto or "", re.I)
    m_ch = re.search(r"Carga\s+Hor[aá]ria\s*:\s*([0-9]+\s*h(?:\s*\d+)?)", texto or "", re.I)
    if m_serie:
        campos["serie"] = " ".join(m_serie.group(1).split())[:40]
    if m_ch:
        campos["carga_horaria"] = " ".join(m_ch.group(1).split())
    if not campos["resumo"]:
        intro = juntar("_intro")
        campos["resumo"] = limpar(intro or texto or "", 1500)

    # Trimestres por títulos no texto ("1º TRIMESTRE", "2º TRIMESTRE"...)
    linhas = (texto or "").splitlines()
    marcas: list[tuple[int, int]] = []
    for i, ln in enumerate(linhas):
        l = norm(ln)
        for t in (1, 2, 3):
            if re.search(rf"\b{t}\s*o\s+trimestre\b", l, re.I):
                if all(idx != t for _, idx in marcas[-3:]):
                    marcas.append((i, t))
                break
    for pos, (i, t) in enumerate(marcas):
        fim = marcas[pos + 1][0] if pos + 1 < len(marcas) else len(linhas)
        bloco = "\n".join(x.strip() for x in linhas[i:fim] if x.strip())
        # remove o título da primeira linha
        bloco = re.sub(r"^\s*\d\s*o?\s*trimestre\s*[:\-]?\s*", "", bloco, flags=re.I)
        if bloco.strip():
            campos["trimestres"][str(t)] = limpar(bloco, 2500)
    return campos


def extrair_componentes_curriculares(texto: str) -> dict[str, str]:
    """Segmenta ementas por 'Componente curricular: NOME' (inclui continuação)."""
    linhas = (texto or "").splitlines()
    cabecalhos: list[tuple[int, str]] = []
    i = 0
    while i < len(linhas):
        m = re.match(r"^\s*componente\s+curricular\s*:\s*(.+?)\s*$", linhas[i], re.I)
        if not m:
            i += 1
            continue
        nome = m.group(1).strip()
        j = i + 1
        extras = 0
        while j < len(linhas) and extras < 2:
            prox = linhas[j].strip()
            if not prox:
                break
            nl = _leve(prox)
            if re.match(r"^(serie|carga\s+horaria|ementa|competencias|habilidades|referencias)\b", nl):
                break
            if ":" in prox or len(prox) > 80 or re.search(r"[a-z]", prox):
                break
            nome = f"{nome} {prox}"
            extras += 1
            j += 1
        nome = re.sub(r"\s*-\s*", "-", " ".join(nome.split()))
        nome = re.sub(r"\s*/\s*", "/ ", nome).strip(" :;-")
        if nome:
            cabecalhos.append((i, nome))
        i = max(j, i + 1)
    if not cabecalhos:
        return {}
    resultado: dict[str, str] = {}
    for pos, (ini, nome) in enumerate(cabecalhos):
        fim = cabecalhos[pos + 1][0] if pos + 1 < len(cabecalhos) else len(linhas)
        bloco = "\n".join(linhas[ini:fim]).strip()
        if nome in resultado:
            resultado[nome] = resultado[nome] + "\n" + bloco
        elif bloco:
            resultado[nome] = bloco
    return resultado


def segmentar_por_disciplina(texto: str, disciplinas: list[str] | None,
                             nome_arquivo: str = "") -> dict[str, str]:
    texto = texto or ""
    conhecidas = [d for d in (disciplinas or []) if d]
    comps = extrair_componentes_curriculares(texto)
    if comps:
        resultado: dict[str, str] = {}
        for nome, bloco in comps.items():
            alvo = nome
            nn = norm(nome)
            for d in conhecidas:
                nd = norm(d)
                if nd and nn and (nd == nn or (len(nd) >= 4 and (nd in nn or nn in nd))):
                    alvo = d
                    break
            resultado[alvo] = bloco
        return resultado
    arq_norm = norm(Path(nome_arquivo).stem)
    # 1) nome do arquivo identifica uma disciplina
    for d in conhecidas:
        nd = norm(d)
        if nd and (nd in arq_norm or arq_norm in nd) and len(nd) >= 4:
            return {d: texto}
    if not conhecidas:
        return {Path(nome_arquivo).stem or "Disciplina": texto}

    # 2) títulos de disciplinas dentro do texto
    linhas = texto.splitlines()
    achados: list[tuple[int, str]] = []
    for i, ln in enumerate(linhas):
        l = norm(ln)
        if not l or len(l) > 120:
            continue
        for d in conhecidas:
            nd = norm(d)
            if nd and (l == nd or l.startswith(nd) or l.endswith(nd)):
                if not achados or achados[-1][1] != d:
                    achados.append((i, d))
    if achados:
        achados.sort(key=lambda x: x[0])
        resultado = {}
        for pos, (ini, d) in enumerate(achados):
            # se a mesma disciplina aparecer de novo, junta no primeiro bloco
            if d in resultado:
                continue
            fim = len(linhas)
            for outro_i, outra_d in achados:
                if outro_i > ini and outra_d != d:
                    fim = outro_i
                    break
            bloco = "\n".join(linhas[ini:fim]).strip()
            if bloco:
                resultado[d] = bloco
        if resultado:
            return resultado
    return {Path(nome_arquivo).stem or "Disciplina": texto}


def processar_pdfs(caminhos: list[str | Path], disciplinas_conhecidas: list[str] | None = None,
                   ano_ref: int | None = None) -> dict[str, Any]:
    resultado: dict[str, Any] = {
        "fontes": [],
        "calendario": {},
        "ementas": {},
        "avisos": [],
    }
    calendario_merge: dict[str, Any] = {}
    for caminho in caminhos or []:
        p = Path(caminho)
        try:
            texto = extrair_texto_pdf(p)
        except Exception as exc:  # noqa: BLE001
            resultado["avisos"].append(f"{p.name}: falha ao ler PDF ({str(exc)[:120]})")
            continue
        if not (texto or "").strip():
            resultado["avisos"].append(f"{p.name}: sem texto extraível (PDF escaneado?)")
            continue
        resultado["fontes"].append(p.name)
        texto_norm = norm(texto[:2500])
        nome_norm = norm(p.stem)
        # Só extrai calendário de documentos que realmente são calendário
        eh_doc_calendario = (
            "CALENDARIO" in texto_norm or "CALENDARIO" in nome_norm
            or ("TRIMESTRE" in texto_norm and bool(_datas_da_linha(texto, ano_ref or _ano_do_texto(texto))))
        )
        if eh_doc_calendario:
            cal = extrair_calendario(texto, ano_ref=ano_ref)
            if cal.get("inicio") or cal.get("fim") or cal.get("trimestres") or cal.get("feriados"):
                for campo in ("ano_letivo", "inicio", "fim"):
                    if cal.get(campo) and not calendario_merge.get(campo):
                        calendario_merge[campo] = cal[campo]
                for t, v in (cal.get("trimestres") or {}).items():
                    alvo = calendario_merge.setdefault("trimestres", {}).setdefault(t, {})
                    for k, val in v.items():
                        if val not in (None, "") and not alvo.get(k):
                            alvo[k] = val
                if cal.get("feriados") and not calendario_merge.get("feriados"):
                    calendario_merge["feriados"] = cal["feriados"]
                if cal.get("sabados_letivos") and not calendario_merge.get("sabados_letivos"):
                    calendario_merge["sabados_letivos"] = cal["sabados_letivos"]
                if cal.get("observacoes"):
                    calendario_merge["observacoes"] = cal["observacoes"]

        # PDF só de calendário não deve ser tratado como ementa
        eh_calendario = "CALENDARIO" in texto_norm or "CALENDARIO" in nome_norm
        tem_ementa = any(t in texto_norm for t in (
            "EMENTA", "OBJETIVOS", "CONTEUDOS", "UNIDADES TEMATICAS",
            "CRONOGRAMA", "AVALIACAO"))
        if eh_calendario and not tem_ementa:
            continue
        segmentos = segmentar_por_disciplina(texto, disciplinas_conhecidas, p.name)
        for nome, bloco in segmentos.items():
            campos = extrair_campos_ementa(bloco)
            campos["componente"] = nome
            campos["fonte"] = p.name
            # se já existe (outro PDF), prefere o que tem mais conteúdo de ementa
            atual = resultado["ementas"].get(nome)
            if not atual or len(campos.get("resumo") or "") >= len(atual.get("resumo") or ""):
                resultado["ementas"][nome] = campos
    resultado["calendario"] = calendario_merge
    return resultado
