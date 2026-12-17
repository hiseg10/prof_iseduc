# -*- coding: utf-8 -*-
"""Importação de notas, frequência, aulas e grade do SysAva para o prof_iseduc.

Fontes aceitas:
  - pasta do SysAva (raiz, data/, data/repo/plugins/ ou pasta de backup);
  - .zip de backup do SysAva (ex.: fechamento com plugins/ e banco/backup_clean.db);
  - upload de .zip no navegador.

Mapeia turmas pelo código/nome e disciplinas por nome normalizado usando o
SQLite do SysAva quando disponível (classes, subjects, class_subjects).
"""
from __future__ import annotations

import io
import json
import re
import sqlite3
import tempfile
import unicodedata
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any, BinaryIO

from core import paths  # noqa: F401
from persistence import dados_sysava as ds_store
from persistence import grade_horaria as gh
from persistence import notas_locais as nl_store
from persistence import recuperacao as rec_store
from persistence import workspace_data as wdata

NOMES_ARQUIVOS = {
    "scores": "student_scores.json",
    "attendance": "student_attendance.json",
    "aulas": "aulas_coletadas.json",
    "grade": "grade_horaria.json",
}


def _norm_txt(s: Any) -> str:
    t = str(s or "").replace("º", "o").replace("ª", "a").replace("°", "o")
    t = unicodedata.normalize("NFD", t)
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^A-Za-z0-9]+", " ", t).upper().split())


def _compact(s: Any) -> str:
    return re.sub(r"[^A-Z0-9]+", "", _norm_txt(s))


def _canon_disc(s: Any) -> str:
    t = _norm_txt(s)
    t = re.sub(r"\([^)]*\)", " ", t)
    t = re.sub(r"\b20\d{2}\s*[A-Z]?\b", " ", t)
    return " ".join(t.split())


def _match_disciplina(nome_sysava: Any, disciplinas_ws: list[str]) -> str:
    alvo = _canon_disc(nome_sysava)
    if not alvo:
        return ""
    for d in disciplinas_ws:
        if _canon_disc(d) == alvo:
            return d
    ca = _compact(alvo)
    for d in disciplinas_ws:
        if _compact(_canon_disc(d)) == ca:
            return d
    # um contém o outro (ex.: "FUNDAMENTOS DE UI UX OU IHC" x "FUNDAMENTOS DE UI UX")
    for d in disciplinas_ws:
        cd = _compact(_canon_disc(d))
        if cd and ca and len(cd) >= 6 and (cd in ca or ca in cd):
            return d
    return ""


def _sigla(nome: str) -> str:
    ignorar = {"DE", "DA", "DO", "DAS", "DOS", "E", "A", "O", "EM", "PARA", "OU"}
    palavras = [p for p in re.sub(r"[^A-Za-z0-9À-ÿ]+", " ", str(nome or "")).split()
                if _norm_txt(p) not in ignorar]
    return "".join(_norm_txt(p)[0] for p in palavras if _norm_txt(p))


def _match_por_sigla(rotulo: Any, disciplinas_ws: list[str]) -> str:
    r = _compact(rotulo)
    if not r:
        return ""
    achados = [d for d in disciplinas_ws if _sigla(d) == r]
    if len(achados) == 1:
        return achados[0]
    return ""


def _ler_json(caminho: Path | None) -> Any:
    if not caminho or not caminho.exists():
        return None
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except Exception:
        try:
            return json.loads(caminho.read_text(encoding="utf-8-sig"))
        except Exception:
            return None


def _extrair_zip_bytes(origem: bytes | BinaryIO | str | Path, tmpdir: Path) -> Path:
    if isinstance(origem, (bytes, bytearray)):
        bruto = bytes(origem)
    elif hasattr(origem, "read"):
        bruto = origem.read()
    else:
        bruto = None
    if bruto is None:
        # caminho de arquivo .zip
        with zipfile.ZipFile(str(origem)) as zf:
            return _extrair_zip(zf, tmpdir)
    with zipfile.ZipFile(io.BytesIO(bruto)) as zf:
        return _extrair_zip(zf, tmpdir)


