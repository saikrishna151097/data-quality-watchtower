# 🏰 Data Quality Watchtower

> *Stopping bad order data before it reaches NovaMart's reporting systems.*

[![CI](https://github.com/YOUR_USERNAME/data-quality-watchtower/actions/workflows/ci.yml/badge.svg)](https://github.com/YOUR_USERNAME/data-quality-watchtower/actions/workflows/ci.yml)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-blue?logo=python&logoColor=white)](https://python.org)
[![Pandas](https://img.shields.io/badge/Pandas-2.2-150458?logo=pandas)](https://pandas.pydata.org)
[![SQLite](https://img.shields.io/badge/SQLite-3-003B57?logo=sqlite)](https://sqlite.org)
[![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)](https://docker.com)
[![Tests](https://img.shields.io/badge/Tests-60%20passing-22c55e?logo=pytest)](https://pytest.org)

---

## Business Problem

NovaMart's analytics team kept seeing wrong revenue figures.
After investigation, the root cause was simple: **dirty order data
was flowing straight into the reporting database** — null amounts,
duplicate records, orders referencing customers that didn't exist.

This pipeline is the fix. Every record is inspected before it reaches
the database. Clean records go to reporting tables; bad records go to
quarantine with a clear rejection reason so the source system can be fixed.

---

## How It Works

```
CSV / JSON  →  Ingest  →  Validate  →  Split  →  Database  →  Dashboard
                          (schema +             clean tables
                           business             quarantine
                           rules)               quality_metrics
```

Six pipeline stages, clearly separated so each one can be tested and
swapped independently.

---

## Tech Stack

| Layer | Tool | Why |
|-------|------|-----|
| Language | Python 3.12 | Industry standard for data pipelines |
| Transforms | Pandas 2.2 | Fast, readable DataFrame operations |
| Database | SQLite + SQLAlchemy | Zero-config; swap to Postgres in one line |
| Orchestration | Python workflow runner | Same stage logic as Airflow, no overhead |
| Containers | Docker + Compose | One command runs everything |
| Tests | pytest (60 tests) | Every validation rule is unit tested |
| Dashboard | HTML + Chart.js | Self-contained, no server required |
| Logging | Python logging (rotating) | Console + file output per run |

---

## Data Quality Checks

| Rule | Datasets | Catches |
|------|----------|---------|
| Required fields not null | All | Missing IDs, names, dates |
| Email format (regex) | Customers | `alice@`, `@gmail.com`, `not-email` |
| Date format YYYY-MM-DD | All | `32/13/2023`, `not-a-date` |
| Amount > 0 | Orders, Payments | Negative amounts, null amounts |
| Amount ≤ $50,000 | Orders | Suspiciously large orders |
| Valid status enum | Orders | `shipped`, `DONE`, `error` |
| Valid payment method | Payments | `cash`, `crypto`, `barter` |
| Duplicate records | All | Same ID appearing multiple times |
| FK: customer exists | Orders | Orders with no matching customer |
| FK: order exists | Payments | Payments with no matching order |

---

## Folder Structure

```
data-quality-watchtower/
│
├── src/
│   ├── config.py          ← all settings in one place
│   ├── logger.py          ← rotating log setup
│   ├── generate_data.py   ← synthetic NovaMart data with defects
│   ├── ingest.py          ← Stage 1: read raw CSV / JSON
│   ├── validate.py        ← Stages 2+3: schema + business rules
│   ├── load.py            ← Stage 4: write to SQLite
│   ├── report.py          ← Stage 5: generate HTML dashboard
│   └── pipeline.py        ← orchestrator (runs all stages)
│
├── tests/
│   └── test_validate.py   ← 60 unit tests
│
├── data/
│   ├── raw/               ← source files (CSV, JSON)
│   ├── clean/             ← (reserved for CSV exports)
│   └── quarantine/        ← (reserved for CSV exports)
│
├── reports/
│   └── quality_report.html   ← generated dashboard
│
├── logs/
│   └── pipeline.log          ← rotating log file
│
├── docs/
│   └── ARCHITECTURE.md       ← system diagram + DB schema
│
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

---

## Setup & Run

### Option A — Docker (recommended, zero setup)

```bash
git clone https://github.com/YOUR_USERNAME/data-quality-watchtower.git
cd data-quality-watchtower

# Run the full pipeline
docker compose up --build

# Then open the dashboard
start reports\quality_report.html      # Windows
open reports/quality_report.html       # macOS / Linux
```

### Option B — Local Python

```bash
# Clone and enter the project
git clone https://github.com/YOUR_USERNAME/data-quality-watchtower.git
cd data-quality-watchtower

# Create virtual environment
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS / Linux

# Install dependencies
pip install -r requirements.txt

# Generate data + run all pipeline stages
python -m src.pipeline

# Open the dashboard
start reports\quality_report.html
```

---

## Run Commands

```bash
# Full pipeline (generate fresh data → validate → load → report)
python -m src.pipeline

# Re-run on existing data (skip generation)
python -m src.pipeline --no-generate

# Unit tests
pytest tests/ -v

# Unit tests + coverage report
pytest tests/ -v --cov=src --cov-report=term-missing

# Tests in Docker
docker compose run tests
```

---

## Sample Results

One pipeline run across **1,185 total records**:

| Dataset | Total | Clean | Rejected | Pass Rate |
|---------|-------|-------|----------|-----------|
| customers | 210 | 180 | 30 | 85.7% |
| orders | 515 | 374 | 141 | 72.6% |
| payments | 460 | 309 | 151 | 67.2% |

Rejected rows carry a `_rejection_reasons` column, for example:
```
FK_VIOLATION:customer_id | INVALID_DATE:order_date
INVALID_AMOUNT:zero_or_negative
DUPLICATE
```

---

## Dashboard

After running the pipeline, open `reports/quality_report.html` in any browser.

The dashboard shows:
- KPI cards — total / clean / rejected / pass rate
- Stacked bar chart — pass vs fail per dataset
- Horizontal bar — top issue categories by frequency
- Quarantine inspector — browse the latest rejected records per dataset
- Run history — all previous pipeline runs

---

## Configuration

All thresholds live in `src/config.py`. Change one value, the entire pipeline picks it up:

```python
MIN_ORDER_AMOUNT    = 0.01          # orders below this → rejected
MAX_ORDER_AMOUNT    = 50_000.00     # orders above this → rejected
DATE_FORMAT         = "%Y-%m-%d"    # expected date format
VALID_ORDER_STATUSES = {pending, completed, cancelled, refunded}
```

**Switching to PostgreSQL** — change one line in `config.py`:
```python
DB_URL = "postgresql://user:password@localhost:5432/watchtower"
```
No other changes needed.

---

## Contact

**Sai Krishna** — [github.com/saikrishna151097](https://github.com/saikrishna151097)
