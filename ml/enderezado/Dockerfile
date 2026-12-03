# syntax=docker/dockerfile:1

FROM python:3.11-slim AS runtime

LABEL org.opencontainers.image.title="IMACASA ENDEREZADO ML"
LABEL org.opencontainers.image.description="PatchCore inference CLI for ENDEREZADO; no dataset or credentials baked in."

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

COPY requirements-ml.txt ./
RUN python -m pip install --no-cache-dir --disable-pip-version-check \
    -r requirements-ml.txt

COPY src ./src

RUN useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app

USER appuser

ENTRYPOINT ["python", "-m", "enderezado_ml"]
CMD ["--help"]
