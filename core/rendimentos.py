# -*- coding: utf-8 -*-
"""Leitura das fichas de rendimento (PDF iSeduc) e geração da página
`rendimento_situacao` (mesmo layout funcional do SysAva, adaptado ao workspace).
"""
from __future__ import annotations

import datetime
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

import pdfplumber

COLS = ["NM1", "NM2", "NM3", "T1_MT", "RPT1", "T1_MTF",
        "NM1_2", "NM2_2", "NM3_2", "T2_MT", "RPT2", "T2_MTF",
        "NM1_3", "NM2_3", "NM3_3", "T3_MT", "RPT3", "T3_MTF",
        "A1MTF", "A2MTF", "A3MTF", "MA", "PF", "MAF", "RCF", "TGF", "RF"]
RF_LIKE = {"CUR", "AP", "RE", "DE", "FA", "AB", "TR", "CA", "TT", "TO", "PP", "N/D"}
ALPHA = re.compile(r"[A-Za-z\u00C0-\u00fa]")


def norm(s: Any) -> str:
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.upper().split())


def to_nota(t: Any) -> float | None:
    t = (str(t) if t is not None else "").strip().replace(",", ".")
    if re.fullmatch(r"\d+(\.\d+)?", t):
        try:
            return float(t)
        except ValueError:
            return None
    return None


def cluster_rows(words: list[dict[str, Any]], tol: float = 5.0) -> list[list[dict[str, Any]]]:
    ws = sorted(words, key=lambda w: (round(w["top"], 1), w["x0"]))
    rows, cur, ref = [], [], None
    for w in ws:
        if ref is None or (w["top"] - ref) <= tol:
            if ref is None:
                ref = w["top"]
            cur.append(w)
        else:
            rows.append(cur)
            cur = [w]
            ref = w["top"]
    if cur:
        rows.append(cur)
    return rows


def parse_pdf(path: str | Path) -> list[dict[str, Any]]:
    """Lê a ficha de rendimento do iSeduc (layout 27 colunas por coordenadas)."""
    with pdfplumber.open(str(path)) as pdf:
        words = pdf.pages[0].extract_words()
    nm1 = [w for w in words if w["text"] == "NM1"]
    if not nm1:
        return []
    htop = Counter(round(w["top"]) for w in nm1).most_common(1)[0][0]
    hdr = sorted([w for w in words if abs(w["top"] - htop) < 3], key=lambda w: w["x0"])
    centers = [((w["x0"] + w["x1"]) / 2.0) for w in hdr[:len(COLS)]]
    alunos: list[dict[str, Any]] = []
    for ws in cluster_rows(words):
        ws = sorted(ws, key=lambda w: w["x0"])
        texts = [w["text"] for w in ws]
        first = ws[0]
        if not (re.fullmatch(r"\d+", first["text"]) and first["x0"] < 90):
            continue
        nome_parts = [w["text"] for w in ws
                      if w["x0"] < 200 and ALPHA.search(w["text"])
                      and w["text"].upper() not in ("Nº", "N°", "ESTUDANTE")]
        nome = " ".join(nome_parts).strip()
        if not nome:
            continue
        vals: dict[str, float | None] = {c: None for c in COLS}
        for w in ws:
            if w["x0"] < 200:
                continue
            n = to_nota(w["text"])
            if n is None:
                continue
            cx = (w["x0"] + w["x1"]) / 2.0
            best_i, best_d = None, 1e9
            for i, cc in enumerate(centers):
                d = abs(cx - cc)
                if d < best_d:
                    best_d, best_i = d, i
            if best_i is not None and best_d < 11:
                vals[COLS[best_i]] = n
        rf = ""
        for t in reversed(texts):
            if t.upper() in RF_LIKE:
                rf = t.upper()
                break
        alunos.append({
            "nome": nome, "ra": None,
            "T1": {"NM1": vals["NM1"], "NM2": vals["NM2"], "NM3": vals["NM3"],
                   "MT": vals["T1_MT"], "RPT": vals["RPT1"], "MTF": vals["T1_MTF"]},
            "T2": {"NM1": vals["NM1_2"], "NM2": vals["NM2_2"], "NM3": vals["NM3_2"],
                   "MT": vals["T2_MT"], "RPT": vals["RPT2"], "MTF": vals["T2_MTF"]},
            "T3": {"NM1": vals["NM1_3"], "NM2": vals["NM2_3"], "NM3": vals["NM3_3"],
                   "MT": vals["T3_MT"], "RPT": vals["RPT3"], "MTF": vals["T3_MTF"]},
            "MA": vals["MA"], "MAF": vals["MAF"], "TGF": vals["TGF"], "RF": rf,
        })
    return alunos


