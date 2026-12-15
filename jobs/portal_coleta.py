# -*- coding: utf-8 -*-
"""Executa coleta de aulas ou notas do portal em subprocesso."""
from __future__ import annotations

import argparse
import json
import os
import traceback
from datetime import datetime, timezone
from pathlib import Path

from core import paths


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _gravar_status(caminho: Path, dados: dict) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(dados, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, caminho)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Coleta de aulas/notas do portal iSeduc")
    parser.add_argument("--tipo", choices=["aulas", "notas"], required=True)
    parser.add_argument("--workspace-id", required=True)
    parser.add_argument("--turma-codigo", default="")
    parser.add_argument("--disciplina", default="")
    parser.add_argument("--trimestre", type=int, default=1)
    parser.add_argument("--trimestres", default="")
    parser.add_argument("--run-id", default=datetime.now().strftime("%Y%m%d_%H%M%S"))
    parser.add_argument("--status-file", default=str(paths.DATA_DIR / "coleta_status.json"))
    parser.add_argument("--log-file", default="")
    parser.add_argument("--timeout-login", type=int, default=600)
    args = parser.parse_args(argv)

    paths.garantir_dirs()
    status_path = Path(args.status_file)
    log_path = Path(args.log_file) if args.log_file else (
        paths.LOGS_DIR / f"coleta_{args.tipo}_{args.run_id}.log")
    log_path.parent.mkdir(parents=True, exist_ok=True)

    def log(msg: str) -> None:
        linha = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
        try:
            with open(log_path, "a", encoding="utf-8") as fh:
                fh.write(linha + "\n")
        except OSError:
            pass
        try:
            print(linha, flush=True)
        except Exception:
            pass

    status = {
        "run_id": args.run_id, "tipo": args.tipo,
        "workspace_id": args.workspace_id,
        "estado": "iniciando", "mensagem": "Abrindo o navegador do portal...",
        "iniciado_em": _agora(), "atualizado_em": _agora(),
        "log_file": str(log_path), "resultado": None, "erro": None,
    }
    _gravar_status(status_path, status)
    log(f"Coleta '{args.tipo}' iniciada para workspace {args.workspace_id}.")

    try:
        def on_log(msg: str) -> None:
            log(msg)
            status["atualizado_em"] = _agora()
            if "Aguardando o professor fazer login" in msg:
                status["estado"] = "aguardando_login"
                status["mensagem"] = "Faça login no portal na janela do navegador."
            elif "Login:" in msg or "Abrindo Notas" in msg or "card(s) para coletar" in msg:
                status["estado"] = "coletando"
                status["mensagem"] = msg
            _gravar_status(status_path, status)

        if args.tipo == "aulas":
            from portal.coleta import executar_coleta_aulas
            resultado = executar_coleta_aulas(
                args.workspace_id, log=on_log, timeout_login=args.timeout_login)
        else:
            from portal.coleta import executar_coleta_notas_lote
            if args.trimestres:
                trims = [int(x.strip()) for x in args.trimestres.split(",") if x.strip()]
            else:
                trims = [int(args.trimestre)]
            resultado = executar_coleta_notas_lote(
                args.workspace_id, args.turma_codigo, args.disciplina, trims,
                log=on_log, timeout_login=args.timeout_login)
        status.update({
            "estado": "concluido", "mensagem": "Coleta concluída.",
            "atualizado_em": _agora(), "resultado": resultado,
        })
        _gravar_status(status_path, status)
        log("Coleta concluída com sucesso.")
        return 0
    except Exception as exc:  # noqa: BLE001
        log(f"ERRO: {exc}")
        log(traceback.format_exc())
        status.update({"estado": "erro", "mensagem": str(exc), "erro": str(exc),
                       "atualizado_em": _agora()})
        _gravar_status(status_path, status)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
