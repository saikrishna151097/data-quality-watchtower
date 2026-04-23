"""
config.py — Central Configuration
==================================
All file paths, database settings, and business-rule thresholds
live here. Changing one value here affects the entire pipeline.
"""

from pathlib import Path

# ── Project root ──────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parent.parent

# ── Directory paths ───────────────────────────────────────────────────────────
DATA_DIR       = ROOT / "data"
RAW_DIR        = DATA_DIR / "raw"
CLEAN_DIR      = DATA_DIR / "clean"
QUARANTINE_DIR = DATA_DIR / "quarantine"
REPORTS_DIR    = ROOT / "reports"
LOGS_DIR       = ROOT / "logs"

# ── Raw source files ──────────────────────────────────────────────────────────
RAW_CUSTOMERS = RAW_DIR / "customers.csv"
RAW_ORDERS    = RAW_DIR / "orders.json"
RAW_PAYMENTS  = RAW_DIR / "payments.csv"

# ── Database ──────────────────────────────────────────────────────────────────
DB_PATH = ROOT / "watchtower.db"
DB_URL  = f"sqlite:///{DB_PATH}"

# ── Business-rule thresholds ──────────────────────────────────────────────────
MIN_ORDER_AMOUNT    = 0.01        # orders below this are invalid
MAX_ORDER_AMOUNT    = 50_000.00   # orders above this are suspicious
DATE_FORMAT         = "%Y-%m-%d"
EMAIL_REGEX         = r"^[\w\.\+\-]+@[\w\-]+\.[a-zA-Z]{2,}$"

VALID_ORDER_STATUSES    = {"pending", "completed", "cancelled", "refunded"}
VALID_PAYMENT_METHODS   = {"credit_card", "debit_card", "paypal", "bank_transfer"}

# ── Pipeline identity ─────────────────────────────────────────────────────────
PIPELINE_NAME   = "DataQualityWatchtower"
REPORT_PATH     = REPORTS_DIR / "quality_report.html"
