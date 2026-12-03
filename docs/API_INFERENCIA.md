# API de inferencia PC08 · Entrega 2

El servicio mock del Checkpoint 1 (`app/api.py`) evolucionó a servicio de inferencia. La UI no cambió:
sigue en el puerto 8080 y ahora también reenvía `/predict`, así que **una sola URL pública** expone
`/health`, `/info` y `/predict` junto con la interfaz.

## Estructura

```
app/
  api.py                 # endpoints /health, /info, /predict
  ui.py                  # interfaz + reenvío de /health, /info y /predict a la API
  inference/
    config.py            # variables de entorno (credenciales, motor, modo, umbral)
    auth.py              # HTTP Basic (curl -u) + Bearer heredado; comparación en tiempo constante
    schemas.py           # contrato de respuesta (pydantic); quita detections/label según el modo
    preprocess.py        # misma segmentación y alineación que el dataset (lienzo 1024 x 320)
    engine.py            # StubEngine (sin modelo) y PatchCoreEngine (Anomalib)
    postprocess.py       # mapa de anomalía -> veredicto, confianza y cajas
models/                  # patchcore_pc08.pt (no va a Git; DVC o release)
muestras/ok, muestras/defecto   # fotos reales del M11-4 que usa el docente y el CI
tests/test_predict_contract.py  # contrato de la Entrega 2
tests/test_inference_unit.py    # preproceso y postproceso
.github/workflows/ci.yml        # ruff -> pytest -> docker build -> prueba de humo
```

## Pipeline de /predict

1. **Validación:** solo JPG o PNG, máximo 15 MB (413); si la imagen no se puede leer, responde 422.
2. **Preproceso:** silueta (color contra la mesa + GrabCut) → giro al eje largo, con la punta a la izquierda → sin mango → recorte del borde → lienzo de 1024 × 320. Se guarda la transformación.
3. **Modelo:** PatchCore da un puntaje global y un mapa de anomalía. Con `ENGINE=stub` no hay modelo.
4. **Postproceso:** veredicto = puntaje ≥ `THRESHOLD`. Las regiones del mapa sobre el umbral y **dentro de la hoja** se convierten en cajas, que se **devuelven en píxeles de la foto enviada**.
5. **Respuesta:** según el modo declarado (`MODE=b`: veredicto + cajas, sin `label`).

## Ejecutar

```powershell
powershell -ExecutionPolicy Bypass -File .\preparar.ps1   # agrega API_USER y API_PASSWORD a .env
docker compose up -d --build
python verificar.py http://localhost:8080
```

Prueba manual, igual que el docente:

```powershell
curl.exe -i http://localhost:8080/health
curl.exe -i http://localhost:8080/info
curl.exe -i -u USUARIO:CLAVE http://localhost:8080/info
curl.exe -i -u USUARIO:CLAVE -F "file=@muestras/defecto/m11-4_caraA_golpe_01.jpg" http://localhost:8080/predict
```

## Activar PatchCore (modelo de ml/enderezado)

El motor `PatchCoreEngine` carga el artefacto del módulo de Alfredo (`memory_bank.npy` + `metadata.json`,
backbone ResNet18) con `enderezado_ml` y aplica un **umbral por modelo de machete**, fijado con calibración
(un umbral único daba 40 % de falsas alarmas; por modelo, 0 % en la prueba final v0.6.1).

1. Artefacto en `ml/enderezado/artifacts/enderezado-patchcore-v0.6.1-resnet18/` (compose lo monta, no va en la imagen).
2. En `.env`: `ENGINE=patchcore`, `UMBRALES=M11-4=1.697,A09-9=1.807,A09-9p2=2.392`, `MODELO_DEFECTO=M11-4`.
3. En `compose.yaml`, servicio `api`: `build: {context: ., target: ml}` y `docker compose up -d --build`.
4. Opcional en `/predict`: campo de formulario `modelo` (p. ej. `-F modelo=A09-9`). Sin él se usa `MODELO_DEFECTO`.
   Un modelo sin umbral responde 422. `/info` lista los umbrales cargados.

Normalización: la API trabaja con puntaje / (2 × umbral del modelo), así `THRESHOLD=0.5` es el umbral de cada
modelo y la `confidence` es comparable entre modelos.

## Pendientes

- **Túnel con URL fija:** el docente necesita conocer la URL antes de la presentación. El túnel rápido de Cloudflare cambia en cada arranque, así que no sirve para eso. Las opciones son un dominio estático gratuito de ngrok o un túnel con nombre de Cloudflare, que necesita un dominio propio.
- **Despliegue sin caída:** levantar la versión nueva junto a la actual, esperar a que pase `/health` y cambiar el tráfico; si falla, volver a la imagen anterior (rollback por etiqueta).
