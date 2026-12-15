# -*- coding: utf-8 -*-
"""Bootloader do portal iSeduc (Playwright).

Abre uma janela visível do Chromium/Chrome no login do portal. O professor
digita as credenciais; o robô detecta o login, seleciona o perfil de professor,
percorre as escolas/entidades disponíveis e coleta:

- nome, RA e perfil do professor;
- ano letivo;
- escolas (nome, id da entidade, INEP, contato);
- turmas e disciplinas (cards da listagem);
- alunos de cada turma (RA e nome, lidos na tela de Notas).

Cada escola gera um workspace separado em ``workspaces/<id>/workspace.json``.
"""
from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse

from core import paths
from persistence import workspaces as ws_store

URL_PORTAL = "https://portal.seduc.pi.gov.br/#!/turmas"
URL_BASE = "https://portal.seduc.pi.gov.br/"

LogFn = Callable[[str], None]


def _sem_log(_: str) -> None:
    return None


def _session_playwright():
    from playwright.sync_api import sync_playwright
    return sync_playwright().start()


def _abrir_browser(pw, log: LogFn, storage_state: str | None = None):
    """Abre o navegador visível; prefere o Chrome instalado no PC.

    Se `storage_state` existir, reaproveita cookies/sessão salvos do portal.
    """
    tentativas = [
        dict(headless=False, channel="chrome", args=["--start-maximized"]),
        dict(headless=False, args=["--start-maximized"]),
    ]
    ultimo_erro = None
    for kwargs in tentativas:
        try:
            browser = pw.chromium.launch(**kwargs)
            ctx_kwargs = {"no_viewport": True}
            if storage_state and Path(storage_state).exists():
                ctx_kwargs["storage_state"] = str(storage_state)
            context = browser.new_context(**ctx_kwargs)
            page = context.new_page()
            page.set_default_timeout(60_000)
            log(f"Navegador aberto ({'Chrome' if kwargs.get('channel') else 'Chromium'})"
                + (" com sessão salva." if ctx_kwargs.get("storage_state") else "."))
            return browser, context, page
        except Exception as exc:  # noqa: BLE001
            ultimo_erro = exc
            continue
    raise RuntimeError(f"Não foi possível abrir o navegador: {ultimo_erro}")


def _frame_por_url(page, trecho: str):
    for frame in page.frames:
        try:
            if trecho in (frame.url or ""):
                return frame
        except Exception:
            continue
    return None


def _frame_entidade(page):
    """Frame React da página Entidades (evita casar com a URL '#!entidades')."""
    for frame in page.frames:
        try:
            url = frame.url or ""
            if "seduc-academico-prod" in url and "/entidade" in url and "listagem-turmas" not in url:
                return frame
        except Exception:
            continue
    return None


def _esperar(predicado: Callable[[], Any], timeout_s: float, intervalo: float = 1.0,
             descricao: str = "", page=None) -> Any:
    fim = time.time() + timeout_s
    while time.time() < fim:
        try:
            valor = predicado()
            if valor:
                return valor
        except Exception:
            pass
        if page is not None:
            try:
                page.wait_for_timeout(int(intervalo * 1000))
            except Exception:
                time.sleep(intervalo)
        else:
            time.sleep(intervalo)
    if descricao:
        raise TimeoutError(f"Tempo esgotado aguardando: {descricao}")
    return None


def _parse_cabecalho_professor(page) -> dict[str, Any]:
    """Lê nome, perfil, RA e ano letivo do cabeçalho superior do portal."""
    corpo = page.locator("body").inner_text(timeout=10_000)
    linhas = [ln.strip() for ln in corpo.splitlines() if ln.strip()]
    nome = linhas[0] if linhas else ""
    perfil = next((ln for ln in linhas if "professor" in ln.lower()), "Professor(a)")
    ra = next((ln for ln in linhas if re.fullmatch(r"\d{6,}", ln)), "")
    m_ano = re.search(r"ANO\s+LETIVO:\s*(\d{4})", corpo, re.IGNORECASE)
    ano = int(m_ano.group(1)) if m_ano else ""
    return {"nome": nome, "perfil": perfil, "ra": ra, "ano_letivo": ano}


