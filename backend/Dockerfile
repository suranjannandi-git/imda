FROM python:3.12-slim

# INSTALL_SPEC is the pip install target; the Postgres override passes ".[postgres]".
ARG INSTALL_SPEC=.
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

WORKDIR /srv/backend
COPY pyproject.toml ./
COPY app/ ./app/
RUN pip install --no-cache-dir "$INSTALL_SPEC"
COPY alembic.ini docker-entrypoint.sh ./
COPY alembic/ ./alembic/

RUN useradd --system --uid 10001 appuser \
    && mkdir -p /data \
    && chown -R appuser /data /srv/backend
USER appuser

EXPOSE 8000
ENTRYPOINT ["sh", "./docker-entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
