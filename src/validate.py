"""
validate.py — Stages 2 & 3: Schema Validation + Business Rule Checks
======================================================================
Two layers of checks run on every row:

  Schema checks   — Is the row structurally readable?
                    (required fields present, no nulls on key columns)

  Business checks — Does the data make business sense?
                    (valid email, parseable date, positive amount, FK exists…)

Each failing row gets a '_rejection_reasons' column that lists every
rule that failed, separated by  |  so the dashboard can count them.

Public API
──────────
  validate_all(raw) → (clean_dict, rejected_dict, metrics_list)
"""

import re
from datetime import datetime

import pandas as pd

from src.config import (
    DATE_FORMAT, EMAIL_REGEX,
    MIN_ORDER_AMOUNT, MAX_ORDER_AMOUNT,
    VALID_ORDER_STATUSES, VALID_PAYMENT_METHODS,
)
from src.logger import get_logger

log = get_logger("validate")


# ─────────────────────────────────────────────────────────────────────────────
# Atomic check functions
# (kept as plain functions so unit tests can import and test them directly)
# ─────────────────────────────────────────────────────────────────────────────

def is_not_null(value) -> bool:
    """Return True when value is not null / empty / 'None' string."""
    if pd.isna(value):
        return False
    return str(value).strip() not in ("", "None", "nan")


def is_valid_email(value) -> bool:
    """Return True when value matches a basic e-mail pattern."""
    if not is_not_null(value):
        return False
    return bool(re.fullmatch(EMAIL_REGEX, str(value).strip()))


def is_valid_date(value) -> bool:
    """Return True when value can be parsed as YYYY-MM-DD."""
    if not is_not_null(value):
        return False
    try:
        datetime.strptime(str(value).strip(), DATE_FORMAT)
        return True
    except ValueError:
        return False


def is_positive_amount(value) -> bool:
    """Return True when value is a number >= MIN_ORDER_AMOUNT."""
    if pd.isna(value):
        return False
    try:
        return float(value) >= MIN_ORDER_AMOUNT
    except (ValueError, TypeError):
        return False


def is_within_max(value) -> bool:
    """Return True when value is a number <= MAX_ORDER_AMOUNT."""
    if pd.isna(value):
        return False
    try:
        return float(value) <= MAX_ORDER_AMOUNT
    except (ValueError, TypeError):
        return False


def is_valid_enum(value, allowed: set) -> bool:
    """Return True when value.lower() is in the allowed set."""
    if not is_not_null(value):
        return False
    return str(value).strip().lower() in allowed


# ─────────────────────────────────────────────────────────────────────────────
# Row-level validators
# ─────────────────────────────────────────────────────────────────────────────

def check_customer(row: pd.Series) -> list[str]:
    """Return list of failure reasons for one customer row (empty = valid)."""
    failures = []
    if not is_not_null(row.get("customer_id")):
        failures.append("MISSING:customer_id")
    if not is_not_null(row.get("first_name")):
        failures.append("MISSING:first_name")
    if not is_not_null(row.get("last_name")):
        failures.append("MISSING:last_name")
    if not is_not_null(row.get("email")):
        failures.append("MISSING:email")
    elif not is_valid_email(row.get("email")):
        failures.append("INVALID_EMAIL")
    if not is_valid_date(row.get("signup_date")):
        failures.append("INVALID_DATE:signup_date")
    if not is_not_null(row.get("city")):
        failures.append("MISSING:city")
    return failures


def check_order(row: pd.Series, valid_cust_ids: set) -> list[str]:
    """Return list of failure reasons for one order row."""
    failures = []
    if not is_not_null(row.get("order_id")):
        failures.append("MISSING:order_id")

    cid = row.get("customer_id")
    if not is_not_null(cid):
        failures.append("MISSING:customer_id")
    elif str(cid).strip() not in valid_cust_ids:
        failures.append("FK_VIOLATION:customer_id")

    if not is_positive_amount(row.get("amount")):
        failures.append("INVALID_AMOUNT:zero_or_negative")
    elif not is_within_max(row.get("amount")):
        failures.append("INVALID_AMOUNT:exceeds_max")

    if not is_valid_date(row.get("order_date")):
        failures.append("INVALID_DATE:order_date")

    if not is_valid_enum(row.get("status"), VALID_ORDER_STATUSES):
        failures.append("INVALID_STATUS")
    return failures


def check_payment(row: pd.Series, valid_order_ids: set) -> list[str]:
    """Return list of failure reasons for one payment row."""
    failures = []
    if not is_not_null(row.get("payment_id")):
        failures.append("MISSING:payment_id")

    oid = row.get("order_id")
    if not is_not_null(oid):
        failures.append("MISSING:order_id")
    elif str(oid).strip() not in valid_order_ids:
        failures.append("FK_VIOLATION:order_id")

    if not is_valid_enum(row.get("payment_method"), VALID_PAYMENT_METHODS):
        failures.append("INVALID_PAYMENT_METHOD")

    if not is_positive_amount(row.get("paid_amount")):
        failures.append("INVALID_AMOUNT:paid_amount")

    if not is_valid_date(row.get("payment_date")):
        failures.append("INVALID_DATE:payment_date")
    return failures


# ─────────────────────────────────────────────────────────────────────────────
# Deduplication helper
# ─────────────────────────────────────────────────────────────────────────────