def _aguardar_login_manual(page, log: LogFn, timeout_login: int,
                           credenciais: dict[str, Any] | None = None) -> dict[str, Any]:
    """Abre o login e espera o professor entrar; usa credenciais salvas se houver."""
    log("Aguardando o professor fazer login no portal (janela do navegador)...")
    page.goto(URL_PORTAL, wait_until="domcontentloaded", timeout=60_000)

    fim = time.time() + max(30, int(timeout_login))
    perfil_clicado = False
    avisou_perfil = False
    tentou_credenciais = False
    while time.time() < fim:
        if page.is_closed():
            raise RuntimeError("A janela do portal foi fechada antes do login terminar.")
        # Se há credenciais salvas no Windows e a tela de login apareceu, tenta entrar.
        if credenciais and not tentou_credenciais and not perfil_clicado:
            try:
                inp_user = page.locator("#username")
                inp_pass = page.locator("#password")
                if inp_user.count() > 0 and inp_pass.count() > 0 and inp_user.first.is_visible():
                    log("Usando credenciais salvas no Windows para entrar no portal...")
                    inp_user.first.fill(str(credenciais.get("username") or ""))
                    inp_pass.first.fill(str(credenciais.get("password") or ""))
                    page.locator('button[ng-click="logar(login)"]').first.click(timeout=5000)
                    tentou_credenciais = True
                    page.wait_for_timeout(3000)
                    continue
            except Exception as exc:  # noqa: BLE001
                log(f"Aviso ao usar credenciais salvas: {str(exc)[:120]}")
                tentou_credenciais = True
        try:
            perfis = page.locator('a.collection-item[ng-click="selecionarPerfil(perfil)"]')
            n_perfis = perfis.count()
        except Exception:
            n_perfis = 0
        if n_perfis and not perfil_clicado:
            try:
                rotulos = [perfis.nth(i).inner_text(timeout=1000).strip()
                           for i in range(n_perfis)]
            except Exception:
                rotulos = []
            if not avisou_perfil:
                log(f"Login detectado. Perfis: {', '.join(rotulos) or 'não listados'}.")
                avisou_perfil = True
            idx = next((i for i, r in enumerate(rotulos) if "professor" in r.lower()), 0)
            try:
                perfis.nth(idx).click(timeout=5000)
                perfil_clicado = True
                log("Perfil selecionado automaticamente.")
                page.wait_for_timeout(2000)
                continue
            except Exception as exc:  # noqa: BLE001
                log(f"Aviso ao selecionar perfil: {str(exc)[:120]}")
        try:
            corpo = page.locator("body").inner_text(timeout=1500)
        except Exception:
            corpo = ""
        if "ANO LETIVO:" in corpo and ("Entidades" in corpo or "#!entidades" in page.url):
            log("Login concluído.")
            return _parse_cabecalho_professor(page)
        if n_perfis and perfil_clicado:
            # Página pode estar mudando para entidades; segue tentando.
            pass
        page.wait_for_timeout(800)
    raise TimeoutError(
        f"Login não concluído em {timeout_login}s. Feche/reabra o bootloader e tente novamente.")


def _coletar_escolas(page, log: LogFn) -> list[dict[str, Any]]:
    """Coleta os cards de escolas exibidos no iframe-container (página Entidades)."""
    log("Aguardando lista de escolas...")
    frame = _esperar(
        lambda: _frame_entidade(page),
        timeout_s=60,
        descricao="iframe de entidades do portal",
        page=page,
    )
    _esperar(
        lambda: frame.locator('div.rounded-xl h2').count() > 0,
        timeout_s=60,
        descricao="cards de escolas",
        page=page,
    )
    escola_els = frame.locator("div.rounded-xl")
    escolas: list[dict[str, Any]] = []
    for i in range(escola_els.count()):
        card = escola_els.nth(i)
        h2 = card.locator("h2")
        if h2.count() == 0:
            continue
        try:
            nome = h2.first.inner_text(timeout=3000).strip()
        except Exception:
            continue
        if not nome:
            continue
        texto = card.inner_text()
        telefone = ""
        email = ""
        endereco = ""
        for p in card.locator("p").all_inner_texts():
            t = p.strip()
            m = re.match(r"Telefone:\s*(.*)", t, re.I)
            if m:
                telefone = m.group(1).strip()
            m = re.match(r"E-mail:\s*(.*)", t, re.I)
            if m:
                email = m.group(1).strip()
        # Endereço costuma ser o último <p> simples do bloco do locate-fixed.
        try:
            ps = [x.strip() for x in card.locator("p").all_inner_texts() if x.strip()]
            if ps:
                endereco = ps[-1]
        except Exception:
            pass
        escola = {
            "nome": nome,
            "entidade_id": str(card.get_attribute("data-id") or "").strip(),
            "inep": str(card.get_attribute("data-inep") or "").strip(),
            "telefone": telefone,
            "email": email,
            "endereco": endereco,
        }
        escolas.append(escola)
    log(f"{len(escolas)} escola(s) encontrada(s): " +
        ", ".join(e["nome"] for e in escolas))
    return escolas


