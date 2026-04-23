"""
generate_data.py — Synthetic Dataset Generator
================================================
Creates realistic fake data for NovaMart, an e-commerce retailer.
Intentional data quality problems are seeded so the pipeline has
something meaningful to catch and report on.

Problems injected
─────────────────
  customers : missing emails, malformed emails, bad dates, duplicates
  orders    : negative amounts, null amounts, bad dates, invalid statuses,
              FK violations (ghost customer IDs), duplicates
  payments  : missing payment method, invalid method, FK violations, duplicates
"""

import json
import random
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from src.config import RAW_CUSTOMERS, RAW_ORDERS, RAW_PAYMENTS, RAW_DIR
from src.logger import get_logger

log = get_logger("generate_data")

# ── Reproducibility ───────────────────────────────────────────────────────────
random.seed(42)

# ── Lookup tables ─────────────────────────────────────────────────────────────
FIRST  = ["Alice","Bob","Carol","David","Eve","Frank","Grace","Hank",
           "Iris","Jack","Karen","Leo","Mia","Noah","Olivia","Paul",
           "Quinn","Rosa","Sam","Tina","Uma","Victor","Wendy","Xander"]
LAST   = ["Smith","Johnson","Williams","Brown","Jones","Garcia",
           "Miller","Davis","Wilson","Moore","Taylor","Anderson","Thomas"]
DOMAINS = ["gmail.com","yahoo.com","outlook.com","retailmail.com","shopzone.net"]
CITIES  = ["New York","Los Angeles","Chicago","Houston","Phoenix",
            "San Diego","Dallas","Austin","Seattle","Miami"]
CATEGORIES = ["Electronics","Clothing","Books","Home & Garden","Sports",
               "Toys","Beauty","Automotive","Food","Tools"]
STATUSES = ["pending","completed","cancelled","refunded"]
METHODS  = ["credit_card","debit_card","paypal","bank_transfer"]


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _rand_date(start: int = 2023, end: int = 2024) -> str:
    s = datetime(start, 1, 1)
    e = datetime(end, 12, 31)
    return (s + timedelta(days=random.randint(0, (e - s).days))).strftime("%Y-%m-%d")


def _rand_email(first: str, last: str) -> str:
    sep = random.choice([".", "_", ""])
    return f"{first.lower()}{sep}{last.lower()}@{random.choice(DOMAINS)}"


# ─────────────────────────────────────────────────────────────────────────────
# Customers  (CSV)
# ─────────────────────────────────────────────────────────────────────────────

def _make_customers(n: int = 200) -> pd.DataFrame:
    rows = []
    for i in range(1, n + 1):
        fn, ln = random.choice(FIRST), random.choice(LAST)
        email  = _rand_email(fn, ln)
        dob    = _rand_date()

        # ── inject problems ──────────────────────────────────────────────────
        # ~6 % missing email
        if random.random() < 0.06:
            email = None
        # ~5 % malformed email (but not already None)
        elif random.random() < 0.05:
            email = random.choice([
                f"{fn}@",
                f"@{random.choice(DOMAINS)}",
                f"{fn}.{ln}",
                f"{fn}@@{random.choice(DOMAINS)}",
            ])

        # ~3 % bad date
        if random.random() < 0.03:
            dob = random.choice(["32-13-2023", "not-a-date", "2023/99/01", ""])

        rows.append({
            "customer_id": i,
            "first_name":  fn,
            "last_name":   ln,
            "email":       email,
            "city":        random.choice(CITIES),
            "signup_date": dob,
        })

    df = pd.DataFrame(rows)
    # inject 10 duplicate rows
    df = pd.concat([df, df.sample(10, random_state=1)], ignore_index=True)
    log.info(f"  customers: {len(df)} rows (10 duplicates injected)")
    return df


# ─────────────────────────────────────────────────────────────────────────────
# Orders  (JSON)
# ─────────────────────────────────────────────────────────────────────────────

