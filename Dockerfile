FROM python:3.12-slim AS base
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
# Pesos del modelo: models/ va vacío en Git (solo README); el archivo .pt se monta o se copia al construir.
COPY models ./models
RUN useradd --create-home demo && mkdir /data && chown demo:demo /data
USER demo
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"
CMD ["uvicorn", "app.api:app", "--host", "0.0.0.0", "--port", "8000"]

FROM base AS test
USER root
COPY requirements-dev.txt ruff.toml ./
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY tests ./tests
COPY muestras ./muestras
COPY dataset/inventory_enderezado.py ./dataset/ 
USER demo
CMD ["python", "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"]

# Imagen con PatchCore real: módulo ml/enderezado (Alfredo) + torch CPU. Construir con:
#   docker build --target ml -t pc08:ml .
# El artefacto (memory_bank.npy + metadata.json) NO va en la imagen: se monta en /app/ml/enderezado/artifacts.
# Los pesos de ResNet18 se descargan al construir, para no depender de internet al arrancar.
FROM base AS ml
USER root
RUN pip install --no-cache-dir pillow torch==2.5.1 torchvision==0.20.1 --index-url https://download.pytorch.org/whl/cpu \
 && python -c "import torchvision; torchvision.models.resnet18(weights='IMAGENET1K_V1')" \
 && mkdir -p /home/demo/.cache && cp -r /root/.cache/torch /home/demo/.cache/ && chown -R demo:demo /home/demo/.cache
COPY ml/enderezado/src ./ml/enderezado/src
ENV PYTHONPATH=/app/ml/enderezado/src ENGINE=patchcore
USER demo

FROM base AS runtime
