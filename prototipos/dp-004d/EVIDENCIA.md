# Evidencia DP-004D

- Base Git cotejada: b7a65dd904bb6fa899759693aa79de2279268585, integración independiente de DP-004C.
- Linux x86_64, Python 3.14.4 con SQLite 3.46.1. Resultado focal: 14/14, salida 0 (0,481 s en la ejecución registrada). No se repitieron los bancos de las fases anteriores.
- Para reproducir sobre el mismo tipo de almacenamiento, fijar TMPDIR en un directorio de ensayo privado y vacío de un sistema de archivos local ext4, antes de usar el comando de README.md. La ejecución acreditada usó ext4 local y eliminó los directorios de prueba; /tmp era tmpfs y no se usó para ese resultado.
- Configuración efectiva: journal_mode=delete, synchronous=2 (FULL), foreign_keys=1 y espera nominal de 250 ms. Sin sincronización rebajada.
- Dos terminaciones de subproceso reales: salida 73 después de la primera alta SQL y antes de COMMIT (0 altas, 0 recibos tras reabrir); salida 74 después de COMMIT y antes de responder (2 altas, 1 recibo recuperado, sin repetir efectos).
- Éxito sin altas: recibo conservado ante un cambio posterior, con revisión histórica distinta de la actual. Dos conexiones con la misma revisión: una confirma y otra recibe stale; con el escritor retenido se observa busy acotado. Expiración, unicidad, ausencia de recibos huérfanos y peticiones alteradas contrastados.
- No se hicieron ensayos de corte eléctrico ni se acredita durabilidad en otro entorno, Windows, aplicaciones reales, hojas, servicios o despliegue. No equivale a garantía de entrega exactamente una vez.
