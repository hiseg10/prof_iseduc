# -*- coding: utf-8 -*-
"""Executa registro de planos de aula ou de notas no portal em subprocesso."""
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
    parser = argparse.ArgumentParser(description="Registro de aulas/notas no portal iSeduc")
    parser.add_argument("--tipo", choices=["aulas", "notas", "recuperacao"], required=True)
    parser.add_argument("--workspace-id", required=True)
    parser.add_argument("--plano-ids", default="")
    parser.add_argument("--turma-codigo", default="")
    parser.add_argument("--disciplina", default="")
    parser.add_argument("--trimestre", type=int, default=1)
    parser.add_argument("--alvos", default="NM1,NM2,NM3")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--permitir-pendentes", action="store_true", default=True)
    parser.add_argument("--run-id", default=datetime.now().strftime("%Y%m%d_%H%M%S"))
    parser.add_argument("--status-file", default=str(paths.DATA_DIR / "registro_status.json"))
    parser.add_argument("--log-file", default="")
    parser.add_argument("--timeout-login", type=int, default=600)
    args = parser.parse_args(argv)

    paths.garantir_dirs()
    status_path = Path(args.status_file)
    log_path = Path(args.log_file) if args.log_file else (
        paths.LOGS_DIR / f"registro_{args.tipo}_{args.run_id}.log")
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
    log(f"Registro '{args.tipo}' iniciado para workspace {args.workspace_id}.")

    try:
        def on_log(msg: str) -> None:
            log(msg)
            status["atualizado_em"] = _agora()
            if "Aguardando o professor fazer login" in msg:
                status["estado"] = "aguardando_login"
                status["mensagem"] = "Faça login no portal na janela do navegador."
            elif "Login:" in msg or "Registrando" in msg or "Abrindo Notas" in msg or "Registro de aulas:" in msg:
                status["estado"] = "registrando"
                status["mensagem"] = msg
            _gravar_status(status_path, status)

        if args.tipo == "aulas":
            from portal.registro import executar_registro_aulas
            ids = [x.strip() for x in args.plano_ids.split(",") if x.strip()]
            resultado = executar_registro_aulas(
                args.workspace_id, ids or None, dry_run=args.dry_run,
                permitir_pendentes=True, log=on_log, timeout_login=args.timeout_login)
        elif args.tipo == "recuperacao":
            from portal.registro import executar_registro_recuperacao
            resultado = executar_registro_recuperacao(
                args.workspace_id, args.turma_codigo, args.disciplina,
                int(args.trimestre), dry_run=args.dry_run, log=on_log,
                timeout_login=args.timeout_login)
        else:
            from portal.registro import executar_registro_notas
            alvos = [x.strip().upper() for x in args.alvos.split(",") if x.strip()]
            resultado = executar_registro_notas(
                args.workspace_id, args.turma_codigo, args.disciplina,
                int(args.trimestre), alvos or ["NM1", "NM2", "NM3"],
                dry_run=args.dry_run, log=on_log, timeout_login=args.timeout_login)
        status.update({
            "estado": "concluido",
            "mensagem": "Registro concluído." if (resultado or {}).get("ok") else "Registro concluído com pendências.",
            "atualizado_em": _agora(), "resultado": resultado,
        })
        _gravar_status(status_path, status)
        log("Registro concluído.")
        return 0 if (resultado or {}).get("ok") else 2
    except Exception as exc:  # noqa: BLE001
        log(f"ERRO: {exc}")
        log(traceback.format_exc())
        status.update({"estado": "erro", "mensagem": str(exc), "erro": str(exc),
                       "atualizado_em": _agora()})
        _gravar_status(status_path, status)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
