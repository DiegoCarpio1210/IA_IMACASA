# Modelo PC08 v0.6.1 · ficha de reproducción

Modelo definitivo de la entrega final. No se reentrena ni se modifica: esta ficha documenta cómo cargarlo,
verificarlo y reproducirlo.

## Identidad

| Campo | Valor |
|---|---|
| Artefacto | `enderezado-patchcore-v0.6.1-resnet18` (`memory_bank.npy` + `metadata.json`) |
| Método | PatchCore, solo piezas buenas en entrenamiento (detección de anomalías) |
| Backbone | `torchvision-resnet18-l2l3-proj128-s0`: ResNet18 IMAGENET1K_V1, capas 2+3, pooling 3×3, proyección aleatoria a 128 (semilla 0) |
| Entrada | lienzo 1024 × 320 reducido a 512 × 160; coreset 0,003 |
| Entrenamiento | 980 imágenes buenas (15 fotos originales, 5 machetes IMACASA) |
| Alcance | modo b: veredicto OK/DEFECTO + cajas; detecta golpes vistos desde arriba |
| Umbrales crudos por modelo de machete | M11-4 = 1,697 · A09-9 = 1,807 · A09-9p2 = 2,392 (máximo puntaje de las buenas de calibración de cada familia) |
| Umbral de la API | 0,5 sobre el puntaje normalizado `s = crudo / (2 × umbral del modelo de machete)` |
| Confianza | distancia de `s` al umbral, en [0,5; 1]; no es una probabilidad |
| SHA-256 | `docs/evidencias/modelo/SHA256_modelo_v0.6.1.txt` (lo genera `scripts/recolectar_v061.ps1`) |
| Datos | partición `dataset-v0.6.1`: `datos-locales/splits_v0.6.1/manifiesto_v0.6.1.csv` (SHA-256 por imagen) |

## Dónde va cada cosa

| Ruta | Contenido |
|---|---|
| `ml/enderezado/artifacts/enderezado-patchcore-v0.6.1-resnet18/` | artefacto (no va en Git; se descarga del release `modelo-v0.6.1`) |
| `ml/enderezado/src/enderezado_ml/` | carga del artefacto y reconstrucción del backbone desde `metadata.json` |
| `app/inference/` | preproceso, motor y postproceso de `/predict` |
| `datos-locales/dataset_patchcore/` | partición v0.6.1 (release `dataset-v0.6.1`) |
| `datos-locales/calibracion_normal/`, `datos-locales/excluidas_base_en_train/` | buenas de calibración y golpes excluidos |

## Dependencias

| Uso | Versiones |
|---|---|
| Servicio (imagen Docker `ml`) | `python:3.12-slim`, `requirements.txt` (numpy 2.2.6, opencv-python-headless 4.11.0.86, fastapi 0.115.6), `torch==2.5.1`, `torchvision==0.20.1` (CPU), Pillow sin versión fija |
| CI del módulo ML | Python 3.11, numpy 1.26.4, Pillow 13.0.0, pytest 8.3.4 (`ml/enderezado/requirements-ml-dev.txt`) |
| Entrenar | lo anterior + `ml/enderezado/requirements-ml-torch.txt` |

## Comandos

```powershell
# Servicio con el modelo real
#   .env: ENGINE=patchcore, ARTEFACTO=enderezado-patchcore-v0.6.1-resnet18, API_USER, API_PASSWORD, API_TOKEN
docker compose build api
docker compose up -d api
python verificar.py http://localhost:8000

# Prueba de humo del artefacto sin Docker (mismo camino que /predict)
$env:PYTHONPATH = "ml/enderezado/src"
python scripts/smoke_artefacto.py ml/enderezado/artifacts/enderezado-patchcore-v0.6.1-resnet18

# Pruebas del módulo ML con sus dependencias oficiales
cd ml/enderezado; pip install -r requirements-ml-dev.txt; python -m pytest tests -q

# Validar la partición v0.6.1
$env:PYTHONPATH = "ml/enderezado/src"
python -m enderezado_ml validate-dataset --dataset-root datos-locales/dataset_patchcore

# Umbrales y métricas (calibración y prueba)
python umbral_y_metricas.py
```

Reentrenar (solo para reproducir; la entrega no lo requiere): `python -m enderezado_ml train --backbone resnet18
--proj-dim 128 --coreset-ratio 0.003 --random-seed 0 ...`. Los valores exactos de `--image-size` y rutas se leen del
`metadata.json` del artefacto (`config`, `dataset`); no tenemos registrado el comando completo.

## Resultados esperados

| Muestra | Veredicto | Confianza | Cajas |
|---|---|---|---|
| `muestras/defecto/m11-4_caraA_golpe_01.jpg` | DEFECTO | 0,607–0,614 | 4–5 |
| `muestras/defecto/m11-4_caraA_golpe_02.jpg` | DEFECTO | 0,604–0,614 | 4–5 |
| `muestras/ok/m11-4_caraA_ok_01.jpg` | OK | 0,553–0,564 | 0 |
| `muestras/ok/m11-4_caraA_ok_02.jpg` | OK | 0,506–0,520 | 0 |

Observado el 3 dic. 2026 (0,49–0,65 s por foto en CPU). La variación menor entre corridas se atribuye a la
segmentación (GrabCut); el veredicto no cambió.

## Métricas (v0.6.1, prueba final)

| Evaluación | Detección | Falsas alarmas | n |
|---|---|---|---|
| Umbral único 1,7735 (Youden en calibración) | 96,7 % | 40 % | 150 golpes, 100 buenas |
| Umbral por modelo de machete (sin F10) | 92,3 % (120/130) | 0 % (0/80) | 80 buenas de 4 fotos originales; límite superior al 95 % ≈ 3,8 % |
| AUROC por familia | M11-4 reales 1,000 · sintéticos 0,991 · A09-9 1,000 · F10 0,980 · A09-9p2 0,927 | | |

Caso que falla (versión anterior v0.6.0): 19/40 buenas (47,5 %) de una pieza A09-9 no vista en entrenamiento
salieron DEFECTO. Con v0.6.1 vía API: machetes usados y Truper 20/20 DEFECTO (piezas no vistas).

## Limitaciones experimentales

- 5 machetes IMACASA físicos y 34 fotos originales; las 1 490 imágenes son variaciones de esas fotos.
- Separación por foto original, **no por machete físico**: los mismos machetes están en entrenamiento, calibración
  y prueba. Con 5 piezas no se podía separar sin dejar familias sin datos.
- Golpes reales de un solo machete (M11-4): 9 fotos; las 90 imágenes "reales" son variaciones de esas 9.
- Umbrales por familia fijados con 1–2 fotos por familia; F10 y A06-9 sin umbral propio.
- Fotos con celular y luz no controlada; las piezas OK quedan cerca del umbral (0,51–0,56).
- Sin clasificación del tipo de defecto; ondulación y enconchado solo como prueba de concepto geométrica
  (`ml/perfil/`), fuera de la API.
- No hay prueba automática del artefacto ResNet18 en CI (pesa ~2 GB con PyTorch); se cubre con
  `scripts/smoke_artefacto.py`.
- La zona de duda del plan debe leerse sobre `s` (0,45–0,55), no sobre la confianza.
