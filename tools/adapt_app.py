"""One-off: adapt src/app.html (copied from NMG MSMS Tracker) to the PHMP action plan."""
from pathlib import Path

p = Path(__file__).resolve().parents[1] / "src" / "app.html"
t = p.read_text(encoding="utf-8")
R = [
    ("<title>NMG MSMS Compliance Tracker</title>", "<title>NMG PHMP Compliance Tracker</title>"),
    ("<h1>MSMS Compliance Tracker</h1>", "<h1>PHMP Compliance Tracker</h1>"),
    ("action plan from the MSMS self-assessment of 27 November 2026",
     "principal mining hazard action plan from the PMHMP self-assessment of 4 December 2026"),
    # filters / labels use the timeframe names
    ('<option value="${p.id}">Phase ${p.id}: ${esc(p.name)}</option>', '<option value="${p.id}">${esc(p.name)}</option>'),
    ('<label for="fPhase">Phase</label>', '<label for="fPhase">Timeframe</label>'),
    ('<option value="">All phases</option>', '<option value="">All timeframes</option>'),
    ("<h2>Status by phase</h2>", "<h2>Status by timeframe</h2>"),
    ("<p class=\"hint\">Number of actions in each phase, by status.</p>", "<p class=\"hint\">Number of actions in each timeframe, by status.</p>"),
    ('stacked($("#byPhase"),PH.map(p=>({label:"Phase "+p.id,sub:p.name.length>26?p.name.slice(0,25)+"…":p.name,',
     'stacked($("#byPhase"),PH.map(p=>{const s=p.name.split(": ").slice(1).join(": ");return {label:p.tf,sub:s.length>26?s.slice(0,25)+"…":s,'),
    ('items:list.filter(a=>a.phase===p.id)})).filter(g=>g.items.length));',
     'items:list.filter(a=>a.phase===p.id)}}).filter(g=>g.items.length));'),
    ('h+=`<tr class="ph"><td colspan="7">Phase ${p.id}: ${esc(p.name)} &middot; due by ${fd(p.by)}</td></tr>`;',
     'h+=`<tr class="ph"><td colspan="7">${esc(p.name)} &middot; due by ${fd(p.by)}</td></tr>`;'),
    ('${a.std.length?`<p class="hint">Standards: ${a.std.join(", ")}</p>`:""}',
     '${a.msms?`<p class="hint">Linked MSMS tracker action: ${esc(a.msms)}</p>`:""}${a.std.length?`<p class="hint">Self-assessment standards: ${a.std.join(", ")}</p>`:""}'),
    ('rows.push([a.id,"Phase "+a.phase,', 'rows.push([a.id,(PH.find(p=>p.id===a.phase)||{}).tf,'),
    ('const rows=[["No.","Phase",', 'const rows=[["No.","Timeframe",'),
    ('"Updated by","Updated at","Standards"]];', '"Updated by","Updated at","Standards","MSMS link"]];'),
    ('r.by||"",r.at||"",a.std.join(", ")])', 'r.by||"",r.at||"",a.std.join(", "),a.msms||""])'),
    ('l.download="NMG_MSMS_Tracker_"', 'l.download="NMG_PHMP_Tracker_"'),
    # chart range Dec 2026 - Oct 2027
    ("const start=new Date(2026,11,1),end=new Date(2027,6,1),span=end-start;",
     "const NM=10,start=new Date(2026,11,1),end=new Date(2026,11+NM,1),span=end-start;"),
    ("for(let m=0;m<=7;m++){const d=new Date(2026,11+m,1);", "for(let m=0;m<=NM;m++){const d=new Date(2026,11+m,1);"),
    ("for(let m=0;m<7;m++){const a=new Date(2026,11+m,1)", "for(let m=0;m<NM;m++){const a=new Date(2026,11+m,1)"),
    # principal hazards card
    ("""      <div class="card">
        <h2>Overdue</h2>""",
     """      <div class="card wide">
        <h2>Principal mining hazards</h2>
        <p class="hint">Each hazard in r.612(2), and each hazard NMG calls principal, with the status of its plan at the self-assessment (4 Dec 2026). Changes when the plan is rewritten and approved.</p>
        <table class="tbl" id="pmh"><thead><tr><th style="width:260px">Hazard</th><th style="width:150px">Law</th><th>Plan at 4 Dec 2026</th><th style="width:120px">Status</th></tr></thead><tbody></tbody></table>
      </div>
      <div class="card">
        <h2>Overdue</h2>"""),
    (".tag.late{background:var(--bad5);color:var(--bad)}",
     ".tag.late{background:var(--bad5);color:var(--bad)}\n.tag.s-Missing{background:var(--bad);color:#fff}.tag.s-Inadequate{background:var(--sand);color:#5A4410}.tag.s-Partial{background:var(--sand5);color:#5A4410;outline:1px solid var(--sand)}.tag.s-na{background:var(--grey5);color:var(--ink)}"),
    ("// ---------- lists ----------",
     """// ---------- principal hazards ----------
function pmh(){const P=DATA.pmh||[];$("#pmh tbody").innerHTML=P.map(r=>`<tr><td class="t">${esc(r.pmh)}</td><td>${esc(r.ref)}</td><td>${esc(r.plan)}</td><td><span class="tag ${r.status==="Not applicable"?"s-na":"s-"+r.status}">${esc(r.status)}</span></td></tr>`).join("")}

// ---------- lists ----------"""),
    ("burn(list);stds(list);lists(list);}", "burn(list);stds(list);pmh();lists(list);}"),
]
for a, b in R:
    assert t.count(a) == 1, (t.count(a), a[:70])
    t = t.replace(a, b)
p.write_text(t, encoding="utf-8", newline="")
print("adapted", len(R), "edits")