def _extrair_zip(zf: zipfile.ZipFile, tmpdir: Path) -> Path:
    desejados = set(NOMES_ARQUIVOS.values())
    extraidos = 0
    for info in zf.infolist():
        if info.is_dir():
            continue
        nome = info.filename.replace("\\", "/")
        if nome.startswith("/") or ".." in nome.split("/"):
            continue
        base = nome.rsplit("/", 1)[-1].lower()
        if base in desejados or base.endswith(".db"):
            destino = tmpdir / nome
            destino.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(destino, "wb") as dst:
                dst.write(src.read())
            extraidos += 1
    if not extraidos:
        raise ValueError("ZIP sem arquivos reconhecidos do SysAva (student_scores.json, student_attendance.json, aulas_coletadas.json, grade_horaria.json ou .db).")
    return tmpdir


def localizar_arquivos(origem: str | Path | bytes | BinaryIO) -> dict[str, Any]:
    """Encontra os arquivos do SysAva em pasta/zip enviado."""
    tmp = None
    try:
        if isinstance(origem, (bytes, bytearray)) or hasattr(origem, "read"):
            tmp = tempfile.TemporaryDirectory()
            raiz = _extrair_zip_bytes(origem, Path(tmp.name))
        else:
            p = Path(origem)
            if not p.exists():
                raise ValueError(f"Caminho não encontrado: {p}")
            if p.is_file() and p.suffix.lower() == ".zip":
                tmp = tempfile.TemporaryDirectory()
                raiz = _extrair_zip_bytes(p, Path(tmp.name))
            elif p.is_dir():
                raiz = p
            else:
                raise ValueError("Selecione uma pasta do SysAva ou um arquivo .zip.")
        achados: dict[str, Path | None] = {"scores": None, "attendance": None,
                                           "aulas": None, "grade": None, "db": None}

        def _primeiro_existente(relativos: list[Path]) -> Path | None:
            for rel in relativos:
                cand = raiz / rel
                if cand.is_file():
                    return cand
            return None

        for chave, nome in NOMES_ARQUIVOS.items():
            achados[chave] = _primeiro_existente([
                Path("data") / "repo" / "plugins" / nome,
                Path("repo") / "plugins" / nome,
                Path("plugins") / nome,
                Path("data") / nome,
                Path(nome),
            ])
        achados["db"] = _primeiro_existente([
            Path("data") / "escola_ativa.db",
            Path("data") / "banco" / "escola_ativa.db",
            Path("banco") / "escola_ativa.db",
            Path("escola_ativa.db"),
            Path("plugins") / "escola_ativa.db",
            Path("data") / "repo" / "plugins" / "escola_ativa.db",
            Path("banco") / "backup_clean.db",
            Path("backup_clean.db"),
        ])
        proibidos = {
            "apps", "dist", "build", ".venv", "venv", "__pycache__", ".git",
            "graphify-out", "node_modules", "backups", "backup_sysava", "bkup",
        }

        def _fallback(pred) -> Path | None:
            for arq in sorted(raiz.rglob("*")):
                if not arq.is_file():
                    continue
                rel = arq.relative_to(raiz)
                pais = [part.lower() for part in rel.parts[:-1]]
                if any(p in proibidos or p.startswith("backup_") for p in pais):
                    continue
                if pred(arq):
                    return arq
            return None

        for chave, nome in NOMES_ARQUIVOS.items():
            if achados[chave] is None:
                achados[chave] = _fallback(lambda a, n=nome.lower(): a.name.lower() == n)
        if achados["db"] is None:
            achados["db"] = _fallback(lambda a: a.name.lower() in ("backup_clean.db",)
                                      or "backup_clean" in a.name.lower())
        if achados["db"] is None:
            achados["db"] = _fallback(lambda a: a.suffix.lower() == ".db")
        if not any(achados[k] for k in ("scores", "attendance", "aulas", "grade")):
            raise ValueError(
                "Não encontrei arquivos de dados do SysAva na origem "
                "(student_scores.json, student_attendance.json, aulas_coletadas.json ou grade_horaria.json)."
            )
        return {"raiz": raiz, "tmp": tmp, "arquivos": achados}
    except Exception:
        if tmp is not None:
            tmp.cleanup()
        raise


