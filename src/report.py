"""
report.py — Stage 5: HTML Quality Dashboard
=============================================
Reads quality_metrics and quarantine tables from SQLite,
then renders a self-contained HTML file that opens in any browser.

No web server needed — everything is bundled in one file.
"""

import json
from datetime import datetime, timezone

import pandas as pd
import sqlalchemy as sa

from src.config import DB_URL, REPORT_PATH, REPORTS_DIR
from src.logger import get_logger

log = get_logger("report")
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


# ─────────────────────────────────────────────────────────────────────────────
# Data helpers
# ─────────────────────────────────────────────────────────────────────────────

def _fetch(run_id: str) -> dict:
    engine = sa.create_engine(DB_URL, echo=False)
    with engine.connect() as conn:
        metrics = pd.read_sql(
            "SELECT * FROM quality_metrics WHERE run_id=:r ORDER BY dataset",
            conn, params={"r": run_id}
        )
        history = pd.read_sql(
            "SELECT run_id, run_timestamp, dataset, total_records, "
            "clean_records, rejected_records, pass_rate_pct "
            "FROM quality_metrics ORDER BY run_timestamp DESC LIMIT 30",
            conn
        )
        quarantine = {}
        for ds in ("customers", "orders", "payments"):
            try:
                quarantine[ds] = pd.read_sql(
                    f"SELECT * FROM {ds}_quarantine "
                    f"WHERE _quarantined_at=(SELECT MAX(_quarantined_at) FROM {ds}_quarantine) "
                    f"LIMIT 12",
                    conn
                )
            except Exception:
                quarantine[ds] = pd.DataFrame()
    return {"metrics": metrics, "history": history, "quarantine": quarantine}


def _kpis(m: pd.DataFrame) -> dict:
    total = int(m["total_records"].sum())
    clean = int(m["clean_records"].sum())
    rej   = int(m["rejected_records"].sum())
    pct   = round(clean / total * 100, 1) if total else 0.0
    return {"total": total, "clean": clean, "rejected": rej, "pass_pct": pct}


def _top_issues(m: pd.DataFrame) -> list[dict]:
    combined: dict[str, int] = {}
    for _, row in m.iterrows():
        for code, cnt in json.loads(row["issue_counts_json"] or "{}").items():
            combined[code] = combined.get(code, 0) + cnt
    return [{"issue": k, "count": v}
            for k, v in sorted(combined.items(), key=lambda x: -x[1])]


def _q_html(df: pd.DataFrame) -> str:
    if df.empty:
        return "<p class='no-data'>No rejected records.</p>"
    show = [c for c in df.columns if not c.startswith("_") or c == "_rejection_reasons"]
    return df[show].to_html(index=False, border=0, classes="q-table")


# ─────────────────────────────────────────────────────────────────────────────
# HTML template
# ─────────────────────────────────────────────────────────────────────────────

def _render(run_id: str, ts: str, kpis: dict,
            metrics_df: pd.DataFrame, issues: list[dict],
            quarantine: dict, history_html: str) -> str:

    # per-dataset rows
    rows_html = ""
    for _, r in metrics_df.iterrows():
        pct   = float(r["pass_rate_pct"])
        color = "#22c55e" if pct >= 90 else ("#f59e0b" if pct >= 75 else "#ef4444")
        bar   = (f'<div class="bar-wrap">'
                 f'<div class="bar" style="width:{pct}%;background:{color}"></div>'
                 f'<span>{pct}%</span></div>')
        rows_html += (
            f'<tr><td><span class="chip">{r["dataset"]}</span></td>'
            f'<td>{int(r["total_records"]):,}</td>'
            f'<td class="green">{int(r["clean_records"]):,}</td>'
            f'<td class="red">{int(r["rejected_records"]):,}</td>'
            f'<td>{bar}</td></tr>'
        )

    # quarantine tabs
    tab_btns = ""
    tab_panels = ""
    for i, ds in enumerate(("customers", "orders", "payments")):
        active = "active" if i == 0 else ""
        tab_btns   += f'<button class="tab {active}" onclick="switchTab(\'{ds}\')" id="btn-{ds}">{ds}</button>'
        tab_panels += f'<div class="panel {active}" id="panel-{ds}">{_q_html(quarantine[ds])}</div>'

    # chart data
    labels  = json.dumps([r["dataset"] for _, r in metrics_df.iterrows()])
    passes  = json.dumps([float(r["pass_rate_pct"]) for _, r in metrics_df.iterrows()])
    fails   = json.dumps([round(100 - float(r["pass_rate_pct"]), 1) for _, r in metrics_df.iterrows()])
    i_labels = json.dumps([d["issue"] for d in issues[:10]])
    i_counts = json.dumps([d["count"] for d in issues[:10]])

    kpi_color = "#22c55e" if kpis["pass_pct"] >= 90 else ("#f59e0b" if kpis["pass_pct"] >= 75 else "#ef4444")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Data Quality Watchtower — NovaMart</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.2/dist/chart.umd.min.js"></script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Plus+Jakarta+Sans:wght@300;400;600;700&display=swap" rel="stylesheet">
