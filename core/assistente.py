# -*- coding: utf-8 -*-
"""Regras locais do assistente: guia de navegação, intenções e modelos de plano."""
from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, timedelta
from typing import Any


def norm(s: Any) -> str:
    t = unicodedata.normalize("NFD", str(s or ""))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^A-Za-z0-9/:_-]+", " ", t).upper().split())


GUIA_APP: list[dict[str, Any]] = [
    {
        "pagina": "Início",
        "palavras": ["inicio", "pagina inicial", "painel", "resumo", "passo a passo"],
        "como": "A página **Início** mostra o passo a passo e os indicadores do workspace ativo (turmas, aulas coletadas, notas, planos e horário).",
    },
    {
        "pagina": "Bootloader",
        "palavras": ["bootloader", "login portal", "conectar portal", "coletar turmas", "criar workspace"],
        "como": "Use **Bootloader** para abrir o portal iSeduc, fazer login manual, coletar professor/escola/turmas/disciplinas/alunos e criar/atualizar o workspace.",
    },
    {
        "pagina": "Aulas",
        "palavras": ["aulas", "coletar aulas", "registros de aula", "horario semanal"],
        "como": "Em **Aulas** você coleta os registros de aula do portal; o horário semanal é derivado automaticamente. A coleta roda na Estação/versão desktop.",
    },
    {
        "pagina": "Notas",
        "palavras": ["notas", "coletar notas", "trimestre", "lote"],
        "como": "Em **Notas** colete as notas por turma/disciplina/trimestre (ou todas as disciplinas e todos os trimestres em lote).",
    },
    {
        "pagina": "Planejamento → Aula individual",
        "palavras": ["planejamento", "plano de aula", "aula individual", "frequencia", "faltas", "fila de planos"],
        "como": "Na página **Planejamento**, aba **📝 Aula individual**, cadastre o plano (turma, disciplina, aula, data, horário, conteúdo, estratégia) e marque a **lista de faltas** dos alunos ausentes. Também dá para editar a frequência de planos já criados.",
    },
    {
        "pagina": "Planejamento → Planejamento trimestral",
        "palavras": ["planejamento trimestral", "trimestral", "imprimir planejamento", "coordenacao", "entregar"],
        "como": "Na página **Planejamento**, aba **📅 Planejamento trimestral**, escolha turma/disciplina/trimestre. Os dados de calendário/ementas dos PDFs são preenchidos automaticamente; edite metodologia/recursos/observações, salve e clique em **🖨️ Baixar planejamento trimestral para imprimir (HTML/PDF)**.",
    },
    {
        "pagina": "Consolidação",
        "palavras": ["consolidacao", "faltantes", "carga", "avanco"],
        "como": "**Consolidação** mostra carga × registradas × prontas × pendentes × faltantes por turma/disciplina.",
    },
    {
        "pagina": "Configurações → Calendário anual",
        "palavras": ["calendario", "feriados", "sabados letivos", "dias letivos", "limite iseduc"],
        "como": "Em **Configurações**, aba **📅 Calendário anual**, edite ano/datas/trimestres/feriados/sábados letivos ou importe o PDF do calendário SEDUC. O calendário 2026 já vem como padrão.",
    },
    {
        "pagina": "Configurações → Horários das aulas",
        "palavras": ["horarios", "intervalo", "recreio", "horario das aulas"],
        "como": "Em **Configurações**, aba **⏰ Horários das aulas**, cadastre as faixas da escola (tipo Aula/Intervalo). Elas sincronizam a grade semanal.",
    },
    {
        "pagina": "Configurações → Ementas",
        "palavras": ["ementas", "ementa", "pdf ementa", "curriculo"],
        "como": "Em **Configurações**, aba **📖 Ementas**, envie PDFs de ementa/planejamento da SEDUC; o extrator reconhece componentes curriculares, séries, competências, habilidades e referências.",
    },
    {
        "pagina": "Configurações → Grade semanal",
        "palavras": ["grade", "grade semanal", "rotulos", "tipos de carga"],
        "como": "Em **Configurações**, abas **📚 Tipos de carga**, **🏷️ Rótulos** e **🗓️ Grade semanal**, defina a carga anual/mensal, monte a grade de cada turma e gere planos da semana.",
    },
    {
        "pagina": "Configurações → Frequência",
        "palavras": ["lista de faltas", "frequencia", "configurar frequencia", "alunos frequencia"],
        "como": "Em **Configurações**, aba **📋 Frequência**, ative/desative a lista de faltas e escolha quais alunos de cada turma aparecem na frequência.",
    },
    {
        "pagina": "Configurações → IA / Assistente",
        "palavras": ["token", "api", "openai", "deepseek", "gemini", "chave ia", "configurar ia"],
        "como": "Em **Configurações**, aba **🤖 IA / Assistente**, escolha o provedor/modelo padrão e salve os tokens da OpenAI, DeepSeek e Gemini. Os tokens ficam protegidos no Windows (Credential Manager/DPAPI).",
    },
    {
        "pagina": "Cadastros",
        "palavras": ["cadastros", "sysava", "exportar", "importar cadastros", "pacote"],
        "como": "Em **Cadastros** você exporta/importa o pacote de escola/turmas/disciplinas/alunos entre prof_iseduc e SysAva.",
    },
    {
        "pagina": "Backup",
        "palavras": ["backup", "zip", "final de ano", "restaurar"],
        "como": "Em **Backup** gere o ZIP de final de ano dos seus workspaces (sem segredos) e baixe o arquivo.",
    },
    {
        "pagina": "Agenda",
        "palavras": ["agenda", "compromissos", "reuniao", "lembrete", "marcar"],
        "como": "Em **Agenda** você cadastra, conclui e remove compromissos. O assistente também lista e marca compromissos pelo chat.",
    },
    {
        "pagina": "Notas → registrar / recuperação",
        "palavras": ["registrar notas", "lancar notas", "atualizar notas", "recuperacao",
                     "rpt", "bot de notas"],
        "como": "Na página **Notas** use **✍️ Lançar / atualizar notas no portal** (NM1/NM2/NM3) e **♻️ Lançar recuperação (RPT)**. Pelo assistente, diga por exemplo: \"registrar notas de [disciplina] 1º trimestre\" ou \"lançar recuperação de [disciplina] 2º trimestre\". O robô grava, recalcula a média, recarrega e confere.",
    },
    {
        "pagina": "Rendimentos",
        "palavras": ["rendimentos", "rendimento", "fichas", "ficha de rendimento",
                     "rendimento_situacao", "situacao das turmas"],
        "como": "Na página **Rendimentos** baixe as **Fichas de Rendimento** (PDF) do portal por turma/disciplina e clique em **Gerar / atualizar página rendimento_situacao** para criar o painel de situação das turmas (visão geral, detalhes, aprovados, pendentes e recuperações). Pelo assistente: \"baixar fichas de rendimento\" ou \"gerar rendimento_situacao\".",
    },
    {
        "pagina": "Assistente",
        "palavras": ["assistente", "ajuda", "como faco", "onde fica", "navegar"],
        "como": "Você está na página **Assistente**. Pergunte em linguagem natural: navegação no app, gerar plano de aula, ver ou marcar compromissos, baixar fichas, gerar rendimento_situacao ou acionar o bot de notas e recuperações.",
    },
]


