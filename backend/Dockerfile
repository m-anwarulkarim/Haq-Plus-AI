FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /srv

COPY pyproject.toml constraints.txt ./
COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
COPY tests ./tests
ARG INSTALL_DEV=false
# constraints.txt pins every dependency to the versions the tests ran against (a fresh
# opentelemetry release once broke FastAPI at runtime). Regenerate it deliberately when upgrading.
RUN if [ "$INSTALL_DEV" = "true" ]; then pip install -c constraints.txt ".[dev]"; else pip install -c constraints.txt .; fi

RUN useradd --create-home appuser \
    && mkdir -p /home/appuser/.cache/fastembed \
    && chown -R appuser:appuser /home/appuser/.cache
ENV FASTEMBED_CACHE_PATH=/home/appuser/.cache/fastembed
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
