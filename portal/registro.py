# -*- coding: utf-8 -*-
"""Registro de planos de aula e de notas no portal iSeduc (Playwright).

Reutiliza login/sessão/iframe/cards de `portal.bootloader` e `portal.coleta`.
"""
from __future__ import annotations

import contextlib
import re
import time
import unicodedata
from typing import Any, Callable

from core import paths  # noqa: F401
from core import registro as regras
from persistence import notas_locais as nl_store
from persistence import planejamento as plan_mod
from persistence import recuperacao as rec_store
from persistence import workspace_data as wdata
from persistence import workspaces as ws_store
from portal import bootloader as B
from portal import coleta as C

LogFn = Callable[[str], None]


def _log_none(_: str) -> None:
    return None


def _ms(page, ms: int) -> None:
    try:
        page.wait_for_timeout(int(ms))
    except Exception:
        time.sleep(max(0.0, ms / 1000.0))


def _contextos(page, ctx):
    saida = []
    for c in [ctx, page] + list(page.frames):
        if c is not None and c not in saida:
            saida.append(c)
    return saida


def _primeiro_loc(page, ctx, selector: str, texto_pat: str | None = None,
                  timeout_s: float = 15.0):
    pat = re.compile(texto_pat, re.I) if texto_pat else None
    fim = time.time() + timeout_s
    while time.time() < fim:
        for base in _contextos(page, ctx):
            try:
                loc = base.locator(selector)
                if pat is not None:
                    loc = loc.filter(has_text=pat)
                n = loc.count()
                if n > 0:
                    for i in range(min(n, 8)):
                        cand = loc.nth(i)
                        try:
                            if cand.is_visible():
                                return cand
                        except Exception:
                            pass
                    return loc.first
            except Exception:
                continue
        _ms(page, 400)
    return None


def _clicar(loc, log: LogFn | None = None, desc: str = "") -> None:
    if loc is None:
        raise RuntimeError(f"Elemento não encontrado para clicar: {desc}")
    try:
        loc.scroll_into_view_if_needed(timeout=5000)
    except Exception:
        pass
    try:
        loc.click(timeout=6000)
    except Exception:
        try:
            loc.evaluate("el => el.click()")
        except Exception:
            raise
    if log and desc:
        log(f"      clique: {desc}")


def _clicar_botao(page, ctx, texto_pat: str, log: LogFn, timeout_s: float = 30.0) -> bool:
    loc = _primeiro_loc(page, ctx, "button", texto_pat, timeout_s=timeout_s)
    if loc is None:
        return False
    _clicar(loc, log, f"botão /{texto_pat}/")
    return True


def _confirmar_sim(page, ctx, log: LogFn) -> bool:
    loc = _primeiro_loc(page, ctx, "button", r"^\s*Sim\s*$", timeout_s=4.0)
    if loc is None:
        return False
    _clicar(loc, log, "confirmar Sim")
    return True


def _label(page, ctx, texto_pat: str, timeout_s: float = 15.0):
    return _primeiro_loc(page, ctx, "label", texto_pat, timeout_s=timeout_s)


def _controle_por_label(page, ctx, texto_pat: str, tag: str = "button"):
    lab = _label(page, ctx, texto_pat)
    if lab is None:
        return None
    for xp in (f"xpath=following::{tag}[1]", f"xpath=..//{tag}", f"xpath=ancestor::*[self::div or self::fieldset][1]//{tag}"):
        try:
            loc = lab.locator(xp).first
            if loc.count() > 0:
                return loc
        except Exception:
            continue
    return None


def _option_textos(page, ctx) -> list[str]:
    for base in _contextos(page, ctx):
        try:
            loc = base.locator("[role='option']")
            n = loc.count()
            if n == 0:
                continue
            textos = []
            for i in range(n):
                el = loc.nth(i)
                try:
                    if not el.is_visible():
                        continue
                    t = " ".join((el.inner_text(timeout=1500) or "").split())
                    if t:
                        textos.append(t)
                except Exception:
                    continue
            if textos:
                return textos
        except Exception:
            continue
    return []


def _clicar_option(page, ctx, texto_alvo: str, log: LogFn) -> bool:
    pat = re.compile(r"^\s*" + re.escape(texto_alvo.strip()) + r"\s*$", re.I)
    for base in _contextos(page, ctx):
        try:
            loc = base.locator("[role='option']").filter(has_text=pat)
            if loc.count() > 0:
                _clicar(loc.first, log, f"opção '{texto_alvo}'")
                return True
        except Exception:
            pass
    # fallback contém
    for base in _contextos(page, ctx):
        try:
            loc = base.locator("[role='option']").filter(has_text=re.compile(re.escape(texto_alvo.strip()), re.I))
            if loc.count() > 0:
                _clicar(loc.first, log, f"opção '{texto_alvo}'")
                return True
        except Exception:
            pass
    return False


def _js_em_contextos(page, ctx, script: str, arg: Any = None) -> Any:
    for base in _contextos(page, ctx):
        try:
            val = base.evaluate(script, arg) if arg is not None else base.evaluate(script)
            if val:
                return val
        except Exception:
            continue
    return None


def _preencher_controle(page, ctx, texto_pat: str, valor: str, log: LogFn,
                        fallback_tag: str = "textarea") -> bool:
    valor = str(valor or "")
    loc = _controle_por_label(page, ctx, texto_pat, fallback_tag)
    if loc is None:
        loc = _primeiro_loc(page, ctx, fallback_tag, timeout_s=6.0)
    if loc is None:
        return False
    try:
        loc.scroll_into_view_if_needed(timeout=4000)
    except Exception:
        pass
    try:
        loc.fill(valor, timeout=5000)
    except Exception:
        try:
            _clicar(loc)
            loc.press("Control+A")
            loc.press("Backspace")
            loc.type(valor, delay=5)
        except Exception:
            try:
                loc.evaluate("(el, v) => { el.value = v; el.dispatchEvent(new Event('input', {bubbles:true})); }", valor)
            except Exception:
                return False
    try:
        loc.evaluate("el => el.dispatchEvent(new Event('change', {bubbles:true}))")
    except Exception:
        pass
    log(f"      campo /{texto_pat}/ preenchido ({len(valor)} caracteres).")
    return True


