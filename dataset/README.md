# Dataset ENDEREZADO

Alcance: **solo proceso ENDEREZADO**. No mezclar imágenes de otros procesos.
Las imágenes no se modifican, renombran, mueven ni eliminan desde el módulo ML.

## Estructura actual

```text
dataset/
├─ good/
│  ├─ train/
│  │  └─ good/                     # 960 JPEG normales para entrenar
│  └─ test/                        # prueba final reservada completa
│     ├─ good/                     # 220 JPEG normales
│     ├─ golpe/                    # 220 JPEG; grupo recuperado sin etiqueta nueva
│     ├─ golpe_real_m11-4/         # 90 JPEG; grupo recuperado sin etiqueta nueva
│     ├─ otra_familia_truper/      # 20 JPEG; grupo recuperado sin etiqueta nueva
│     └─ usada_imacasa/            # 20 JPEG; grupo recuperado sin etiqueta nueva
└─ defectos_PC08/
   ├─ enconchado_real_m11-4/
   ├─ golpes_reales_m11-4/
   ├─ golpes_sinteticos/
   ├─ ondulacion_real_terceros/
   └─ ondulacion_sintetica_otros/
```

`dataset/good/` debe contener `train/` y `test/`.
`dataset/good/train/` y `dataset/good/test/` pueden contener subcarpetas
recuperadas; no se eliminan ni renombran desde el módulo.
`dataset/defectos_PC08/` debe contener las cinco carpetas listadas.

## Conteos verificados

| Ruta | Archivos |
|---|---:|
| `good/train/good/` | 960 JPEG |
| `good/test/good/` | 220 JPEG |
| `good/test/golpe/` | 220 JPEG |
| `good/test/golpe_real_m11-4/` | 90 JPEG |
| `good/test/otra_familia_truper/` | 20 JPEG |
| `good/test/usada_imacasa/` | 20 JPEG |
| `defectos_PC08/enconchado_real_m11-4/` | 61 (60 JPEG + 1 PNG) |
| `defectos_PC08/golpes_reales_m11-4/` | 90 JPEG |
| `defectos_PC08/golpes_sinteticos/` | 220 JPEG |
| `defectos_PC08/ondulacion_real_terceros/` | 62 (60 JPEG + 2 PNG) |
| `defectos_PC08/ondulacion_sintetica_otros/` | 66 (60 JPEG + 6 PNG) |

Total validado: 2029 imágenes, 1719 SHA-256 únicos. El dataset nuevo no contiene
MPO. El módulo conserva lectura de MPO usando solo el frame 0 para otros usos.

## Roles

- `good/train/`: única fuente permitida para entrenar PatchCore. Todas sus
  imágenes se tratan como normales por contrato de carpeta.
- `good/test/`: todo el árbol es prueba final reservada. No se usa para entrenar
  ni para calibrar el umbral. Cada subcarpeta de primer nivel se reporta como
  grupo independiente.
- `defectos_PC08/`: validación/calibración descriptiva, nunca entrenamiento.

El grupo `good/test/good` se marca como `normal`. Los grupos recuperados
(`golpe`, `golpe_real_m11-4`, `otra_familia_truper`, `usada_imacasa`) se
reportan como `unlabeled`; no se inventan etiquetas.

## Métodos por clase de defecto

| Clase | Método |
|---|---|
| `enconchado_real_m11-4` | OpenCV/perfil; no evaluable por PatchCore |
| `ondulacion_real_terceros` | OpenCV/perfil; no evaluable por PatchCore |
| `ondulacion_sintetica_otros` | OpenCV/perfil; no evaluable por PatchCore |
| `golpes_reales_m11-4` | candidata PatchCore; requiere selección explícita |
| `golpes_sinteticos` | candidata PatchCore; requiere selección explícita |

El módulo no convierte automáticamente todas las carpetas en clases evaluables
de PatchCore. Para calibrar una clase candidata se debe indicar explícitamente
con `--defect-class`; las clases OpenCV/perfil se rechazan.

## Duplicados exactos detectados

La validación por SHA-256 detectó 310 grupos de imágenes idénticas entre
`defectos_PC08/` y `good/test/`:

| Origen en `defectos_PC08/` | Copia en `good/test/` | Grupos |
|---|---|---:|
| `golpes_sinteticos/` | `golpe/` | 220 |
| `golpes_reales_m11-4/` | `golpe_real_m11-4/` | 90 |

No hay duplicados exactos entre `good/train/` y otro conjunto. Tampoco se
detectaron duplicados internos en `good/test/`, en `defectos_PC08/` ni entre
`good/train/` consigo mismo.

Consecuencia obligatoria: esas 310 imágenes no se usan para calibrar y luego
reportar la misma prueba final. El comando `calibrate` las excluye por SHA-256.
En el estado actual, ambas clases candidatas PatchCore quedan sin imágenes
utilizables para calibración porque el 100% de sus imágenes está duplicado en
`good/test/`.

## Metadatos ausentes

No existe manifiesto CSV, `piece_id` ni metadato equivalente en este layout.
Por tanto:

- no se inventan piezas, etiquetas ni splits;
- no se puede verificar fuga por pieza física;
- el SHA-256 se deriva del contenido y el rol de la carpeta;
- un manifiesto canónico se calcula en memoria para trazabilidad del artefacto.

## Validación

Desde la raíz del repositorio:

```powershell
$env:PYTHONPATH = (Resolve-Path "ml\enderezado\src").Path
python -m enderezado_ml validate-dataset `
  --dataset-root "dataset"
```

El comando falla cerrado si falta una carpeta obligatoria, hay una carpeta
inesperada en la raíz o en `defectos_PC08`, existe una extensión no permitida o
hay una imagen ilegible.

Los duplicados exactos entre calibración y prueba final no bloquean la
validación, pero se reportan de forma explícita. Los duplicados que involucren
`good/train` sí bloquean el entrenamiento.

Estado real actual: `ok_with_warnings`, con 2029 imágenes y 310 duplicados
`defectos_PC08` ↔ `good/test`.

## Inventario legado

`dataset/inventory_enderezado.py` fue creado para el layout antiguo
`dataset/ENDEREZADO/`, que ya no existe. No se usa para el dataset actual y no se
eliminó en esta etapa. La fuente de verdad es la estructura de carpetas descrita
arriba.

## Reglas

- No mover, renombrar ni borrar imágenes desde el módulo ML.
- No recuperar imágenes de otros procesos.
- No usar `good/test/` para entrenar ni calibrar.
- No usar `defectos_PC08` para entrenar.
- No reutilizar una imagen duplicada para calibrar y luego reportarla como prueba
  final.
- No evaluar clases OpenCV/perfil con PatchCore.
- No declarar umbral, OK/DEFECTO ni métricas industriales sin evaluación
  representativa y revisión humana.
