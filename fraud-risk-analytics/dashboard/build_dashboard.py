"""Builds dashboard/Risk_Command_Dashboard.html - a self-contained interactive version of the
three-page Risk Command Dashboard (blueprint in brief Section 12.1).

It is a stand-in for the Power BI / Tableau file (those are desktop apps): same three pages, same
threshold slider, same KPI definitions as the DAX in dashboard/powerbi_measures.dax.
All numbers are derived from the Week 1 outputs; nothing is typed in by hand.

Usage:  python dashboard/build_dashboard.py            -> Risk_Command_Dashboard.html
        python dashboard/build_dashboard.py --demo     -> adds a 'SYNTHETIC DEMO DATA' banner
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
SQLRES = ROOT / "reports" / "sql_results"
DEMO = "--demo" in sys.argv

txn = pd.read_csv(PROC / "transactions_scored.csv")
seg = pd.read_csv(PROC / "segment_profile.csv")
curve = pd.read_csv(PROC / "threshold_curve.csv")
golden = json.loads((PROC / "golden_numbers.json").read_text())
audit = json.loads((PROC / "data_quality_audit.json").read_text())

# --- segment x threshold table (so the segment page reacts to the slider) ---------------------
thr_grid = np.round(np.arange(0, 1.0001, 0.01), 2)
seg_thr = {}
for s, g in txn.groupby("risk_segment"):
    p, f, a = g.fraud_probability.values, g.is_fraud.values, g.amount.values
    rows = []
    for t in thr_grid:
        m = p >= t
        rows.append([int(m.sum()), int((m & (f == 1)).sum()), float(a[m & (f == 1)].sum())])
    seg_thr[s] = rows

# --- hourly profile with Z-scores (same method as SQL Query 3) -------------------------------
p0 = txn.is_fraud.mean()
h = txn.groupby("hour_of_day").agg(n=("txn_id", "size"), frauds=("is_fraud", "sum")).reset_index()
h["rate"] = h.frauds / h.n
h["z"] = (h.rate - p0) / np.sqrt(p0 * (1 - p0) / h.n)

# --- volume spikes (read the SQL result if it exists, else empty) ----------------------------
sp_file = SQLRES / "q2_volume_spikes.csv"
spikes = pd.read_csv(sp_file) if sp_file.exists() else pd.DataFrame()

top = txn.sort_values("fraud_probability", ascending=False).head(1500)[
    ["txn_id", "risk_segment", "hour_of_day", "amount", "fraud_probability", "is_fraud"]]

data = {
    "demo": DEMO,
    "totals": {"txns": int(len(txn)), "fraud": int(txn.is_fraud.sum()), "loss": float(txn.loc[txn.is_fraud == 1, "amount"].sum()),
               "amount": float(txn.amount.sum()), "model": golden["best_model"], "rows_raw": audit.get("rows_raw")},
    "curve": curve.fillna(0).to_dict("records"),
    "seg": seg.assign(risk_tier=seg.risk_tier.astype(str)).to_dict("records"),
    "seg_thr": seg_thr,
    "hours": h.round(6).to_dict("records"),
    "spikes": spikes.head(200).fillna("").to_dict("records"),
    "top": top.round(6).to_dict("records"),
    "p0": float(p0),
}

HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Risk Command Dashboard</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--ink:#1d2330;--mut:#667085;--line:#dfe3ea;--risk:#b3122b;--grey:#9aa3b2;--g2:#c9cfda;--soft:#f0f2f6}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--bg:#12161f;--card:#1a2030;--ink:#e8ebf2;--mut:#9aa4b8;--line:#2b3347;--risk:#ff6b7f;--grey:#8b95aa;--g2:#3a4358;--soft:#222a3c}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 system-ui,Segoe UI,Roboto,sans-serif;padding:env(safe-area-inset-top,0) 0 env(safe-area-inset-bottom,0)}
header{padding:14px 20px;display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between;border-bottom:1px solid var(--line);background:var(--card)}
h1{font-size:18px;margin:0}nav{display:flex;gap:6px;flex-wrap:wrap}
nav button{border:1px solid var(--line);background:var(--soft);color:var(--ink);padding:7px 12px;border-radius:8px;cursor:pointer;font:inherit}
nav button[aria-selected=true]{background:var(--risk);border-color:var(--risk);color:#fff}
main{padding:16px 20px;max-width:1280px;margin:0 auto}.banner{background:#fff3cd;color:#664d03;padding:8px 20px;font-weight:600;text-align:center}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px}.grid{display:grid;gap:12px}
.kpis{grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}.kpi .l{color:var(--mut);font-size:12px}.kpi .v{font-size:22px;font-weight:700;margin-top:2px}.kpi .d{font-size:12px;color:var(--mut)}
.risk{color:var(--risk)}.two{grid-template-columns:repeat(auto-fit,minmax(380px,1fr))}.ctl{display:flex;flex-wrap:wrap;gap:20px;align-items:center}
.ctl label{font-weight:600}.ctl input[type=range]{width:min(360px,70vw);vertical-align:middle;accent-color:var(--risk)}
.cap{font-size:12px;color:var(--mut);margin-top:6px}.wrap{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:13px}th,td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th:first-child,td:first-child{text-align:left}th{color:var(--mut);font-weight:600;cursor:pointer;position:sticky;top:0;background:var(--card)}
.tier{display:inline-block;padding:1px 8px;border-radius:10px;font-weight:600;font-size:12px;border:1px solid var(--line)}
.tier.High{background:var(--risk);color:#fff;border-color:var(--risk)}.tier.Medium{background:var(--g2)}.tier.Low{background:var(--soft);color:var(--mut)}
.tier.High::before{content:"\25B2 "}.tier.Medium::before{content:"\25C6 "}.tier.Low::before{content:"\25BC "}
svg text{fill:var(--mut);font-size:11px}.page{display:none}.page.on{display:block}h2{font-size:15px;margin:0 0 8px}
select{background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:4px 8px;font:inherit}
.method{font-size:12px;color:var(--mut)}tr.row-fraud td{font-weight:700}tr.clickable{cursor:pointer}tr.clickable:hover{background:var(--soft)}
</style></head><body>
__BANNER__
<header><h1>Risk Command Dashboard <span class="method">Visa Payments Risk &amp; Fraud Analytics</span></h1>
<nav role="tablist"><button role="tab" aria-selected="true" data-p="p1">1. Executive Overview</button><button role="tab" aria-selected="false" data-p="p2">2. Behavioural Risk Segmentation</button><button role="tab" aria-selected="false" data-p="p3">3. Transaction Drill-through</button></nav></header>
<main>
<section class="card ctl" style="margin-bottom:12px">
<div><label for="thr">Fraud Probability Threshold: <span id="thrv" class="risk">0.50</span></label><br><input id="thr" type="range" min="0" max="1" step="0.01" value="0.5" aria-label="Fraud probability threshold"></div>
<div><label for="cost">Review cost per alert: <span id="costv" class="risk">5</span></label><br><input id="cost" type="range" min="0" max="50" step="1" value="5" aria-label="Review cost per alert"></div>
<div class="method" id="meth"></div></section>

<div id="p1" class="page on">
<div class="grid kpis" id="kpis"></div>
<div class="grid two" style="margin-top:12px">
<div class="card"><h2>Threshold trade-off</h2><div id="ch_tradeoff"></div><div class="cap">Recall (left axis) and false positive rate (right axis) vs threshold. Vertical line = selected threshold.</div></div>
<div class="card"><h2>Fraud rate by hour of day</h2><div id="ch_hour"></div><div class="cap">Hour relative to start of capture window. Dashed line = overall fraud rate. Filled markers = statistically elevated (|z| &gt; 1.96).</div></div>
</div></div>

<div id="p2" class="page">
<div class="grid two">
<div class="card"><h2>Segment volume vs fraud rate</h2><div id="ch_scatter"></div><div class="cap">x = transactions, y = fraud rate, bubble size = fraud loss. Red = High tier.</div></div>
<div class="card"><h2>Fraud loss by segment</h2><div id="ch_bar"></div><div class="cap">Total actual fraud loss per Behavioural Risk Segment.</div></div></div>
<div class="card wrap" style="margin-top:12px"><h2>Segment table (reacts to threshold) - click a row to drill through</h2><table id="seg_tbl"></table></div>
<div class="card wrap" style="margin-top:12px"><h2>Volume spike alerts (vw_volume_spikes)</h2><table id="spk_tbl"></table><div class="cap" id="spk_cap"></div></div></div>

<div id="p3" class="page"><div class="card">
<div class="ctl" style="margin-bottom:8px"><div><label for="f_seg">Segment</label> <select id="f_seg"></select></div>
<div><label for="f_hr">Hour of day</label> <select id="f_hr"></select></div><div class="method" id="f_info"></div></div>
<div class="wrap" style="max-height:560px;overflow:auto"><table id="drill"></table></div>
<div class="cap">Flagged transactions at the current threshold, sorted by fraud probability. The table lists the 1,500 highest-probability transactions; bold rows are confirmed fraud.</div></div></div>
</main>
<script>
const D=__DATA__;
const $=s=>document.querySelector(s), fmt=(n,d=0)=>Number(n).toLocaleString(undefined,{minimumFractionDigits:d,maximumFractionDigits:d});
const pct=(x,d=2)=>(x*100).toFixed(d)+'%';
let thr=0.5,cost=5,segSel='All',hrSel='All',sortKey='fraud_loss',sortDir=-1;
const cv=t=>D.curve[Math.round(t*100)];
const base=cv(0.5);
function kpi(l,v,d,r){return `<div class="card kpi"><div class="l">${l}</div><div class="v ${r?'risk':''}">${v}</div><div class="d">${d||'&nbsp;'}</div></div>`}
const sgn=n=>(n>=0?'+':'')+fmt(n);
function renderKpis(){const c=cv(thr),tn=c.tn,fpr=c.fp/(c.fp+tn),prec=c.flagged?c.tp/c.flagged:0,rec=c.tp/(c.tp+c.fn);
 const nb=c.prevented_loss-c.fp*cost,nb0=base.prevented_loss-base.fp*cost;
 $('#kpis').innerHTML=kpi('Total transactions',fmt(D.totals.txns))+kpi('Actual fraud',fmt(D.totals.fraud),pct(D.p0,3)+' of volume',1)+kpi('Total fraud loss',fmt(D.totals.loss,2),'',1)+
 kpi('Flagged transactions',fmt(c.flagged),sgn(c.flagged-base.flagged)+' vs 0.50')+kpi('Precision',pct(prec),'TP '+fmt(c.tp)+' / flagged')+kpi('Recall',pct(rec),'caught '+fmt(c.tp)+' of '+fmt(D.totals.fraud))+
 kpi('False positive rate',pct(fpr,3),fmt(c.fp)+' false alerts')+kpi('Prevented loss',fmt(c.prevented_loss,2),sgn(Math.round(c.prevented_loss-base.prevented_loss))+' vs 0.50',1)+kpi('Missed loss',fmt(c.missed_loss,2),'',1)+
 kpi('Net benefit',fmt(nb,2),sgn(Math.round(nb-nb0))+' vs 0.50 (cost '+cost+'/alert)');
 $('#meth').innerHTML='Data &amp; method: '+fmt(D.totals.txns)+' de-duplicated transactions ('+fmt(D.totals.rows_raw||D.totals.txns)+' raw). Model: '+D.totals.model.replace(/_/g,' ')+'. Scoring: 5-fold out-of-fold probabilities (no row scored by a model that saw it).';}
function line(el,series,opt){const W=560,H=250,m={l:46,r:46,t:10,b:46},iw=W-m.l-m.r,ih=H-m.t-m.b;let s=`<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="${opt.label}">`;
 for(let i=0;i<=4;i++){const y=m.t+ih*i/4;s+=`<line x1="${m.l}" x2="${W-m.r}" y1="${y}" y2="${y}" stroke="var(--line)"/><text x="${m.l-6}" y="${y+4}" text-anchor="end">${(opt.max0*(1-i/4)*100).toFixed(0)}%</text>`;if(opt.max1)s+=`<text x="${W-m.r+6}" y="${y+4}">${(opt.max1*(1-i/4)*100).toFixed(1)}%</text>`}
 for(let i=0;i<=10;i++){const x=m.l+iw*i/10;s+=`<text x="${x}" y="${H-8}" text-anchor="middle">${(i/10).toFixed(1)}</text>`}
 series.forEach(se=>{const mx=se.axis==1?opt.max1:opt.max0;s+=`<polyline fill="none" stroke="${se.color}" stroke-width="2.2" ${se.dash?'stroke-dasharray="6 4"':''} points="${se.pts.map(p=>(m.l+iw*p[0]).toFixed(1)+','+(m.t+ih*(1-p[1]/mx)).toFixed(1)).join(' ')}"/>`});
 const x=m.l+iw*thr;s+=`<line x1="${x}" x2="${x}" y1="${m.t}" y2="${m.t+ih}" stroke="var(--risk)" stroke-width="1.5" stroke-dasharray="3 3"/><text x="${x+4}" y="${m.t+11}" style="fill:var(--risk)">threshold ${thr.toFixed(2)}</text>`;
 let lx=m.l+8;series.forEach(se=>{s+=`<line x1="${lx}" x2="${lx+18}" y1="${H-26}" y2="${H-26}" stroke="${se.color}" stroke-width="2.2" ${se.dash?'stroke-dasharray="6 4"':''}/><text x="${lx+22}" y="${H-22}">${se.name}</text>`;lx+=150});
 el.innerHTML=s+'</svg>'}
function renderTradeoff(){const fm=Math.max(...D.curve.map(c=>c.fp/(c.fp+c.tn)))||1;
 line($('#ch_tradeoff'),[{name:'Recall',color:'var(--risk)',axis:0,pts:D.curve.map((c,i)=>[i/100,c.tp/(c.tp+c.fn)])},{name:'False positive rate (right axis)',color:'var(--grey)',dash:1,axis:1,pts:D.curve.map((c,i)=>[i/100,c.fp/(c.fp+c.tn)])}],{max0:1,max1:fm,label:'Recall and false positive rate versus threshold'})}
function renderHours(){const W=560,H=250,m={l:46,r:12,t:10,b:36},iw=W-m.l-m.r,ih=H-m.t-m.b,mx=Math.max(...D.hours.map(h=>h.rate),D.p0)*1.15||0.01;let s=`<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Fraud rate by hour of day">`;
 for(let i=0;i<=4;i++){const y=m.t+ih*i/4;s+=`<line x1="${m.l}" x2="${W-m.r}" y1="${y}" y2="${y}" stroke="var(--line)"/><text x="${m.l-6}" y="${y+4}" text-anchor="end">${(mx*(1-i/4)*100).toFixed(2)}%</text>`}
 const bw=iw/24;D.hours.forEach(h=>{const x=m.l+bw*h.hour_of_day,bh=ih*h.rate/mx,sig=Math.abs(h.z)>1.96;s+=`<rect x="${x+2}" y="${m.t+ih-bh}" width="${bw-4}" height="${bh}" fill="${sig?'var(--risk)':'var(--g2)'}"><title>Hour ${h.hour_of_day}: ${pct(h.rate,3)} (n=${fmt(h.n)}, z=${h.z.toFixed(2)})</title></rect>`;if(sig)s+=`<circle cx="${x+bw/2}" cy="${m.t+ih-bh-5}" r="3.5" fill="var(--risk)"/>`;if(h.hour_of_day%3==0)s+=`<text x="${x+bw/2}" y="${H-20}" text-anchor="middle">${h.hour_of_day}</text>`});
 const y0=m.t+ih*(1-D.p0/mx);s+=`<line x1="${m.l}" x2="${W-m.r}" y1="${y0}" y2="${y0}" stroke="var(--ink)" stroke-dasharray="5 4"/><text x="${m.l+4}" y="${H-5}">Hour relative to start of capture window</text></svg>`;$('#ch_hour').innerHTML=s}
function segRows(){return D.seg.map(s=>{const t=D.seg_thr[s.risk_segment][Math.round(thr*100)];return {...s,flagged:t[0],tp:t[1],prevented:t[2]}})}
function renderSeg(){const rows=segRows();rows.sort((a,b)=>sortDir*((a[sortKey]>b[sortKey])-(a[sortKey]<b[sortKey])));
 const cols=[['risk_segment','Segment'],['risk_tier','Tier'],['txn_count','Txns'],['fraud_count','Fraud'],['fraud_rate','Fraud rate'],['risk_lift','Lift'],['fraud_loss','Fraud loss'],['flagged','Flagged @thr'],['tp','Caught @thr'],['prevented','Prevented loss']];
 $('#seg_tbl').innerHTML='<thead><tr>'+cols.map(c=>`<th data-k="${c[0]}">${c[1]}${sortKey==c[0]?(sortDir<0?' \u25BE':' \u25B4'):''}</th>`).join('')+'</tr></thead><tbody>'+rows.map(r=>`<tr class="clickable" data-s="${r.risk_segment}"><td>${r.risk_segment}</td><td><span class="tier ${r.risk_tier}">${r.risk_tier}</span></td><td>${fmt(r.txn_count)}</td><td>${fmt(r.fraud_count)}</td><td>${pct(r.fraud_rate,3)}</td><td>${r.risk_lift.toFixed(2)}x</td><td>${fmt(r.fraud_loss,2)}</td><td>${fmt(r.flagged)}</td><td>${fmt(r.tp)}</td><td>${fmt(r.prevented,2)}</td></tr>`).join('')+'</tbody>';
 document.querySelectorAll('#seg_tbl th').forEach(th=>th.onclick=()=>{const k=th.dataset.k;sortDir=(sortKey==k)?-sortDir:-1;sortKey=k;renderSeg()});
 document.querySelectorAll('#seg_tbl tr.clickable').forEach(tr=>tr.onclick=()=>{segSel=tr.dataset.s;$('#f_seg').value=segSel;show('p3');renderDrill()});
 // scatter
 const W=560,H=280,m={l:56,r:14,t:10,b:34},iw=W-m.l-m.r,ih=H-m.t-m.b,xm=Math.max(...D.seg.map(s=>s.txn_count))*1.08,ym=Math.max(...D.seg.map(s=>s.fraud_rate))*1.15||0.01,lm=Math.max(...D.seg.map(s=>s.fraud_loss))||1;
 let s=`<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Segment volume versus fraud rate">`;for(let i=0;i<=4;i++){const y=m.t+ih*i/4;s+=`<line x1="${m.l}" x2="${W-m.r}" y1="${y}" y2="${y}" stroke="var(--line)"/><text x="${m.l-6}" y="${y+4}" text-anchor="end">${(ym*(1-i/4)*100).toFixed(2)}%</text>`;s+=`<text x="${m.l+iw*i/4}" y="${H-14}" text-anchor="middle">${fmt(xm*i/4)}</text>`}
 D.seg.forEach(g=>{const hi=g.risk_tier=='High';s+=`<circle cx="${m.l+iw*g.txn_count/xm}" cy="${m.t+ih*(1-g.fraud_rate/ym)}" r="${4+14*Math.sqrt(g.fraud_loss/lm)}" fill="${hi?'var(--risk)':'var(--grey)'}" fill-opacity=".55" stroke="${hi?'var(--risk)':'var(--grey)'}"><title>${g.risk_segment} | ${g.risk_tier} | fraud rate ${pct(g.fraud_rate,3)} | loss ${fmt(g.fraud_loss,2)}</title></circle>`});
 $('#ch_scatter').innerHTML=s+'</svg>';
 // bar
 const bs=[...D.seg].sort((a,b)=>b.fraud_loss-a.fraud_loss).slice(0,12),bh=20,H2=bs.length*bh+16,mx=Math.max(...bs.map(b=>b.fraud_loss))||1;
 $('#ch_bar').innerHTML=`<svg viewBox="0 0 560 ${H2}" width="100%" role="img" aria-label="Fraud loss by segment">`+bs.map((b,i)=>`<text x="62" y="${i*bh+14}" text-anchor="end">${b.risk_segment}</text><rect x="68" y="${i*bh+3}" width="${440*b.fraud_loss/mx}" height="${bh-6}" fill="${b.risk_tier=='High'?'var(--risk)':'var(--grey)'}"/><text x="${72+440*b.fraud_loss/mx}" y="${i*bh+14}">${fmt(b.fraud_loss,0)}</text>`).join('')+'</svg>';
 const sp=D.spikes;$('#spk_tbl').innerHTML=sp.length?'<thead><tr>'+Object.keys(sp[0]).map(k=>`<th>${k}</th>`).join('')+'</tr></thead><tbody>'+sp.map(r=>'<tr>'+Object.values(r).map(v=>`<td>${v}</td>`).join('')+'</tr>').join('')+'</tbody>':'<tbody><tr><td>No spikes at 4x baseline with the project rules (or run the SQL first).</td></tr></tbody>';
 $('#spk_cap').textContent='Spike = hour with volume >= 4x the trailing 24-hour baseline (+300%), min history 12 h, min volume 20. Morning ramp-ups can be normal daily cycle - compare same_hour_prev_day.'}
function renderDrill(){let rows=D.top.filter(r=>r.fraud_probability>=thr&&(segSel=='All'||r.risk_segment==segSel)&&(hrSel=='All'||r.hour_of_day==hrSel));const n=rows.length;rows=rows.slice(0,300);
 $('#f_info').textContent=fmt(n)+' flagged in the top-1,500 list'+(n>300?' (showing first 300)':'');
 $('#drill').innerHTML='<thead><tr><th>txn_id</th><th>Segment</th><th>Hour</th><th>Amount</th><th>Fraud probability</th><th>Actual fraud</th></tr></thead><tbody>'+rows.map(r=>`<tr class="${r.is_fraud?'row-fraud':''}"><td>${r.txn_id}</td><td>${r.risk_segment}</td><td>${r.hour_of_day}</td><td>${fmt(r.amount,2)}</td><td>${r.fraud_probability.toFixed(4)}</td><td>${r.is_fraud?'Yes':'No'}</td></tr>`).join('')+'</tbody>'}
function show(p){document.querySelectorAll('.page').forEach(e=>e.classList.toggle('on',e.id==p));document.querySelectorAll('nav button').forEach(b=>b.setAttribute('aria-selected',b.dataset.p==p))}
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>show(b.dataset.p));
$('#f_seg').innerHTML='<option>All</option>'+D.seg.map(s=>`<option>${s.risk_segment}</option>`).join('');$('#f_hr').innerHTML='<option>All</option>'+[...Array(24).keys()].map(h=>`<option>${h}</option>`).join('');
$('#f_seg').onchange=e=>{segSel=e.target.value;renderDrill()};$('#f_hr').onchange=e=>{hrSel=e.target.value;renderDrill()};
function all(){renderKpis();renderTradeoff();renderSeg();renderDrill()}
$('#thr').oninput=e=>{thr=+e.target.value;$('#thrv').textContent=thr.toFixed(2);all()};$('#cost').oninput=e=>{cost=+e.target.value;$('#costv').textContent=cost;renderKpis()};
renderHours();all();
</script></body></html>"""

banner = '<div class="banner">SYNTHETIC DEMO DATA - dry run only, NOT the Kaggle dataset. Do not quote any number from this page.</div>' if DEMO else ""
out = ROOT / "dashboard" / ("demo_preview_SYNTHETIC.html" if DEMO else "Risk_Command_Dashboard.html")
out.write_text(HTML.replace("__BANNER__", banner).replace("__DATA__", json.dumps(data, separators=(",", ":"), allow_nan=False)), encoding="utf-8")
print("wrote", out.relative_to(ROOT), f"({out.stat().st_size / 1e3:.0f} KB)")
