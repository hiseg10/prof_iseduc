# -*- coding: utf-8 -*-
"""Backup de final de ano: zip do(s) workspace(s) + manifesto, sem segredos."""
from __future__ import annotations

import io
import json
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

from core import paths
from persistence import workspaces as ws_store


def backups_dir() -> Path:
    d = paths.PROJECT_ROOT / "backups"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _somar_zip_dir(zf: zipfile.ZipFile, base: Path, prefixo: str,
                   incluir: list[Path] | None = None) -> int:
    arquivos = 0
    if not base.exists():
        return 0
    for item in sorted(base.rglob("*")):
        if not item.is_file():
            continue
        rel = item.relative_to(base)
        # Nunca incluir segredos/ambiente
        if item.name in {".env", "secrets.toml", "credentials.json"}:
            continue
        arcname = f"{prefixo}/{rel.as_posix()}"
        zf.write(item, arcname)
        arquivos += 1
    return arquivos


def gerar_backup(workspace_id: str | None = None, *, workspace_ids: list[str] | None = None,
                 salvar_em_disco: bool = True) -> dict[str, Any]:
    """Gera zip de backup de um workspace (ou de todos, se None).

    Retorna {nome, caminho, bytes, manifesto}.
    """
    if workspace_id:
        ws = ws_store.carregar_workspace(workspace_id)
        if not ws:
            raise ValueError(f"Workspace não encontrado: {workspace_id}")
        workspaces = [ws]
    elif workspace_ids:
        workspaces = [w for w in (ws_store.carregar_workspace(i) for i in workspace_ids) if w]
        if not workspaces:
            raise ValueError("Nenhum workspace válido para incluir no backup.")
    else:
        workspaces = ws_store.listar_workspaces()
        if not workspaces:
            raise ValueError("Nenhum workspace para incluir no backup.")

    agora = datetime.now()
    stamp = agora.strftime("%Y%m%d_%H%M%S")
    nome = f"backup_prof_iseduc_{stamp}.zip"
    buf = io.BytesIO()
    total_arqs = 0
    resumo = []
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for ws in workspaces:
            wid = str(ws.get("id"))
            base = paths.WORKSPACES_DIR / wid
            n = _somar_zip_dir(zf, base, f"workspaces/{wid}")
            total_arqs += n
            turmas = ws.get("turmas") or []
            resumo.append({
                "id": wid,
                "nome": ws.get("nome"),
                "escola": (ws.get("escola") or {}).get("nome"),
                "ano_letivo": ws.get("ano_letivo"),
                "turmas": len(turmas),
                "alunos": sum(len(t.get("alunos") or []) for t in turmas),
                "arquivos": n,
            })
        manifesto = {
            "tipo": "backup_final_ano_prof_iseduc",
            "schema_version": 1,
            "gerado_em": agora.isoformat(timespec="seconds"),
            "workspaces": resumo,
            "total_arquivos": total_arqs,
        }
        zf.writestr("manifest.json", json.dumps(manifesto, ensure_ascii=False, indent=2))

    data = buf.getvalue()
    caminho = None
    if salvar_em_disco:
        destino = backups_dir() / nome
        destino.write_bytes(data)
        caminho = str(destino)
    return {"nome": nome, "caminho": caminho, "bytes": data, "manifesto": manifesto}


def listar_backups() -> list[dict[str, Any]]:
    d = backups_dir()
    itens = []
    for p in sorted(d.glob("backup_prof_iseduc_*.zip"), key=lambda x: x.stat().st_mtime, reverse=True):
        itens.append({"nome": p.name, "caminho": str(p),
                      "tamanho_kb": round(p.stat().st_size / 1024, 1),
                      "modificado_em": datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds")})
    return itens
