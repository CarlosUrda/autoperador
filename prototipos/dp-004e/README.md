# DP-004E · Traspaso y recuperación sintéticos entre procesos

[Unidad #16](https://github.com/CarlosUrda/autoperador/issues/16), sobre la
integración de DP-004D. Un supervisor local planifica con los fixtures previos
y un hijo aplicador recibe el encargo por tubería. No es una API, un servicio,
un formato de intercambio productivo ni una decisión de almacenamiento.

## Reproducción desde la raíz

    PYTHONPATH=prototipos/dp-004a:prototipos/dp-004b:prototipos/dp-004c:prototipos/dp-004d python3 -B -m unittest discover -s prototipos/dp-004e -v

Usar TMPDIR en un directorio de pruebas privado, vacío y local si se quiere
reproducir sobre ext4. Cada caso usa SQLite ficticio de DP-004D en un
subdirectorio temporal propio que se limpia al cerrar. No se repiten ni se
modifican bancos anteriores.

## Protocolo v1 y límites

- Una ejecución admite un único objeto JSON UTF-8 y EOF. Entrada: versión,
  identidad de intento, ID lógico del destino, fixture enumerado, revisión
  esperada y plan completo tipado. El plan contiene su revisión de partida y
  las decisiones ordenadas de DP-004B. No se aceptan rutas, instrucciones,
  parámetros de ejecución ni contenido de aplicaciones. La ruta se fija por
  separado en el banco privado local.
- El aplicador lee a lo sumo 16 KiB + un byte centinela antes de decodificar.
  Máximo de 32 decisiones, suficiente para los fixtures del banco. Deriva tipos
  DP-004B/D sólo después de validar esquema cerrado, claves únicas, UTF-8 válido,
  versión y tipos exactos. Rechaza flotantes, no finitos, autoridades no
  enumeradas y coerciones. Reutiliza el recálculo y la comparación canónica de
  DP-004D, sin modificarlo ni tratar un hash como identidad autenticada.
- stdout sólo emite el objeto de respuesta y EOF; el supervisor lee como máximo
  4 KiB (más un byte para detectar un exceso). stderr tiene diagnósticos
  estáticos y un máximo capturado de 1 KiB (más un byte centinela). Ambas cotas
  se aplican mientras se leen las tuberías, no después de acumularlas. Un frame
  inválido de entrada hace salir con código 2 sin llegar a SQLite. Un fallo sin
  respuesta correlacionada no se convierte en rechazo confirmado.
- La respuesta declara versión, intento, destino, resultado, revisión actual
  observada y recibo si procede. El recibo conserva su revisión histórica de
  partida y resultado, distintas de la revisión actual en una relectura
  posterior. El supervisor exige correlación de intento y destino y coherencia
  del recibo y revisiones. Sólo confirma una salida completa, válida y con
  código 0; busy y expired son resultados explícitos.

## Resultado incierto y recuperación

El supervisor serializa una vez el encargo y lo conserva como bytes inmutables
junto con su solicitud tipada. El aplicador usa un plazo cooperativo de 1 s
para el destino y un bloqueo SQLite de hasta 250 ms; el supervisor tiene un
plazo separado de 4 s por defecto, acotado a 10 s. En exceso de salida o plazo
agotado interrumpe el hijo directo y lo recolecta; la limpieza tiene hasta
2 s adicionales. Una imposibilidad de confirmar la limpieza no se reporta
como éxito. Los procesos de este banco no crean nietos.

Timeout exterior, salida truncada, identidad incorrecta, exceso de salida o
muerte del hijo devuelven unknown, no rollback. Si el supervisor sigue vivo,
una reconciliación explícita reenvía exactamente los mismos bytes y el mismo
intento. El recibo persistente permite recuperar una respuesta perdida después
de COMMIT aun si la revisión ya cambió. Antes de COMMIT puede no haber recibo;
es el destino el que revalida el mismo intento. No hay un bucle automático ni
un diario añadido para restaurar el supervisor tras su propia caída. El timeout
externo no interrumpe de forma segura una confirmación SQLite en curso.

La disposición del intercambio más reciente y la incertidumbre del intento
histórico son independientes. Después de un resultado incierto, una consulta
posterior busy o expired informa de ese impedimento y mantiene
historical_pending, junto con los mismos bytes. Un primer envío busy o expired
no genera por sí mismo un historial incierto. El supervisor fija el directorio
local fuera del mensaje desde el primer envío y rechaza otro directorio antes de
crear un hijo. Incluso en el mismo directorio, si DP-004D comprueba que la base
tiene otro identificador, wrong-destination no resuelve el intento anterior; el
eco del identificador en la respuesta no acredita haber consultado el destino
correcto. Se puede volver a solicitar explícitamente la reconciliación desde el
último resultado, sin guardar aparte el primero. Sólo la respuesta definitiva
del destino correcto resuelve la incertidumbre: puede recuperar el recibo,
aplicar el mismo intento si no se había confirmado o confirmar un rechazo tras
consultar si existía un recibo. No añade un nuevo intento ni un bucle automático.

## Alcance

Sólo procesos locales y datos ficticios. El banco contrasta directamente
enlaces, revisiones y recibos, claves foráneas, integridad SQLite y ausencia de
procesos o ficheros temporales huérfanos en los casos probados. No demuestra
autenticación, entrega exactamente una vez, cortes eléctricos, Windows,
aplicaciones reales, hojas, servicios o despliegue. DP-003, DP-004A/B/C/D y
PR #1 quedan intactos. Véase EVIDENCIA.md.
