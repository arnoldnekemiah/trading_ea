FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /srv

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app

# Unprivileged user; uid 10001 must be able to read the mounted private key (see README).
RUN useradd --system --uid 10001 --no-create-home licence
USER 10001

EXPOSE 8000

# Migrations first, then one API process (the rate limiter lives in that process).
# Forwarded headers are trusted only from the addresses in FORWARDED_ALLOW_IPS (default 127.0.0.1).
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn --factory app.main:create_app --host 0.0.0.0 --port 8000 --proxy-headers"]
