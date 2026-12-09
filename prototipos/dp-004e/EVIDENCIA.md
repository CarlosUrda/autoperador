# Evidencia DP-004E

- Base Git cotejada: d437838c9842cbb6b3dd1d83b4c2f85b2343dd86, integración independiente de DP-004D.
- Linux x86_64, ext4 local, Python 3.14.4 y SQLite 3.46.1. Resultado focal final: 13/13, salida 0 (6,973 s en la ejecución registrada). No se repitieron bancos anteriores. Véase README.md para el comando y los límites.
- Se probaron alta múltiple y éxito sin alta entre procesos. El hijo terminó antes de COMMIT; se corroboró la conservación del estado y se reconcilió el mismo encargo. Tras COMMIT se probó pérdida de respuesta de una alta y de un éxito sin alta, avance posterior y recuperación del recibo histórico sin duplicar efectos.
- Se comprobó correlación de intento y recibo, rechazo de frames inválidos antes de efectos, límite exacto de entrada, límites independientes de stdout/stderr, salida truncada, timeout exterior y rechazo de reutilización incompatible. La reconciliación reenvió la misma instancia de bytes del supervisor.
- La suite comprobó altas, revisiones y recibos directamente en la base ficticia, integridad SQLite y claves foráneas. Verificó la recolección de hijos (waitpid ya no los ve) y la retirada del directorio temporal, sin ficheros huérfanos en los casos probados.
- Esto no acredita recuperación tras caída del supervisor, corte eléctrico, autenticación, Windows ni despliegue. Ningún acceso a aplicaciones, datos reales o servicios durante el banco.
