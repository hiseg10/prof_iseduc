# -*- coding: utf-8 -*-
"""Baixa as Fichas de Rendimento (PDFs) do portal iSeduc para o workspace."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any, Callable

import requests

from core import paths  # noqa: F401
from core import rendimentos as rend_mod
from persistence import workspaces as ws_store
from portal import bootloader as B
from portal import coleta as C
from portal import registro as P

LogFn = Callable[[str], None]


def _log_none(_: str) -> None:
    return None


def _sanitize(name: str) -> str:
    name = re.sub(r'[\\/:*?"<>|]', "-", str(name or ""))
    return re.sub(r"\s+", " ", name).strip()


def _esperar_pronto(page, timeout_s: float = 45.0) -> dict[str, Any] | None:
    js = r"""
    () => {
      const els = [...document.querySelectorAll("a[ng-click='relatorioFichaDeRendimento()']")];
      for (const el of els) {
        if (!window.angular) continue;
        const s = angular.element(el).scope() || {};
        if (s.idDisciplina && s.idTurma) {
          return { idDisciplina: s.idDisciplina, idTurma: s.idTurma,
                   url: s.url || null };
        }
      }
      return null;
    }
    """
    fim = time.time() + timeout_s
    ultimo = None
    while time.time() < fim:
        ultimo = P._js_em_contextos(page, page, js)
        if isinstance(ultimo, dict) and ultimo.get("idDisciplina") and ultimo.get("idTurma"):
            return ultimo
        P._ms(page, 800)
    return ultimo if isinstance(ultimo, dict) else None


def _obter_url_ficha(page, context, log: LogFn) -> str | None:
    link = P._primeiro_loc(page, page, "a[ng-click='relatorioFichaDeRendimento()']", timeout_s=15)
    if link is None:
        raise RuntimeError("Link 'Ficha de Rendimento' não encontrado na tela de Notas.")
    for tentativa in range(1, 4):
        pages_before = list(context.pages)
        url_before = page.url
        P._clicar(link, log, f"Ficha de Rendimento (tentativa {tentativa})")
        url = None
        fim = time.time() + 20
        while time.time() < fim:
            novas = [p for p in context.pages if p not in pages_before]
            if novas:
                nova = novas[0]
                try:
                    url = nova.url or ""
                except Exception:
                    url = ""
                try:
                    nova.close()
                except Exception:
                    pass
                if url:
                    break
            try:
                atual = page.url or ""
            except Exception:
                atual = ""
            if "report/academico" in atual and atual != url_before:
                url = atual
                break
            P._ms(page, 500)
        if url and "report/academico" in url and "idDisciplina" in url:
            return url
        log(f"      tentativa {tentativa}: ficha não abriu (url={url!r}); tentando novamente...")
        # se abriu nova aba que não fechou
        for p in list(context.pages):
            if p not in pages_before:
                try:
                    p.close()
                except Exception:
                    pass
        P._ms(page, 2500)
    return None


def _baixar_pdf_url(context, url: str, log: LogFn) -> bytes | None:
    # 1) APIRequestContext do Playwright (usa cookies da sessão)
    try:
        resp = context.request.get(
            url,
            headers={"Referer": B.URL_BASE + "#!/notas"},
            timeout=120_000,
        )
        if resp.ok:
            body = resp.body()
            if body[:4] == b"%PDF" or "pdf" in str(resp.headers.get("content-type") or "").lower():
                return body
    except Exception as exc:  # noqa: BLE001
        log(f"      download via Playwright falhou: {str(exc)[:120]}")
    # 2) fallback requests com cookies do contexto
    try:
        cookies = {c["name"]: c["value"] for c in context.cookies()}
        r = requests.get(
            url, cookies=cookies,
            headers={"Referer": B.URL_BASE + "#!/notas"},
            timeout=60,
        )
        if r.status_code < 400 and (r.content[:4] == b"%PDF" or "pdf" in r.headers.get("Content-Type", "").lower()):
            return r.content
    except Exception as exc:  # noqa: BLE001
        log(f"      download via requests falhou: {str(exc)[:120]}")
    return None


def _alvos_fichas(workspace: dict[str, Any], turma_codigo: str = "",
                  disciplina: str = "") -> list[dict[str, str]]:
    alvos = []
    tc = str(turma_codigo or "").strip()
    dc = str(disciplina or "").strip()
    for t in workspace.get("turmas") or []:
        code = str(t.get("codigo") or "")
        if tc and code != tc:
            continue
        nome_t = str(t.get("nome_portal") or t.get("nome") or code)
        for d in t.get("disciplinas") or []:
            d = str(d or "").strip()
            if not d:
                continue
            if dc and C._norm(d) != C._norm(dc):
                continue
            alvos.append({
                "turma_codigo": code, "turma_nome": nome_t, "disciplina": d,
                "arquivo": f"{_sanitize(nome_t)}_{_sanitize(d)}.pdf",
            })
    return alvos


def executar_baixar_fichas(workspace_id: str, turma_codigo: str = "",
                           disciplina: str = "", *, log: LogFn | None = None,
                           timeout_login: int = 600) -> dict[str, Any]:
    log = log or _log_none
    workspace = ws_store.carregar_workspace(workspace_id)
    if not workspace:
        raise ValueError(f"Workspace não encontrado: {workspace_id}")
    alvos = _alvos_fichas(workspace, turma_codigo, disciplina)
    if not alvos:
        raise ValueError("Nenhuma turma/disciplina encontrada no workspace para baixar fichas.")
    log(f"Fichas de rendimento: {len(alvos)} turma/disciplina para baixar.")
    pasta = rend_mod.pasta_fichas_workspace(workspace_id)
    meta_path = pasta / "fichas_meta.json"
    meta: dict[str, Any] = {}
    if meta_path.exists():
        try:
            existente = json.loads(meta_path.read_text(encoding="utf-8"))
            if isinstance(existente, dict) and isinstance(existente.get("fichas"), dict):
                meta = existente["fichas"]
            elif isinstance(existente, dict):
                meta = existente
        except Exception:
            meta = {}

    baixadas: list[dict[str, Any]] = []
    falhas: list[dict[str, str]] = []
    with P._portal_workspace(workspace, log, timeout_login) as page:
        context = page.context
        for i, alvo in enumerate(alvos, 1):
            log(f"[{i}/{len(alvos)}] {alvo['turma_codigo']} | {alvo['disciplina']} — abrindo Notas...")
            try:
                C._voltar_para_cards(page, log)
                card, disc_portal = P._card_por_turma_disc(
                    page, alvo["turma_codigo"], alvo["disciplina"])
                if card is None:
                    raise RuntimeError("Card da turma/disciplina não encontrado")
                item = card.locator("li").filter(has_text=re.compile("Notas", re.I)).first
                P._clicar(item, log, "Notas")
                P._ms(page, 2500)
                P._selecionar_trimestre_notas(page, 1, log)
                P._ms(page, 1500)
                info = _esperar_pronto(page, timeout_s=45)
                log(f"      IDs do relatório: {info}")
                url = _obter_url_ficha(page, context, log)
                if not url:
                    raise RuntimeError("URL do relatório (report/academico) não capturada")
                log(f"      Ficha PDF: {url[:140]}")
                body = _baixar_pdf_url(context, url, log)
                if not body:
                    raise RuntimeError("PDF da ficha não foi baixado")
                destino = pasta / alvo["arquivo"]
                destino.write_bytes(body)
                meta[alvo["arquivo"]] = {
                    "turma_codigo": alvo["turma_codigo"],
                    "turma_nome": alvo["turma_nome"],
                    "disciplina": alvo["disciplina"],
                    "baixado_em": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
                }
                baixadas.append({
                    "turma_codigo": alvo["turma_codigo"], "disciplina": alvo["disciplina"],
                    "arquivo": alvo["arquivo"], "caminho": str(destino), "bytes": len(body),
                })
                log(f"      PDF salvo: {destino} ({len(body)} bytes)")
            except Exception as exc:  # noqa: BLE001
                msg = str(exc)[:240]
                falhas.append({"turma_codigo": alvo["turma_codigo"],
                               "disciplina": alvo["disciplina"], "erro": msg})
                log(f"      ERRO: {msg}")
            try:
                C._voltar_para_cards(page, log)
            except Exception:
                try:
                    page.goto(B.URL_BASE + "#!/turmas", wait_until="domcontentloaded", timeout=60_000)
                    P._ms(page, 1500)
                except Exception:
                    pass

    try:
        meta_path.write_text(json.dumps({"fichas": meta}, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
    log(f"Download de fichas concluído: {len(baixadas)} baixada(s), {len(falhas)} falha(s).")
    return {"ok": bool(baixadas) or not falhas, "total": len(alvos),
            "baixadas": baixadas, "falhas": falhas, "pasta": str(pasta)}
