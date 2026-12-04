# Integración pendiente y operación

## Responsable del modelo

Entregar artefacto definitivo ResNet18 en `ml/enderezado/artifacts/enderezado-patchcore-v0.6.1-resnet18/` con `memory_bank.npy` y `metadata.json`, o comunicar identificador y ruta definitivos para configurar ARTEFACTO. Entregar SHA-256, versión del dataset y manifiesto, metadata, umbrales por familia, dependencias compatibles y configuración aprobada. No modificar ni recalibrar estos elementos durante la integración de infraestructura.

Aportar evidencia real OK, DEFECTO con cajas, caso fallido explicado, fotos identificadas y respuestas JSON originales. Informar métricas, tiempos, equipo de ejecución, limitaciones, justificación del alcance y resultados de pruebas ML en el entorno oficial. Confirmar la política de reentrenamiento y criterios de aceptación descritos en ENTREGA_2.md. Las 90 pruebas históricas locales no validan la demo ResNet18.

El contenedor `api` monta artifacts de solo lectura en `/app/ml/enderezado/artifacts`. Docker usa el target `ml` y PYTHONPATH incluye el módulo existente. El responsable debe confirmar compatibilidad con las dependencias específicas actuales antes de la entrega. Mantener ENGINE=patchcore. Una ruta faltante impide iniciar, sin sustitución automática por stub.

## Operación e infraestructura

La API expone 8000 y la UI 8080 solo en loopback. La UI reenvía autenticación y devuelve 502 si la API no responde. El volumen `historial` conserva SQLite en `/data/events.sqlite3`. La inferencia por sí sola no garantiza que cada respuesta quede registrada con versión de dataset y confirmación humana. Esa trazabilidad completa sigue propuesta.

Para copia consistente, usar la API sqlite3.Connection.backup desde el contenedor UI hacia un archivo nuevo con fecha UTC en una ubicación privada, o detener únicamente UI y copiar el volumen con sus archivos WAL/SHM. Registrar SHA-256, fecha, versión y permisos. No subir bases, credenciales ni copias privadas a Git. Ensayar restauración en un volumen separado y comprobar integridad, usuarios, sesiones y eventos antes de cambiar tráfico. Retención y frecuencia deben acordarse con IMACASA.

Monitorear salud, disponibilidad, errores 4xx/5xx, latencia, disco y antigüedad del último respaldo. Alertar al operador, registrar incidentes sin credenciales y usar revisión manual ante indisponibilidad. La calidad del modelo corresponde a QA y al responsable del modelo.

Actualizar mediante versión nueva de imagen y artefacto identificados, manteniendo los anteriores. Aplicar [blue/green](DESPLIEGUE_SIN_CORTES.md), probar contrato y evidencia real aprobada, cambiar tráfico y conservar rollback. Las migraciones de historial deben ser compatibles con ambas versiones.

## Túnel y seguridad

El perfil `publico` usa Cloudflare hacia UI. El perfil `fijo` requiere NGROK_AUTHTOKEN local antes de arrancar. La configuración general ya no exige ese secreto cuando se usa solo api/ui. Un token vacío no habilita ngrok. No imprimir `docker compose config` sin `--quiet` con credenciales reales.

GitHub Actions construye y prueba infraestructura con stub explícito. No despliega automáticamente en planta. Publicar una versión requiere evidencia real, autorización y validación externa del túnel. Conservar HTTPS, credenciales únicas, roles y respaldos privados. No publicar secretos en logs ni evidencias.

## Alcance verificado

Pruebas API, autenticación, formatos y UI/SQLite se ejecutan con stub controlado y base temporal. No acreditan inferencia real, persistencia tras reinicio Docker ni instalación industrial. El plan de seis meses, costos históricos sujetos a cotización, recursos IMACASA, cabina, banda futura, seguridad, 1.400 piezas/7.000 imágenes e integración PC08/PC10/PC12 están en [complemento](ENTREGA_2.md) y sus referencias conservadas.
