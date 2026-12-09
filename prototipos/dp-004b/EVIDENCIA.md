# Evidencia DP-004B

- Base Git cotejada: 98c67d815f11881959f693bc58d06d09f32c95bd, la integración de DP-004A.
- Linux x86_64, Python 3.14.4. Suite focal: 12 pruebas, salida 0 (0,009 s en la ejecución registrada). No se repitieron bancos anteriores, ni se afirma validación en otro entorno.
- Demostración: una intención en revisión inicial, repetición sin intención en revisión simulada y dos conflictos sobre el mismo registro en el lote. Ningún escenario aplica el plan.
- En la suite se comparan las decisiones completas, incluida la revisión de partida y el motivo. Se contrastan permutaciones de entrada, duplicados exactos, conflicto contra estado previo, dos ejecuciones nuevas en disputa, cuatro resultados sin coincidencia única, identidad inválida y ausencia de mutación.
- Los comandos reproducibles están en README.md. Sin dependencias, workflows, persistencia, aplicaciones reales ni acceso a hojas o servicios durante la ejecución del banco.
