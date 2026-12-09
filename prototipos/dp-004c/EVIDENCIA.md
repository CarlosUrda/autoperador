# Evidencia DP-004C

- Base cotejada: 0e126aaa1d3629d591d29f22668d07e9a93ec85a, integración independiente de DP-004B.
- Linux x86_64, Python 3.14.4. Suite focal: 14/14, salida 0 (0,039 s en la ejecución registrada). No se repitieron bancos anteriores ni se afirma validación en otro entorno.
- Dos altas válidas: ambas quedan en el único valor nuevo, generación 1. Fallo tras preparar un alta: se conserva el estado inicial con cero altas y generación 0. Plan anterior sobre estado nuevo: rechazo obsoleto. Replanificación sobre estado actual: sin cambios ni revisión nueva.
- La suite verifica además bloqueo íntegro de un lote con alta y conflicto o dato retenido, verificación completa del plan y su orden, rechazo obsoleto antes de planificar o preparar, revisión ligada al contenido, lote vacío y ausencia de mutación.
- Los comandos reproducibles figuran en README.md. Bancos y estados sólo en memoria, sin dependencias, cambios en DP-003/004A/004B, ventanas reales, persistencia, servicios, instalaciones o despliegue.
