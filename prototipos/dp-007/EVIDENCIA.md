# Evidencia de autor · DP-007

- Base `1f8fe6de405841c869cd1fa37da7264ca511db38`.
- Admisión: 20:26:43.820 UTC → 20:27:28.921 UTC, 45,101 s;
  mínimo vigente 45 s, sin implicaciones causales.
- Linux x86_64, ext4, Python 3.14.4, SQLite 3.46.1.
  Journal local `delete`, `synchronous=FULL`; plazo de bloqueo 40 ms por defecto,
  sin reintentos automáticos. Directorio privado temporal por prueba.
- Suite DP-007: 14/14 con cada semilla 1 y 31337. Regresiones focales de
  dependencias intactas: DP-005 13/13, DP-006 14/14. Reproducción en README.
- Las pruebas leen directamente enlaces, recibos completos, consumos por
  aprobación, revisión e integridad referencial. Se fuerza la contención
  con conexiones reales. Tres excepciones pre-COMMIT y una post-COMMIT
  son puntos de inyección; dos controles terminan un proceso de verdad
  con códigos 71 y 72 y se verifican reabriendo el banco. No es ensayo de
  corte eléctrico. La vigencia y expiración de la consulta son de fixture,
  no de reloj real. No hay auditoría independiente en este documento.
