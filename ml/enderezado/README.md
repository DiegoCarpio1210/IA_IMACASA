# Módulo IA/MLOps — ENDEREZADO

Módulo aislado para el flujo de visión de ENDEREZADO. No importa `app/`, no
modifica API, UI, RBAC ni base de datos.

La versión actual es `0.5.0`. El contrato de dataset es
`enderezado-layout-v3`: conserva todas las subcarpetas recuperadas de
`good/test/` como prueba final, separa calibración de evaluación y detecta
duplicados exactos por SHA-256.

## Estado actual

- Validación real del dataset: `ok_with_warnings`, 2029 imágenes, 1719 SHA-256
  únicos.
- Entrenamiento real ejecutado solo desde `good/train/` con 960 imágenes.
- Artefacto local versionado en
  `ml/enderezado/artifacts/enderezado-patchcore-v0.5.0/` (ignorado por Git).
- `good/test/` completo reservado como prueba final: 570 imágenes en cinco
  grupos.
- `defectos_PC08/` separado para calibración descriptiva, nunca entrenamiento.
- Detección exacta de duplicados entre calibración y prueba final: 310 grupos.
- Calibración PatchCore bloqueada: las dos clases candidatas están 100%
  duplicadas en `good/test/` y se excluyen por SHA-256. Se mantiene bloqueada
  por decisión de alcance hasta disponer de imágenes no duplicadas.
- Grupos recuperados de `good/test/` confirmados como `unlabeled`.
- `anomaly_score` y `anomaly_map` sin umbral ni decisión OK/DEFECTO.
- Docker verificado localmente: imagen construida y comandos `--help` e `infer` ejecutados correctamente.
- CI activo en `.github/workflows/enderezado-ml.yml`.

Limitaciones deliberadas:

- El backbone incluido es `DeterministicPatchBackbone`, un extractor sintáctico
  por parche, no un modelo industrial preentrenado.
- No hay métricas industriales, umbral calibrado ni validación de producción.
- No hay `piece_id` ni manifiesto externo; no se puede verificar fuga por pieza
  física.
- Los grupos recuperados de `good/test/` no tienen etiqueta explícita y se
  reportan como `unlabeled`.

## Dataset

La estructura y las reglas completas están en `dataset/README.md`.

```text
dataset/
├─ good/
│  ├─ train/good/                  # 960 JPEG normales para entrenar
│  └─ test/                        # 570 JPEG de prueba final
│     ├─ good/                     # 220 normales
│     ├─ golpe/                    # 220 sin etiqueta inventada
│     ├─ golpe_real_m11-4/         # 90 sin etiqueta inventada
│     ├─ otra_familia_truper/      # 20 sin etiqueta inventada
│     └─ usada_imacasa/            # 20 sin etiqueta inventada
└─ defectos_PC08/
   ├─ enconchado_real_m11-4/
   ├─ golpes_reales_m11-4/
   ├─ golpes_sinteticos/
   ├─ ondulacion_real_terceros/
   └─ ondulacion_sintetica_otros/
```

Reglas principales:

- `good/train/` es la única fuente de entrenamiento.
- Todo `good/test/` es prueba final y no se usa para entrenar ni calibrar.
- `defectos_PC08/` no se usa para entrenar.
- No se inventan etiquetas, piezas ni splits.
- No se modifica ninguna imagen.
- `ondulacion_*` y `enconchado_*` están reservadas a OpenCV/perfil.
- `golpes_*` son candidatas PatchCore sin confirmación automática.
- Las imágenes de calibración que también existen en `good/test/` se excluyen
  de `calibrate` por SHA-256.

El manifiesto se deriva en memoria del layout. Su hash canónico se guarda en el
artefacto como `manifest_sha256`. No existe ni se requiere `manifest.csv`.

### Duplicados reales

| Origen | Copia en `good/test/` | Grupos |
|---|---|---:|
| `defectos_PC08/golpes_sinteticos/` | `golpe/` | 220 |
| `defectos_PC08/golpes_reales_m11-4/` | `golpe_real_m11-4/` | 90 |