def _ir_para_entidades(page, log: LogFn):
    """Garante que a página principal está em #!/entidades com o iframe carregado."""
    if "#!entidades" not in (page.url or ""):
        try:
            link = page.locator('a[href="#!entidades"]').first
            if link.count() > 0:
                link.click(timeout=5000)
            else:
                page.goto(URL_BASE + "#!/entidades", wait_until="domcontentloaded", timeout=60_000)
        except Exception:
            try:
                page.goto(URL_BASE + "#!/entidades", wait_until="domcontentloaded", timeout=60_000)
            except Exception:
                pass
    page.wait_for_timeout(1500)


def _clicar_abrir_escola(page, escola: dict[str, Any], log: LogFn) -> None:
    """Clica no ABRIR da escola escolhida na página Entidades."""
    _ir_para_entidades(page, log)
    frame = _esperar(
        lambda: _frame_entidade(page),
        timeout_s=60,
        descricao="iframe de entidades para abrir escola",
        page=page,
    )
    _esperar(
        lambda: frame.locator('div.rounded-xl h2').count() > 0,
        timeout_s=60,
        descricao="cards de escolas para abrir",
        page=page,
    )
    entidade_id = escola.get("entidade_id") or ""
    inep = escola.get("inep") or ""
    nome = escola.get("nome") or ""
    cards = frame.locator("div.rounded-xl")
    escolhido = None
    for i in range(cards.count()):
        c = cards.nth(i)
        if entidade_id and (c.get_attribute("data-id") or "") == entidade_id:
            escolhido = c
            break
        if inep and (c.get_attribute("data-inep") or "") == inep:
            escolhido = c
            break
        try:
            if nome and nome in c.locator("h2").first.inner_text():
                escolhido = c
                break
        except Exception:
            continue
    if escolhido is None:
        raise RuntimeError(f"Escola não encontrada na lista do portal: {nome}")
    log(f"Abrindo escola: {nome}")
    btn = escolhido.locator("button").filter(has_text=re.compile("ABRIR", re.I)).first
    if btn.count() == 0:
        btn = escolhido.locator("button").first
    btn.click(timeout=10_000)


def _frame_listagem(page):
    """Retorna o frame da listagem de turmas assim que existir."""
    frame = _esperar(
        lambda: _frame_por_url(page, "listagem-turmas"),
        timeout_s=60,
        descricao="iframe de listagem de turmas",
        page=page,
    )
    return frame


def _ler_cards_listagem(frame, page=None) -> dict[str, dict[str, Any]]:
    """Lê os cards de turma/disciplina do iframe de listagem."""
    _esperar(
        lambda: frame.locator("div.rounded-lg h3").count() > 0,
        timeout_s=60,
        descricao="cards de turmas/disciplinas",
        page=page,
    )
    cards = frame.locator("div.rounded-lg")
    turmas: dict[str, dict[str, Any]] = {}
    for i in range(cards.count()):
        c = cards.nth(i)
        try:
            h3 = c.locator("h3").first.inner_text(timeout=3000).strip()
        except Exception:
            continue
        if not h3:
            continue
        texto = c.inner_text()
        m_code = re.search(r"Código da Turma:\s*(\d+)", texto, re.IGNORECASE)
        codigo = m_code.group(1) if m_code else ""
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
        chave = codigo or h3
        if chave not in turmas:
            turmas[chave] = {
                "codigo": codigo,
                "nome_portal": h3,
                "disciplinas": [],
                "alunos": [],
            }
        if disciplina and disciplina not in turmas[chave]["disciplinas"]:
            turmas[chave]["disciplinas"].append(disciplina)
    return turmas