def _card_por_turma_disc(page, turma_codigo: str, disciplina: str):
    frame = C._frame_listagem_com_cards(page)
    cards = C._listar_cards(frame)
    alvo = C._norm(disciplina)
    escolhido = None
    for c in cards:
        if str(c.get("codigo") or "") != str(turma_codigo):
            continue
        nc = C._norm(c.get("disciplina"))
        if nc == alvo or (alvo and (alvo in nc or nc in alvo)):
            escolhido = c
            break
    if escolhido:
        card = C._achar_card(frame, turma_codigo, escolhido["disciplina"])
        if card is not None:
            return card, escolhido["disciplina"]
    card = C._achar_card(frame, turma_codigo, disciplina)
    return card, disciplina


@contextlib.contextmanager
def _portal_workspace(workspace: dict[str, Any], log: LogFn, timeout_login: int):
    pw = B._session_playwright()
    browser = context = None
    try:
        from persistence import cofre as cofre_mod
        from persistence import sessoes as sessoes_mod
        chave_prof = sessoes_mod.chave_para_workspace(workspace)
        credenciais = cofre_mod.obter_credenciais(chave_prof)
        storage = (str(sessoes_mod.caminho_sessao(chave_prof))
                   if sessoes_mod.existe_sessao(chave_prof) else None)
        browser, context, page = B._abrir_browser(pw, log, storage_state=storage)
        C._entrar_no_workspace(page, log, workspace, credenciais=credenciais)
        try:
            sessoes_mod.salvar_sessao(context, chave_prof)
        except Exception:
            pass
        yield page
    finally:
        try:
            if context is not None:
                context.close()
        except Exception:
            pass
        try:
            if browser is not None:
                browser.close()
        except Exception:
            pass
        try:
            pw.stop()
        except Exception:
            pass


def _selecionar_tipo_aula(page, ctx, tipo: str, log: LogFn) -> bool:
    alvo_norm = regras.norm_txt(tipo or "Aula Normal")
    for tentativa in range(1, 4):
        try:
            btn = _controle_por_label(page, ctx, r"Tipo de Aula", "button")
            if btn is None:
                btn = _primeiro_loc(page, ctx, "button[role='combobox']", timeout_s=8)
            if btn is None:
                raise RuntimeError("combobox Tipo de Aula não encontrado")
            _clicar(btn, log, f"Tipo de Aula (tentativa {tentativa})")
            _ms(page, 1200)
            opts = _option_textos(page, ctx)
            escolhido = next((o for o in opts if alvo_norm in regras.norm_txt(o)), None)
            if not escolhido and opts:
                escolhido = next((o for o in opts if "AULA NORMAL" in regras.norm_txt(o)), None)
            if escolhido:
                _clicar_option(page, ctx, escolhido, log)
                _ms(page, 1000)
                txt = ""
                try:
                    txt = btn.inner_text(timeout=3000)
                except Exception:
                    pass
                if regras.norm_txt(tipo) in regras.norm_txt(txt) or not txt.strip():
                    log(f"      Tipo de Aula confirmado: {escolhido}.")
                    return True
        except Exception as exc:  # noqa: BLE001
            log(f"      Aviso Tipo de Aula (tentativa {tentativa}/3): {str(exc)[:120]}")
            _ms(page, 800)
    return False


def _mes_ano_header(header: str) -> tuple[int | None, int | None]:
    meses = {
        "JANEIRO": 1, "FEVEREIRO": 2, "MARCO": 3, "ABRIL": 4, "MAIO": 5,
        "JUNHO": 6, "JULHO": 7, "AGOSTO": 8, "SETEMBRO": 9, "OUTUBRO": 10,
        "NOVEMBRO": 11, "DEZEMBRO": 12,
    }
    n = regras.norm_txt(header)
    mes = next((v for k, v in meses.items() if k in n), None)
    m = re.search(r"\b(20\d{2})\b", n)
    ano = int(m.group(1)) if m else None
    return mes, ano


def _texto_calendario(page, ctx) -> str:
    for base in _contextos(page, ctx):
        try:
            loc = base.locator("[aria-live='polite'], .rdp-caption_label")
            if loc.count() > 0:
                for i in range(min(loc.count(), 4)):
                    try:
                        t = loc.nth(i).inner_text(timeout=1500).strip()
                        if t:
                            return t
                    except Exception:
                        continue
        except Exception:
            continue
    return ""


def _nav_calendario(page, ctx, direcao: str, log: LogFn) -> bool:
    nome = "next-month" if direcao == "next" else "previous-month"
    for base in _contextos(page, ctx):
        for sel in (f"button[name='{nome}']",):
            try:
                loc = base.locator(sel)
                if loc.count() > 0:
                    _clicar(loc.first, log, f"calendário {direcao}")
                    return True
            except Exception:
                pass
    js = r"""
    (dir) => {
      const alvo = dir === 'next' ? 'lucide-chevron-right' : 'lucide-chevron-left';
      const btns = [...document.querySelectorAll('button')];
      const b = btns.find(x => (x.innerHTML || '').includes(alvo) ||
        (x.getAttribute('name') || '').includes(dir === 'next' ? 'next-month' : 'previous-month'));
      if (b) { b.click(); return true; }
      return false;
    }
    """
    return bool(_js_em_contextos(page, ctx, js, direcao))


