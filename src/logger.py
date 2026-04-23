"""
logger.py — Logging Setup
==========================
Provides a single get_logger() function used by every pipeline module.
Logs go to both the terminal (INFO) and a rotating log file (DEBUG).
"""

import logging
import sys
from logging.handlers import RotatingFileHandler

from src.config import LOGS_DIR, PIPELINE_NAME

LOGS_DIR.mkdir(parents=True, exist_ok=True)
_LOG_FILE = LOGS_DIR / "pipeline.log"

_FMT_CONSOLE = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_FMT_FILE    = "%(asctime)s | %(levelname)-8s | %(name)s | %(funcName)s:%(lineno)d | %(message)s"
_DATEFMT     = "%H:%M:%S"


def get_logger(module_name: str) -> logging.Logger:
    """
    Return a logger named '<PIPELINE_NAME>.<module_name>'.
    Safe to call multiple times — handlers are never duplicated.
    """
    logger = logging.getLogger(f"{PIPELINE_NAME}.{module_name}")
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)

    # Console handler — INFO and above
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(logging.Formatter(_FMT_CONSOLE, _DATEFMT))

    # File handler — DEBUG and above, max 5 MB, keeps last 3 files
    fh = RotatingFileHandler(_LOG_FILE, maxBytes=5_242_880, backupCount=3, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter(_FMT_FILE, datefmt="%Y-%m-%d %H:%M:%S"))

    logger.addHandler(ch)
    logger.addHandler(fh)
    return logger
