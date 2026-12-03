# Paquete PC08 · modelo v0.6.1 (reproducibilidad y evidencias)

Archivos para cerrar los pendientes de la auditoría **sin reentrenar ni modificar el modelo**. Las rutas reproducen
las del repositorio: se copian sobre la raíz en una rama nueva. No toca `main` ni archivos existentes (todo es nuevo).

```powershell
git checkout feature/api-inferencia
git checkout -b feature/modelo-v061-evidencias
Expand-Archive paquete_pc08_v0.6.1.zip -DestinationPath . -Force      # crea la carpeta paquete_pc08_v0.6.1
Copy-Item paquete_pc08_v0.6.1/* . -Recurse                            # sin -Force: no sobrescribe nada existente
powershell -ExecutionPolicy Bypass -File scripts/recolectar_v061.ps1  # SOLO en la PC que tiene el artefacto
git add docs/MODELO_V0.6.1.md docs/evidencias/modelo ml/perfil ml/dataset_generacion scripts
git status                                                            # no debe aparecer .env, release/ ni *.zip
```

## Contenido

| Ruta | Qué es | Estado |
|---|---|---|
| `docs/MODELO_V0.6.1.md` | ficha: identidad, rutas, dependencias, umbrales, comandos, resultados esperados, limitaciones | listo |
| `docs/evidencias/modelo/golpe_01.json` | respuesta real de `/predict` (DEFECTO, 5 cajas, 651 ms), 3 dic. 2026 | real |
| `docs/evidencias/modelo/captura_IMG-0005_defecto.jpg`, `captura_IMG-0006_ok.jpg` | capturas reales de la interfaz con el modelo | real |
| `docs/evidencias/modelo/pruebas_ml_90.txt` | 90/90 pruebas del módulo ML, Python 3.11, numpy 1.26.4, Pillow 13.0.0 (deps oficiales) | real |
| `docs/evidencias/modelo/validate_dataset_v0.6.1.json` | `validate-dataset` sobre la partición v0.6.1: status ok, 0 duplicados ni solapamientos | real |
| `scripts/smoke_artefacto.py` | prueba de humo del artefacto: verifica ResNet18 y veredicto de las 4 muestras (mismo camino que `/predict`) | probado con el artefacto antiguo; falta correrlo con v0.6.1 |
| `scripts/recolectar_v061.ps1` | en la PC del modelo: zip + SHA-256 del artefacto, `metadata.json`, resultados v0.6.1, JSON de `/info`, OK y caso que falla, prueba de humo | por ejecutar |
| `ml/perfil/` | detector geométrico de ondulación y enconchado, prueba de concepto fuera de la API | listo |
| `ml/dataset_generacion/` | scripts que generaron el dataset (de `PC08_codigo.zip`, sin cambios) | listo |

**Release aparte (no va en Git):** `dataset-v0.6.1.zip` reconstruye la partición exacta de v0.6.1 (1 490 imágenes,
cada una comprobada con el SHA-256 de `piece_id_por_foto_base.csv`) en `datos-locales/`, con
`splits_v0.6.1/manifiesto_v0.6.1.csv` (ruta, SHA-256, partición, etiqueta, foto base, machete físico). Las versiones
anteriores no se tocan. El artefacto va como release `modelo-v0.6.1` con el zip que genera `recolectar_v061.ps1`.

## Lo que no se pudo hacer desde aquí

El artefacto v0.6.1, sus resultados JSON/CSV y la API con el modelo están solo en la PC de Daniel. Por eso los
puntos 1, 3, 4 (OK, caso que falla, `/info`) y la corrida de la prueba de humo con v0.6.1 los completa
`scripts/recolectar_v061.ps1` en esa PC. No genera credenciales en archivos: las lee del `.env` en memoria.

## Verificar antes de publicar

- `info.json` y los JSON de `/predict` no contienen credenciales (revisar igual).
- El dataset solo tiene fotos de machetes del equipo; no incluye las imágenes de terceros (Truper de internet, usadas).
- Las capturas de la interfaz muestran el nombre "Supervisor de demostración", no datos personales.