def _selecionar_data(page, ctx, data_iso: str, log: LogFn) -> bool:
    try:
        dt = __import__("datetime").datetime.strptime(data_iso[:10], "%Y-%m-%d").date()
    except ValueError:
        raise RuntimeError(f"Data inválida: {data_iso}")
    btn = _controle_por_label(page, ctx, r"^\s*Data\b", "button")
    if btn is None:
        btn = _primeiro_loc(page, ctx, "button", "Data", timeout_s=6.0)
    if btn is None:
        raise RuntimeError("campo Data não encontrado")
    _clicar(btn, log, "abrir calendário")
    _ms(page, 1200)
    for i in range(24):
        header = _texto_calendario(page, ctx)
        mes, ano = _mes_ano_header(header)
        if mes == dt.month and ano == dt.year:
            break
        if mes and ano:
            avancar = (dt.year * 12 + dt.month) > (ano * 12 + mes)
        else:
            avancar = True
        _nav_calendario(page, ctx, "next" if avancar else "prev", log)
        _ms(page, 600)
    js = r"""
    ({ iso, dia }) => {
      const nodes = [...document.querySelectorAll("[data-day], [role='gridcell'], td, button")];
      for (const n of nodes) {
        const dd = n.getAttribute('data-day') || '';
        const txt = (n.textContent || '').trim();
        const cls = (n.className || '').toString();
        const disabled = n.disabled || n.getAttribute('aria-disabled') === 'true';
        if (disabled) continue;
        if (dd === iso || (txt === String(dia) && !/outside|muted|disabled/i.test(cls))) {
          const alvo = n.querySelector('button') || n;
          if (alvo.disabled || alvo.getAttribute('aria-disabled') === 'true') continue;
          alvo.click();
          return true;
        }
      }
      return false;
    }
    """
    ok = _js_em_contextos(page, ctx, js, {"iso": dt.isoformat(), "dia": dt.day})
    if not ok:
        # fallback locator data-day
        for base in _contextos(page, ctx):
            try:
                loc = base.locator(f"button[data-day='{dt.isoformat()}'], td[data-day='{dt.isoformat()}']")
                if loc.count() > 0:
                    _clicar(loc.first, log, f"dia {dt.day}")
                    ok = True
                    break
            except Exception:
                continue
    if not ok:
        raise RuntimeError(f"Dia {dt.day:02d}/{dt.month:02d}/{dt.year} não encontrado no calendário")
    log(f"      Data selecionada: {dt.strftime('%d/%m/%Y')}.")
    _ms(page, 1800)
    return True


def _selecionar_horario(page, ctx, horario: str, log: LogFn):
    btn = _controle_por_label(page, ctx, r"Hor[aá]rio", "button")
    if btn is None:
        raise RuntimeError("campo Horário não encontrado")
    _clicar(btn, log, "abrir horários")
    _ms(page, 1200)
    opts = [o for o in _option_textos(page, ctx)
            if ":" in o and "SELECIONE" not in regras.norm_txt(o)]
    alvo = regras.match_horario_portal(horario, opts)
    if not alvo:
        log(f"      Horários disponíveis no portal: {opts}")
        log(f"      Conflito: horário '{horario}' não está disponível neste dia.")
        try:
            page.keyboard.press("Escape")
        except Exception:
            pass
        return None
    _clicar_option(page, ctx, alvo, log)
    _ms(page, 900)
    log(f"      Horário selecionado: {alvo}.")
    return alvo


def _marcar_faltas(page, ctx, faltas: list[dict[str, str]], log: LogFn) -> dict[str, Any]:
    if not faltas:
        log("      Frequência: sem faltas para marcar.")
        return {"marcadas": 0, "ja_marcadas": 0, "nao_encontradas": 0}
    js = r"""
    ({ ra, nome }) => {
      const semAcento = (s) => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toUpperCase();
      const norm = (s) => semAcento(s).replace(/[^A-Z0-9]+/g, ' ').trim();
      const rows = [...document.querySelectorAll('tr')].filter(tr => tr.offsetParent !== null);
      let row = null;
      const raLimpo = (ra || '').replace(/\D/g, '');
      if (raLimpo) {
        row = rows.find(tr => (tr.innerText || '').replace(/\s+/g, '').includes(raLimpo));
      }
      if (!row && nome) {
        const nAlvo = norm(nome);
        row = rows.find(tr => {
          const n = norm(tr.innerText);
          return nAlvo.length >= 4 && (n.includes(nAlvo) || nAlvo.includes(n));
        });
      }
      if (!row) return { ok: false, motivo: 'aluno_nao_encontrado' };
      const sw = row.querySelector("button[role='switch']") || row.querySelector("input[type='checkbox']");
      if (!sw) return { ok: false, motivo: 'switch_nao_encontrado' };
      const estado = sw.getAttribute('data-state') || (sw.checked ? 'checked' : 'unchecked');
      if (estado === 'checked') {
        sw.click();
        return { ok: true, acao: 'marcada' };
      }
      return { ok: true, acao: 'ja_marcada' };
    }
    """
    res = {"marcadas": 0, "ja_marcadas": 0, "nao_encontradas": 0}
    for f in faltas:
        r = _js_em_contextos(page, ctx, js, {"ra": f.get("ra") or "", "nome": f.get("nome") or ""})
        rotulo = f.get("nome") or f.get("ra") or "?"
        if not isinstance(r, dict) or not r.get("ok"):
            res["nao_encontradas"] += 1
            motivo = (r or {}).get("motivo") if isinstance(r, dict) else "erro"
            log(f"      Falta não marcada para {rotulo}: {motivo}")
            continue
        if r.get("acao") == "marcada":
            res["marcadas"] += 1
            log(f"      Falta marcada: {rotulo}")
        else:
            res["ja_marcadas"] += 1
            log(f"      Aluno já estava marcado com falta: {rotulo}")
        _ms(page, 200)
    return res


def _registro_existe(registros: list[dict[str, Any]], aula: dict[str, Any]) -> bool:
    alvo_data = aula.get("data_br")
    m_alvo = re.search(r"(\d{1,2}:\d{2})", str(aula.get("horario") or ""))
    hora_alvo = m_alvo.group(1).zfill(5) if m_alvo else ""
    for r in registros or []:
        if str(r.get("data") or "").strip() != alvo_data:
            continue
        hor = str(r.get("horario") or "")
        horas = re.findall(r"\d{1,2}:\d{2}", hor)
        if not hora_alvo:
            return True
        if horas and horas[0].zfill(5) == hora_alvo:
            return True
    return False