def _info_db(db_path: Path | None) -> dict[str, Any]:
    info: dict[str, Any] = {"classes": [], "subjects": [], "class_subjects": [],
                            "weekly_schedule": [], "student_grades": [], "historico_aulas": []}
    if not db_path or not db_path.exists():
        return info
    try:
        con = sqlite3.connect(str(db_path))
        con.row_factory = sqlite3.Row
        tabs = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for tab in ("classes", "subjects", "class_subjects", "weekly_schedule",
                    "student_grades", "historico_aulas"):
            if tab not in tabs:
                continue
            try:
                chave = "weekly_schedule" if tab == "weekly_schedule" else tab
                info[chave] = [dict(r) for r in con.execute(f"SELECT * FROM '{tab}'").fetchall()]
            except Exception:
                info[tab] = []
        con.close()
    except Exception:
        pass
    return info


def _aliases_turma(ws: dict[str, Any], db: dict[str, Any]) -> dict[str, str]:
    """Mapa de aliases normalizados -> código da turma do workspace."""
    codigos = {str(t.get("codigo") or "") for t in (ws.get("turmas") or []) if t.get("codigo")}
    aliases: dict[str, str] = {}
    for t in ws.get("turmas") or []:
        code = str(t.get("codigo") or "")
        if not code:
            continue
        for campo in ("codigo", "nome_portal", "nome", "official_name", "portal_name"):
            val = t.get(campo)
            if val:
                aliases[_compact(val)] = code
    for c in db.get("classes") or []:
        code = str(c.get("code") or c.get("codigo") or "")
        if code not in codigos:
            continue
        for campo in ("code", "name", "official_name", "portal_name"):
            val = c.get(campo)
            if val:
                aliases[_compact(val)] = code
    return aliases


def _resolver_turma(texto: Any, aliases: dict[str, str], codigos_ws: set[str],
                    codigo_hint: Any = "") -> str:
    hint = str(codigo_hint or "").strip()
    if hint and hint in codigos_ws:
        return hint
    txt = str(texto or "")
    if not txt:
        return ""
    for code in codigos_ws:
        if code and code in txt:
            return code
    chave = _compact(txt)
    if chave in aliases:
        return aliases[chave]
    for alias, code in aliases.items():
        if alias and len(alias) >= 4 and (alias in chave or chave in alias):
            return code
    return ""


def _mapa_subjects(ws: dict[str, Any], db: dict[str, Any]) -> list[dict[str, Any]]:
    """Relaciona subject_id do SysAva -> lista de (turma_codigo, disciplina_ws)."""
    codigos_ws = {str(t.get("codigo") or "") for t in (ws.get("turmas") or []) if t.get("codigo")}
    aliases = _aliases_turma(ws, db)
    discs_por_code = {
        str(t.get("codigo") or ""): [str(d) for d in (t.get("disciplinas") or []) if str(d).strip()]
        for t in (ws.get("turmas") or [])
    }

    classes = db.get("classes") or []
    subjects = db.get("subjects") or []
    class_subjects = db.get("class_subjects") or []
    class_id_to_code: dict[str, str] = {}
    for c in classes:
        code = str(c.get("code") or "")
        if code in codigos_ws:
            class_id_to_code[str(c.get("id") or "")] = code
        else:
            resolvido = _resolver_turma(
                c.get("portal_name") or c.get("official_name") or c.get("name"),
                aliases, codigos_ws, c.get("code"))
            if resolvido:
                class_id_to_code[str(c.get("id") or "")] = resolvido

    subs_por_class: dict[str, list[str]] = defaultdict(list)
    for cs in class_subjects:
        cid = str(cs.get("class_id") or "")
        sid = str(cs.get("subject_id") or "")
        if cid and sid:
            subs_por_class[cid].append(sid)
    subject_name = {str(s.get("id")): str(s.get("name") or "") for s in subjects}

    mapa: list[dict[str, Any]] = []
    if subjects and class_id_to_code and class_subjects:
        for cid, code in class_id_to_code.items():
            discs = discs_por_code.get(code) or []
            for sid in subs_por_class.get(cid, []):
                nome_s = subject_name.get(sid)
                if not nome_s:
                    continue
                disc = _match_disciplina(nome_s, discs)
                if disc:
                    mapa.append({"subject_id": sid, "subject_nome": nome_s,
                                 "turma_codigo": code, "disciplina": disc})
    if not mapa and subjects:
        # fallback sem class_subjects: casa pelo nome em todas as turmas
        for s in subjects:
            sid = str(s.get("id") or "")
            nome_s = str(s.get("name") or "")
            for code, discs in discs_por_code.items():
                disc = _match_disciplina(nome_s, discs)
                if disc:
                    mapa.append({"subject_id": sid, "subject_nome": nome_s,
                                 "turma_codigo": code, "disciplina": disc})
    # dedup
    vistos = set()
    saida = []
    for m in mapa:
        k = (m["subject_id"], m["turma_codigo"], m["disciplina"])
        if k in vistos:
            continue
        vistos.add(k)
        saida.append(m)
    return saida


