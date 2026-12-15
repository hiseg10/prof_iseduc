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

if __name__ == "__main__" and getattr(sys, "frozen", False):
    _BASE = Path(__file__).resolve().parent
    if str(_BASE) not in sys.path:
        sys.path.insert(0, str(_BASE))

from core import paths

ROOT = paths.RESOURCES_DIR
LOGS = paths.LOGS_DIR


def _cmd_worker(modulo: str, argumentos: list[str] | None = None) -> list[str]:
    """Comando para rodar jobs em subprocesso (dev usa -m; frozen usa o próprio exe)."""
    args = list(argumentos or [])
    if getattr(sys, "frozen", False):
        return [sys.executable, "--run-module", modulo, *args]
    return [sys.executable, "-m", modulo, *args]


def _rodar_modulo(modulo: str, argumentos: list[str]) -> int:
    import importlib
    mod = importlib.import_module(modulo)
    return int(mod.main(argumentos) or 0)


def _rodar_streamlit_embutido(argumentos: list[str]) -> int:
    from streamlit.web import cli as stcli
    main_py = str(Path(ROOT) / "app" / "main.py")
    sys.argv = ["streamlit", "run", main_py, *argumentos]
    try:
        stcli.main()
    except SystemExit as exc:
        return int(exc.code or 0)
    return 0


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
    main_py = str(Path(ROOT) / "app" / "main.py")
    comuns = [
        "--server.port", str(porta),
        "--server.address", "127.0.0.1",
        "--server.headless", "true",
        "--browser.gatherUsageStats", "false",
        "--server.fileWatcherType", "none",
        "--global.developmentMode", "false",
    ]
    if getattr(sys, "frozen", False):
        cmd = [sys.executable, "--streamlit-server", *comuns]
    else:
        cmd = [sys.executable, "-m", "streamlit", "run", main_py, *comuns]
    kwargs = {"cwd": str(paths.PROJECT_ROOT), "stdout": log_fh, "stderr": subprocess.STDOUT}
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
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "--streamlit-server":
        return _rodar_streamlit_embutido(argv[1:])
    if len(argv) >= 2 and argv[0] == "--run-module":
        return _rodar_modulo(argv[1], argv[2:])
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