def _contem_termo(texto_norm: str, termo: str) -> bool:
    t = norm(termo)
    if not t:
        return False
    return bool(re.search(rf"(?<![A-Z0-9]){re.escape(t)}(?![A-Z0-9])", texto_norm))


def responder_navegacao(pergunta: str) -> str | None:
    p = norm(pergunta)
    if not p:
        return None
    melhores: list[tuple[int, dict[str, Any]]] = []
    for item in GUIA_APP:
        score = sum(1 for w in item["palavras"] if _contem_termo(p, w))
        if score:
            melhores.append((score, item))
    if not melhores:
        return None
    melhores.sort(key=lambda x: -x[0])
    top = [item for score, item in melhores if score == melhores[0][0]][:3]
    linhas = [f"**{item['pagina']}** — {item['como']}" for item in top]
    if len(linhas) == 1:
        return linhas[0]
    return "\n\n".join(f"- {ln}" for ln in linhas)


def parece_consulta_agenda(pergunta: str) -> bool:
    p = norm(pergunta)
    if not p:
        return False
    if any(k in p for k in ("QUAIS", "O QUE TENHO", "MINHA AGENDA", "VER AGENDA",
                             "MOSTRAR AGENDA", "PROXIMOS", "COMPROMISSOS", "AGENDA")):
        if not re.search(r"\b(AGENDAR|AGENDE|MARQUE|MARCAR|CRIAR|NOVO|NOVA)\b", p):
            return True
    return False


_MESES = {
    "janeiro": 1, "fevereiro": 2, "marco": 3, "abril": 4, "maio": 5, "junho": 6,
    "julho": 7, "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12,
}


def _sem_acento(s: str) -> str:
    t = unicodedata.normalize("NFD", str(s or ""))
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _formatar_data(d: date) -> str:
    return d.isoformat()


