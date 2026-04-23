"""
pipeline.py — Pipeline Orchestrator
=====================================
Runs every stage in order. Each stage is timed and logged.
If any stage fails the error is captured and re-raised after
printing a clear message — so you know exactly which stage broke.

Usage
─────
  python -m src.pipeline               # generate fresh data + run pipeline
  python -m src.pipeline --no-generate # skip data generation (re-use existing)
"""

import sys
import time
import uuid
from datetime import datetime, timezone

from src.config import PIPELINE_NAME
from src.logger import get_logger

log = get_logger("pipeline")


def _run(label: str, fn, *args, **kwargs):
    """Execute fn with timing and structured logging."""
    log.info(f"\n{'═'*55}")
    log.info(f"▶  {label}")
    log.info(f"{'═'*55}")
    t0 = time.perf_counter()
    try:
        result = fn(*args, **kwargs)
        log.info(f"✅  {label} — done in {time.perf_counter()-t0:.2f}s")
        return result
    except Exception as exc:
        log.error(f"❌  {label} FAILED after {time.perf_counter()-t0:.2f}s: {exc}",
                  exc_info=True)
        raise


def run(generate: bool = True) -> str:
    """
    Execute the complete Data Quality Watchtower pipeline.

    Parameters
    ----------
    generate : bool
        When True (default) fresh synthetic data is generated first.

    Returns
    -------
    run_id : str
        Unique identifier for this run (stored in quality_metrics).
    """
    run_id = (f"run_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_"
              f"{uuid.uuid4().hex[:6]}")
    t_start = time.perf_counter()

    log.info("\n" + "█" * 55)
    log.info(f"  {PIPELINE_NAME}")
    log.info(f"  run_id  : {run_id}")
    log.info(f"  started : {datetime.now(timezone.utc).isoformat()}")
    log.info("█" * 55)

    # Stage 0 — optional data generation
    if generate:
        from src.generate_data import generate_all
        _run("Stage 0 — Generate Data", generate_all)

    # Stage 1 — ingest
    from src.ingest import ingest_all
    raw = _run("Stage 1 — Ingest", ingest_all)

    # Stages 2 & 3 — validate
    from src.validate import validate_all
    clean, rejected, metrics = _run("Stages 2+3 — Validate", validate_all, raw)

    # Stage 4 — load
    from src.load import load_all
    _run("Stage 4 — Load", load_all, raw, clean, rejected, metrics, run_id)

    # Stage 5 — report
    from src.report import generate_report
    _run("Stage 5 — Report", generate_report, run_id)

    elapsed = time.perf_counter() - t_start
    log.info(f"\n{'─'*55}")
    log.info(f"  PIPELINE COMPLETE")
    log.info(f"  run_id  : {run_id}")
    log.info(f"  elapsed : {elapsed:.2f}s")
    log.info(f"{'─'*55}\n")
    return run_id


if __name__ == "__main__":
    no_gen = "--no-generate" in sys.argv
    try:
        rid = run(generate=not no_gen)
        print(f"\n✅  Done. run_id={rid}")
        print("    Open reports/quality_report.html in your browser.")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌  Pipeline failed: {e}")
        sys.exit(1)