def _extrair_notas_scores(scores: Any, mapa_subj: list[dict[str, Any]],
                          ws: dict[str, Any]) -> tuple[dict[tuple[str, str, int], list[dict]], list[str]]:
    avisos: list[str] = []
    if not isinstance(scores, dict):
        return {}, ["student_scores.json ausente/ilegível."]
    students = scores.get("students_data") or {}
    if not isinstance(students, dict):
        return {}, ["student_scores.json sem 'students_data'."]
    por_turma_disc: dict[tuple[str, str], list[str]] = defaultdict(list)
    for m in mapa_subj:
        key = (m["turma_codigo"], m["disciplina"])
        if m["subject_id"] not in por_turma_disc[key]:
            por_turma_disc[key].append(str(m["subject_id"]))
    resultado: dict[tuple[str, str, int], list[dict]] = {}
    turmas = {str(t.get("codigo") or ""): t for t in (ws.get("turmas") or [])}
    for (code, disc), sids in por_turma_disc.items():
        turma = turmas.get(code) or {}
        alunos_ws = [a for a in (turma.get("alunos") or []) if str(a.get("ra") or "").strip()]
        if not alunos_ws:
            continue
        for tri in (1, 2, 3):
            linhas = []
            tem_valor = False
            for a in alunos_ws:
                ra = str(a.get("ra") or "").strip()
                dados_ra = students.get(ra) or {}
                subs_ra = dados_ra.get("subjects") or {}
                valores = {}
                for sid in sids:
                    sub = subs_ra.get(str(sid)) or {}
                    bloco = sub.get(f"T{tri}") or {}
                    for n in (1, 2, 3):
                        v = bloco.get(f"N{n}")
                        if v is None and tri == 1:
                            v = sub.get(f"nm{n}")
                        if v is None:
                            v = sub.get(f"N{n}")
                        if v is not None and str(v).strip() != "":
                            try:
                                v = round(float(str(v).replace(",", ".")), 1)
                            except ValueError:
                                v = str(v)
                            valores[f"NM{n}"] = v
                            tem_valor = True
                linhas.append({
                    "ra": ra, "nome": str(a.get("nome") or dados_ra.get("name") or "").strip(),
                    "valores": valores,
                })
            if tem_valor:
                resultado[(code, disc, tri)] = linhas
    return resultado, avisos


def _extrair_recuperacoes_scores(scores: Any, mapa_subj: list[dict[str, Any]],
                                 ws: dict[str, Any]) -> tuple[dict[tuple[str, str, int], list[dict]], list[str]]:
    avisos: list[str] = []
    if not isinstance(scores, dict):
        return {}, ["student_scores.json ausente/ilegível (recuperações)."]
    students = scores.get("students_data") or {}
    if not isinstance(students, dict):
        return {}, ["student_scores.json sem 'students_data' (recuperações)."]
    por_turma_disc: dict[tuple[str, str], list[str]] = defaultdict(list)
    for m in mapa_subj:
        key = (m["turma_codigo"], m["disciplina"])
        if m["subject_id"] not in por_turma_disc[key]:
            por_turma_disc[key].append(str(m["subject_id"]))
    resultado: dict[tuple[str, str, int], list[dict]] = {}
    turmas = {str(t.get("codigo") or ""): t for t in (ws.get("turmas") or [])}
    for (code, disc), sids in por_turma_disc.items():
        turma = turmas.get(code) or {}
        alunos_ws = [a for a in (turma.get("alunos") or []) if str(a.get("ra") or "").strip()]
        if not alunos_ws:
            continue
        for tri in (1, 2, 3):
            linhas = []
            for a in alunos_ws:
                ra = str(a.get("ra") or "").strip()
                dados_ra = students.get(ra) or {}
                subs_ra = dados_ra.get("subjects") or {}
                melhor = None
                for sid in sids:
                    sub = subs_ra.get(str(sid)) or {}
                    bloco = sub.get(f"T{tri}") or {}
                    v = bloco.get("RPT")
                    if v is None or str(v).strip() == "":
                        continue
                    try:
                        n = round(float(str(v).replace(",", ".")), 2)
                    except (TypeError, ValueError):
                        continue
                    if n < 6.0 or n > 10.0:
                        continue
                    if melhor is None or n > melhor:
                        melhor = n
                if melhor is not None:
                    linhas.append({
                        "ra": ra,
                        "nome": str(a.get("nome") or dados_ra.get("name") or "").strip(),
                        "nota": melhor,
                    })
            if linhas:
                resultado[(code, disc, tri)] = linhas
    return resultado, avisos