def extrair_comando_agenda(texto: str, hoje: date | None = None) -> dict[str, Any] | None:
    """Interpreta comandos simples: 'agendar reunião dia 20/12 às 14h'."""
    original = str(texto or "").strip()
    if not original:
        return None
    baixa = _sem_acento(original).lower()
    if not re.search(r"\b(agend\w*|marqu\w*|marcar|lembr\w*|compromisso|reuniao|reunião|consulta|entrega)\b",
                     baixa):
        return None
    if re.search(r"\b(quais|o que tenho|minha agenda|ver agenda|mostrar agenda|proximos)\b", baixa) \
            and not re.search(r"\b(agend\w*|marqu\w*|marcar|criar|novo|nova)\b", baixa):
        return None
    hoje = hoje or date.today()
    data_iso = ""
    usados: list[tuple[int, int]] = []

    m = re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", original)
    if m:
        dia, mes = int(m.group(1)), int(m.group(2))
        ano = int(m.group(3) or hoje.year)
        if ano < 100:
            ano += 2000
        try:
            data_iso = _formatar_data(date(ano, mes, dia))
            usados.append(m.span())
        except ValueError:
            data_iso = ""
    if not data_iso:
        m2 = re.search(r"\b(\d{1,2})\s+de\s+([a-zA-ZçÇ]+)(?:\s+de\s+(\d{4}))?", original)
        if m2:
            mes = _MESES.get(_sem_acento(m2.group(2)).lower())
            if mes:
                try:
                    data_iso = _formatar_data(date(int(m2.group(3) or hoje.year), mes, int(m2.group(1))))
                    usados.append(m2.span())
                except ValueError:
                    data_iso = ""
    if not data_iso:
        if re.search(r"\bdepois de amanha\b", baixa):
            data_iso = _formatar_data(hoje + timedelta(days=2))
            m3 = re.search(r"depois de amanh[aã]", original, re.I)
            if m3:
                usados.append(m3.span())
        elif re.search(r"\bamanha\b", baixa):
            data_iso = _formatar_data(hoje + timedelta(days=1))
            m3 = re.search(r"amanh[aã]", original, re.I)
            if m3:
                usados.append(m3.span())
        elif re.search(r"\bhoje\b", baixa):
            data_iso = _formatar_data(hoje)
            m3 = re.search(r"hoje", original, re.I)
            if m3:
                usados.append(m3.span())

    hora = ""
    mh = re.search(r"\b(?:[aà]s\s*)?([01]?\d|2[0-3])\s*(?::\s*(\d{2})|h\s*(\d{2})?)\b", original, re.I)
    if mh:
        hh = int(mh.group(1))
        mm = int(mh.group(2) or mh.group(3) or 0)
        if 0 <= hh <= 23 and 0 <= mm <= 59:
            hora = f"{hh:02d}:{mm:02d}"
            usados.append(mh.span())
    if not data_iso:
        if hora:
            data_iso = _formatar_data(hoje)
        else:
            return None
    if not hora:
        hora = "09:00"

    restante = original
    for ini, fim in sorted(usados, key=lambda x: x[0], reverse=True):
        restante = restante[:ini] + " " + restante[fim:]
    restante = re.sub(r"^\s*(?:por favor[,\s]*)?(?:agende|agendar|agenda|marque|marcar|lembre|lembrar|"
                      r"lembrete|crie|criar|novo|nova|compromisso|dia)\b[\s:,-]*", "",
                      restante, flags=re.I)
    restante = re.sub(r"^\s*(?:dia|para|no dia|na|em|as|às)\b[\s:,-]*", "", restante, flags=re.I)
    restante = re.sub(r"\b(?:dia|no\s+dia|para\s+o\s+dia|às|as)\b", " ", restante, flags=re.I)
    titulo = re.sub(r"\s+", " ", restante).strip(" .,-:;")
    if not titulo:
        titulo = "Compromisso"
    return {"titulo": titulo[:160], "data": data_iso, "hora": hora, "observacoes": ""}


def montar_system_prompt(contexto: str = "") -> str:
    guia = "\n".join(f"- {g['pagina']}: {g['como']}" for g in GUIA_APP)
    base = (
        "Você é o assistente virtual do professor no app prof_iseduc. "
        "Responda em português do Brasil, de forma objetiva, prática e sem inventar dados. "
        "Você ajuda o professor a: (1) navegar no app, (2) gerar planos de aula, "
        "(3) consultar e organizar a agenda de compromissos. "
        "Só aja quando o professor pedir ajuda; não tome decisões no lugar dele. "
        "Não invente notas, alunos, datas ou textos de ementa: use apenas o contexto fornecido. "
        "Se faltar informação, pergunte de forma curta.\n\n"
        "Guia de navegação do app:\n" + guia + "\n"
    )
    if contexto:
        base += "\nContexto atual do professor:\n" + contexto + "\n"
    return base


