# ─────────────────────────────────────────────────────────────
# Dockerfile — Data Quality Watchtower
# ─────────────────────────────────────────────────────────────
FROM python:3.12-slim

LABEL description="Data Quality Watchtower — NovaMart Pipeline"

# System packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl sqlite3 \
    && rm -rf /var/lib/apt/lists/*

# Non-root user for security
RUN useradd --create-home --shell /bin/bash watchtower
WORKDIR /app

# Install Python dependencies (cached layer)
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
 && pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create runtime directories and fix ownership
RUN mkdir -p data/raw data/clean data/quarantine reports logs \
 && chown -R watchtower:watchtower /app

USER watchtower

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

# Default: run the full pipeline
CMD ["python", "-m", "src.pipeline"]