def _importar_notas_db(db: dict[str, Any], ws: dict[str, Any]) -> dict[tuple[str, str, int], list[dict]]:
    """Fallback: usa student_grades (trimestre 1) quando não há student_scores."""
    grades = db.get("student_grades") or []
    if not grades:
        return {}
    codigos_ws = {str(t.get("codigo") or "") for t in (ws.get("turmas") or []) if t.get("codigo")}
    aliases = _aliases_turma(ws, db)
    resultado: dict[tuple[str, str, int], list[dict]] = {}
    for t in ws.get("turmas") or []:
        code = str(t.get("codigo") or "")
        discs = [str(d) for d in (t.get("disciplinas") or [])]
        for g in grades:
            code_g = _resolver_turma(g.get("class_name"), aliases, codigos_ws, "")
            if code_g != code:
                continue
            disc = _match_disciplina(g.get("subject"), discs)
            if not disc:
                continue
            try:
                tri = int(g.get("trimester") or 1)
            except (TypeError, ValueError):
                tri = 1
            if tri not in (1, 2, 3):
                continue
            nome_g = str(g.get("student_name") or "")
            alvo = None
            for a in t.get("alunos") or []:
                if _compact(a.get("nome")) == _compact(nome_g):
                    alvo = a
                    break
            if not alvo:
                continue
            valores = {}
            for n in (1, 2, 3):
                v = g.get(f"nm{n}")
                if v is not None and str(v).strip() != "":
                    try:
                        v = round(float(str(v).replace(",", ".")), 1)
                    except ValueError:
                        pass
                    valores[f"NM{n}"] = v
            if not valores:
                continue
            linhas = resultado.setdefault((code, disc, tri), [])
            exist = next((x for x in linhas if x["ra"] == str(alvo.get("ra"))), None)
            if exist:
                exist["valores"].update(valores)
            else:
                linhas.append({"ra": str(alvo.get("ra") or ""), "nome": str(alvo.get("nome") or ""),
                               "valores": valores})
    return resultado


def _importar_aulas(files: dict[str, Any], db: dict[str, Any], ws: dict[str, Any]):
    codigos_ws = {str(t.get("codigo") or "") for t in (ws.get("turmas") or []) if t.get("codigo")}
    aliases = _aliases_turma(ws, db)
    turmas = {str(t.get("codigo") or ""): t for t in (ws.get("turmas") or [])}
    disc_por_code = {code: [str(d) for d in (t.get("disciplinas") or [])]
                     for code, t in turmas.items()}
    brutos: list[dict[str, Any]] = []
    if files.get("aulas"):
        dados = _ler_json(files["aulas"])
        if isinstance(dados, dict):
            dados = dados.get("registros") or dados.get("aulas") or []
        if isinstance(dados, list):
            brutos = [d for d in dados if isinstance(d, dict)]
    if not brutos:
        for r in db.get("historico_aulas") or []:
            brutos.append({
                "dataAula": r.get("data_aula"), "horario": r.get("horario"),
                "turma": r.get("turma"), "componenteCurricular": r.get("disciplina"),
                "status": r.get("status"),
            })
    registros = []
    ignorados = 0
    for r in brutos:
        code = _resolver_turma(r.get("turma") or r.get("nome_turma_portal"),
                               aliases, codigos_ws, r.get("turma_codigo") or r.get("turma_id"))
        if not code:
            ignorados += 1
            continue
        discs = disc_por_code.get(code) or []
        disc_orig = r.get("componenteCurricular") or r.get("disciplina") or ""
        disc = _match_disciplina(disc_orig, discs) or str(disc_orig)
        horario = str(r.get("horario") or "").replace(" às ", " - ").strip()
        registros.append({
            "data": str(r.get("dataAula") or r.get("data_aula") or r.get("data") or "").strip(),
            "horario": horario,
            "turma_codigo": code,
            "nome_turma_portal": str(r.get("turma") or "").strip(),
            "disciplina": disc,
            "status": str(r.get("status") or "").strip(),
            "data_cadastro": str(r.get("data_cadastro") or "").strip(),
            "origem": "sysava",
        })
    return registros, ignorados


