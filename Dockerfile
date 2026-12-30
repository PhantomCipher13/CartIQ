# CartIQ Phase 2 — Production Container Image (Django 5.2 LTS + Gunicorn + WhiteNoise + psycopg)
# Target platform: Cloudflare Containers (linux/amd64) backed by external managed PostgreSQL (DATABASE_URL).

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Create unprivileged runtime user
RUN addgroup --system cartiq && adduser --system --ingroup cartiq cartiq

# Install pinned Python dependencies (uses psycopg[binary] — zero PostgreSQL build toolchain needed)
COPY requirements.txt .
RUN pip install --upgrade pip && pip install --no-cache-dir -r requirements.txt

# Copy verified CartIQ application source & expanded CSV ecosystem
COPY --chown=cartiq:cartiq . .

# Collect static assets cleanly using WhiteNoise CompressedStaticFilesStorage
# Note: CARTIQ_COLLECTSTATIC_BUILD=True is build-time only and cannot execute at runtime.
RUN CARTIQ_COLLECTSTATIC_BUILD=True \
    DJANGO_DEBUG=False \
    DJANGO_SECRET_KEY=cartiq-collectstatic-build-only-key-not-valid-at-runtime \
    python manage.py collectstatic --noinput

USER cartiq

EXPOSE 8000

# Gunicorn trusts forwarded proto/host headers inside Cloudflare Container runtime proxy
CMD ["gunicorn", "cartiq.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "4", "--timeout", "60", "--forwarded-allow-ips", "*", "--access-logfile", "-", "--error-logfile", "-"]
