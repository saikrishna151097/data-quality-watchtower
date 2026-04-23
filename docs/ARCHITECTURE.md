# Architecture — Data Quality Watchtower

## System Diagram

```
┌──────────────────────────────────────────────────────────────────────────┐
│                        NovaMart Order Pipeline                           │
└──────────────────────────────────────────────────────────────────────────┘

  RAW SOURCES              PIPELINE STAGES                    OUTPUTS
  ───────────              ───────────────────────────        ─────────────

  customers.csv  ───┐
                    │   ┌────────────────────────┐
  orders.json    ───┼──▶│  Stage 1: INGEST        │
                    │   │  • Read CSV / JSON       │
  payments.csv   ───┘   │  • Add metadata cols     │
                        └──────────┬─────────────-┘
                                   │
                        ┌──────────▼──────────────┐
                        │  Stage 2: SCHEMA CHECK   │
                        │  • Required columns?     │
                        │  • Null key fields?      │
                        └──────────┬──────────────┘
                                   │
                        ┌──────────▼──────────────┐
                        │  Stage 3: BUSINESS RULES │
                        │  • Valid email?          │
                        │  • Parseable date?       │
                        │  • Positive amount?      │
                        │  • Valid status/method?  │
                        │  • FK integrity?         │
                        │  • Duplicates?           │
                        └──────────┬──────────────┘
                                   │
                        ┌──────────▼──────────────┐
                        │  Stage 4: LOAD           │
                        └───┬──────────────┬───────┘
                            │              │
                    ┌───────▼────┐   ┌─────▼──────────┐
                    │ CLEAN ZONE │   │  QUARANTINE     │
                    │ customers  │   │  *_quarantine   │
                    │ orders     │   │  + reasons col  │
                    │ payments   │   └─────────────────┘
                    └────────────┘
                            │              │
                            └──────┬───────┘
                                   │
                        ┌──────────▼──────────────┐
                        │  quality_metrics table   │
                        └──────────┬──────────────┘
                                   │
                        ┌──────────▼──────────────┐
                        │  Stage 5: HTML REPORT    │
                        │  • KPI cards             │
                        │  • Pass-rate charts      │
                        │  • Quarantine inspector  │
                        │  • Run history           │
                        └─────────────────────────┘
```

## Database Schema

### Clean Tables

```
customers          orders              payments
──────────         ──────────          ──────────
customer_id (PK)   order_id (PK)       payment_id (PK)
first_name         customer_id (FK)    order_id (FK)
last_name          product_category    payment_method
email              amount              paid_amount
city               order_date          payment_date
signup_date        status              _source
_source            _source             _ingested_at
_ingested_at       _ingested_at        _loaded_at
_loaded_at         _loaded_at
```

### Quarantine Tables

Same columns as clean tables, plus:
```
_rejection_reasons   TEXT    pipe-separated list of failed rule codes
_quarantined_at      TEXT    ISO timestamp
id                   INTEGER auto-increment surrogate key
```

### quality_metrics

```
id                  INTEGER  PK
run_id              TEXT     unique per pipeline execution
run_timestamp       TEXT     ISO UTC timestamp
dataset             TEXT     customers | orders | payments
total_records       INTEGER
clean_records       INTEGER
rejected_records    INTEGER
pass_rate_pct       REAL
issue_counts_json   TEXT     JSON: {"FK_VIOLATION": 27, "INVALID_EMAIL": 14, ...}
```

## Tech Choices

| Decision | Choice | Reason |
|----------|--------|--------|
| Language | Python 3.12 | Industry standard for data engineering |
| Transforms | Pandas 2.x | Readable, powerful DataFrame operations |
| Storage | SQLite | Zero-config; swap to Postgres with 1 line |
| ORM | SQLAlchemy | DB-agnostic abstraction layer |
| Orchestration | Python runner | Lightweight; same stage logic as Airflow |
| Containers | Docker | Reproducible one-command environment |
| Tests | pytest | Standard; pure-function validators are trivially testable |
| Dashboard | HTML + Chart.js | No server required; browser-native |