<style>
:root{{
  --bg:#07090f;--surf:#0f1117;--surf2:#161b27;--border:#1e2535;
  --blue:#3b82f6;--green:#22c55e;--red:#ef4444;--amber:#f59e0b;
  --text:#e2e8f0;--muted:#64748b;
  --font:'Plus Jakarta Sans',sans-serif;--mono:'JetBrains Mono',monospace;
}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:var(--bg);color:var(--text);font-family:var(--font);min-height:100vh}}

/* header */
header{{
  background:linear-gradient(135deg,#0b0f1a,#111827);
  border-bottom:1px solid var(--border);
  padding:20px 40px;
  display:flex;align-items:center;justify-content:space-between;
}}
.logo{{display:flex;align-items:center;gap:14px}}
.logo-icon{{
  width:42px;height:42px;background:var(--blue);border-radius:10px;
  display:flex;align-items:center;justify-content:center;font-size:20px;
}}
.logo h1{{font-size:18px;font-weight:700;letter-spacing:-.3px}}
.logo p{{font-size:11px;color:var(--muted);font-family:var(--mono)}}
.header-right{{text-align:right}}
.run-label{{font-family:var(--mono);font-size:10px;color:var(--muted)}}
.run-ts{{font-size:12px;color:var(--text);margin-top:3px}}

/* layout */
main{{max-width:1280px;margin:0 auto;padding:32px 40px}}
section{{margin-bottom:36px}}
.section-label{{
  font-size:11px;font-weight:600;letter-spacing:1.2px;text-transform:uppercase;
  color:var(--muted);margin-bottom:14px;padding-bottom:8px;
  border-bottom:1px solid var(--border);
}}

/* KPI cards */
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}}
.kpi{{
  background:var(--surf);border:1px solid var(--border);border-radius:12px;
  padding:22px 20px;position:relative;overflow:hidden;
}}
.kpi::before{{content:'';position:absolute;top:0;left:0;right:0;height:3px}}
.kpi.k-total::before{{background:var(--blue)}}
.kpi.k-clean::before{{background:var(--green)}}
.kpi.k-bad::before{{background:var(--red)}}
.kpi.k-rate::before{{background:{kpi_color}}}
.kpi-label{{font-size:10px;color:var(--muted);text-transform:uppercase;letter-spacing:.8px;margin-bottom:8px}}
.kpi-val{{font-size:34px;font-weight:700;font-family:var(--mono);line-height:1}}
.kpi.k-total .kpi-val{{color:var(--blue)}}
.kpi.k-clean .kpi-val{{color:var(--green)}}
.kpi.k-bad   .kpi-val{{color:var(--red)}}
.kpi.k-rate  .kpi-val{{color:{kpi_color}}}
.kpi-sub{{font-size:11px;color:var(--muted);margin-top:6px}}

/* charts */
.charts{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}
.chart-card{{
  background:var(--surf);border:1px solid var(--border);border-radius:12px;padding:22px;
}}
.chart-card h3{{font-size:13px;font-weight:600;margin-bottom:18px}}
.chart-wrap{{position:relative;height:220px}}