def _registrar_uma_aula(page, aula: dict[str, Any], log: LogFn) -> tuple[bool, str]:
    card, disc_portal = _card_por_turma_disc(page, aula["turma_codigo"], aula["disciplina"])
    if card is None:
        raise RuntimeError(f"Card não encontrado para {aula['turma_codigo']} / {aula['disciplina']}")
    log(f"    Turma {aula['turma_codigo']} | {disc_portal} | {aula['data_br']} | {aula['horario']}")
    item = card.locator("li").filter(has_text=re.compile("Registro de aulas", re.I)).first
    _clicar(item, log, "Registro de aulas")
    ctx = C._contexto_com(page, "button", 60_000, r"Adicionar aula")
    if ctx is None:
        raise RuntimeError("Tela de Registro de aulas não abriu (botão Adicionar aula ausente)")
    _ms(page, 1200)
    try:
        ctx.locator("table tbody tr").first.wait_for(state="attached", timeout=15_000)
    except Exception:
        pass
    existentes = []
    try:
        existentes = C._ler_registros_aulas(ctx, log)
    except Exception as exc:  # noqa: BLE001
        log(f"    Aviso ao ler tabela de registros existentes: {str(exc)[:120]}")
    if _registro_existe(existentes, aula):
        log("    Aula já está registrada no portal (duplicidade evitada).")
        return True, "já estava registrado no portal"

    if not _clicar_botao(page, ctx, r"Adicionar aula", log, timeout_s=15):
        raise RuntimeError("Botão 'Adicionar aula' não encontrado")
    _ms(page, 1800)

    tipo = "Aula Normal"
    if not _selecionar_tipo_aula(page, ctx, tipo, log):
        raise RuntimeError("Tipo de Aula não confirmado")

    if not _selecionar_data(page, ctx, aula["data"], log):
        raise RuntimeError("Data não selecionada")
    horario_ok = _selecionar_horario(page, ctx, aula["horario"], log)
    if not horario_ok:
        return False, "horário indisponível no portal"

    if not _preencher_controle(page, ctx, r"Conte[uú]do abordado", aula.get("conteudo") or "", log):
        raise RuntimeError("Campo Conteúdo abordado não encontrado/preenchido")
    _preencher_controle(page, ctx, r"Estrat[eé]gia metodol[oó]gica", aula.get("estrategia") or "", log)
    _ms(page, 900)

    if not _clicar_botao(page, ctx, r"Avan[cç]ar", log, timeout_s=15):
        raise RuntimeError("Botão Avançar não encontrado")
    _confirmar_sim(page, ctx, log)
    _ms(page, 1800)

    # Plano de aula -> Frequência
    if not _clicar_botao(page, ctx, r"Salvar e Avan[cç]ar", log, timeout_s=15):
        raise RuntimeError("Botão Salvar e Avançar (plano de aula) não encontrado")
    _ms(page, 1600)
    _marcar_faltas(page, ctx, aula.get("faltas") or [], log)
    _ms(page, 700)

    # Frequência -> Recursos didáticos
    if not _clicar_botao(page, ctx, r"Salvar e Avan[cç]ar", log, timeout_s=15):
        raise RuntimeError("Botão Salvar e Avançar (frequência) não encontrado")
    _ms(page, 1500)

    # Recursos -> Atividade/finalização
    if _clicar_botao(page, ctx, r"Salvar e Avan[cç]ar", log, timeout_s=10):
        _ms(page, 1500)

    final_ok = False
    for padrao in (r"Salvar e Finalizar", r"Finalizar", r"^\s*Salvar\s*$"):
        loc = _primeiro_loc(page, ctx, "button", padrao, timeout_s=6)
        if loc is not None:
            _clicar(loc, log, f"botão final /{padrao}/")
            _confirmar_sim(page, ctx, log)
            final_ok = True
            break
    if not final_ok:
        raise RuntimeError("Botão de finalização (Salvar e Finalizar) não encontrado")
    _ms(page, 2500)
    log("    Aula registrada/finalizada no portal.")
    return True, "registrado no portal"


def executar_registro_aulas(workspace_id: str, plano_ids: list[str] | None = None,
                            *, dry_run: bool = False, permitir_pendentes: bool = True,
                            log: LogFn | None = None, timeout_login: int = 600) -> dict[str, Any]:
    log = log or _log_none
    workspace = ws_store.carregar_workspace(workspace_id)
    if not workspace:
        raise ValueError(f"Workspace não encontrado: {workspace_id}")
    planos = plan_mod.carregar_planos(workspace_id)
    elegiveis, ignorados = regras.selecionar_planos_para_registro(
        planos, plano_ids, permitir_pendentes=permitir_pendentes)
    log(f"Registro de aulas: {len(elegiveis)} plano(s) elegível(is), {len(ignorados)} ignorado(s).")
    for ig in ignorados:
        log(f"  Ignorado {ig.get('id')}: {ig.get('motivo')}")
    if dry_run:
        for a in elegiveis:
            faltas = ", ".join(f.get("nome") or f.get("ra") or "?" for f in a.get("faltas") or []) or "sem faltas"
            log(f"  [SIMULAÇÃO] {a['turma_codigo']} | {a['disciplina']} | {a['data_br']} | "
                f"{a['horario']} | aula {a.get('numero_aula')} | faltas: {faltas}")
        return {"ok": True, "dry_run": True, "total": len(elegiveis),
                "registrados": 0, "simulados": len(elegiveis), "falhas": [],
                "ignorados": ignorados}
    if not elegiveis:
        return {"ok": True, "total": 0, "registrados": 0, "falhas": [], "ignorados": ignorados}

    registrados = []
    falhas = []
    with _portal_workspace(workspace, log, timeout_login) as page:
        for i, aula in enumerate(elegiveis, 1):
            log(f"[{i}/{len(elegiveis)}] Registrando aula {aula['plano_id']} — "
                f"{aula['turma_codigo']} / {aula['disciplina']} / {aula['data_br']} {aula['horario']}")
            try:
                if aula.get("sabado"):
                    log("    Aviso: data em sábado — tentando registrar normalmente.")
                C._voltar_para_cards(page, log)
                ok, detalhe = _registrar_uma_aula(page, aula, log)
                if ok:
                    plan_mod.marcar_registrado(workspace_id, aula["plano_id"], detalhe)
                    registrados.append({"plano_id": aula["plano_id"],
                                        "turma": aula["turma_codigo"],
                                        "disciplina": aula["disciplina"],
                                        "detalhe": detalhe})
                    log(f"    OK: plano {aula['plano_id']} marcado como registrado ({detalhe}).")
                else:
                    falhas.append({"plano_id": aula["plano_id"], "erro": detalhe})
                    log(f"    Falha: {detalhe}")
            except Exception as exc:  # noqa: BLE001
                msg = str(exc)[:240]
                falhas.append({"plano_id": aula["plano_id"], "erro": msg})
                log(f"    ERRO no plano {aula['plano_id']}: {msg}")
            try:
                C._voltar_para_cards(page, log)
            except Exception:
                try:
                    page.goto(B.URL_BASE + "#!/turmas", wait_until="domcontentloaded", timeout=60_000)
                    page.wait_for_timeout(1500)
                except Exception:
                    pass
    ok_geral = bool(registrados) or not falhas
    log(f"Registro de aulas concluído: {len(registrados)} registrada(s), {len(falhas)} falha(s).")
    return {"ok": ok_geral, "total": len(elegiveis), "registrados": registrados,
            "falhas": falhas, "ignorados": ignorados}