def parse_name(fname: str | Path) -> tuple[str, str]:
    base = re.sub(r"\.pdf$", "", Path(fname).name, flags=re.I)
    parts = base.split("_")
    turma = parts[0]
    disc = parts[1] if len(parts) > 1 else base
    disc = re.sub(r"_?errata$", "", disc, flags=re.I).strip()
    return turma, disc


def _sanitize(name: str) -> str:
    name = re.sub(r'[\\/:*?"<>|]', "-", str(name or ""))
    return re.sub(r"\s+", " ", name).strip()


def mapa_ra_do_workspace(workspace: dict[str, Any]) -> dict[str, str]:
    mapa: dict[str, str] = {}
    for t in workspace.get("turmas") or []:
        for a in t.get("alunos") or []:
            ra = str(a.get("ra") or "").strip()
            nome = norm(a.get("nome"))
            if ra and nome and nome not in mapa:
                mapa[nome] = ra
    return mapa


def _achar_ra(nome: str, mapa: dict[str, str]) -> str | None:
    n = norm(nome)
    if n in mapa:
        return mapa[n]
    # fallback: correspondência parcial única (nomes com pequenas diferenças)
    if len(n) < 8:
        return None
    achados = [ra for nome_m, ra in mapa.items() if n in nome_m or nome_m in n]
    if len(achados) == 1:
        return achados[0]
    return None


def _turma_code(workspace: dict[str, Any], turma_nome: str) -> str:
    alvo = norm(turma_nome)
    for t in workspace.get("turmas") or []:
        code = str(t.get("codigo") or "")
        if norm(t.get("nome_portal")) == alvo or norm(t.get("nome")) == alvo:
            return code
        if code and code in str(turma_nome):
            return code
    return ""


def build_consolidado(workspace: dict[str, Any], pasta: str | Path) -> dict[str, Any]:
    pasta = Path(pasta)
    mapa_ra = mapa_ra_do_workspace(workspace)
    meta: dict[str, Any] = {}
    meta_arq = pasta / "fichas_meta.json"
    if meta_arq.exists():
        try:
            meta = json.loads(meta_arq.read_text(encoding="utf-8"))
        except Exception:
            meta = {}
    if isinstance(meta.get("fichas"), dict):
        meta = meta["fichas"]
    data: dict[str, Any] = {
        "gerado_em": datetime.datetime.now().isoformat(timespec="seconds"),
        "workspace": workspace.get("nome") or workspace.get("id"),
        "turmas": {},
    }
    pdfs = sorted(pasta.glob("*.pdf"))
    for f in pdfs:
        info = meta.get(f.name) if isinstance(meta.get(f.name), dict) else {}
        if info:
            turma = str(info.get("turma_nome") or info.get("turma") or info.get("turma_codigo") or "")
            disc = str(info.get("disciplina") or "")
        else:
            turma, disc = parse_name(f)
        code = str(info.get("turma_codigo") or "") or _turma_code(workspace, turma)
        if not turma:
            turma = code or "Turma"
        if not disc:
            disc = f.stem
        alunos = parse_pdf(f)
        if not alunos:
            continue
        for a in alunos:
            ra = _achar_ra(a.get("nome") or "", mapa_ra)
            a["ra"] = ra
            a["st"] = "Normal"
            a["bl"] = False
        t = data["turmas"].setdefault(turma, {"code": code, "disciplinas": {}})
        if code and not t.get("code"):
            t["code"] = code
        t["disciplinas"][disc] = {"arquivo": f.name, "alunos": alunos}
    return data


