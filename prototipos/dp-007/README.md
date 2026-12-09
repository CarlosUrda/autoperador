# DP-007 · Registro duradero de un éxito autorizado
[Unidad #22](https://github.com/CarlosUrda/autoperador/issues/22).

Banco de laboratorio con SQLite local temporal y Python estándar. Usa
la elegibilidad de DP-005 y las decisiones de DP-006 sin cambios; no usa
el alta genérica de DP-004D/E como autorización. Cada invocación tramita
una sola solicitud explícita. El estado/recibo previo se reconstruye de
SQLite; no se acepta evidencia, reloj ni autorización del solicitante
como fuente autoritativa. El solicitante aporta su contenido exacto para
contrastar y para identificar su resultado.

## Frontera y precedencia

- El **control del fixture** crea por separado el banco, escoge una de
  las muestras finitas de DP-005 y persiste el reloj ficticio monotónico
  y la decisión tipada. La creación registra el instante de decisión;
  una revocación cambia su vigencia, no la fecha original. Ese control
  solo es para las pruebas. Ruta y destino quedan fijados fuera de la
  solicitud. Un identificador ficticio no autentica a su portador.
- El aplicador abre **BEGIN IMMEDIATE**. Dentro de esa transacción relee
  base, destino, reloj, decisión, revisión y ocupación; recalcula DP-005
  a través de DP-006 y exige igualdad íntegra del encargo, operación,
  actor, evidencia, candidato y regla. El intervalo es semiabierto
  `[valid_from, expires)`. Toda revocación confirmada antes de adquirir
  la transacción es visible. Una que aún no ha confirmado no se presume.
  Los escritores comparten la misma exclusión de SQLite. No equivale a
  comprobar la revocación simultánea fuera de esa frontera ni un reloj
  real.
- Se insertan enlace, revisión y recibo/decisión aplicada en un único
  COMMIT. Las claves foráneas diferidas enlazan recibo y alta en las dos
  direcciones; las unicidades impiden duplicar ejecución, candidato,
  propuesta, intento o consumo de la misma aprobación. El recibo guarda
  contenido canónico completo, decisión favorable, instante original,
  intervalo e instante aplicado. Intentos rechazados no escriben negocio
  ni consumen aprobación. Dos altas distintas en los ensayos son dos
  solicitudes explícitas separadas, no un lote.
- La recuperación usa una conexión de solo lectura y una instantánea:
  compara el destino e intento completo y devuelve recibo y revisiones
  histórica/actual por separado. Una caducidad o revocación posterior no
  borra una escritura confirmada. `busy`, `expired` (señal inyectada por
  fixture), destino incorrecto o error no resuelven qué ocurrió. Tampoco
  «no encontrado en esta instantánea» constituye prueba de que un
  aplicador en curso no vaya a confirmar. Se conserva el mismo encargo y
  nunca se reintenta automáticamente.
- Las pruebas inyectan excepciones entre los pasos y después de COMMIT.
  Además dos subprocesos de prueba terminan con `os._exit`, tras ejecutar
  el INSERT real del enlace o tras el COMMIT real, antes de responder.
  Los padres reabren SQLite y contrastan filas y revisión, no solo el
  resultado devuelto. Las rutas privadas temporales no admiten datos
  reales. Se usa `synchronous=FULL` y el journal local por defecto,
  sin reducir garantías de sincronización.

No acredita corte eléctrico, manipulación del banco por terceros,
autenticación, entrega exactamente una vez, permisos productivos,
Windows ni Data Protector. La consulta del historial completo del banco
no pretende escalar. Registro persistente de rechazos y auditoría
integral quedan pendientes. No se toca DP-003 ni la PR #1.

## Reproducción desde la raíz

```sh
export PYTHONPATH=prototipos/dp-004a:prototipos/dp-004b:prototipos/dp-005:prototipos/dp-006:prototipos/dp-007
PYTHONHASHSEED=1 python3 -B -m unittest discover -s prototipos/dp-007 -v
PYTHONHASHSEED=31337 python3 -B -m unittest discover -s prototipos/dp-007 -v
python3 -B -m unittest discover -s prototipos/dp-005
python3 -B -m unittest discover -s prototipos/dp-006
```
