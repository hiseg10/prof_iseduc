#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Lê PDFs de planejamento da SEDUC e tenta extrair calendário anual e ementas.

Uso:
    python scripts/extrair_pdfs_planejamento.py --pasta data/pdfs_planejamento
    python scripts/extrair_pdfs_planejamento.py --arquivo calendario.pdf --arquivo ementas.pdf
    python scripts/extrair_pdfs_planejamento.py --pasta ... --workspace-id 2026-... --apply

Sem --apply é dry-run: imprime o resumo/JSON e grava em
data/planejamento_extraido/ (a menos que --out seja informado).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import pdf_planejamento  # noqa: E402
from persistence import config_anual  # noqa: E402
from persistence import workspaces as ws_store  # noqa: E402


def _coletar_pdfs(pasta: str | None, arquivos: list[str] | None) -> list[Path]:
    saida: list[Path] = []
    for a in arquivos or []:
        p = Path(a)
        if p.exists():
            saida.append(p)
        else:
            print(f"[AVISO] arquivo não encontrado: {p}")
    if pasta:
        d = Path(pasta)
        if d.exists():
            saida.extend(sorted(d.glob("*.pdf")))
        else:
            print(f"[AVISO] pasta não encontrada: {d}")
    # remove duplicados preservando ordem
    vistos = set()
    unicos = []
    for p in saida:
        k = str(p.resolve())
        if k not in vistos:
            vistos.add(k)
            unicos.append(p)
    return unicos


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Extrai calendário e ementas de PDFs SEDUC")
    parser.add_argument("--pasta", default=str(ROOT / "data" / "pdfs_planejamento"))
    parser.add_argument("--arquivo", action="append", help="PDF específico (pode repetir)")
    parser.add_argument("--workspace-id", default="")
    parser.add_argument("--ano", type=int, default=0)
    parser.add_argument("--out", default="")
    parser.add_argument("--apply", action="store_true",
                        help="Salva calendário/ementas no workspace informado")
    args = parser.parse_args(argv)

    pdfs = _coletar_pdfs(args.pasta if not args.arquivo else None, args.arquivo)
    if not pdfs:
        print("Nenhum PDF encontrado. Informe --pasta ou --arquivo.")
        return 1

    disciplinas = []
    ws = None
    if args.workspace_id:
        ws = ws_store.carregar_workspace(args.workspace_id)
        if not ws:
            print(f"[ERRO] workspace não encontrado: {args.workspace_id}")
            return 1
        disciplinas = sorted({str(d) for t in (ws.get("turmas") or [])
                              for d in (t.get("disciplinas") or [])})
    else:
        for w in ws_store.listar_workspaces():
            disciplinas.extend(str(d) for t in (w.get("turmas") or [])
                               for d in (t.get("disciplinas") or []))
        disciplinas = sorted(set(disciplinas))

    resultado = pdf_planejamento.processar_pdfs(
        [str(p) for p in pdfs], disciplinas_conhecidas=disciplinas,
        ano_ref=args.ano or None)

    print(f"PDFs lidos: {len(resultado.get('fontes') or [])}")
    print(f"Calendário: {json.dumps(resultado.get('calendario') or {}, ensure_ascii=False)[:800]}")
    print(f"Ementas encontradas: {len(resultado.get('ementas') or {})}")
    for nome, campos in (resultado.get("ementas") or {}).items():
        print(f"  - {nome}: resumo={len(campos.get('resumo') or '')} chars, "
              f"conteúdos={len(campos.get('conteudos') or '')}, "
              f"trimestres={list((campos.get('trimestres') or {}).keys())}")
    for aviso in resultado.get("avisos") or []:
        print("  [AVISO]", aviso)

    if args.workspace_id and args.apply:
        config_anual.fundir_calendario(args.workspace_id, resultado.get("calendario") or {})
        config_anual.fundir_ementas(args.workspace_id, resultado.get("ementas") or {},
                                    fontes=resultado.get("fontes") or [])
        print(f"[OK] Salvo no workspace {args.workspace_id}.")
        return 0

    if args.out:
        destino = Path(args.out)
    else:
        out_dir = ROOT / "data" / "planejamento_extraido"
        out_dir.mkdir(parents=True, exist_ok=True)
        destino = out_dir / f"extraido_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] Resultado salvo em: {destino}")
    if args.workspace_id and not args.apply:
        print("[DRY-RUN] Use --apply para salvar no workspace.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