def _selecionar_trimestre_notas(page, trimestre: int, log: LogFn) -> bool:
    numero = int(trimestre)
    padrao_exato = re.compile(rf"^\s*{numero}\s*[ºo°]?\s*TRIMESTRE\s*$", re.I)
    alvo = None
    for base in [page] + list(page.frames):
        try:
            loc = base.locator("md-tab-item").filter(has_text=padrao_exato)
            if loc.count() > 0:
                alvo = loc.first
                break
        except Exception:
            continue
    if alvo is None:
        for base in [page] + list(page.frames):
            try:
                loc = base.locator("md-tab-item").filter(
                    has_text=re.compile(rf"{numero}\s*[ºo°]?\s*TRIMESTRE", re.I)).first
                if loc.count() > 0:
                    alvo = loc
                    break
            except Exception:
                continue
    if alvo is None:
        log(f"    Aviso: aba do {numero}º trimestre não encontrada; usando aba ativa.")
        return False
    try:
        _clicar(alvo, log, f"{numero}º trimestre")
    except Exception:
        log(f"    Aviso: falha ao clicar na aba do {numero}º trimestre.")
        return False
    _ms(page, 2000)
    return True


def _ler_notas(page, trimestre: int, log: LogFn) -> dict[str, Any]:
    return C._ler_notas_trimestre(page, trimestre, log)


def _ler_notas_ativa(page, log: LogFn) -> dict[str, Any]:
    """Lê a tabela da aba atual (ex.: RESULTADO DO 1º TRIMESTRE) sem trocar de aba."""
    js = r"""
    () => {
      const out = { headers: [], rows: [] };
      const cont = document.querySelector('md-tab-content.md-active');
      if (!cont) return out;
      const tables = [...cont.querySelectorAll('table')];
      const table = tables.find(t => t.querySelector('tbody tr')) || tables[0];
      if (!table) return out;
      out.headers = [...table.querySelectorAll('thead th')].map(th => (th.innerText || '').replace(/\s+/g, ' ').trim());
      const vistos = new Set();
      table.querySelectorAll('tbody tr').forEach(tr => {
        if (tr.classList.contains('ng-hide') || tr.getAttribute('aria-hidden') === 'true' || tr.offsetParent === null) return;
        const strong = tr.querySelector('td strong');
        if (!strong) return;
        const clone = strong.cloneNode(true);
        clone.querySelectorAll('samp').forEach(x => x.remove());
        const nome = (clone.textContent || '').replace(/\s+/g, ' ').trim();
        let ra = '';
        tr.querySelectorAll('td span').forEach(sp => {
          const m = (sp.textContent || '').match(/C[oó]digo RA:\s*(\d+)/i);
          if (m) ra = m[1];
        });
        if (!nome || !ra || vistos.has(ra)) return;
        vistos.add(ra);
        const tds = [...tr.querySelectorAll('td')];
        const valores = {};
        tds.forEach((td, i) => {
          const h = out.headers[i] || ('COL' + i);
          const inp = td.querySelector('input, textarea, select');
          let v = inp ? (inp.value || '') : (td.innerText || '').replace(/\s+/g, ' ').trim();
          if (h === 'ESTUDANTE' || i === 0) return;
          valores[h] = String(v || '').trim();
        });
        out.rows.push({ ra, nome, valores });
      });
      return out;
    }
    """
    dados = {"headers": [], "rows": []}
    for _ in range(30):
        try:
            dados = page.evaluate(js) or {"headers": [], "rows": []}
        except Exception:
            dados = {"headers": [], "rows": []}
        if dados.get("rows"):
            break
        _ms(page, 400)
    log(f"    Aba atual: {len(dados.get('rows') or [])} aluno(s) e {len(dados.get('headers') or [])} coluna(s).")
    return dados


def _selecionar_aba_texto_exato(page, texto_pat: str, log: LogFn) -> bool:
    alvo = None
    pat = re.compile(texto_pat, re.I)
    for base in [page] + list(page.frames):
        try:
            loc = base.locator("md-tab-item").filter(has_text=pat)
            if loc.count() > 0:
                alvo = loc.first
                break
        except Exception:
            continue
    if alvo is None:
        log(f"    Aviso: aba /{texto_pat}/ não encontrada.")
        return False
    _clicar(alvo, log, f"aba /{texto_pat}/")
    _ms(page, 2000)
    return True