def _achar_card_turma(frame, turma: dict[str, Any]):
    """Localiza o primeiro card (de qualquer disciplina) pertencente à turma."""
    cards = frame.locator("div.rounded-lg")
    alvo_nome = turma.get("nome_portal") or ""
    alvo_codigo = turma.get("codigo") or ""
    for i in range(cards.count()):
        c = cards.nth(i)
        try:
            texto = c.inner_text()
            h3 = c.locator("h3").first.inner_text(timeout=2000).strip()
        except Exception:
            continue
        if alvo_codigo and alvo_codigo in texto:
            return c
        if alvo_nome and h3 == alvo_nome:
            return c
    return None


def _voltar_para_turmas(page, log: LogFn):
    """Da tela de Notas volta para a listagem de turmas."""
    try:
        link = page.locator('#breadcrumbs-wrapper a[href="#!turmas"]').first
        if link.count() > 0:
            link.click(timeout=5000)
        else:
            page.goto(URL_BASE + "#!/turmas", wait_until="domcontentloaded", timeout=60_000)
    except Exception:
        try:
            page.goto(URL_BASE + "#!/turmas", wait_until="domcontentloaded", timeout=60_000)
        except Exception:
            pass
    page.wait_for_timeout(1500)
    return _frame_listagem(page)


def _ler_alunos_notas(page, log: LogFn) -> list[dict[str, str]]:
    """Lê os alunos visíveis na tabela da tela de Notas (nome + Código RA)."""
    page.wait_for_timeout(1500)

    js = """
    () => {
      const out = [];
      const vistos = new Set();
      document.querySelectorAll("tr[ng-repeat*='aluno']").forEach(tr => {
        if (tr.classList.contains('ng-hide')) return;
        if (tr.getAttribute('aria-hidden') === 'true') return;
        if (tr.offsetParent === null) return;
        const strong = tr.querySelector('td strong');
        if (!strong) return;
        const clone = strong.cloneNode(true);
        clone.querySelectorAll('samp').forEach(x => x.remove());
        const nome = (clone.textContent || '').replace(/\\s+/g, ' ').trim();
        let ra = '';
        tr.querySelectorAll('td span').forEach(sp => {
          const m = (sp.textContent || '').match(/Código RA:\\s*(\\d+)/i);
          if (m) ra = m[1];
        });
        if (!nome || !ra || vistos.has(ra)) return;
        vistos.add(ra);
        out.push({ra, nome});
      });
      return out;
    }
    """
    alunos: list[dict[str, str]] = []
    for _ in range(40):
        try:
            alunos = page.evaluate(js) or []
        except Exception:
            alunos = []
        if alunos:
            break
        page.wait_for_timeout(500)
    alunos.sort(key=lambda a: (a["nome"], a["ra"]))
    return alunos


def _coletar_turmas_e_alunos(page, turmas: dict[str, dict[str, Any]],
                             log: LogFn) -> list[dict[str, Any]]:
    """Para cada turma, abre a tela de Notas pela primeira disciplina e lê alunos."""
    resultado: list[dict[str, Any]] = []
    for turma in turmas.values():
        log(f"Turma {turma['nome_portal']} ({turma['codigo']}): lendo alunos...")
        try:
            frame = _frame_listagem(page)
            _esperar(lambda: frame.locator("div.rounded-lg h3").count() > 0,
                     timeout_s=60, descricao="cards para abrir Notas", page=page)
            card = _achar_card_turma(frame, turma)
            if card is None:
                log(f"  Aviso: card não encontrado para {turma['nome_portal']}.")
                resultado.append(turma)
                continue
            li_notas = card.locator("li").filter(has_text=re.compile("Notas", re.I)).first
            li_notas.click(timeout=10_000)
            _esperar(
                lambda: page.locator("tr[ng-repeat*='aluno']:visible").count() > 0,
                timeout_s=60,
                descricao="tabela de alunos na tela de Notas",
                page=page,
            )
            alunos = _ler_alunos_notas(page, log)
            turma["alunos"] = alunos
            log(f"  {len(alunos)} aluno(s) coletado(s).")
        except Exception as exc:  # noqa: BLE001
            log(f"  Aviso: falha ao coletar alunos de {turma['nome_portal']}: {str(exc)[:140]}")
        resultado.append(turma)
        try:
            frame = _voltar_para_turmas(page, log)
            _esperar(lambda: frame.locator("div.rounded-lg h3").count() > 0,
                     timeout_s=60, descricao="retorno à listagem de turmas", page=page)
        except Exception as exc:  # noqa: BLE001
            log(f"  Aviso ao voltar para listagem: {str(exc)[:140]}")
    return resultado


