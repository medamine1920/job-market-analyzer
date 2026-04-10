# ── Stage 1: Builder ──────────────────────────────────────────────────────────
# WHY MULTI-STAGE BUILD?
# Stage 1 installs all build dependencies (gcc, etc.) needed to compile packages.
# Stage 2 copies only the final installed packages — smaller final image (~300MB vs ~800MB).
FROM python:3.11-slim AS builder

WORKDIR /app

# Install build deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential gcc curl \
    && rm -rf /var/lib/apt/lists/*

# Copy and install Python deps
# WHY COPY requirements FIRST?
# Docker caches layers. If only code changes (not requirements), this layer
# is reused from cache — saving 2-3 minutes on every rebuild.
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# Download spaCy model into the user site-packages
RUN python -m spacy download en_core_web_sm


# ── Stage 2: Runtime ──────────────────────────────────────────────────────────
FROM python:3.11-slim AS runtime

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /root/.local /root/.local

# Copy application code
COPY src/      ./src/
COPY api/      ./api/
COPY app/      ./app/
COPY scripts/  ./scripts/
COPY .env.example .env

# Create data directory (volume will be mounted here in production)
RUN mkdir -p /app/data /app/mlruns

# Make sure scripts are executable
ENV PATH=/root/.local/bin:$PATH
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app

# Default: run the API
# Override in docker-compose for the dashboard
EXPOSE 8000
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