No hay duplicados exactos entre `good/train/` y otro conjunto. Por tanto el
entrenamiento no usa imágenes de prueba, pero tampoco existe material de
calibración no duplicado para las dos clases candidatas PatchCore.

## Arquitectura

```text
good/train/ ----------> layout fail-closed + SHA-256 + formatos + duplicados
                              |
                              v
                       manifiesto en memoria
                              |
                              v
                       solo rol train_normal
                              |
                              v
          frame 0 de MPO/JPEG/PNG -> preprocesamiento determinista
                              |
                              v
          PatchCore + backbone inyectable -> coreset determinista
                              |
                              v
          artefacto: memory_bank.npy + metadata.json

good/test/* ----------> evaluate: scores descriptivos por grupo, sin umbral
defectos_PC08/* ------> calibrate: scores descriptivos, excluyendo duplicados
                       de good/test y rechazando clases OpenCV/perfil
```

## Estructura del módulo

```text
ml/enderezado/
├─ Dockerfile
├─ .dockerignore
├─ .gitignore
├─ README.md
├─ requirements-ml.txt
├─ requirements-ml-dev.txt
├─ ci/enderezado-ml.yml
├─ artifacts/
│  └─ enderezado-patchcore-v0.5.0/  # local, ignorado por Git
├─ src/enderezado_ml/
│  ├─ __init__.py
│  ├─ __main__.py
│  ├─ backbones.py
│  ├─ cli.py
│  ├─ config.py
│  ├─ dataset.py
│  ├─ errors.py
│  ├─ evaluation.py
│  ├─ infer.py
│  ├─ manifest.py
│  ├─ patchcore.py
│  ├─ preprocess.py
│  ├─ train.py
│  └─ io/
│     ├─ __init__.py
│     ├─ mpo.py
│     └─ validate.py
└─ tests/
   ├─ conftest.py
   ├─ support.py
   ├─ test_artifacts.py
   ├─ test_backbones.py
   ├─ test_cli.py
   ├─ test_dataset.py
   ├─ test_evaluation.py
   ├─ test_inference_contract.py
   ├─ test_manifest_fail_closed.py
   ├─ test_mpo_frame0.py
   ├─ test_patchcore_training.py
   ├─ test_preprocess_determinism.py
   └─ test_validation.py
```

## Preparar Python

Desde la raíz del repositorio:

```powershell
$env:PYTHONPATH = (Resolve-Path "ml\enderezado\src").Path
.\.venv\Scripts\python.exe -m pip install -r ml\enderezado\requirements-ml-dev.txt
```

## Validar dataset sin entrenar

```powershell
$env:PYTHONPATH = (Resolve-Path "ml\enderezado\src").Path
.\.venv\Scripts\python.exe -m enderezado_ml validate-dataset `
  --dataset-root "dataset"
```

Valida:

- existencia de `good/train`, `good/test` y las cinco clases de
  `defectos_PC08`;
- ausencia de carpetas inesperadas en la raíz, en `good` y en `defectos_PC08`;
- subcarpetas recuperadas dentro de `good/test/`, que se conservan y agrupan;
- extensiones permitidas, formato real, dimensiones, frames y legibilidad;
- lectura completa del frame 0;
- duplicados exactos por SHA-256 y su rol;
- roles, clases, métodos y hashes derivados.

No crea artefactos ni entrena. El estado real actual es `ok_with_warnings`.

## Entrenar

El artefacto real de esta etapa se generó con:

```powershell
$env:PYTHONPATH = (Resolve-Path "ml\enderezado\src").Path
.\.venv\Scripts\python.exe -m enderezado_ml train `
  --dataset-root "dataset" `
  --output "ml\enderezado\artifacts\enderezado-patchcore-v0.5.0" `
  --image-size 256 256 `
  --patch-size 8 `
  --coreset-ratio 0.01 `
  --random-seed 0