def _ler_portal_ids(page) -> dict[str, str]:
    """Extrai os parâmetros da URL do iframe listagem-turmas."""
    try:
        src = page.locator('iframe[src*="listagem-turmas"]').first.get_attribute("src") or ""
    except Exception:
        src = ""
    if not src:
        frame = _frame_por_url(page, "listagem-turmas")
        src = frame.url if frame else ""
    qs = parse_qs(urlparse(src).query)
    chaves = ("idUsuario", "idAnoLetivo", "idEntidade", "idVinculo",
              "idPerfil", "idServidor", "usuario")
    return {k: (qs.get(k) or [""])[0] for k in chaves}


def executar_bootloader(*, log: LogFn | None = None, timeout_login: int = 600,
                        salvar: bool = True) -> dict[str, Any]:
    """Executa o fluxo completo do bootloader e devolve um resumo."""
    log = log or _sem_log
    paths.garantir_dirs()
    pw = _session_playwright()
    browser = None
    context = None
    try:
        browser, context, page = _abrir_browser(pw, log)
        cabecalho = _aguardar_login_manual(page, log, timeout_login)
        professor = {
            "nome": cabecalho.get("nome") or "",
            "ra": cabecalho.get("ra") or "",
            "perfil": cabecalho.get("perfil") or "Professor(a)",
        }
        ano_letivo = cabecalho.get("ano_letivo") or ""
        if not professor["nome"]:
            raise RuntimeError("Não foi possível ler o nome do professor no portal.")
        log(f"Professor(a): {professor['nome']} (RA {professor['ra']}) | Ano letivo: {ano_letivo}")
        try:
            from persistence import sessoes as _sessoes
            if _sessoes.salvar_sessao(context, professor["ra"] or professor["nome"]):
                log("Sessão do portal salva para reutilização.")
        except Exception:
            pass

        escolas = _coletar_escolas(page, log)
        if not escolas:
            raise RuntimeError("Nenhuma escola encontrada na lista de entidades do portal.")

        criados: list[dict[str, Any]] = []
        for escola in escolas:
            log(f"=== Coletando workspace da escola: {escola['nome']} ===")
            _clicar_abrir_escola(page, escola, log)
            frame = _frame_listagem(page)
            portal_ids = _ler_portal_ids(page)
            turmas_map = _ler_cards_listagem(frame, page=page)
            log(f"{len(turmas_map)} turma(s) encontrada(s) nesta escola.")
            turmas = _coletar_turmas_e_alunos(page, turmas_map, log)

            ws_id = ws_store.gerar_workspace_id(
                ano_letivo, escola.get("inep"), escola.get("entidade_id"), professor["ra"])
            existente = ws_store.carregar_workspace(ws_id)
            doc = ws_store.montar_workspace(
                professor=professor,
                escola=escola,
                ano_letivo=ano_letivo,
                portal={"url": URL_BASE, **portal_ids},
                turmas=turmas,
                origem="bootloader_playwright",
                existente=existente,
            )
            if salvar:
                ws_store.salvar_workspace(doc)
                log(f"Workspace salvo: {ws_id}")
            criados.append(doc)
        log(f"Coleta concluída: {len(criados)} workspace(s).")
        try:
            from persistence import sessoes as _sessoes
            _sessoes.salvar_sessao(context, professor["ra"] or professor["nome"])
        except Exception:
            pass
        return {
            "ok": True,
            "professor": professor,
            "ano_letivo": ano_letivo,
            "workspaces": [
                {"id": d["id"], "nome": d["nome"], "turmas": len(d["turmas"]),
                 "alunos": sum(len(t["alunos"]) for t in d["turmas"])}
                for d in criados
            ],
        }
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