def _aplicar_notas_na_tabela(page, payload: dict[str, dict[str, float]],
                             alvos: list[str], log: LogFn,
                             dry_run: bool = False) -> dict[str, Any]:
    cont = page.locator("md-tab-content.md-active")
    try:
        cont.first.wait_for(state="visible", timeout=20_000)
    except Exception:
        pass
    try:
        page.locator(
            "md-tab-content.md-active tbody tr:not(.ng-hide):not([aria-hidden='true'])"
        ).first.wait_for(state="visible", timeout=45_000)
        _ms(page, 1500)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"Tabela de notas não carregou: {str(exc)[:120]}")

    headers = []
    try:
        headers = [" ".join(t.split()).upper() for t in
                   page.locator("md-tab-content.md-active thead th").all_inner_texts()]
    except Exception:
        headers = []
    idx_col = {}
    for a in alvos:
        a_up = str(a).strip().upper()
        if a_up in headers:
            idx_col[a_up] = headers.index(a_up)
    if not idx_col:
        raise RuntimeError(f"Colunas {alvos} não encontradas na tabela. Cabeçalhos: {headers}")

    rows = page.locator("md-tab-content.md-active tbody tr")
    n_rows = rows.count()
    mapa_ra: dict[str, int] = {}
    for i in range(n_rows):
        try:
            row_i = rows.nth(i)
            cls = row_i.get_attribute("class") or ""
            if "ng-hide" in cls or (row_i.get_attribute("aria-hidden") or "").lower() == "true":
                continue
            if not row_i.is_visible():
                continue
            txt = row_i.inner_text(timeout=2500)
        except Exception:
            continue
        m = re.search(r"C[oó]digo\s+RA\s*:\s*(\d+)", txt, re.I)
        ra = m.group(1) if m else ""
        if not ra:
            m2 = re.search(r"\b(\d{6,})\b", txt)
            ra = m2.group(1) if m2 else ""
        if ra and ra not in mapa_ra:
            mapa_ra[ra] = i
    log(f"    Tabela: {len(mapa_ra)} aluno(s) mapeado(s), colunas {list(idx_col.keys())}.")

    cont_alunos = 0
    atualizadas = 0
    for ra, valores in payload.items():
        idx_linha = mapa_ra.get(str(ra))
        if idx_linha is None:
            log(f"      RA {ra} não encontrado na tabela do portal; pulando.")
            continue
        row = rows.nth(idx_linha)
        try:
            nome = ""
            try:
                nome = (row.locator("td").first.locator("strong").first.inner_text(timeout=1500)
                        .split("(")[0].strip())
            except Exception:
                pass
            log(f"      Aluno {ra} {nome[:36]:<36}")
        except Exception:
            pass
        for a_up, col_idx in idx_col.items():
            if a_up not in valores:
                continue
            valor = float(valores[a_up])
            try:
                inp = row.locator("td").nth(col_idx).locator("input").first
                if inp.count() == 0:
                    log(f"         {a_up}: célula sem input; pulando.")
                    continue
                if dry_run:
                    log(f"         {a_up}: seria gravado {valor:.1f} (simulação)")
                    continue
                atual = ""
                try:
                    atual = inp.input_value(timeout=1500)
                except Exception:
                    atual = ""
                try:
                    if atual.strip() and abs(float(atual.replace(",", ".")) - valor) < 0.001:
                        log(f"         {a_up}: já está {valor:.1f}")
                        continue
                except ValueError:
                    pass
                try:
                    inp.scroll_into_view_if_needed(timeout=3000)
                except Exception:
                    pass
                inp.click(timeout=4000)
                _ms(page, 200)
                inp.press("Control+A")
                inp.press("Backspace")
                _ms(page, 250)
                inp.type(f"{valor:.1f}", delay=25)
                _ms(page, 200)
                inp.press("Tab")
                try:
                    inp.evaluate("el => el.blur()")
                except Exception:
                    pass
                atualizadas += 1
                log(f"         {a_up}: {valor:.1f}")
                _ms(page, 700)
            except Exception as exc:  # noqa: BLE001
                log(f"         ERRO em {a_up} do RA {ra}: {str(exc)[:100]}")
        cont_alunos += 1
        _ms(page, 250)
    return {"alunos_processados": cont_alunos, "celulas_digitadas": atualizadas,
            "headers": headers, "colunas": idx_col}


def _recalcular_medias(page, log: LogFn) -> bool:
    for base in [page] + list(page.frames):
        try:
            loc = base.locator("a").filter(
                has_text=re.compile(r"Recalcular\s+M[eé]dia", re.I))
            if loc.count() > 0:
                _clicar(loc.first, log, "Recalcular Média")
                return True
            loc2 = base.locator("a[ng-click*='recalcularMedias']")
            if loc2.count() > 0:
                _clicar(loc2.first, log, "Recalcular Média")
                return True
        except Exception:
            continue
    log("    Aviso: link 'Recalcular Média' não encontrado.")
    return False


def executar_registro_notas(workspace_id: str, turma_codigo: str, disciplina: str,
                            trimestre: int, alvos: list[str] | tuple[str, ...] | None = None,
                            *, notas: dict[str, dict[str, float]] | None = None,
                            dry_run: bool = False, log: LogFn | None = None,
                            timeout_login: int = 600) -> dict[str, Any]:
    log = log or _log_none
    workspace = ws_store.carregar_workspace(workspace_id)
    if not workspace:
        raise ValueError(f"Workspace não encontrado: {workspace_id}")
    code = str(turma_codigo or "").strip()
    disc = str(disciplina or "").strip()
    tri = int(trimestre)
    if not code or not disc or tri not in (1, 2, 3):
        raise ValueError("Informe turma, disciplina e trimestre (1, 2 ou 3).")
    local = nl_store.obter_notas_local(workspace_id, code, disc, tri) or {}
    cols = [str(a).strip().upper() for a in (alvos or local.get("headers") or ["NM1", "NM2", "NM3"])
            if str(a).strip()]
    if notas is None:
        rows = local.get("rows") or []
        if not rows:
            # fallback: snapshot coletado do portal
            snap = wdata.obter_notas_portal(workspace_id, code, disc, tri) or {}
            rows = (snap.get("dados") or {}).get("rows") or []
            if not rows:
                raise ValueError("Sem notas locais/coletadas para este trimestre. Salve as notas na página Notas primeiro.")
        payload, avisos = regras.preparar_payload_notas(rows, cols)
    else:
        payload, avisos = {}, []
        for ra, vals in notas.items():
            if not isinstance(vals, dict):
                payload[str(ra)] = {cols[0]: regras.normalizar_nota(vals)} if regras.normalizar_nota(vals) is not None else {}
                continue
            limpos = {}
            for a in cols:
                n = regras.normalizar_nota(vals.get(a))
                if n is not None:
                    limpos[a] = n
            if limpos:
                payload[str(ra)] = limpos
    for av in avisos:
        log(f"  Aviso RA {av.get('ra')} {av.get('coluna')}={av.get('valor')}: {av.get('motivo')}")
    log(f"Registro de notas: turma {code} | {disc} | {tri}º trimestre | "
        f"{len(payload)} aluno(s) | colunas {cols}.")
    if not payload:
        return {"ok": False, "erro": "nenhuma nota válida para lançar", "avisos": avisos}
    if dry_run:
        for ra, vals in payload.items():
            log(f"  [SIMULAÇÃO] RA {ra}: " + ", ".join(f"{k}={v:.1f}" for k, v in vals.items()))
        return {"ok": True, "dry_run": True, "total_alunos": len(payload),
                "celulas": sum(len(v) for v in payload.values()), "avisos": avisos}

    with _portal_workspace(workspace, log, timeout_login) as page:
        card, disc_portal = _card_por_turma_disc(page, code, disc)
        if card is None:
            raise RuntimeError(f"Card de notas não encontrado para {code} / {disc}.")
        log(f"Abrindo Notas: {code} | {disc_portal} | {tri}º trimestre")
        item = card.locator("li").filter(has_text=re.compile("Notas", re.I)).first
        _clicar(item, log, "Notas")
        _ms(page, 2500)
        _selecionar_trimestre_notas(page, tri, log)
        _ms(page, 1500)
        aplic = _aplicar_notas_na_tabela(page, payload, cols, log, dry_run=False)
        if aplic.get("celulas_digitadas"):
            _recalcular_medias(page, log)
            _ms(page, 2200)

        # Conferência: recarrega a página, reabre a aba e relê do portal
        try:
            page.reload(wait_until="domcontentloaded", timeout=60_000)
            _ms(page, 2000)
            _selecionar_trimestre_notas(page, tri, log)
            _ms(page, 1500)
            relido_raw = _ler_notas(page, tri, log)
            relido = {}
            for r in (relido_raw.get("rows") or []):
                relido[str(r.get("ra"))] = r.get("valores") or {}
            divergentes, total_div = regras.comparar_notas(payload, relido, cols)
            if total_div:
                log(f"    Aviso: {total_div} célula(s) não persistiram/divergiram após recarregar.")
                for ra, vals in list(divergentes.items())[:10]:
                    log(f"      RA {ra}: {vals}")
            else:
                log("    Conferência OK: notas relidas do portal conferem com o enviado.")
            try:
                wdata.salvar_notas_portal(workspace_id, code, disc, tri, relido_raw)
            except Exception:
                pass
        except Exception as exc:  # noqa: BLE001
            log(f"    Aviso na conferência após recarregar: {str(exc)[:160]}")
            divergentes, total_div = {}, 0
            relido_raw = {}

        ok = aplic.get("alunos_processados", 0) > 0 and total_div == 0
        log(f"Registro de notas concluído: {aplic.get('alunos_processados', 0)} aluno(s), "
            f"{aplic.get('celulas_digitadas', 0)} célula(s), {total_div} divergência(s).")
        return {
            "ok": ok, "total_alunos": len(payload),
            "alunos_processados": aplic.get("alunos_processados", 0),
            "celulas_digitadas": aplic.get("celulas_digitadas", 0),
            "divergentes": divergentes, "total_divergentes": total_div,
            "avisos": avisos,
        }


