# -*- coding: utf-8 -*-
"""Coleta de registros de aulas e notas do portal iSeduc para um workspace.

Reutiliza a sessão/login/frames do `portal.bootloader`. O professor faz login
manualmente na janela aberta; depois o robô navega apenas dentro da escola do
workspace selecionado.
"""
from __future__ import annotations

import re
import time
from typing import Any, Callable

from core import paths
from persistence import workspace_data as wdata
from persistence import workspaces as ws_store
from portal import bootloader as B

LogFn = Callable[[str], None]
TRIMS = {1: "1º TRIMESTRE", 2: "2º TRIMESTRE", 3: "3º TRIMESTRE"}


def _log_none(_: str) -> None:
    return None


def _norm(s: Any) -> str:
    import unicodedata
    t = unicodedata.normalize("NFD", str(s or ""))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Z0-9]+", " ", t).strip().upper()


def _contexto_com(page, seletor: str, timeout_ms: int = 60_000, texto: str | None = None):
    """Retorna page ou frame que contenha o seletor (opcionalmente com texto)."""
    fim = time.time() + timeout_ms / 1000.0
    while time.time() < fim:
        for ctx in [page] + list(page.frames):
            try:
                loc = ctx.locator(seletor)
                if texto is not None:
                    loc = loc.filter(has_text=re.compile(texto, re.I))
                if loc.count() > 0:
                    return ctx
            except Exception:
                continue
        try:
            page.wait_for_timeout(500)
        except Exception:
            time.sleep(0.5)
    return None


def _frame_listagem_com_cards(page, timeout_s: float = 60.0):
    def _procura():
        for f in page.frames:
            try:
                if f.locator("div.rounded-lg h3").count() > 0:
                    return f
            except Exception:
                continue
        return None
    return B._esperar(_procura, timeout_s=timeout_s, descricao="listagem de turmas com cards", page=page)


def _entrar_no_workspace(page, log: LogFn, workspace: dict[str, Any]) -> None:
    headers = B._aguardar_login_manual(page, log, 600)
    log(f"Login: {headers.get('nome') or 'professor'} | ano letivo {headers.get('ano_letivo')}")
    escola = workspace.get("escola") or {}
    B._clicar_abrir_escola(page, escola, log)
    B._frame_listagem(page)