def _dedup(df: pd.DataFrame, key: str, label: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Split df into (unique_rows, duplicate_rows) on `key`.
    First occurrence is kept; all extras go to duplicates.
    """
    is_dup = df.duplicated(subset=[key], keep="first")
    dupes  = df[is_dup].copy()
    if not dupes.empty:
        dupes["_rejection_reasons"] = "DUPLICATE"
    log.info(f"  dedup [{label}]: {len(df)} → {(~is_dup).sum()} rows "
             f"({is_dup.sum()} duplicates removed)")
    return df[~is_dup].copy(), dupes


# ─────────────────────────────────────────────────────────────────────────────
# Per-dataset validation pipelines
# ─────────────────────────────────────────────────────────────────────────────

def _run_checks(df: pd.DataFrame, check_fn, **kwargs) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """
    Apply check_fn to every row. Returns (clean, rejected, issue_counts).
    issue_counts maps each failure code to how many rows triggered it.
    """
    reasons_series = df.apply(lambda r: check_fn(r, **kwargs), axis=1)
    mask_bad       = reasons_series.map(len) > 0

    clean_df    = df[~mask_bad].copy()
    rejected_df = df[mask_bad].copy()
    if not rejected_df.empty:
        rejected_df["_rejection_reasons"] = reasons_series[mask_bad].map(" | ".join)

    # tally individual issue codes for the metrics table
    issue_counts: dict[str, int] = {}
    for reason_list in reasons_series[mask_bad]:
        for r in reason_list:
            code = r.split(":")[0]
            issue_counts[code] = issue_counts.get(code, 0) + 1

    return clean_df, rejected_df, issue_counts


def validate_customers(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    log.info(f"Validating {len(df):,} customer rows ...")
    df, dups = _dedup(df, "customer_id", "customers")
    clean, bad, issues = _run_checks(df, check_customer)
    rejected = pd.concat([dups, bad], ignore_index=True)
    if dups is not None and not dups.empty:
        issues["DUPLICATE"] = issues.get("DUPLICATE", 0) + len(dups)
    log.info(f"  → clean={len(clean):,}  rejected={len(rejected):,}")
    return clean, rejected, issues


def validate_orders(df: pd.DataFrame, valid_cust_ids: set) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    log.info(f"Validating {len(df):,} order rows ...")
    df, dups = _dedup(df, "order_id", "orders")
    clean, bad, issues = _run_checks(df, check_order, valid_cust_ids=valid_cust_ids)
    rejected = pd.concat([dups, bad], ignore_index=True)
    if dups is not None and not dups.empty:
        issues["DUPLICATE"] = issues.get("DUPLICATE", 0) + len(dups)
    log.info(f"  → clean={len(clean):,}  rejected={len(rejected):,}")
    return clean, rejected, issues


def validate_payments(df: pd.DataFrame, valid_order_ids: set) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    log.info(f"Validating {len(df):,} payment rows ...")
    df, dups = _dedup(df, "payment_id", "payments")
    clean, bad, issues = _run_checks(df, check_payment, valid_order_ids=valid_order_ids)
    rejected = pd.concat([dups, bad], ignore_index=True)
    if dups is not None and not dups.empty:
        issues["DUPLICATE"] = issues.get("DUPLICATE", 0) + len(dups)
    log.info(f"  → clean={len(clean):,}  rejected={len(rejected):,}")
    return clean, rejected, issues


# ─────────────────────────────────────────────────────────────────────────────
# Orchestrated entry point
# ─────────────────────────────────────────────────────────────────────────────

def validate_all(raw: dict[str, pd.DataFrame]) -> tuple[dict, dict, list[dict]]:
    """
    Validate all three datasets in dependency order:
      customers → orders (needs valid customer IDs) → payments (needs valid order IDs)

    Returns
    -------
    clean     : {"customers": df, "orders": df, "payments": df}
    rejected  : {"customers": df, "orders": df, "payments": df}
    metrics   : list of metric dicts, one per dataset
    """
    log.info("─" * 55)
    log.info("STAGE 2 & 3 — Validate")
    log.info("─" * 55)

    # 1. Customers
    c_clean, c_rej, c_issues = validate_customers(raw["customers"])
    valid_cust_ids = set(c_clean["customer_id"].astype(str))

    # 2. Orders — FK check against clean customers
    o_clean, o_rej, o_issues = validate_orders(raw["orders"], valid_cust_ids)
    valid_order_ids = set(o_clean["order_id"].astype(str))

    # 3. Payments — FK check against clean orders
    p_clean, p_rej, p_issues = validate_payments(raw["payments"], valid_order_ids)

    clean    = {"customers": c_clean, "orders": o_clean, "payments": p_clean}
    rejected = {"customers": c_rej,   "orders": o_rej,   "payments": p_rej}

    metrics = []
    for name in ("customers", "orders", "payments"):
        total   = len(raw[name])
        n_clean = len(clean[name])
        n_bad   = len(rejected[name])
        pct     = round(n_clean / total * 100, 1) if total else 0.0
        log.info(f"  [{name:10}] total={total:4d}  clean={n_clean:4d}  "
                 f"rejected={n_bad:4d}  pass={pct}%")
        metrics.append({
            "dataset":          name,
            "total":            total,
            "clean":            n_clean,
            "rejected":         n_bad,
            "pass_rate_pct":    pct,
            "issue_counts":     {"customers": c_issues,
                                 "orders":    o_issues,
                                 "payments":  p_issues}[name],
        })

    return clean, rejected, metrics