def _num_portal(valor: Any) -> float | None:
    if valor is None:
        return None
    s = str(valor).strip().replace("%", "").replace(",", ".")
    if not s:
        return None
    try:
        n = float(s)
    except (TypeError, ValueError):
        return None
    return n if n == n and n not in (float("inf"), float("-inf")) else None


def _norm_col_portal(nome: Any) -> str:
    t = unicodedata.normalize("NFD", str(nome or ""))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Za-z0-9]+", "", t).upper()


def media_portal_do_aluno(row: dict[str, Any], trimestre: int) -> float:
    """Média do aluno na aba RESULTADO DO TRIMESTRE (0 quando não há notas)."""
    valores = row.get("valores") or {}
    mapa = {_norm_col_portal(k): v for k, v in valores.items()}
    tri = int(trimestre)
    candidatos = [
        f"{tri}MTF", f"{tri}MT", f"{tri}MF",
        f"{tri}MEDIAFINAL", f"{tri}MEDIA",
        "MTF", "MT", "MEDIAFINAL", "MEDIA",
    ]
    presente = False
    for c in candidatos:
        if c in mapa:
            presente = True
            n = _num_portal(mapa[c])
            if n is not None:
                return n
    if presente:
        return 0.0
    for k, v in mapa.items():
        if "RPT" in k:
            continue
        if "MEDIA" in k or k.endswith("MT") or k.endswith("MTF"):
            n = _num_portal(v)
            if n is not None:
                return n
    notas = []
    for k, v in mapa.items():
        if "RPT" in k:
            continue
        n = _num_portal(v)
        if n is not None:
            notas.append(n)
    return max(notas) if notas else 0.0


def filtrar_recuperacao_com_notas(payload: dict[str, dict[str, float]],
                                  portal_raw: dict[str, Any] | None,
                                  trimestre: int,
                                  log: LogFn | None = None) -> tuple[dict[str, dict[str, float]], list[str]]:
    """Remove do envio alunos cuja média no portal é zero/ausente (não têm notas)."""
    log = log or _log_none
    rows = {
        str(r.get("ra") or "").strip(): r
        for r in ((portal_raw or {}).get("rows") or [])
        if isinstance(r, dict)
    }
    filtrado: dict[str, dict[str, float]] = {}
    ignorados: list[str] = []
    for ra, vals in (payload or {}).items():
        chave = str(ra).strip()
        row = rows.get(chave)
        if row is None:
            log(f"      RA {ra}: não encontrado no RESULTADO DO TRIMESTRE; recuperação não enviada.")
            ignorados.append(chave)
            continue
        media = media_portal_do_aluno(row, trimestre)
        if media <= 0.0:
            log(f"      RA {ra}: média no portal {media:.1f} (sem notas); recuperação não enviada.")
            ignorados.append(chave)
            continue
        filtrado[ra] = vals
    return filtrado, ignorados