def prompt_plano_aula(*, disciplina: str, turma: str = "", tema: str,
                      data: str = "", numero_aula: Any = None, trimestre: Any = None,
                      ementa: dict[str, Any] | None = None, calendario: dict[str, Any] | None = None,
                      observacoes: str = "") -> str:
    em = ementa or {}
    partes = [
        "Gere um plano de aula completo em português do Brasil para o professor.",
        f"Disciplina/componente: {disciplina}",
        f"Turma: {turma or 'não informada'}",
    ]
    if trimestre:
        partes.append(f"Trimestre: {trimestre}º")
    if numero_aula:
        partes.append(f"Número da aula: {numero_aula}")
    if data:
        partes.append(f"Data planejada: {data}")
    partes.append(f"Tema/conteúdo solicitado: {tema or '(defina um tema adequado à ementa)'}")
    if em.get("serie"):
        partes.append(f"Série: {em['serie']}")
    if em.get("carga_horaria"):
        partes.append(f"Carga horária: {em['carga_horaria']}")
    if em.get("resumo"):
        partes.append("Ementa do componente:\n" + str(em["resumo"])[:2500])
    if em.get("objetivos"):
        partes.append("Competências/habilidades da ementa:\n" + str(em["objetivos"])[:2000])
    if em.get("referencias"):
        partes.append("Referências da ementa (use se pertinente):\n" + str(em["referencias"])[:1200])
    if calendario and (calendario.get("trimestres") or {}):
        tri = str(trimestre or "1")
        t = (calendario.get("trimestres") or {}).get(tri) or {}
        if t:
            partes.append(f"Calendário do {tri}º trimestre: {t.get('inicio')} a {t.get('fim')} "
                          f"({t.get('dias_letivos') or '?'} dias letivos)")
    if observacoes:
        partes.append("Orientações extras do professor: " + observacoes)
    partes.append(
        "Formato de saída em texto simples (sem markdown pesado), com seções:\n"
        "1. Identificação (tema, aula, data, duração sugerida de 50 min)\n"
        "2. Objetivos de aprendizagem\n"
        "3. Conteúdos\n"
        "4. Metodologia e desenvolvimento passo a passo (com tempos)\n"
        "5. Recursos necessários\n"
        "6. Avaliação / atividade em sala\n"
        "7. Tarefa de casa ou observações\n"
        "Seja específico, coerente com a ementa e adequado ao ensino médio/técnico."
    )
    return "\n".join(partes)


def modelo_plano_aula(*, disciplina: str, turma: str = "", tema: str,
                      data: str = "", numero_aula: Any = None, trimestre: Any = None,
                      ementa: dict[str, Any] | None = None, observacoes: str = "") -> str:
    """Plano básico offline (quando o professor ainda não configurou token de IA)."""
    em = ementa or {}
    tema = str(tema or "").strip() or "Tema da aula"
    linhas = [
        "PLANO DE AULA (modelo básico — configure um token de IA em Configurações para gerar automaticamente)",
        "",
        "1. Identificação",
        f"Disciplina: {disciplina or '-'}",
        f"Turma: {turma or '-'}",
        f"Aula nº: {numero_aula or '-'} · Data: {data or '-'}" + (f" · {trimestre}º trimestre" if trimestre else ""),
        f"Duração sugerida: 50 minutos",
        f"Tema: {tema}",
        "",
        "2. Objetivos de aprendizagem",
        (f"- {str(em.get('objetivos') or '').strip()[:900]}" if em.get("objetivos")
         else "- Compreender os conceitos essenciais do tema e aplicar em situações práticas."),
        "",
        "3. Conteúdos",
        (str(em.get("resumo") or em.get("conteudos") or tema).strip()[:1200]),
        "",
        "4. Metodologia e desenvolvimento",
        "- 10 min: retomada dos conhecimentos prévios e apresentação do objetivo.",
        f"- 20 min: explicação dialogada e exemplos sobre {tema}.",
        "- 15 min: atividade prática/colaborativa em duplas ou trios.",
        "- 5 min: síntese, dúvidas e registro da frequência.",
        "",
        "5. Recursos",
        "- Quadro, projetor/computadores (se disponíveis), material didático e lista de exercícios.",
        "",
        "6. Avaliação",
        "- Observação da participação, correção da atividade em sala e pergunta de saída.",
        "",
        "7. Observações",
        str(observacoes or em.get("referencias") or "-"),
    ]
    return "\n".join(linhas)