def _make_orders(valid_cust_ids: list, n: int = 500) -> list[dict]:
    ghost_ids = [8001, 8002, 8003, 8004]   # FK violations

    rows = []
    for i in range(1, n + 1):
        cust_id = random.choice(valid_cust_ids)
        amount  = round(random.uniform(10.0, 3000.0), 2)
        odate   = _rand_date()
        status  = random.choice(STATUSES)

        # ── inject problems ──────────────────────────────────────────────────
        if random.random() < 0.05:                     # FK violation
            cust_id = random.choice(ghost_ids)
        if random.random() < 0.04:                     # negative amount
            amount = round(random.uniform(-500, -0.01), 2)
        if random.random() < 0.03:                     # null amount
            amount = None
        if random.random() < 0.03:                     # bad date
            odate = random.choice(["2024-13-45", "not-a-date", "00/00/0000"])
        if random.random() < 0.03:                     # invalid status
            status = random.choice(["shipped", "DONE", "error", None])

        rows.append({
            "order_id":         i,
            "customer_id":      cust_id,
            "product_category": random.choice(CATEGORIES),
            "amount":           amount,
            "order_date":       odate,
            "status":           status,
        })

    # inject 15 duplicate rows
    dups = random.sample(rows, 15)
    rows.extend(dups)
    log.info(f"  orders: {len(rows)} rows (15 duplicates injected)")
    return rows


# ─────────────────────────────────────────────────────────────────────────────
# Payments  (CSV)
# ─────────────────────────────────────────────────────────────────────────────

def _make_payments(valid_order_ids: list, n: int = 450) -> pd.DataFrame:
    ghost_orders = [9001, 9002, 9003]
    sampled = random.sample(valid_order_ids, min(n, len(valid_order_ids)))

    rows = []
    for i, oid in enumerate(sampled, 1):
        method = random.choice(METHODS)
        pdate  = _rand_date()
        amount = round(random.uniform(10.0, 3000.0), 2)

        # ── inject problems ──────────────────────────────────────────────────
        if random.random() < 0.03:                     # FK violation
            oid = random.choice(ghost_orders)
        if random.random() < 0.04:                     # missing method
            method = None
        elif random.random() < 0.03:                   # invalid method
            method = random.choice(["cash", "crypto", "barter"])
        if random.random() < 0.03:                     # missing date
            pdate = None

        rows.append({
            "payment_id":     i,
            "order_id":       oid,
            "payment_method": method,
            "paid_amount":    amount,
            "payment_date":   pdate,
        })

    df = pd.DataFrame(rows)
    df = pd.concat([df, df.sample(10, random_state=2)], ignore_index=True)
    log.info(f"  payments: {len(df)} rows (10 duplicates injected)")
    return df


# ─────────────────────────────────────────────────────────────────────────────
# Public entry point
# ─────────────────────────────────────────────────────────────────────────────

def generate_all() -> None:
    """Generate all three raw datasets and write them to data/raw/."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    log.info("Generating synthetic NovaMart datasets...")

    # Customers ➜ CSV
    cust_df = _make_customers(200)
    cust_df.to_csv(RAW_CUSTOMERS, index=False)

    # Orders ➜ JSON
    valid_ids = list(range(1, 201))
    orders = _make_orders(valid_ids, 500)
    RAW_ORDERS.write_text(json.dumps(orders, indent=2))

    # Payments ➜ CSV
    pay_df = _make_payments(list(range(1, 501)), 450)
    pay_df.to_csv(RAW_PAYMENTS, index=False)

    log.info("Raw data written to data/raw/")
    log.info(f"  {RAW_CUSTOMERS.name}  ({RAW_CUSTOMERS.stat().st_size // 1024} KB)")
    log.info(f"  {RAW_ORDERS.name}     ({RAW_ORDERS.stat().st_size // 1024} KB)")
    log.info(f"  {RAW_PAYMENTS.name}   ({RAW_PAYMENTS.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    generate_all()