def _voltar_para_cards(page, log: LogFn):
    """Tenta voltar à listagem de turmas pela UI; fallback recarrega #!/turmas."""
    # Botão Voltar (título) no page/frames
    for ctx in [page] + list(page.frames):
        try:
            btn = ctx.locator('button[title="Voltar"]')
            if btn.count() > 0 and btn.first.is_visible():
                btn.first.click(timeout=5000)
                page.wait_for_timeout(1500)
                break
        except Exception:
            continue
    else:
        # link/breadcrumb Turmas
        for ctx in [page] + list(page.frames):
            try:
                link = ctx.locator('a[href="#!turmas"]')
                if link.count() > 0 and link.first.is_visible():
                    link.first.click(timeout=5000)
                    page.wait_for_timeout(1500)
                    break
            except Exception:
                continue
        else:
            try:
                page.goto(B.URL_BASE + "#!/turmas", wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(1500)
            except Exception:
                pass
    return _frame_listagem_com_cards(page)


def _listar_cards(frame) -> list[dict[str, str]]:
    cards = frame.locator("div.rounded-lg")
    itens = []
    for i in range(cards.count()):
        c = cards.nth(i)
        try:
            h3 = c.locator("h3").first.inner_text(timeout=3000).strip()
            texto = c.inner_text()
        except Exception:
            continue
        if not h3:
            continue
        m = re.search(r"Código da Turma:\s*(\d+)", texto, re.I)
        codigo = m.group(1) if m else ""
        disciplina = ""
        try:
            for p in c.locator("p").all_inner_texts():
                t = p.strip()
                if not t or t.lower().startswith("código da turma"):
                    continue
                disciplina = t
                break
        except Exception:
            pass
        itens.append({"codigo": codigo, "nome_portal": h3, "disciplina": disciplina,
                      "indice": str(i)})
    return itens


def _achar_card(frame, codigo: str, disciplina: str):
    cards = frame.locator("div.rounded-lg")
    alvo_disc = _norm(disciplina)
    for i in range(cards.count()):
        c = cards.nth(i)
        try:
            texto = c.inner_text()
        except Exception:
            continue
        if codigo and codigo not in texto:
            continue
        if alvo_disc:
            disc_card = ""
            try:
                for p in c.locator("p").all_inner_texts():
                    t = p.strip()
                    if t and not t.lower().startswith("código da turma"):
                        disc_card = t
                        break
            except Exception:
                pass
            if _norm(disc_card) != alvo_disc:
                continue
        return c
    return None


def _ler_registros_aulas(ctx, log: LogFn) -> list[dict[str, str]]:
    """Lê a tabela de Registro de aulas (todas as páginas visíveis)."""
    ctx.wait_for_timeout(1200)
    # tenta mostrar 50 registros por página
    try:
        combo = ctx.locator("button[role='combobox']").filter(
            has_text=re.compile("Registros", re.I)).first
        if combo.count() > 0:
            combo.click(timeout=5000)
            ctx.wait_for_timeout(600)
            opt50 = ctx.locator("[role='option']").filter(has_text=re.compile(r"^\s*50\b")).first
            if opt50.count() > 0:
                opt50.click(timeout=5000)
                ctx.wait_for_timeout(800)
    except Exception:
        pass

    js = r"""
    () => {
      const out = [];
      document.querySelectorAll('table tbody tr').forEach(tr => {
        if (tr.offsetParent === null) return;
        if (tr.classList.contains('ng-hide')) return;
        const cells = [...tr.querySelectorAll('td')].map(td => (td.innerText || '').replace(/\s+/g, ' ').trim());
        const di = cells.findIndex(c => /^\d{2}\/\d{2}\/\d{4}$/.test(c));
        if (di < 0) return;
        out.push({
          data: cells[di] || '',
          horario: cells[di + 1] || '',
          turma: cells[di + 2] || '',
          disciplina: cells[di + 3] || '',
          data_cadastro: cells[di + 4] || '',
          status: cells[di + 5] || ''
        });
      });
      return out;
    }
    """
    vistos = set()
    todos: list[dict[str, str]] = []
    for _pag in range(10):
        try:
            linhas = ctx.evaluate(js) or []
        except Exception:
            linhas = []
        for r in linhas:
            chave = (r.get("data"), r.get("horario"), r.get("status"),
                     r.get("disciplina"), r.get("turma"))
            if chave not in vistos:
                vistos.add(chave)
                todos.append(r)
        try:
            prox = ctx.locator("button").filter(has_text=re.compile("Próxima", re.I)).first
            if prox.count() == 0 or not prox.is_enabled():
                break
            prox.click(timeout=5000)
            ctx.wait_for_timeout(1000)
        except Exception:
            break
    log(f"      {len(todos)} registro(s) lidos na tabela.")
    return todos


def executar_coleta_aulas(workspace_id: str, *, log: LogFn | None = None,
                          timeout_login: int = 600) -> dict[str, Any]:
    log = log or _log_none
    workspace = ws_store.carregar_workspace(workspace_id)
    if not workspace:
        raise ValueError(f"Workspace não encontrado: {workspace_id}")
    turmas_ws = {str(t.get("codigo") or ""): t for t in (workspace.get("turmas") or [])}
    pw = B._session_playwright()
    browser = context = None
    try:
        browser, context, page = B._abrir_browser(pw, log)
        _entrar_no_workspace(page, log, workspace)
        frame = _frame_listagem_com_cards(page)
        cards = _listar_cards(frame)
        alvos = []
        for c in cards:
            if c["codigo"] not in turmas_ws:
                continue
            disc_ws = turmas_ws[c["codigo"]].get("disciplinas") or []
            if disc_ws and _norm(c["disciplina"]) not in {_norm(d) for d in disc_ws}:
                continue
            alvos.append(c)
        log(f"{len(alvos)} card(s) para coletar registros de aulas.")
        registros: list[dict[str, Any]] = []
        for i, alvo in enumerate(alvos, 1):
            log(f"[{i}/{len(alvos)}] {alvo['nome_portal']} | {alvo['disciplina']}")
            try:
                frame = _frame_listagem_com_cards(page)
                card = _achar_card(frame, alvo["codigo"], alvo["disciplina"])
                if card is None:
                    log("  Aviso: card não localizado; pulando.")
                    continue
                item = card.locator("li").filter(
                    has_text=re.compile("Registro de aulas", re.I)).first
                item.click(timeout=10_000)
                ctx = _contexto_com(page, "button", 60_000, r"Adicionar aula")
                if ctx is None:
                    log("  Aviso: tela de Registro de aulas não abriu; pulando.")
                    continue
                # espera a tabela renderizar
                ctx.locator("table tbody tr").first.wait_for(state="attached", timeout=60_000)
                linhas = _ler_registros_aulas(ctx, log)
                for r in linhas:
                    r["turma_codigo"] = alvo["codigo"]
                    r["nome_turma_portal"] = alvo["nome_portal"]
                    r["disciplina"] = alvo["disciplina"]
                registros.extend(linhas)
                log(f"  {len(linhas)} registro(s) coletado(s).")
            except Exception as exc:  # noqa: BLE001
                log(f"  Aviso: falha em {alvo['disciplina']}: {str(exc)[:140]}")
            try:
                _voltar_para_cards(page, log)
            except Exception as exc:  # noqa: BLE001
                log(f"  Aviso ao voltar: {str(exc)[:120]}")
        meta = {
            "workspace_id": workspace_id,
            "professor": workspace.get("professor") or {},
            "escola": workspace.get("escola") or {},
            "cards": len(alvos),
        }
        salvo = wdata.salvar_aulas_registradas(workspace_id, registros, meta)
        log(f"Coleta de aulas concluída: {len(registros)} registro(s).")
        return {"ok": True, "total": len(registros), "coletado_em": salvo.get("coletado_em")}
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


def _ler_notas_trimestre(page, trimestre: int, log: LogFn) -> dict[str, Any]:
    trim_label = TRIMS[int(trimestre)]
    # seleciona a aba normal do trimestre
    tabs = page.locator("md-tab-item").filter(has_text=re.compile(re.escape(trim_label), re.I))
    if tabs.count() == 0:
        # pode estar dentro de um frame
        for f in page.frames:
            try:
                t2 = f.locator("md-tab-item").filter(has_text=re.compile(re.escape(trim_label), re.I))
                if t2.count() > 0:
                    tabs = t2
                    break
            except Exception:
                continue
    if tabs.count() > 0:
        try:
            tabs.first.click(timeout=8000)
        except Exception:
            try:
                tabs.first.evaluate("el => el.click()")
            except Exception:
                pass
        page.wait_for_timeout(2000)
    else:
        log(f"    Aviso: aba '{trim_label}' não encontrada; lendo aba atual.")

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
        if (tr.classList.contains('ng-hide')) return;
        if (tr.getAttribute('aria-hidden') === 'true') return;
        if (tr.offsetParent === null) return;
        const strong = tr.querySelector('td strong');
        if (!strong) return;
        const clone = strong.cloneNode(true);
        clone.querySelectorAll('samp').forEach(x => x.remove());
        const nome = (clone.textContent || '').replace(/\s+/g, ' ').trim();
        let ra = '';
        tr.querySelectorAll('td span').forEach(sp => {
          const m = (sp.textContent || '').match(/Código RA:\s*(\d+)/i);
          if (m) ra = m[1];
        });
        if (!nome || !ra || vistos.has(ra)) return;
        vistos.add(ra);
        const tds = [...tr.querySelectorAll('td')];
        const valores = {};
        tds.forEach((td, i) => {
          const h = out.headers[i] || ('COL' + i);
          const inp = td.querySelector('input, textarea, select');
          let v = '';
          if (inp) v = inp.value || '';
          else v = (td.innerText || '').replace(/\s+/g, ' ').trim();
          if (h === 'ESTUDANTE' || i === 0) {
            return;
          }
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
        page.wait_for_timeout(500)
    log(f"    {len(dados.get('rows') or [])} aluno(s) e {len(dados.get('headers') or [])} coluna(s).")
    return dados


def executar_coleta_notas(workspace_id: str, turma_codigo: str, disciplina: str,
                          trimestre: int, *, log: LogFn | None = None,
                          timeout_login: int = 600) -> dict[str, Any]:
    log = log or _log_none
    workspace = ws_store.carregar_workspace(workspace_id)
    if not workspace:
        raise ValueError(f"Workspace não encontrado: {workspace_id}")
    trimestre = int(trimestre)
    if trimestre not in TRIMS:
        raise ValueError("Trimestre deve ser 1, 2 ou 3.")
    pw = B._session_playwright()
    browser = context = None
    try:
        browser, context, page = B._abrir_browser(pw, log)
        _entrar_no_workspace(page, log, workspace)
        frame = _frame_listagem_com_cards(page)
        card = _achar_card(frame, str(turma_codigo), disciplina)
        if card is None:
            raise RuntimeError(f"Card não encontrado: turma {turma_codigo} / {disciplina}")
        log(f"Abrindo Notas: {turma_codigo} | {disciplina} | {TRIMS[trimestre]}")
        card.locator("li").filter(has_text=re.compile("Notas", re.I)).first.click(timeout=10_000)
        page.wait_for_timeout(2500)
        # aguarda tela de notas (abas de trimestre)
        try:
            page.locator("md-tab-item").first.wait_for(state="visible", timeout=60_000)
        except Exception:
            pass
        dados = _ler_notas_trimestre(page, trimestre, log)
        salvo = wdata.salvar_notas_portal(workspace_id, str(turma_codigo), disciplina,
                                          trimestre, dados)
        log(f"Coleta de notas concluída: {len(dados.get('rows') or [])} aluno(s).")
        return {"ok": True, "alunos": len(dados.get("rows") or []),
                "coletado_em": salvo.get("coletado_em")}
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