```

Resultado: 960 imágenes de entrenamiento, 983040 parches de origen y 9830
parches seleccionados. No se usaron `good/test/` ni `defectos_PC08/` para
construir el banco.

Parámetros principales:

| Argumento | Valor por defecto | Uso |
|---|---|---|
| `--dataset-root` | `dataset` | Raíz del dataset ENDEREZADO. |
| `--output` | obligatorio | Directorio nuevo del artefacto. |
| `--image-size WIDTH HEIGHT` | `256 256` | Debe ser divisible por `--patch-size`. |
| `--patch-size` | `8` | Parche del backbone determinista. |
| `--coreset-ratio` | `0.1` | Fracción del banco a conservar; el artefacto actual usó `0.01`. |
| `--random-seed` | `0` | Semilla determinista del coreset. |
| `--distance-chunk-size` | `4096` | Bloque de cálculo de distancias. |
| `--max-images` | sin límite | Solo smoke tests; no usar para el modelo final. |
| `--overwrite` | desactivado | Solo con una ruta versionada revisada. |

## Evaluar la prueba final sin umbral

La evaluación es descriptiva. No calcula umbral, precisión, recall ni decisión
OK/DEFECTO. Se ejecuta solo sobre `good/test/`.

```powershell
$env:PYTHONPATH = (Resolve-Path "ml\enderezado\src").Path
.\.venv\Scripts\python.exe -m enderezado_ml evaluate `
  --artifact "ml\enderezado\artifacts\enderezado-patchcore-v0.5.0" `
  --dataset-root "dataset"
```

Se puede filtrar un grupo con `--test-group` (repetible). Los grupos recuperados
se reportan con `known_label: null`.

Resultado real de esta etapa con el artefacto `v0.5.0`:

| Grupo | Imágenes | known_label | media | p95 | máx |
|---|---:|---|---:|---:|---:|
| `good` | 220 | `normal` | 0.03349 | 0.06208 | 0.08156 |
| `golpe` | 220 | `null` | 0.03543 | 0.06854 | 0.11650 |
| `golpe_real_m11-4` | 90 | `null` | 0.04773 | 0.12453 | 0.15654 |
| `otra_familia_truper` | 20 | `null` | 0.03210 | 0.03960 | 0.04263 |
| `usada_imacasa` | 20 | `null` | 0.03910 | 0.04725 | 0.05229 |

Estos valores son solo distribuciones descriptivas. No demuestran detección
industrial ni permiten declarar OK/DEFECTO.

## Calibrar sin reutilizar la prueba final

`calibrate` solo acepta clases candidatas PatchCore y excluye por SHA-256 toda
imagen que también esté en `good/test/`.

```powershell
$env:PYTHONPATH = (Resolve-Path "ml\enderezado\src").Path
.\.venv\Scripts\python.exe -m enderezado_ml calibrate `
  --artifact "ml\enderezado\artifacts\enderezado-patchcore-v0.5.0" `
  --dataset-root "dataset" `
  --defect-class "golpes_reales_m11-4" `
  --defect-class "golpes_sinteticos"
```

Resultado real actual: `status: blocked`.

| Clase | Disponibles | Excluidas por duplicado | Utilizables |
|---|---:|---:|---:|
| `golpes_reales_m11-4` | 90 | 90 | 0 |
| `golpes_sinteticos` | 220 | 220 | 0 |

No se calcula umbral. Para desbloquear una calibración honesta se necesitan
imágenes de estas clases que no estén también en `good/test/`.

Las clases OpenCV/perfil se rechazan:

```text
ondulacion_real_terceros
ondulacion_sintetica_otros
enconchado_real_m11-4
```

## Inferir

```powershell
$env:PYTHONPATH = (Resolve-Path "ml\enderezado\src").Path
.\.venv\Scripts\python.exe -m enderezado_ml infer `
  --artifact "ml\enderezado\artifacts\enderezado-patchcore-v0.5.0" `
  --image "C:\ruta\a\una\imagen.MPO" `
  --output "C:\ruta\salida\inference.json"
```