def _importar_frequencia(files: dict[str, Any], mapa_subj: list[dict[str, Any]],
                         db: dict[str, Any], ws: dict[str, Any]):
    dados = _ler_json(files.get("attendance")) if files.get("attendance") else None
    if not isinstance(dados, dict):
        return [], 0
    alunos_nome: dict[str, str] = {}
    for t in ws.get("turmas") or []:
        for a in t.get("alunos") or []:
            ra = str(a.get("ra") or "").strip()
            if ra:
                alunos_nome[ra] = str(a.get("nome") or "").strip()
    por_sid: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for m in mapa_subj:
        por_sid[str(m["subject_id"])].append(m)
    registros = []
    vistos = set()
    ignorados = 0
    for sid, por_data in dados.items():
        if not isinstance(por_data, dict):
            continue
        alvos = por_sid.get(str(sid))
        if not alvos:
            # frequência de disciplina não mapeada no workspace
            ignorados += 1
            continue
        for data_key, registros_ra in por_data.items():
            if not isinstance(registros_ra, dict):
                continue
            data_iso = str(data_key).strip()
            if "/" in data_iso:
                try:
                    dd, mm, aa = data_iso.split("/")
                    data_iso = f"{aa}-{mm.zfill(2)}-{dd.zfill(2)}"
                except Exception:
                    pass
            for ra_raw, status in registros_ra.items():
                ra_txt = str(ra_raw or "").strip()
                ra_dig = re.sub(r"\D", "", ra_txt)
                ra = ra_dig if len(ra_dig) >= 6 else ra_txt
                if not ra:
                    continue
                for m in alvos:
                    chave = (m["turma_codigo"], m["disciplina"], data_iso, ra)
                    if chave in vistos:
                        continue
                    vistos.add(chave)
                    registros.append({
                        "data": data_iso,
                        "ra": ra,
                        "nome": alunos_nome.get(ra, ""),
                        "status": str(status or "").strip(),
                        "turma_codigo": m["turma_codigo"],
                        "disciplina": m["disciplina"],
                        "subject_id": str(sid),
                        "origem": "sysava",
                    })
    return registros, ignorados