HTML_TMPL = r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>prof_iseduc - Situacao das Turmas</title>
<style>
:root{--verde:#16a34a;--verde-bg:#dcfce7;--amarelo:#ca8a04;--amarelo-bg:#fef9c3;--vermelho:#dc2626;--vermelho-bg:#fee2e2;--cinza:#9ca3af;--cinza-bg:#f3f4f6;--azul:#1e40af;--azul-bg:#dbeafe;--linha:#e5e7eb;}
*{box-sizing:border-box}
body{margin:0;font-family:'Segoe UI',system-ui,Arial,sans-serif;color:#111827;background:#f8fafc}
header{background:linear-gradient(90deg,#1e3a8a,#1d4ed8);color:#fff;padding:18px 26px}
header h1{margin:0;font-size:20px;font-weight:700}
header p{margin:4px 0 0;font-size:12.5px;opacity:.85}
.wrap{max-width:1280px;margin:0 auto;padding:20px 26px 60px}
.controls{display:flex;flex-wrap:wrap;gap:12px;align-items:center;background:#fff;border:1px solid var(--linha);border-radius:12px;padding:14px 16px;box-shadow:0 1px 2px rgba(0,0,0,.04);margin-bottom:18px}
.controls label{font-size:12.5px;font-weight:600;color:#374151}
.controls select,.controls input{font-size:13.5px;padding:7px 10px;border:1px solid #cbd5e1;border-radius:8px;background:#fff;color:#111}
.controls input{min-width:200px}
.seg{display:flex;border:1px solid #cbd5e1;border-radius:8px;overflow:hidden;flex-wrap:wrap}
.seg button{border:0;background:#fff;padding:8px 15px;font-size:13.5px;cursor:pointer;color:#334155}
.seg button.active{background:var(--azul);color:#fff;font-weight:600}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:18px}
.kpi{background:#fff;border:1px solid var(--linha);border-radius:12px;padding:14px 16px;box-shadow:0 1px 2px rgba(0,0,0,.04)}
.kpi .k{font-size:11.5px;text-transform:uppercase;letter-spacing:.4px;color:#64748b;font-weight:700}
.kpi .v{font-size:24px;font-weight:800;margin-top:6px}
.kpi.verde .v{color:var(--verde)} .kpi.amarelo .v{color:var(--amarelo)} .kpi.vermelho .v{color:var(--vermelho)} .kpi.azul .v{color:var(--azul)}
.card{background:#fff;border:1px solid var(--linha);border-radius:12px;box-shadow:0 1px 2px rgba(0,0,0,.04);margin-bottom:20px;overflow:hidden}
.card h2{font-size:15px;margin:0;padding:14px 16px;border-bottom:1px solid var(--linha);background:#f9fbfd;color:#1f2937}
.card .sub{font-size:12px;color:#64748b;font-weight:400;margin-left:8px}
.tbl-wrap{overflow:auto;max-height:70vh}
table{border-collapse:separate;border-spacing:0;width:100%;font-size:13px}
th,td{padding:7px 9px;border-bottom:1px solid var(--linha);text-align:center;white-space:nowrap}
th{position:sticky;top:0;background:#f1f5f9;color:#334155;font-weight:700;font-size:11.5px;text-transform:uppercase;letter-spacing:.3px;z-index:2}
td.nome,th.nome{text-align:left;position:sticky;left:0;background:#fff;z-index:1;min-width:230px;max-width:230px;white-space:normal}
th.nome{z-index:3;background:#f1f5f9}
tr:hover td{background:#f8fafc} tr:hover td.nome{background:#f8fafc}
.cell{display:inline-block;min-width:46px;padding:4px 8px;border-radius:7px;font-weight:700;font-variant-numeric:tabular-nums}
.g{background:var(--verde-bg);color:var(--verde)} .y{background:var(--amarelo-bg);color:#a16207} .r{background:var(--vermelho-bg);color:var(--vermelho)} .n{background:var(--cinza-bg);color:var(--cinza);font-weight:600}
.dim{color:#94a3b8;font-size:11px}
.nm{display:block;font-size:10px;color:#94a3b8;font-weight:600;margin-top:2px;letter-spacing:.2px}
.rpt{display:block;font-size:10px;color:#0e7490;font-weight:800;margin-top:1px}
.rptmark{font-size:10px;color:#0e7490;margin-left:2px;font-weight:800}
.legend{display:flex;gap:16px;flex-wrap:wrap;font-size:12px;color:#475569;padding:10px 16px;border-top:1px solid var(--linha);background:#fafbfc}
.legend span{display:inline-flex;align-items:center;gap:6px}
.dot{width:11px;height:11px;border-radius:50%;display:inline-block}
.risco td.nome{box-shadow: inset 3px 0 0 var(--vermelho)}
.foot{font-size:11.5px;color:#94a3b8;text-align:center;margin-top:10px}
</style></head>
<body>
<header><h1>prof_iseduc &middot; Situa&ccedil;&atilde;o das Turmas</h1><p>Fichas de rendimento (portal iSeduc) &mdash; verde &ge; 6,0 &middot; amarelo 4,0&ndash;5,9 &middot; vermelho &lt; 4,0</p></header>
<div class="wrap">
  <div class="controls">
    <div class="seg" id="segTurma"></div>
    <label>Disciplina <select id="selDisc"></select></label>
    <label>Buscar aluno <input id="txtBusca" type="text" placeholder="nome ou RA..."></label>
  </div>
  <div class="kpis" id="kpis"></div>
  <div class="card">
    <h2>Vis&atilde;o geral &mdash; alunos &times; disciplinas <span class="sub">(nota final de cada disciplina; clique no cabe&ccedil;alho p/ detalhar)</span></h2>
    <div class="tbl-wrap"><table id="tblMatriz"></table></div>
    <div class="legend">
      <span><span class="dot" style="background:var(--verde)"></span> Aprovado (&ge;6)</span>
      <span><span class="dot" style="background:var(--amarelo)"></span> Alerta (4&ndash;5,9)</span>
      <span><span class="dot" style="background:var(--vermelho)"></span> Cr&iacute;tico (&lt;4)</span>
      <span><span class="dot" style="background:var(--cinza)"></span> Sem nota</span>
    </div>
  </div>
  <div class="card">
    <h2 id="detTitle">Detalhe por disciplina</h2>
    <div class="tbl-wrap"><table id="tblDetalhe"></table></div>
    <div class="legend"><span>NM = notas mensais; MTF = m&eacute;dia trimestral final; MAF = m&eacute;dia anual final</span></div>
  </div>
  <div class="card">
    <h2 id="apvTitle">&#9989; Aprovados</h2>
    <div class="tbl-wrap"><table id="tblAprov"></table></div>
    <div class="legend"><span>Aprovado = todas as disciplinas avaliadas &ge; 6,0 (m&eacute;dia final).</span></div>
  </div>
  <div class="card">
    <h2 id="penTitle">&#9888;&#65039; Pendentes</h2>
    <div class="tbl-wrap"><table id="tblPend"></table></div>
    <div class="legend"><span>Pendente = alguma disciplina &lt; 6,0 ou sem nota (mostra as pend&ecirc;ncias).</span></div>
  </div>
  <div class="card">
    <h2 id="recTitle">Recupera&ccedil;&otilde;es (RPT)</h2>
    <div class="tbl-wrap"><table id="tblRec"></table></div>
    <div class="legend"><span><b>&#8635;</b> = trimestre com recupera&ccedil;&atilde;o; <b>RPT</b> substitui a MT no c&aacute;lculo (verde &ge;6)</span></div>
  </div>
  <div class="foot" id="foot"></div>
</div>
<script>
const DATA = __PAYLOAD__;
const turmas = Object.keys(DATA.turmas || {});
let turmaSel = turmas[0] || "", discSel = "__ALL__", busca = "";
function notaCor(n){ if(n===null||n===undefined||isNaN(n)) return "n"; if(n>=6) return "g"; if(n>=4) return "y"; return "r"; }
function fmt(n){ return (n===null||n===undefined||isNaN(n))? "\u2014" : Number(n).toFixed(1).replace(".",","); }
function overall(a){ if(a.MAF!==null&&a.MAF!==undefined) return a.MAF;
  const m=[a.T1.MTF,a.T2.MTF,a.T3.MTF].filter(x=>x!==null&&x!==undefined);
  return m.length? m.reduce((x,y)=>x+y,0)/m.length : null; }
const ABREV={"FUNDAMENTOS DE UI-UX":"UI/UX","INTRODU\u00c7\u00c3O AO ECOSSISTEMA DEVops":"DevOps","INTELIG\u00caNCIA ARTIFICIAL":"I.A.","INTELIGENCIA ARTIFICIAL":"I.A.","MENTORIAS TEC II":"Mentorias","PENSAMENTO COMPUTACIONAL II":"P.C. II","PROGRAMA\u00c7\u00c3O ESTRUTURADA":"Prog. Estr.","PROGRAMA\u00c7\u00c3O ORIENTADA \u00c0 OBJETOS - POO":"POO","PROGRAMA\u00c7\u00c3O WEB FRONT-END":"Web FE","PROGRAMA\u00c7\u00c3O WEB BACK-END":"Web BE","PROGRAMA\u00c7\u00c3O PARA DISPOSITIVOS M\u00d3VEIS":"Mobile","L\u00d3GICA DE PROGRAMA\u00c7\u00c3O":"L\u00f3gica","MANUTEN\u00c7\u00c3O DE SISTEMAS":"Manut.","TESTE DE SISTEMAS E SEGURAN\u00c7A DE DADOS":"Testes","INTERNET DAS COISAS \u2013 IOT":"IoT","ORIENTA\u00c7\u00c3O PROFISSIONAL E EMPREENDEDORISMO":"Orient."};
function abrevia(d){ return ABREV[d] || (d.length>12 ? d.slice(0,11)+"\u2026" : d); }
function turma(){ return (DATA.turmas||{})[turmaSel] || {disciplinas:{}}; }
function discs(){ return Object.keys(turma().disciplinas||{}); }
function alunosOf(d){ return (turma().disciplinas[d]||{}).alunos || []; }
function alunosBase(){ const ds=discs(); return ds.length ? alunosOf(ds[0]).map(a=>a.nome) : []; }
function matchBusca(nome,ra){ if(!busca) return true; const q=busca.toLowerCase(); return (nome||"").toLowerCase().includes(q)||String(ra||"").includes(q); }
function renderControls(){
  const seg=document.getElementById("segTurma"); seg.innerHTML="";
  turmas.forEach(t=>{ const b=document.createElement("button"); b.textContent=t.includes("I-A")?"Turma I-A":(t.includes("I-B")?"Turma I-B":(t.length>28?t.slice(0,26)+"\u2026":t)); b.title=t; b.className=(t===turmaSel?"active":""); b.onclick=()=>{turmaSel=t;discSel="__ALL__";render();}; seg.appendChild(b); });
  const sd=document.getElementById("selDisc"); sd.innerHTML="";
  const oa=document.createElement("option"); oa.value="__ALL__"; oa.textContent="Todas as disciplinas"; sd.appendChild(oa);
  discs().forEach(d=>{ const o=document.createElement("option"); o.value=d; o.textContent=d; sd.appendChild(o); });
  sd.value=discSel; sd.onchange=()=>{discSel=sd.value;render();};
}
function alunosUnicos(ds){
  const mapa=new Map();
  ds.forEach(d=>alunosOf(d).forEach(a=>{
    const key=a.ra||a.nome;
    if(!mapa.has(key)) mapa.set(key,{nome:a.nome,ra:a.ra,notas:[]});
    const o=overall(a); if(o!==null) mapa.get(key).notas.push(o);
  }));
  return [...mapa.values()];
}
function renderKPIs(){
  const box=document.getElementById("kpis"); box.innerHTML="";
  const ds=discSel==="__ALL__"?discs():[discSel];
  const alunos=alunosUnicos(ds).filter(a=>matchBusca(a.nome,a.ra));
  const total=alunos.length;
  let vals=[],verdes=0,amarelos=0,vermelhos=0,aprov=0;
  alunos.forEach(a=>{
    if(!a.notas.length) return;
    const media=a.notas.reduce((x,y)=>x+y,0)/a.notas.length;
    vals.push(media);
    if(media>=6){verdes++;}else if(media>=4){amarelos++;}else{vermelhos++;}
    if(a.notas.every(n=>n>=6)) aprov++;
  });
  const media=vals.length?vals.reduce((a,b)=>a+b,0)/vals.length:null;
  const pct=n=>total?Math.round(100*n/total)+"%":"\u2014";
  const cards=[["azul","Alunos",total],["azul","M\u00e9dia geral",fmt(media)],["verde","Verde (\u22656)",verdes+" \u00b7 "+pct(verdes)],["amarelo","Amarelo (4\u20135,9)",amarelos+" \u00b7 "+pct(amarelos)],["vermelho","Vermelho (<4)",vermelhos+" \u00b7 "+pct(vermelhos)],["azul","Aprova\u00e7\u00e3o",pct(aprov)]];
  cards.forEach(([c,k,v])=>{ const d=document.createElement("div"); d.className="kpi "+c; d.innerHTML='<div class="k">'+k+'</div><div class="v">'+v+'</div>'; box.appendChild(d); });
}
function renderMatriz(){
  const dss=discs(); const tbl=document.getElementById("tblMatriz"); tbl.innerHTML="";
  const thead=document.createElement("thead"); const hr=document.createElement("tr");
  const thN=document.createElement("th"); thN.className="nome"; thN.textContent="Aluno"; hr.appendChild(thN);
  dss.forEach(d=>{ const th=document.createElement("th"); th.textContent=abrevia(d); th.title=d; th.style.cursor="pointer"; th.onclick=()=>{discSel=d;render();}; hr.appendChild(th); });
  const thS=document.createElement("th"); thS.textContent="SITUA\u00c7\u00c3O"; hr.appendChild(thS);
  thead.appendChild(hr); tbl.appendChild(thead);
  const tb=document.createElement("tbody");
  const porNome={}; dss.forEach(d=>alunosOf(d).forEach(a=>{(porNome[a.nome]=porNome[a.nome]||{})[d]=a;}));
  alunosBase().forEach(nome=>{
    const any=porNome[nome]||{}; const fa=Object.values(any)[0];
    if(!matchBusca(nome,fa?fa.ra:null))return;
    const tr=document.createElement("tr"); const tdN=document.createElement("td"); tdN.className="nome";
    tdN.innerHTML=nome+(fa&&fa.ra?'<span class="dim"> \u00b7 RA '+fa.ra+'</span>':""); tr.appendChild(tdN);
    let soma=0,cnt=0,critico=false;
    dss.forEach(d=>{ const a=(porNome[nome]||{})[d]; const o=a?overall(a):null; const hasRpt=!!(a&&(a.T1.RPT!=null||a.T2.RPT!=null||a.T3.RPT!=null)); const td=document.createElement("td"); td.innerHTML='<span class="cell '+notaCor(o)+'">'+fmt(o)+'</span>'+(hasRpt?'<span class="rptmark">\u21bb</span>':""); if(o!==null){soma+=o;cnt++; if(o<4)critico=true;} tr.appendChild(td); });
    const media=cnt?soma/cnt:null; const tdS=document.createElement("td"); tdS.innerHTML='<span class="cell '+notaCor(media)+'">'+fmt(media)+'</span>'; tr.appendChild(tdS);
    if(critico)tr.classList.add("risco"); tb.appendChild(tr);
  });
  tbl.appendChild(tb);
}
function triCell(t){ const nms=[t.NM1,t.NM2,t.NM3].map(fmt).join(" / "); let extra=""; if(t.RPT!==null&&t.RPT!==undefined){ extra='<span class="rpt">\u21bb RPT '+fmt(t.RPT)+'</span>'; } const tip='MT '+fmt(t.MT)+' \u00b7 RPT '+fmt(t.RPT)+' \u00b7 MTF '+fmt(t.MTF); return '<span class="cell '+notaCor(t.MTF)+'" title="'+tip+'">'+fmt(t.MTF)+'</span><span class="nm">'+nms+'</span>'+extra; }
function renderDetalhe(){
  const tbl=document.getElementById("tblDetalhe"); tbl.innerHTML=""; const title=document.getElementById("detTitle");
  if(discSel==="__ALL__"){ title.innerHTML='Detalhe por disciplina <span class="sub">(selecione uma disciplina)</span>'; return; }
  title.innerHTML='Detalhe &mdash; '+discSel+' <span class="sub">'+turmaSel+'</span>';
  const alunos=alunosOf(discSel);
  const thead=document.createElement("thead"); const r1=document.createElement("tr");
  const thN=document.createElement("th"); thN.className="nome"; thN.rowSpan=2; thN.textContent="Aluno"; r1.appendChild(thN);
  ["1\u00ba TRIMESTRE","2\u00ba TRIMESTRE","3\u00ba TRIMESTRE"].forEach(t=>{const th=document.createElement("th");th.textContent=t;r1.appendChild(th);});
  const thA=document.createElement("th"); thA.rowSpan=2; thA.textContent="MAF"; r1.appendChild(thA);
  const thR=document.createElement("th"); thR.rowSpan=2; thR.textContent="SIT."; r1.appendChild(thR);
  thead.appendChild(r1); tbl.appendChild(thead);
  const tb=document.createElement("tbody");
  alunos.forEach(a=>{ if(!matchBusca(a.nome,a.ra))return; const tr=document.createElement("tr");
    const tdN=document.createElement("td"); tdN.className="nome"; tdN.innerHTML=a.nome+(a.ra?'<span class="dim"> \u00b7 RA '+a.ra+'</span>':""); tr.appendChild(tdN);
    tr.insertAdjacentHTML("beforeend","<td>"+triCell(a.T1)+"</td><td>"+triCell(a.T2)+"</td><td>"+triCell(a.T3)+"</td>");
    const o=overall(a);
    tr.insertAdjacentHTML("beforeend",'<td><span class="cell '+notaCor(a.MAF)+'">'+fmt(a.MAF)+'</span></td>');
    tr.insertAdjacentHTML("beforeend",'<td><span class="cell '+notaCor(o)+'">'+fmt(o)+'</span></td>');
    if(o!==null&&o<4)tr.classList.add("risco"); tb.appendChild(tr);
  });
  tbl.appendChild(tb);
}
function renderRecuperacoes(){
  const tbl=document.getElementById("tblRec"); tbl.innerHTML="";
  const title=document.getElementById("recTitle");
  const ds=discSel==="__ALL__"?discs():[discSel];
  if(discSel==="__ALL__"){ title.innerHTML='Recupera&ccedil;&otilde;es (RPT) <span class="sub">(todas as disciplinas de '+turmaSel+')</span>'; }
  else { title.innerHTML='Recupera&ccedil;&otilde;es (RPT) <span class="sub">'+discSel+'</span>'; }
  const rows=[];
  ds.forEach(d=>alunosOf(d).forEach(a=>{
    if(!matchBusca(a.nome,a.ra))return;
    ["T1","T2","T3"].forEach((t,i)=>{
      const x=a[t];
      if(x.RPT!==null&&x.RPT!==undefined){ rows.push([a.nome,a.ra,d,(i+1)+"\u00ba",x.MT,x.RPT,x.MTF]); }
    });
  }));
  const thead=document.createElement("thead"); thead.innerHTML='<tr><th class="nome">Aluno</th><th>Trim.</th>'+(discSel==="__ALL__"?'<th>Disciplina</th>':'')+'<th>MT (antes)</th><th>RPT</th><th>MTF (final)</th></tr>';
  tbl.appendChild(thead);
  const tb=document.createElement("tbody");
  if(!rows.length){ const tr=document.createElement("tr"); const td=document.createElement("td"); td.colSpan=discSel==="__ALL__"?6:5; td.className="dim"; td.textContent="Nenhuma recupera\u00e7\u00e3o para o filtro atual."; td.style.textAlign="center"; td.style.padding="14px"; tr.appendChild(td); tb.appendChild(tr); }
  rows.forEach(([nome,ra,d,trim,mt,rpt,mtf])=>{ const tr=document.createElement("tr");
    const tdN=document.createElement("td"); tdN.className="nome"; tdN.innerHTML=nome+(ra?'<span class="dim"> \u00b7 RA '+ra+'</span>':""); tr.appendChild(tdN);
    tr.insertAdjacentHTML("beforeend",'<td>'+trim+'</td>'+(discSel==="__ALL__"?'<td>'+abrevia(d)+'</td>':''));
    tr.insertAdjacentHTML("beforeend",'<td><span class="cell '+notaCor(mt)+'">'+fmt(mt)+'</span></td>');
    tr.insertAdjacentHTML("beforeend",'<td><span class="cell g">'+fmt(rpt)+'</span></td>');
    tr.insertAdjacentHTML("beforeend",'<td><span class="cell '+notaCor(mtf)+'">'+fmt(mtf)+'</span></td>');
    tb.appendChild(tr); });
  tbl.appendChild(tb);
}
function renderListas(){
  const dss=discs(); const EXCL=new Set(["Transferido","Fora do portal","A classificar"]);
  const porNome={}; dss.forEach(d=>alunosOf(d).forEach(a=>{(porNome[a.nome]=porNome[a.nome]||{})[d]=a;}));
  const aprov=[], pend=[];
  alunosBase().forEach(nome=>{
    const any=porNome[nome]||{}; const fa=Object.values(any)[0];
    if(!fa || EXCL.has(fa.st) || !matchBusca(nome, fa.ra)) return;
    let ev=0, soma=0, abaixo=[], semReal=[];
    dss.forEach(d=>{ const a=(porNome[nome]||{})[d]; if(!a) return; const o=overall(a);
      if(o===null){ semReal.push(d); } else { ev++; soma+=o; if(o<6) abaixo.push([d,o]); } });
    const media = ev? soma/ev : null;
    if(ev>0 && abaixo.length===0 && semReal.length===0) aprov.push({nome,ra:fa.ra,media});
    else pend.push({nome,ra:fa.ra,abaixo,sem:semReal,media});
  });
  const ta=document.getElementById("tblAprov");
  document.getElementById("apvTitle").innerHTML='&#9989; Aprovados <span class="sub">'+turmaSel+' &middot; '+aprov.length+' apto(s) nas disciplinas lan&ccedil;adas</span>';
  let h='<thead><tr><th class="nome">Aluno</th><th>M&eacute;dia geral</th></tr></thead><tbody>';
  if(!aprov.length) h+='<tr><td class="nome dim">Nenhum apto no filtro atual.</td><td>\u2014</td></tr>';
  aprov.forEach(x=>{ h+='<tr><td class="nome">'+x.nome+(x.ra?'<span class="dim"> \u00b7 RA '+x.ra+'</span>':'')+'</td><td><span class="cell '+notaCor(x.media)+'">'+fmt(x.media)+'</span></td></tr>'; });
  ta.innerHTML=h+'</tbody>';
  const tp=document.getElementById("tblPend");
  document.getElementById("penTitle").innerHTML='&#9888; Pendentes <span class="sub">'+turmaSel+' &middot; '+pend.length+' aluno(s)</span>';
  let hp='<thead><tr><th class="nome">Aluno</th><th style="text-align:left">Pend\u00eancias (&lt; 6,0 / sem nota)</th></tr></thead><tbody>';
  if(!pend.length) hp+='<tr><td class="nome dim">Nenhum pendente.</td><td>\u2014</td></tr>';
  pend.forEach(x=>{
    const chips=x.abaixo.map(([d,o])=>'<span class="cell '+notaCor(o)+'" title="'+d+'">'+abrevia(d)+' '+fmt(o)+'</span>').join(' ')
      + (x.sem.length?' <span class="cell n" title="sem nota">s/nota: '+x.sem.map(abrevia).join(', ')+'</span>':'');
    hp+='<tr><td class="nome">'+x.nome+(x.ra?'<span class="dim"> \u00b7 RA '+x.ra+'</span>':'')+'</td><td style="text-align:left;white-space:normal">'+chips+'</td></tr>';
  });
  tp.innerHTML=hp+'</tbody>';
}
function render(){ if(!turmas.length){ document.getElementById("kpis").innerHTML='<div class="kpi azul"><div class="k">Sem dados</div><div class="v">Baixe fichas</div></div>'; return; } renderControls(); renderKPIs(); renderMatriz(); renderDetalhe(); renderListas(); renderRecuperacoes();
  document.getElementById("foot").textContent=turmas.length+" turmas \u00b7 "+alunosBase().length+" alunos em "+turmaSel+" \u00b7 "+discs().length+" disciplinas \u00b7 gerado "+(DATA.gerado_em||""); }
document.getElementById("txtBusca").addEventListener("input",e=>{busca=e.target.value.trim();renderKPIs();renderMatriz();renderDetalhe();renderListas();renderRecuperacoes();});
render();
</script>
</body>
</html>
"""


def build_html(data: dict[str, Any]) -> str:
    data = dict(data)
    data["gerado_em_html"] = datetime.datetime.now().isoformat(timespec="seconds")
    payload = json.dumps(data, ensure_ascii=False)
    return HTML_TMPL.replace("__PAYLOAD__", payload)


def pasta_fichas_workspace(workspace_id: str) -> Path:
    from persistence import workspace_data as wdata
    d = wdata.dados_dir(workspace_id) / "fichas_rendimento"
    d.mkdir(parents=True, exist_ok=True)
    return d


def gerar_rendimento_workspace(workspace_id: str) -> dict[str, Any]:
    from persistence import workspaces as ws_store
    workspace = ws_store.carregar_workspace(workspace_id)
    if not workspace:
        raise ValueError(f"Workspace não encontrado: {workspace_id}")
    pasta = pasta_fichas_workspace(workspace_id)
    data = build_consolidado(workspace, pasta)
    json_path = pasta / "rendimento_consolidado.json"
    html_path = pasta / "rendimento_situacao.html"
    json_path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    html_path.write_text(build_html(data), encoding="utf-8")
    turmas = []
    for nome, t in (data.get("turmas") or {}).items():
        turmas.append({"turma": nome, "code": t.get("code"),
                       "disciplinas": list((t.get("disciplinas") or {}).keys())})
    return {"ok": bool(data.get("turmas")), "json": str(json_path), "html": str(html_path),
            "pasta": str(pasta), "turmas": turmas, "total_turmas": len(turmas),
            "total_pdfs": len(list(pasta.glob("*.pdf"))),
            "data": data}