/* dataset table */
.card{{background:var(--surf);border:1px solid var(--border);border-radius:12px;overflow:hidden}}
.data-table{{width:100%;border-collapse:collapse}}
.data-table th{{
  font-size:10px;color:var(--muted);text-transform:uppercase;letter-spacing:.8px;
  padding:10px 16px;text-align:left;border-bottom:1px solid var(--border);
}}
.data-table td{{padding:13px 16px;font-size:13px;border-bottom:1px solid var(--border)}}
.data-table tr:last-child td{{border-bottom:none}}
.data-table tbody tr:hover{{background:rgba(255,255,255,.02)}}
.green{{color:var(--green)}} .red{{color:var(--red)}}
.chip{{
  background:rgba(59,130,246,.15);color:var(--blue);
  padding:3px 10px;border-radius:20px;font-size:11px;
  font-family:var(--mono);font-weight:600;
}}
.bar-wrap{{display:flex;align-items:center;gap:10px}}
.bar{{height:6px;border-radius:3px;min-width:2px}}
.bar-wrap span{{font-family:var(--mono);font-size:12px;color:var(--muted)}}

/* tabs */
.tab-bar{{
  display:flex;gap:2px;padding:0 22px;
  border-bottom:1px solid var(--border);
}}
.tab{{
  background:none;border:none;cursor:pointer;
  padding:12px 16px;font-size:12px;font-family:var(--font);
  color:var(--muted);border-bottom:2px solid transparent;transition:all .15s;
}}
.tab.active{{color:var(--blue);border-bottom-color:var(--blue)}}
.tab:hover{{color:var(--text)}}
.panel{{display:none;padding:18px 22px}}
.panel.active{{display:block}}

/* quarantine table */
.q-table{{width:100%;border-collapse:collapse;font-size:11px}}
.q-table th{{
  background:rgba(239,68,68,.08);color:var(--red);
  padding:8px 10px;text-align:left;font-size:10px;
  text-transform:uppercase;letter-spacing:.5px;
  border-bottom:1px solid var(--border);
}}
.q-table td{{
  padding:8px 10px;border-bottom:1px solid var(--border);
  color:var(--text);max-width:180px;word-break:break-word;vertical-align:top;
}}
.q-table tr:last-child td{{border-bottom:none}}
.q-table tr:hover td{{background:rgba(239,68,68,.03)}}
.no-data{{color:var(--muted);font-size:12px;padding:10px 0}}

footer{{
  text-align:center;padding:20px;color:var(--muted);
  font-size:11px;border-top:1px solid var(--border);margin-top:36px;
}}
</style>
</head>
<body>
<header>
  <div class="logo">
    <div class="logo-icon">🏰</div>
    <div>
      <h1>Data Quality Watchtower</h1>
      <p>NovaMart · Order Data Pipeline</p>
    </div>
  </div>
  <div class="header-right">
    <div class="run-label">RUN ID: {run_id}</div>
    <div class="run-ts">{ts}</div>
  </div>
</header>

<main>

<!-- KPIs -->
<section>
  <div class="section-label">Pipeline Summary</div>
  <div class="kpis">
    <div class="kpi k-total">
      <div class="kpi-label">Total Records</div>
      <div class="kpi-val">{kpis['total']:,}</div>
      <div class="kpi-sub">Across all 3 datasets</div>
    </div>
    <div class="kpi k-clean">
      <div class="kpi-label">Clean Records</div>
      <div class="kpi-val">{kpis['clean']:,}</div>
      <div class="kpi-sub">Passed all quality gates</div>
    </div>
    <div class="kpi k-bad">
      <div class="kpi-label">Rejected Records</div>
      <div class="kpi-val">{kpis['rejected']:,}</div>
      <div class="kpi-sub">Sent to quarantine</div>
    </div>
    <div class="kpi k-rate">
      <div class="kpi-label">Overall Pass Rate</div>
      <div class="kpi-val">{kpis['pass_pct']}%</div>
      <div class="kpi-sub">Target ≥ 90%</div>
    </div>
  </div>
</section>

<!-- Charts -->
<section>
  <div class="section-label">Quality Breakdown</div>
  <div class="charts">
    <div class="chart-card">
      <h3>Pass Rate by Dataset</h3>
      <div class="chart-wrap"><canvas id="passChart"></canvas></div>
    </div>
    <div class="chart-card">
      <h3>Top Data Quality Issues</h3>
      <div class="chart-wrap"><canvas id="issueChart"></canvas></div>
    </div>
  </div>