def _importar_grade(files: dict[str, Any], db: dict[str, Any], ws: dict[str, Any],
                    cfg: dict[str, Any]):
    codigos_ws = {str(t.get("codigo") or "") for t in (ws.get("turmas") or []) if t.get("codigo")}
    aliases = _aliases_turma(ws, db)
    turmas = {str(t.get("codigo") or ""): t for t in (ws.get("turmas") or [])}
    fonte = _ler_json(files.get("grade")) if files.get("grade") else None
    if not isinstance(fonte, dict) or not fonte:
        # fallback: weekly_schedule do SQLite
        fonte = {}
        for row in db.get("weekly_schedule") or []:
            nome_t = row.get("class_name")
            dia = row.get("day_of_week")
            slot = row.get("time_slot")
            comp = row.get("subject_name")
            if not (nome_t and dia and slot):
                continue
            fonte.setdefault(nome_t, {}).setdefault(dia, {})[slot] = comp

    cfg = json.loads(json.dumps(cfg))  # cópia profunda
    cfg.setdefault("rotulos", [])
    cfg.setdefault("turmas", {})
    horas_importadas: list[str] = []
    turmas_ok = 0
    slots_ok = 0
    for nome_t, dias in fonte.items():
        if not isinstance(dias, dict):
            continue
        code = _resolver_turma(nome_t, aliases, codigos_ws)
        if not code:
            continue
        discs = [str(d) for d in ((turmas.get(code) or {}).get("disciplinas") or [])]
        turma_cfg = cfg["turmas"].setdefault(code, {"nome": nome_t, "grade": {}})
        turma_cfg["nome"] = (turmas.get(code) or {}).get("nome_portal") or nome_t
        grade = turma_cfg.setdefault("grade", {})
        config_horas = dias.get("config_horarios") or dias.get("horarios")
        if isinstance(config_horas, list):
            for h in config_horas:
                h = str(h).strip()
                if h and h not in horas_importadas:
                    horas_importadas.append(h)
        importou_turma = False
        for dia, slots in dias.items():
            if dia in ("config_horarios", "horarios") or not isinstance(slots, dict):
                continue
            dia_norm = next((d for d in gh.DIAS if _norm_txt(d) == _norm_txt(dia)), None)
            if not dia_norm:
                continue
            dia_grade = grade.setdefault(dia_norm, {})
            for slot, rotulo in slots.items():
                slot = str(slot).strip()
                if not slot:
                    continue
                rotulo = str(rotulo or "").strip()
                cel = dia_grade.get(slot)
                if not isinstance(cel, dict):
                    cel = {"rotulo": "", "disciplina": ""}
                cel["rotulo"] = rotulo
                disc = _match_disciplina(rotulo, discs) or _match_por_sigla(rotulo, discs)
                if disc:
                    cel["disciplina"] = disc
                elif not str(cel.get("disciplina") or "").strip():
                    cel["disciplina"] = ""
                dia_grade[slot] = cel
                if rotulo:
                    slots_ok += 1
                    importou_turma = True
                if rotulo and not any(str(r.get("nome")) == rotulo for r in cfg["rotulos"]):
                    cfg["rotulos"].append({"nome": rotulo, "tipo": gh.inferir_tipo_disciplina(rotulo)})
        if importou_turma:
            turmas_ok += 1

    horas_atuais = [str(h) for h in (cfg.get("horarios") or gh.HORARIOS_PADRAO)]
    novas_horas = []
    for h in horas_atuais + horas_importadas:
        if h and h not in novas_horas:
            novas_horas.append(h)
    if horas_importadas:
        # preserva a ordem do SysAva primeiro
        ordem = []
        for h in horas_importadas + novas_horas:
            if h and h not in ordem:
                ordem.append(h)
        cfg["horarios"] = ordem
    # garante células para todos os horários/dias em todas as turmas configuradas
    for code, tc in (cfg.get("turmas") or {}).items():
        grade = tc.setdefault("grade", {})
        for dia in gh.DIAS:
            dg = grade.setdefault(dia, {})
            for h in cfg["horarios"]:
                dg.setdefault(h, {"rotulo": "", "disciplina": ""})
    return cfg, {"turmas": turmas_ok, "slots": slots_ok,
                 "rotulos": len(cfg.get("rotulos") or []),
                 "horarios": len(cfg.get("horarios") or [])}


