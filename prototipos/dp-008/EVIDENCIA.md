# Evidencia de autor · DP-008
- Base `d40881f6c6a3f612e7562eb3de0f91c09602ff0c`.
- Admisión: 20:51:46.162 → 20:52:36.263 UTC (50,101 s, mínimo 50 s).
- Python 3.14.4, Linux x86_64/ext4; 16/16 con cada semilla 1 y 31337;
  regresiones DP-005 13/13. Reproducible desde README.
- Oráculo positivo construye tipos DP-004/005 directamente y coteja el informe
  íntegro. Los negativos relevantes demuestran que DP-005 no se invoca.
  Serializar los fixtures antes/después comprueba su invariancia; un control
  impide apertura de archivos, sockets y subprocesos durante la revisión.
  No es un aislamiento de producción ni certifica una fuente nativa.