</section>

<!-- Dataset detail -->
<section>
  <div class="section-label">Dataset Detail</div>
  <div class="card">
    <table class="data-table">
      <thead>
        <tr>
          <th>Dataset</th><th>Total</th>
          <th>Clean</th><th>Rejected</th>
          <th style="min-width:160px">Pass Rate</th>
        </tr>
      </thead>
      <tbody>{rows_html}</tbody>
    </table>
  </div>
</section>

<!-- Quarantine inspector -->
<section>
  <div class="section-label">Quarantine Inspector — Latest Rejected Records</div>
  <div class="card">
    <div class="tab-bar">{tab_btns}</div>
    {tab_panels}
  </div>
</section>

<!-- Run history -->
<section>
  <div class="section-label">Run History</div>
  <div class="card" style="padding:18px 22px;overflow-x:auto">
    {history_html}
  </div>
</section>

</main>
<footer>Data Quality Watchtower · NovaMart Engineering · Python + Pandas + SQLite</footer>

<script>
// Pass-rate chart
new Chart(document.getElementById('passChart'),{{
  type:'bar',
  data:{{
    labels:{labels},
    datasets:[
      {{label:'Pass %',data:{passes},backgroundColor:'rgba(34,197,94,.7)',borderColor:'#22c55e',borderWidth:1,borderRadius:6}},
      {{label:'Fail %',data:{fails},backgroundColor:'rgba(239,68,68,.35)',borderColor:'#ef4444',borderWidth:1,borderRadius:6}}
    ]
  }},
  options:{{
    responsive:true,maintainAspectRatio:false,
    scales:{{
      x:{{stacked:true,grid:{{color:'#1e2535'}},ticks:{{color:'#94a3b8'}}}},
      y:{{stacked:true,max:100,grid:{{color:'#1e2535'}},ticks:{{color:'#94a3b8',callback:v=>v+'%'}}}}
    }},
    plugins:{{legend:{{labels:{{color:'#94a3b8',font:{{size:11}}}}}}}}
  }}
}});

// Issues chart
new Chart(document.getElementById('issueChart'),{{
  type:'bar',
  data:{{
    labels:{i_labels},
    datasets:[{{
      label:'Occurrences',data:{i_counts},
      backgroundColor:'rgba(245,158,11,.7)',borderColor:'#f59e0b',
      borderWidth:1,borderRadius:6
    }}]
  }},
  options:{{
    indexAxis:'y',responsive:true,maintainAspectRatio:false,
    scales:{{
      x:{{grid:{{color:'#1e2535'}},ticks:{{color:'#94a3b8'}}}},
      y:{{grid:{{display:false}},ticks:{{color:'#94a3b8',font:{{size:10}}}}}}
    }},
    plugins:{{legend:{{display:false}}}}
  }}
}});

// Tab switcher
function switchTab(name){{
  document.querySelectorAll('.tab').forEach(b=>b.classList.remove('active'));
  document.querySelectorAll('.panel').forEach(p=>p.classList.remove('active'));
  document.getElementById('btn-'+name).classList.add('active');
  document.getElementById('panel-'+name).classList.add('active');
}}
</script>
</body>
</html>"""


# ─────────────────────────────────────────────────────────────────────────────
# Public entry point
# ─────────────────────────────────────────────────────────────────────────────

def generate_report(run_id: str) -> None:
    log.info("─" * 55)
    log.info("STAGE 5 — Generate Report")
    log.info("─" * 55)

    data = _fetch(run_id)
    m    = data["metrics"]
    if m.empty:
        log.warning("No metrics found — skipping report")
        return

    kpis   = _kpis(m)
    issues = _top_issues(m)
    ts     = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    hist_html = (data["history"]
                 .to_html(index=False, border=0, classes="q-table")
                 if not data["history"].empty else "<p class='no-data'>No history yet.</p>")

    html = _render(run_id, ts, kpis, m, issues, data["quarantine"], hist_html)
    REPORT_PATH.write_text(html, encoding="utf-8")
    log.info(f"  Report → {REPORT_PATH}")
