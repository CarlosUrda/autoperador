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


## Subsanación DEF-DP008-COBERTURA-DOMINIO

- Admisión: 21:06:55.287 → 21:07:45.388 UTC (50,101 s, mínimo 50 s).
- 20/20 con cada semilla; 13/13 regresiones DP-005. Se preservan las 16
  pruebas originales, actualizando el oráculo del alcance.
- Con la proyección por trabajo, los dos casos de auditoría retenidos
  antes de invocar DP-005. Con universo completo, el enlace previo
  fuera de trabajo coincide con el conflicto exacto del oráculo
  DP-005; la observación contradictoria de otro trabajo se retiene como
  dato inválido y el oráculo completo devuelve HELD sin propuesta.
- Controles nuevos: prueba de cierre ausente o de otra revisión y
  universo completo con otra ejecución elegible que no recibe una
  propuesta fuera del ámbito solicitado. Cero escrituras.


## Subsanación DEF-DP008-COBERTURA-INFORME

- Admisión: 21:14:09.105 → 21:14:59.206 UTC (50,101 s, mínimo 50 s).
- 21/21 con cada semilla; 13/13 regresiones DP-005. La prueba de dos
  trabajos coteja contra el oráculo DP-005 del universo íntegro: el
  candidato ajeno con observación en ventana no se publica; el
  candidato sin observación real dentro del ámbito sigue marcado
  «no observado». El conflicto de ocupación global y la contradicción
  entre trabajos permanecen cubiertos por el oráculo anterior.