def executar_registro_recuperacao(workspace_id: str, turma_codigo: str, disciplina: str,
                                  trimestre: int, *,
                                  notas: dict[str, float] | None = None,
                                  dry_run: bool = False, log: LogFn | None = None,
                                  timeout_login: int = 600) -> dict[str, Any]:
    """Lança as notas de recuperação (coluna 1RPT/2RPT/3RPT) na aba RESULTADO DO TRIMESTRE."""
    log = log or _log_none
    workspace = ws_store.carregar_workspace(workspace_id)
    if not workspace:
        raise ValueError(f"Workspace não encontrado: {workspace_id}")
    code = str(turma_codigo or "").strip()
    disc = str(disciplina or "").strip()
    tri = int(trimestre)
    if not code or not disc or tri not in (1, 2, 3):
        raise ValueError("Informe turma, disciplina e trimestre (1, 2 ou 3).")
    coluna = f"{tri}RPT"
    if notas is None:
        local = rec_store.obter_recuperacao_local(workspace_id, code, disc, tri) or {}
        rows = local.get("rows") or []
        if not rows:
            raise ValueError(
                f"Sem notas de recuperação locais para {tri}º trimestre. "
                "Preencha em Notas → Lançar recuperação (RPT)."
            )
        payload, avisos = regras.preparar_payload_notas(rows, [coluna])
        payload = {ra: {coluna: vals[coluna]} for ra, vals in payload.items() if coluna in vals}
        descartados = [ra for ra, vals in payload.items() if vals.get(coluna, 0) < 6.0]
        for ra in descartados:
            log(f"  Recuperação {ra} = {payload[ra][coluna]:.1f} descartada (< 6,0; deve repetir).")
        payload = {ra: vals for ra, vals in payload.items() if vals.get(coluna, 0) >= 6.0}
    else:
        payload, avisos = {}, []
        for ra, bruto in (notas or {}).items():
            if isinstance(bruto, dict):
                bruto = bruto.get(coluna, bruto.get(coluna.lower(), bruto.get("RPT")))
            n = regras.normalizar_nota(bruto)
            if n is None:
                continue
            if n < 6.0:
                log(f"  Recuperação {ra} = {n:.1f} descartada (< 6,0; deve repetir).")
                continue
            payload[str(ra)] = {coluna: n}
    for av in avisos:
        log(f"  Aviso RA {av.get('ra')} {av.get('coluna')}={av.get('valor')}: {av.get('motivo')}")
    rotulo = f"RESULTADO DO {tri}º TRIMESTRE"
    log(f"Registro de recuperação ({coluna}) em '{rotulo}': {len(payload)} aluno(s).")
    if not payload:
        return {"ok": False, "erro": "nenhuma nota de recuperação válida", "avisos": avisos}
    if dry_run:
        for ra, vals in payload.items():
            log(f"  [SIMULAÇÃO] RA {ra}: {coluna}={vals[coluna]:.1f}")
        return {"ok": True, "dry_run": True, "total_alunos": len(payload),
                "alunos_processados": 0, "celulas_digitadas": 0,
                "total_divergentes": 0, "avisos": avisos}

    pat_aba = rf"^\s*RESULTADO\s+DO\s+{tri}\s*[ºo°]?\s*TRIMESTRE\s*$"
    with _portal_workspace(workspace, log, timeout_login) as page:
        card, disc_portal = _card_por_turma_disc(page, code, disc)
        if card is None:
            raise RuntimeError(f"Card de notas não encontrado para {code} / {disc}.")
        log(f"Abrindo Notas para recuperação: {code} | {disc_portal} | {tri}º trimestre")
        item = card.locator("li").filter(has_text=re.compile("Notas", re.I)).first
        _clicar(item, log, "Notas")
        _ms(page, 2500)
        if not _selecionar_aba_texto_exato(page, pat_aba, log):
            raise RuntimeError(f"Aba '{rotulo}' não encontrada no portal.")
        _ms(page, 1500)
        portal_raw = _ler_notas_ativa(page, log)
        payload, ignorados_sem_nota = filtrar_recuperacao_com_notas(payload, portal_raw, tri, log)
        if not payload:
            log("    Nenhum aluno com média > 0 no portal; recuperação não enviada.")
            return {
                "ok": False,
                "erro": "nenhum aluno com notas (média > 0) no portal",
                "total_alunos": 0, "coluna": coluna,
                "alunos_processados": 0, "celulas_digitadas": 0,
                "divergentes": {}, "total_divergentes": 0,
                "avisos": avisos, "ignorados_sem_nota": ignorados_sem_nota,
            }
        aplic = _aplicar_notas_na_tabela(page, payload, [coluna], log, dry_run=False)
        if aplic.get("celulas_digitadas"):
            _recalcular_medias(page, log)
            _ms(page, 2200)

        try:
            page.reload(wait_until="domcontentloaded", timeout=60_000)
            _ms(page, 2000)
            _selecionar_aba_texto_exato(page, pat_aba, log)
            _ms(page, 1500)
            relido_raw = _ler_notas_ativa(page, log)
            relido = {str(r.get("ra")): (r.get("valores") or {})
                      for r in (relido_raw.get("rows") or [])}
            divergentes, total_div = regras.comparar_notas(payload, relido, [coluna])
            if total_div:
                log(f"    Aviso: {total_div} RPT não persistiu/divergiu; regravando...")
                try:
                    _aplicar_notas_na_tabela(page, divergentes, [coluna], log, dry_run=False)
                    _recalcular_medias(page, log)
                    _ms(page, 2000)
                    page.reload(wait_until="domcontentloaded", timeout=60_000)
                    _ms(page, 2000)
                    _selecionar_aba_texto_exato(page, pat_aba, log)
                    _ms(page, 1200)
                    relido_raw = _ler_notas_ativa(page, log)
                    relido = {str(r.get("ra")): (r.get("valores") or {})
                              for r in (relido_raw.get("rows") or [])}
                    divergentes, total_div = regras.comparar_notas(payload, relido, [coluna])
                except Exception as exc:  # noqa: BLE001
                    log(f"    Aviso ao regravar RPT divergente: {str(exc)[:140]}")
            if total_div:
                log(f"    Atenção: {total_div} RPT continua divergente.")
            else:
                log("    Conferência OK: RPT relido do portal confere com o enviado.")
        except Exception as exc:  # noqa: BLE001
            log(f"    Aviso na conferência da recuperação: {str(exc)[:160]}")
            divergentes, total_div = {}, 0

        ok = aplic.get("alunos_processados", 0) > 0 and total_div == 0
        log(f"Registro de recuperação concluído: {aplic.get('alunos_processados', 0)} aluno(s), "
            f"{aplic.get('celulas_digitadas', 0)} célula(s), {total_div} divergência(s).")
        return {
            "ok": ok, "total_alunos": len(payload), "coluna": coluna,
            "alunos_processados": aplic.get("alunos_processados", 0),
            "celulas_digitadas": aplic.get("celulas_digitadas", 0),
            "divergentes": divergentes, "total_divergentes": total_div,
            "avisos": avisos, "ignorados_sem_nota": ignorados_sem_nota,
        }
