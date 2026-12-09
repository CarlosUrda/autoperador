# DP-004D · Destino experimental SQLite con recibos recuperables

[Unidad #14](https://github.com/CarlosUrda/autoperador/issues/14). Banco aislado en
Linux local, con SQLite del módulo sqlite3 de Python. No elige el almacenamiento
de producción. Conserva íntegros DP-003, DP-004A/B/C y no incorpora la PR #1.

## Reproducción desde la raíz

    PYTHONPATH=prototipos/dp-004a:prototipos/dp-004b:prototipos/dp-004c python3 -B -m unittest discover -s prototipos/dp-004d -v

Cada prueba crea su directorio temporal privado y lo retira al terminar. El
subproceso auxiliar es exclusivo del banco: se le interrumpe en dos puntos
deterministas y se comprueba su código de salida antes de reabrir la base. No se
interrumpe ningún servicio ni proceso real.

## Contrato de destino

El banco inicia un fichero nuevo exclusivo (0600) con nombre fijo, en un
directorio privado propio. Reabre sin opción de creación; comprueba el marcador
de aplicación y versión de esquema. No soporta un directorio controlado por
terceros, escritores ajenos a la prueba, sistemas de archivos remotos ni bases
recuperadas de origen desconocido. Las comprobaciones de fichero no se
presentan como sandbox resistente a carreras hostiles.

La revisión de negocio liga el ID del destino a la revisión canónica de
DP-004C, que comprende generación y enlaces. El plan mantiene también su propia
revisión de DP-004C. Al leer se reconstruye el estado y se comprueba su revisión
guardada. Una solicitud tipada contiene intento, destino, fixture autorizado,
revisión esperada y plan completo. No se importan planes ni propuestas serializadas.
La comparación de recibo usa los *bytes completos* de una representación
canónica versionada, incluyendo todas las decisiones en su orden y sus motivos.
No se acepta un hash aportado por el llamador como prueba de equivalencia,
identidad o autorización.

## Transacción y respuesta

- Usar conexiones explícitas y BEGIN IMMEDIATE. Bajo la misma transacción:
  leer el estado, comprobar el destino, buscar recibo, validar la revisión
  y recalcular el plan con los fixtures cerrados de DP-004A/B/C. Rechazar
  íntegramente si el plan no coincide, está obsoleto o contiene una decisión
  retenida o conflictiva. Sin altas parciales.
- Si el intento ya tiene recibo, comparar contenido antes de revisar si la
  revisión de partida quedó obsoleta. Coincidencia exacta devuelve el recibo
  histórico y la revisión actual observada en esa transacción, sin repetir
  efectos. Contenido distinto rechaza. Si nunca se confirmó el intento, no
  queda recibo con el que detectar una reutilización.
- Guardar altas, revisión y recibo en un solo COMMIT. La generación sube una
  vez por lote con altas; un éxito sin altas sólo graba su recibo y conserva
  la revisión de negocio. Ejecución, propuesta y registro tienen restricciones
  únicas. Los enlaces tienen una clave foránea diferida a su recibo; un recibo
  de éxito sin cambios no requiere altas. Fallos y rechazos no crean recibos.
- Contención se devuelve como busy, o expired cuando venció el plazo.
  Espera SQLite acotada (250 ms nominales, máximo configurable 5 s) y plazo
  monotónico opcional comprobado entre pasos y antes de COMMIT. No hay un
  temporizador que aborte un COMMIT que ya está en ejecución. En errores que
  impidan conocer el resultado, reconciliar el mismo intento mediante el
  recibo antes de plantear otra operación. No hay reintentos automáticos.

La prueba usa diario de reversión DELETE y synchronous FULL como mínimo, sin
bajar un ajuste más estricto. La atomicidad comprobada es la del banco en ese
entorno ante interrupción del proceso. No se afirma durabilidad frente a corte
eléctrico, autenticación, entrega exactamente una vez, Windows, aplicaciones
reales, hojas, servicios ni despliegue. Véase EVIDENCIA.md.
