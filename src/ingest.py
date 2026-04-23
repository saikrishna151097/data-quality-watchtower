"""
ingest.py — Stage 1: Raw Data Ingestion
=========================================
Reads raw files from data/raw/ into Pandas DataFrames.
All columns are loaded as strings so validation can inspect
raw values without Python auto-casting hiding problems.
Two metadata columns are added to every row:
  _source       name of the source file
  _ingested_at  UTC timestamp of this ingest run
"""

import json
from datetime import datetime, timezone

import pandas as pd

from src.config import RAW_CUSTOMERS, RAW_ORDERS, RAW_PAYMENTS
from src.logger import get_logger

log = get_logger("ingest")

_NOW = datetime.now(timezone.utc).isoformat()


def _stamp(df: pd.DataFrame, source: str) -> pd.DataFrame:
    """Add pipeline metadata columns to a DataFrame."""
    df = df.copy()
    df["_source"]      = source
    df["_ingested_at"] = _NOW
    return df


def load_customers() -> pd.DataFrame:
    log.info(f"Reading {RAW_CUSTOMERS.name} ...")
    df = pd.read_csv(RAW_CUSTOMERS, dtype=str, keep_default_na=False)
    df.replace("", pd.NA, inplace=True)
    df = _stamp(df, RAW_CUSTOMERS.name)
    log.info(f"  → {len(df):,} rows loaded")
    return df


def load_orders() -> pd.DataFrame:
    log.info(f"Reading {RAW_ORDERS.name} ...")
    raw = json.loads(RAW_ORDERS.read_text())
    df  = pd.DataFrame(raw).astype(str)
    df.replace({"None": pd.NA, "nan": pd.NA, "": pd.NA}, inplace=True)
    df = _stamp(df, RAW_ORDERS.name)
    log.info(f"  → {len(df):,} rows loaded")
    return df


def load_payments() -> pd.DataFrame:
    log.info(f"Reading {RAW_PAYMENTS.name} ...")
    df = pd.read_csv(RAW_PAYMENTS, dtype=str, keep_default_na=False)
    df.replace("", pd.NA, inplace=True)
    df = _stamp(df, RAW_PAYMENTS.name)
    log.info(f"  → {len(df):,} rows loaded")
    return df


def ingest_all() -> dict[str, pd.DataFrame]:
    """
    Run all three loaders and return a dict of raw DataFrames.
    Raises FileNotFoundError if any source file is missing.
    """
    for f in (RAW_CUSTOMERS, RAW_ORDERS, RAW_PAYMENTS):
        if not f.exists():
            raise FileNotFoundError(
                f"Missing: {f}  →  Run 'python -m src.generate_data' first."
            )

    log.info("─" * 55)
    log.info("STAGE 1 — Ingest")
    log.info("─" * 55)

    raw = {
        "customers": load_customers(),
        "orders":    load_orders(),
        "payments":  load_payments(),
    }

    total = sum(len(v) for v in raw.values())
    log.info(f"Ingest complete — {total:,} total rows across 3 datasets")
    return raw