La salida contiene `anomaly_score`, `anomaly_map`, `grid_size`, `image_size` e
`image_id`. `--output` es opcional. No se emite `threshold`, `OK`, `DEFECTO`,
precisión ni recall.

Verificación real de carga e inferencia con el artefacto:

| Imagen | `anomaly_score` | `grid_size` |
|---|---:|---|
| `dataset/good/test/good/ok_0001.jpg` | 0.038768 | `32 x 32` |
| `dataset/good/test/golpe/golpe_0001.jpg` | 0.032675 | `32 x 32` |

La segunda imagen obtuvo un score menor que la primera; esto refuerza que no se
puede interpretar el score sin calibración y validación representativa.

## Artefactos y procedencia

`PatchCoreModel.save()` escribe:

- `memory_bank.npy`: banco de parches `float32`;
- `metadata.json`: versión, configuración, fecha, backbone, procedencia y hashes.

El artefacto no usa `pickle`. La carga valida versión de formato, backbone,
hashes de configuración, forma y valores finitos.

Metadatos relevantes del dataset:

| Campo | Contenido |
|---|---|
| `loader_version` | `enderezado-layout-dataset-v3`. |
| `layout_version` | `enderezado-layout-v3`. |
| `manifest_sha256` | Hash canónico derivado del layout. |
| `selected_role` | `train_normal`. |
| `selected_images` | Imágenes usadas para entrenar. |
| `test_final_images` | Imágenes reservadas para prueba final. |
| `test_groups` | Grupos de `good/test/`, incluidos los recuperados. |
| `defect_calibration_images` | Defectos disponibles para calibración. |
| `defect_classes` / `defect_methods` | Clases presentes y método asociado. |
| `manifest_summary.duplicate_counts` | Duplicados por tipo de rol. |
| `frame_index` | `0`. |
| `normal_only` | `true`. |
| `warnings` | Advertencias de método, duplicados y ausencia de `piece_id`. |

Artefacto real de esta etapa:

```text
ml/enderezado/artifacts/enderezado-patchcore-v0.5.0/
├─ memory_bank.npy   # 9830 x 8 float32
└─ metadata.json
```

El directorio `artifacts/` está ignorado por Git. Para rollback, cada
entrenamiento debe usar un directorio nuevo. La inferencia recibe `--artifact`,
por lo que revertir consiste en apuntar al artefacto anterior.

## Pruebas

```powershell
$env:PYTHONPATH = (Resolve-Path "ml\enderezado\src").Path
.\.venv\Scripts\python.exe -m compileall -q ml\enderezado\src ml\enderezado\tests
.\.venv\Scripts\python.exe -m pytest ml\enderezado\tests -q -p no:cacheprovider
```

Las pruebas usan imágenes sintéticas. No acceden al dataset real ni entrenan un
modelo industrial.

Resultado local de esta etapa: `80 passed`.

## Docker

La imagen no incluye dataset, artefactos ni credenciales. El artefacto y las
imágenes se montan en tiempo de ejecución.

```powershell
docker build `
  -t imacasa-enderezado-ml:0.5.0 `
  -f ml\enderezado\Dockerfile `
  ml\enderezado
```

Comprobar la CLI:

```powershell
docker run --rm imacasa-enderezado-ml:0.5.0 --help
```

Inferencia con artefacto montado:

```powershell
docker run --rm --network none `
  -v "C:\ruta\artefacto:/artifacts:ro" `
  -v "C:\ruta\imagenes:/input:ro" `
  imacasa-enderezado-ml:0.5.0 `
  infer `
  --artifact /artifacts/enderezado-patchcore-v0.5.0 `
  --image /input/muestra.MPO
