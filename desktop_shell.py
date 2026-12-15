# -*- coding: utf-8 -*-
"""Shell desktop do prof_iseduc (janela nativa via pywebview/WebView2).

Inicia o único app Streamlit (app/main.py) em 127.0.0.1 numa porta livre, oculto
(sem janela de terminal) e abre uma janela desktop apontando para ele. Ao fechar
a janela, encerra o servidor Streamlit.
"""
from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOGS = ROOT / "artifacts" / "logs"


def _porta_livre() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _health_ok(porta: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{porta}/_stcore/health", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def _iniciar_streamlit(porta: int):
    LOGS.mkdir(parents=True, exist_ok=True)
    log_path = LOGS / "desktop_shell.log"
    log_fh = open(log_path, "a", encoding="utf-8")
    cmd = [
        sys.executable, "-m", "streamlit", "run", str(ROOT / "app" / "main.py"),
        "--server.port", str(porta),
        "--server.address", "127.0.0.1",
        "--server.headless", "true",
        "--browser.gatherUsageStats", "false",
        "--server.fileWatcherType", "none",
    ]
    kwargs = {"cwd": str(ROOT), "stdout": log_fh, "stderr": subprocess.STDOUT}
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    proc = subprocess.Popen(cmd, **kwargs)
    return proc, log_fh, log_path


def _aguardar_servidor(proc, porta: int, timeout_s: float = 90.0) -> bool:
    fim = time.time() + timeout_s
    while time.time() < fim:
        if proc.poll() is not None:
            return False
        if _health_ok(porta):
            return True
        time.sleep(0.5)
    return False


def _encerrar(proc) -> None:
    if proc is None or proc.poll() is not None:
        return
    try:
        proc.terminate()
    except Exception:
        pass
    try:
        proc.wait(timeout=8)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Shell desktop do prof_iseduc")
    parser.add_argument("--check", action="store_true",
                        help="Só sobe o servidor, testa /_stcore/health e encerra")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args(argv)

    porta = args.port or _porta_livre()
    url = f"http://127.0.0.1:{porta}"
    proc = log_fh = None
    try:
        proc, log_fh, log_path = _iniciar_streamlit(porta)
        if not _aguardar_servidor(proc, porta):
            msg = f"[ERRO] O servidor Streamlit não subiu (veja {log_path})."
            try:
                print(msg, file=sys.stderr)
            except Exception:
                pass
            return 1
        if args.check:
            try:
                print(f"[OK] Servidor unificado respondeu em {url} (porta {porta}).")
            except Exception:
                pass
            return 0

        try:
            import webview  # pywebview
            janela = webview.create_window("prof_iseduc", url, width=1440, height=900,
                                          min_size=(1100, 700), confirm_close=False)
            try:
                def _fechou():
                    _encerrar(proc)
                janela.events.closed += _fechou
            except Exception:
                pass
            webview.start(debug=False)
            return 0
        except ImportError:
            # Fallback em desenvolvimento: abre no navegador padrão.
            webbrowser.open(url)
            try:
                proc.wait()
            except KeyboardInterrupt:
                pass
            return 0
    finally:
        _encerrar(proc)
        try:
            if log_fh is not None:
                log_fh.close()
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
