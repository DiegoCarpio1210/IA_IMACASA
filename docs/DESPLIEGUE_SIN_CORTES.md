# Despliegue blue/green propuesto

Mantener blue con imagen, configuración y artefacto identificados por digest/SHA-256. Arrancar green en otro puerto con volúmenes separados de escritura y el modelo montado de solo lectura. Probar salud, autenticación y ejecutar `verificar.py` con muestras OK y DEFECTO contra green. Comparar latencia y resultados con blue. Solo con aceptación QA cambiar el upstream del proxy a green y drenar solicitudes en curso. Monitorear errores, latencia y falsos negativos mediante auditoría humana. Ante degradación revertir el upstream a blue y conservar registros de ambas versiones. No migrar destructivamente el historial. Este procedimiento todavía no está automatizado.

El túnel público se configura según [API](API_INFERENCIA.md). Verificar desde una red externa salud, 401 sin credenciales e inferencia autenticada antes de compartir la URL. No publicar credenciales. No hay URL activa verificada en esta revisión.
