FROM python:3.12-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DATABASE_URL=sqlite:////data/caffeine.db

# Copies the app plus, once the db issue adds them, alembic.ini, alembic/ and seed_data/.
COPY . .
RUN pip install . && mkdir -p /data

VOLUME /data
EXPOSE 8000

# Migrate and seed when alembic.ini exists, then run one uvicorn process
# (one only: the clean-up task runs inside it).
CMD ["sh", "-c", "if [ -f alembic.ini ]; then alembic upgrade head && python -m app.seed; fi && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
