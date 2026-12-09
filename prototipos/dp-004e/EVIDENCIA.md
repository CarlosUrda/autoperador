# Evidencia DP-004E

- Base Git cotejada: d437838c9842cbb6b3dd1d83b4c2f85b2343dd86, integración independiente de DP-004D.
- Linux x86_64, ext4 local, Python 3.14.4 y SQLite 3.46.1. Resultado focal final: 13/13, salida 0 (6,973 s en la ejecución registrada). No se repitieron bancos anteriores. Véase README.md para el comando y los límites.
- Se probaron alta múltiple y éxito sin alta entre procesos. El hijo terminó antes de COMMIT; se corroboró la conservación del estado y se reconcilió el mismo encargo. Tras COMMIT se probó pérdida de respuesta de una alta y de un éxito sin alta, avance posterior y recuperación del recibo histórico sin duplicar efectos.
- Se comprobó correlación de intento y recibo, rechazo de frames inválidos antes de efectos, límite exacto de entrada, límites independientes de stdout/stderr, salida truncada, timeout exterior y rechazo de reutilización incompatible. La reconciliación reenvió la misma instancia de bytes del supervisor.
- La suite comprobó altas, revisiones y recibos directamente en la base ficticia, integridad SQLite y claves foráneas. Verificó la recolección de hijos (waitpid ya no los ve) y la retirada del directorio temporal, sin ficheros huérfanos en los casos probados.
- Esto no acredita recuperación tras caída del supervisor, corte eléctrico, autenticación, Windows ni despliegue. Ningún acceso a aplicaciones, datos reales o servicios durante el banco.

## Subsanación DEF-DP004E-UNCERTAIN-RECONCILIATION

- Regresión sobre el HEAD anterior 514fb271890fb784fea1fa2fe9c122455ff832c7, con DP-004D real: los dos casos de COMMIT sin respuesta (alta y no-op) perdían continuidad después de BUSY y la siguiente reconciliación fallaba. El directorio distinto llegaba a lanzar un hijo. Las tres regresiones fallaron antes del cambio.
- HEAD corregido: 17/17, salida 0, Linux x86_64/ext4 y Python 3.14.4/SQLite 3.46.1 (11,312 s en la ejecución registrada). Cuatro casos focales nuevos, además de conservar los anteriores.
- Para un alta y un no-op ya confirmados, la reconciliación encuentra un escritor retenido y luego expiración de DP-004D; ambas respuestas conservan los bytes y el historial pendiente en el último objeto. Tras avanzar el estado se obtiene REPLAY con el recibo histórico, la revisión actual y los recuentos intactos.
- El supervisor no inicia un hijo si cambia el directorio. La prueba también intercambia dos bases ficticias en la ruta fijada: WRONG_DESTINATION de DP-004D no confirma el resultado anterior. Restaurado el banco correcto se recupera el recibo.
- Si el proceso cae antes de COMMIT y otro intento avanza el estado, el destino correcto confirma STALE sin recibo para el intento original. Si no avanza el estado, se conserva la prueba anterior de reconciliación del mismo encargo. Sin bucles, nuevo intento, persistencia añadida o cambios en DP-004A/B/C/D.