def importar(workspace: dict[str, Any], origem: Any, *,
             aplicar: bool = True,
             partes: dict[str, bool] | None = None) -> dict[str, Any]:
    """Importa dados do SysAva para o workspace (retorno traz contagens/avisos)."""
    partes = {"notas": True, "frequencia": True, "aulas": True, "grade": True, **(partes or {})}
    wid = str(workspace.get("id") or "")
    if not wid:
        raise ValueError("Workspace sem id.")
    loc = localizar_arquivos(origem)
    try:
        files = loc["arquivos"]
        db = _info_db(files.get("db"))
        avisos: list[str] = []
        resumo: dict[str, Any] = {"ok": True, "origem": str(origem) if not isinstance(origem, (bytes, bytearray)) else "upload.zip",
                                  "arquivos": {k: (v.name if v else "") for k, v in files.items()},
                                  "partes": {}}
        mapa_subj = _mapa_subjects(workspace, db)
        if not mapa_subj:
            avisos.append("Não foi possível mapear disciplinas do SysAva para o workspace (SQLite subjects/classes ausente ou nomes diferentes).")

        # -------- Notas --------
        if partes.get("notas"):
            scores_data = _ler_json(files.get("scores"))
            notas, av = _extrair_notas_scores(scores_data, mapa_subj, workspace)
            avisos.extend(av)
            if not notas and db.get("student_grades"):
                notas = _importar_notas_db(db, workspace)
            recup, av_rec = _extrair_recuperacoes_scores(scores_data, mapa_subj, workspace)
            avisos.extend(av_rec)
            n_keys = len(notas)
            n_alunos = len({r["ra"] for rows in notas.values() for r in rows})
            n_recup = sum(len(v) for v in recup.values())
            if aplicar and notas:
                for (code, disc, tri), rows in notas.items():
                    nl_store.salvar_notas_local(wid, code, disc, tri, rows, ["NM1", "NM2", "NM3"])
            if aplicar and recup:
                for (code, disc, tri), rows_r in recup.items():
                    existente = rec_store.obter_recuperacao_local(wid, code, disc, tri) or {}
                    por_ra = {
                        str(r.get("ra")): dict(r)
                        for r in (existente.get("rows") or [])
                        if str(r.get("ra") or "").strip()
                    }
                    for r in rows_r:
                        ra = str(r.get("ra") or "").strip()
                        if not ra:
                            continue
                        atual = str((por_ra.get(ra) or {}).get("nota") or "").strip()
                        if not atual:
                            por_ra[ra] = {
                                "ra": ra, "nome": r.get("nome") or "",
                                "nota": str(r.get("nota")),
                            }
                    rec_store.salvar_recuperacao_local(wid, code, disc, tri, list(por_ra.values()))
            resumo["partes"]["notas"] = {
                "turma_disciplina_trimestre": n_keys,
                "turmas": len({k[0] for k in notas}),
                "disciplinas": len({(k[0], k[1]) for k in notas}),
                "trimestres": len({k[2] for k in notas}),
                "alunos": n_alunos,
                "recuperacoes": n_recup,
            }

        # -------- Frequência --------
        if partes.get("frequencia"):
            freq, ign_f = _importar_frequencia(files, mapa_subj, db, workspace)
            if ign_f:
                avisos.append(f"Frequência: {ign_f} subject_id(s) sem correspondência no workspace foram ignorados.")
            if aplicar:
                ds_store.salvar_frequencia(wid, freq, {"origem": resumo["origem"], "arquivo": resumo["arquivos"].get("attendance")})
            resumo["partes"]["frequencia"] = {
                "registros": len(freq),
                "turmas": len({r["turma_codigo"] for r in freq}),
                "disciplinas": len({(r["turma_codigo"], r["disciplina"]) for r in freq}),
                "alunos": len({r["ra"] for r in freq}),
                "datas": len({r["data"] for r in freq}),
            }

        # -------- Aulas --------
        if partes.get("aulas"):
            aulas, ign_a = _importar_aulas(files, db, workspace)
            if ign_a:
                avisos.append(f"Aulas: {ign_a} registro(s) de turma não mapeada ignorado(s).")
            existentes = (wdata.carregar_aulas_registradas(wid).get("registros") or []) if aplicar else []
            vistos = {(str(r.get("data")), str(r.get("horario")), str(r.get("turma_codigo")),
                       str(r.get("disciplina")), str(r.get("status"))) for r in existentes}
            novos = []
            for r in aulas:
                k = (r["data"], r["horario"], r["turma_codigo"], r["disciplina"], r["status"])
                if k in vistos:
                    continue
                vistos.add(k)
                novos.append(r)
            if aplicar:
                todos = existentes + novos
                wdata.salvar_aulas_registradas(
                    wid, todos,
                    meta={"fonte": "sysava", "importado_em": __import__("datetime").datetime.now().isoformat(timespec="seconds")})
            resumo["partes"]["aulas"] = {
                "encontradas": len(aulas), "novas": len(novos),
                "total": len(existentes) + len(novos) if aplicar else len(novos),
                "turmas": len({r["turma_codigo"] for r in aulas}),
            }

        # -------- Grade --------
        if partes.get("grade"):
            cfg = gh.carregar_config(wid, workspace)
            cfg_novo, grade_info = _importar_grade(files, db, workspace, cfg)
            if aplicar and grade_info.get("slots"):
                gh.salvar_config(wid, cfg_novo)
            resumo["partes"]["grade"] = grade_info

        resumo["avisos"] = avisos
        resumo["aplicado"] = bool(aplicar)
        if aplicar:
            ds_store.salvar_importacao_meta(wid, {
                "origem": resumo["origem"], "arquivos": resumo["arquivos"],
                "partes": resumo["partes"], "avisos": avisos,
            })
        return resumo
    finally:
        tmp = loc.get("tmp")
        if tmp is not None:
            try:
                tmp.cleanup()
            except Exception:
                pass
