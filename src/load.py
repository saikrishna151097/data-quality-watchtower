"""
load.py — Stage 4: Load to Database
=====================================
Writes clean records, quarantine records, and quality metrics
to SQLite using SQLAlchemy.

Table layout
────────────
  CLEAN ZONE     customers | orders | payments
  QUARANTINE     customers_quarantine | orders_quarantine | payments_quarantine
  METRICS        quality_metrics
"""

import json
from datetime import datetime, timezone

import pandas as pd
import sqlalchemy as sa
from sqlalchemy import text

from src.config import DB_URL
from src.logger import get_logger

log = get_logger("load")


# ─────────────────────────────────────────────────────────────────────────────
# DDL — create tables if they don't exist
# ─────────────────────────────────────────────────────────────────────────────

_DDL = """
CREATE TABLE IF NOT EXISTS customers (
    customer_id  TEXT PRIMARY KEY,
    first_name   TEXT, last_name TEXT, email TEXT,
    city TEXT, signup_date TEXT,
    _source TEXT, _ingested_at TEXT, _loaded_at TEXT
);
CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT, product_category TEXT,
    amount REAL, order_date TEXT, status TEXT,
    _source TEXT, _ingested_at TEXT, _loaded_at TEXT
);
CREATE TABLE IF NOT EXISTS payments (
    payment_id TEXT PRIMARY KEY,
    order_id TEXT, payment_method TEXT,
    paid_amount REAL, payment_date TEXT,
    _source TEXT, _ingested_at TEXT, _loaded_at TEXT
);

CREATE TABLE IF NOT EXISTS customers_quarantine (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id TEXT, first_name TEXT, last_name TEXT,
    email TEXT, city TEXT, signup_date TEXT,
    _source TEXT, _ingested_at TEXT,
    _rejection_reasons TEXT, _quarantined_at TEXT
);
CREATE TABLE IF NOT EXISTS orders_quarantine (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id TEXT, customer_id TEXT, product_category TEXT,
    amount TEXT, order_date TEXT, status TEXT,
    _source TEXT, _ingested_at TEXT,
    _rejection_reasons TEXT, _quarantined_at TEXT
);
CREATE TABLE IF NOT EXISTS payments_quarantine (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    payment_id TEXT, order_id TEXT, payment_method TEXT,
    paid_amount TEXT, payment_date TEXT,
    _source TEXT, _ingested_at TEXT,
    _rejection_reasons TEXT, _quarantined_at TEXT
);

CREATE TABLE IF NOT EXISTS quality_metrics (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id           TEXT,
    run_timestamp    TEXT,
    dataset          TEXT,
    total_records    INTEGER,
    clean_records    INTEGER,
    rejected_records INTEGER,
    pass_rate_pct    REAL,
    issue_counts_json TEXT
);
"""

# Column lists per table (only write what the schema expects)
_CLEAN_COLS = {
    "customers": ["customer_id","first_name","last_name","email",
                  "city","signup_date","_source","_ingested_at","_loaded_at"],
    "orders":    ["order_id","customer_id","product_category","amount",
                  "order_date","status","_source","_ingested_at","_loaded_at"],
    "payments":  ["payment_id","order_id","payment_method","paid_amount",
                  "payment_date","_source","_ingested_at","_loaded_at"],
}
_QUARANTINE_COLS = {
    "customers": ["customer_id","first_name","last_name","email","city",
                  "signup_date","_source","_ingested_at",
                  "_rejection_reasons","_quarantined_at"],
    "orders":    ["order_id","customer_id","product_category","amount",
                  "order_date","status","_source","_ingested_at",
                  "_rejection_reasons","_quarantined_at"],
    "payments":  ["payment_id","order_id","payment_method","paid_amount",
                  "payment_date","_source","_ingested_at",
                  "_rejection_reasons","_quarantined_at"],
}


def _engine() -> sa.Engine:
    return sa.create_engine(DB_URL, echo=False)


def _init_schema(engine: sa.Engine) -> None:
    with engine.connect() as conn:
        for stmt in _DDL.strip().split(";"):
            s = stmt.strip()
            if s:
                conn.execute(text(s))
        conn.commit()
    log.info("  DB schema ready")


def _write(df: pd.DataFrame, table: str, cols: list[str], engine: sa.Engine, ts: str) -> int:
    if df.empty:
        return 0
    df = df.copy()
    df["_loaded_at"] = ts
    keep = [c for c in cols if c in df.columns]
    df[keep].to_sql(table, con=engine, if_exists="append", index=False, method="multi")
    return len(df)


def _write_quarantine(df: pd.DataFrame, dataset: str, cols: list[str],
                      engine: sa.Engine, ts: str) -> int:
    if df.empty:
        return 0
    df = df.copy()
    df["_quarantined_at"] = ts
    if "_rejection_reasons" not in df.columns:
        df["_rejection_reasons"] = "UNKNOWN"
    keep = [c for c in cols if c in df.columns]
    df[keep].to_sql(f"{dataset}_quarantine", con=engine,
                    if_exists="append", index=False, method="multi")
    return len(df)


def load_all(
    raw:      dict[str, pd.DataFrame],
    clean:    dict[str, pd.DataFrame],
    rejected: dict[str, pd.DataFrame],
    metrics:  list[dict],
    run_id:   str,
) -> None:
    """
    Full load stage:
      1. Initialise DB schema
      2. Write clean records
      3. Write quarantine records
      4. Write quality metrics
    """
    log.info("─" * 55)
    log.info("STAGE 4 — Load to Database")
    log.info("─" * 55)

    engine = _engine()
    _init_schema(engine)
    ts = datetime.now(timezone.utc).isoformat()

    # ── Clean zone ────────────────────────────────────────────────────────────
    for name in ("customers", "orders", "payments"):
        n = _write(clean[name], name, _CLEAN_COLS[name], engine, ts)
        log.info(f"  clean [{name}]: {n:,} rows written")

    # ── Quarantine ────────────────────────────────────────────────────────────
    for name in ("customers", "orders", "payments"):
        n = _write_quarantine(rejected[name], name, _QUARANTINE_COLS[name], engine, ts)
        log.info(f"  quarantine [{name}]: {n:,} rows written")

    # ── Quality metrics ───────────────────────────────────────────────────────
    metric_rows = []
    for m in metrics:
        metric_rows.append({
            "run_id":            run_id,
            "run_timestamp":     ts,
            "dataset":           m["dataset"],
            "total_records":     m["total"],
            "clean_records":     m["clean"],
            "rejected_records":  m["rejected"],
            "pass_rate_pct":     m["pass_rate_pct"],
            "issue_counts_json": json.dumps(m["issue_counts"]),
        })
    pd.DataFrame(metric_rows).to_sql(
        "quality_metrics", con=engine, if_exists="append", index=False
    )
    log.info(f"  quality_metrics: {len(metric_rows)} rows written (run_id={run_id})")
    log.info("Load complete")
