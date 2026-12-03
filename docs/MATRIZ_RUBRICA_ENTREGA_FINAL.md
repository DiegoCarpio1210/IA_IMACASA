# Matriz de rúbrica — Entrega 2

Estados usados según evidencia real. Los puntos indican ponderación oficial, no calificación obtenida.

| Criterio | Puntos | Estado | Evidencia y prueba | Resultado y pendiente |
|---|---:|---|---|---|
| Servicio Docker | 20 | PARCIALMENTE IMPLEMENTADO | [API](API_INFERENCIA.md), [pruebas](evidencias/cierre-20261203/api-tests.txt) | 34 pruebas API aprobadas. Docker daemon inactivo. Falta validar contenedor real y túnel. |
| Demo visión | 15 | PARCIALMENTE IMPLEMENTADO | [Muestras](../muestras), [evaluación histórica](../datos-locales/resultados_patchcore/evaluacion_final.json) | Modo b implementado. Falta artefacto ResNet18 configurado, JSON OK/DEFECTO y caso fallido real. |
| MLOps | 20 | PARCIALMENTE IMPLEMENTADO | [CI](../.github/workflows/ci.yml), [ML](../.github/workflows/enderezado-ml.yml), [pruebas ML](evidencias/cierre-20261203/ml-tests.txt), [operación](ENTREGA_2.md) | 90 pruebas ML y linter aprobados. CI usa stub. Ejecuciones remotas no verificadas. Blue/green, DVC y MLflow PROPUESTOS. |
| Plan desarrollo | 15 | PROPUESTO | [Informe conservado](informe/CP1_PC08_definitivo_20261114_sanitizado.md), [complemento](ENTREGA_2.md) | Seis meses PC08 con entregables. Costos históricos pendientes de cotización y aceptación industrial. |
| Implementación planta | 10 | PROPUESTO | [Diagramas](diagramas), [complemento](ENTREGA_2.md) | Cabina, operador, captura, revisión, corrección y fallos documentados. Hardware no instalado. |
| Estimación datos | 10 | PROPUESTO | [Estimación y particiones](ENTREGA_2.md), [fuentes](FUENTES_PC08.md) | 1.400 piezas y 7.000 imágenes futuras. Adquisición y suficiencia empírica pendientes. |
| Integración estaciones | 5 | PROPUESTO | [Arquitectura](ARQUITECTURA.md), [complemento](ENTREGA_2.md) | PC08/PC10/PC12 con edge y servidor central documentados. Integración física pendiente. |
| Calidad reporte/repositorio | 5 | PARCIALMENTE IMPLEMENTADO | [README](../README.md), [conservación](evidencias/cierre-20261203/conservacion.json), [lint](evidencias/cierre-20261203/lint.txt) | Integración local y antecedentes preservados. No se declara entrega definitiva mientras falten verificaciones reales. |
| Total | 100 | PENDIENTE de evaluación | Evidencias enlazadas | No se afirma 100 % de cumplimiento. |

## Verificación reproducible

API ejecutada con `python -m pytest tests -q -p no:cacheprovider`. ML con `python -m pytest ml/enderezado/tests -q -p no:cacheprovider`. Linter con `ruff check .`. Entorno local Python 3.13, diferente de CI 3.12/3.11. Las dependencias de API son las fijadas en requirements-dev.txt. ML se probó con NumPy 2.2.6/Pillow 11 del entorno API, sin afirmar reproducción exacta del entorno ML fijado.

Modelo de entrega PENDIENTE por ausencia de `enderezado-patchcore-v0.6.1-resnet18`. Docker intentado mediante `docker info`, sin daemon disponible. No se ejecutó entrenamiento. No se hizo push ni se lanzaron workflows remotos. Las pruebas existentes permanecen intactas.

## Cierre de infraestructura

[Responsables, integración del artefacto, persistencia, respaldos y operación](INTEGRACION_MODELO_Y_OPERACION.md). Modelo real PENDIENTE DEL RESPONSABLE DEL MODELO. Docker, túnel y aceptación industrial PENDIENTES DE VALIDACIÓN EXTERNA. Las pruebas stub solo acreditan infraestructura y contrato.

Verificación posterior a 29f45bd realizada el 2026-12-03. Aprobadas 23 pruebas de contrato, autenticación, validación, UI y persistencia SQLite temporal, con stub explícito. Linter aprobado. Compose validado con `docker compose --env-file .env.example config --quiet`, sin consultar secretos reales. Verificador compilado sin errores, pendiente de ejecución contra servicio real. Sin enlaces relativos rotos en README y docs/*.md. No se verificaron anclas ni URLs externas. Sin cambios a modelo, datos, dependencias ML, Word o PDF. Sin archivos eliminados frente a a456d26. Todas las ramas conservadas. [Salida de pruebas](evidencias/cierre-20261203/infra-tests.txt).