```

Build verificado localmente. También se ejecutaron `validate-dataset` e `infer` dentro del contenedor.

## CI/CD

El workflow activo está en:

```text
.github/workflows/enderezado-ml.yml
```

La copia de referencia se mantiene en:

```text
ml/enderezado/ci/enderezado-ml.yml
```

El workflow:

- se dispara solo con cambios en `ml/enderezado/**` o en su propio archivo;
- instala dependencias;
- ejecuta `compileall`;
- ejecuta pruebas;
- comprueba la CLI;
- construye la imagen Docker.

No publica imágenes, no despliega y no usa secretos.

## Versionado, reentrenamiento y rollback

Esquema:

- **Código**: SemVer en `enderezado_ml.__version__`.
- **Configuración**: `patchcore_config_hash` y `preprocess_config_hash`.
- **Artefacto**: `artifact_format_version` y directorio versionado.
- **Dataset**: `manifest_sha256`, `manifest_summary`, `source_images` y roles.
- **Backbone**: tipo, nombre, dimensión y parámetros persistidos.

Convención sugerida:

```text
enderezado-patchcore-YYYYMMDDTHHMMSSZ-<prefijo-config-hash>
```

Política de reentrenamiento:

1. Crear un artefacto nuevo; no sobrescribir el anterior.
2. Ejecutar `validate-dataset` y revisar advertencias.
3. Entrenar solo con `good/train/`.
4. Revisar `metadata.json` y la procedencia.
5. Ejecutar `evaluate` sobre todos los grupos de `good/test/`.
6. Ejecutar `calibrate` solo con clases candidatas y material no duplicado.
7. Promover el artefacto solo tras revisión humana.

Rollback: apuntar de nuevo al directorio de artefacto anterior. No se requiere
reentrenar para revertir.

## Monitoreo propuesto

No se implementa monitoreo de producción. Indicadores futuros:

- fallos de validación de entrada;
- fallos de carga de artefacto o versión incompatible;
- distribución de `anomaly_score` por lote (P50, P95, P99);
- saturación y desplazamiento del mapa de anomalía;
- latencia, throughput y errores por lote;
- calidad de imagen;
- revisión humana de falsos positivos.

No ajustar umbrales automáticamente sin evaluación representativa y aprobación
del proceso.

## Estimación de imágenes necesarias

No se puede fijar una cantidad garantizada sin información del proceso. Se
necesita:

- taxonomía real de defectos y prevalencia esperada;
- variación de piezas, iluminación, ángulo, distancia y cámara;
- error aceptable y costo de falsos positivos/negativos;
- capacidad de revisión y etiquetado humano;
- agrupación por pieza para evitar fugas.

Método inicial:

1. Definir el objetivo por tipo o familia de defecto.
2. Para proporción esperada `p` y margen `e`, usar como referencia
   `n ≈ z² * p * (1 - p) / e²`.
3. Para defectos raros, usar la regla de tres: si no se observa ningún defecto en
   `n` intentos, la cota superior aproximada al 95% es `3 / n`.
4. Reservar conjuntos separados por pieza para calibración y validación.
5. Revisar el tamaño con datos piloto.

Sin `piece_id` ni imágenes defectuosas confirmadas no se puede estimar
sensibilidad ni calibrar un umbral industrial.

## Decisiones de alcance

- Los grupos recuperados de `good/test/` se mantienen como `unlabeled`; no se
  asignan etiquetas nuevas sin evidencia.
- La calibración de `golpes_reales_m11-4` y `golpes_sinteticos` queda bloqueada
  hasta disponer de imágenes no duplicadas en `good/test/`.
- Docker probado localmente. GitHub Actions está configurado, pero pendiente de ejecución en GitHub.

## Pasos manuales pendientes

1. Aportar imágenes de calibración de `golpes_*` que no estén duplicadas en
   `good/test/`, si se desea desbloquear la calibración.
2. Incorporar `piece_id` o metadatos de pieza para verificar fugas.
3. Definir un umbral solo con evaluación representativa y responsables del
   proceso; no promover el artefacto antes de eso.
4. Ejecutar y revisar el workflow de GitHub Actions después de publicar los cambios.
