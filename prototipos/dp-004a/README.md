# DP-004A · Observaciones y conciliación sintética

Unidad del [issue #7](https://github.com/CarlosUrda/autoperador/issues/7).
Banco de dominio independiente de DP-002/003 y de la propuesta de arquitectura #1.
Python estándar, sin instalaciones, servicios, ficheros de datos ni acceso a plataformas
externas desde el programa. No es un motor operativo.

## Reproducción desde la raíz del repositorio

    python3 -B -m unittest discover -s prototipos/dp-004a -v
    python3 -B prototipos/dp-004a/synthetic.py

La demostración usa una ejecución inventada y un único registro ficticio: produce una
propuesta de coincidencia única con la observación original normalizada a UTC. Imprimir
en stdout es responsabilidad de la demostración, no del conciliador.

## Contrato de observación v1

| Campo | Tipo | Semántica |
| --- | --- | --- |
| version | entero, exactamente 1 | No se interpretan versiones desconocidas. |
| source, execution_id | texto no vacío | Identidad de ejecución lógica (origen, ID); el adaptador debe conservarla entre lecturas. |
| job_id | texto no vacío | Identidad lógica del trabajo dentro del origen. |
| observed_at | ISO con T y zona | Instante de adquisición; no se usa como hora de ejecución. |
| started_at, finished_at | ISO con T y zona, opcional o nulo | Instantes conocidos; no se inventan los ausentes. |
| state | running, succeeded, failed, unknown | Resultado o estado leído del trabajo, no inferido por la conciliación. |
| quality | complete, incomplete, error, unknown | Calidad de adquisición, independiente del estado. |
| metrics | lista opcional de {name, unit, value} | Nombres únicos, unidad explícita, entero con signo de 64 bits. Ausencia de métrica no equivale a cero. |

Los identificadores son opacos y sensibles a mayúsculas; no se recortan ni se cambian.
Los tiempos se representan en UTC a resolución de microsegundo. No se admiten campos
desconocidos en la entrada v1 ni fechas sin zona. Fin anterior al inicio y eventos
posteriores a la observación son errores de contrato. Calidad completa no certifica
por sí sola suficiencia: se requieren inicio y estado conocido, y fin en estados
terminales. Una observación válida de fallo puede obtener una coincidencia única sin
convertirse en ejecución exitosa.

El registro esperado contiene record_id único dentro del lote, origen, trabajo,
intervalo explícito de inicio permitido y pares textuales opcionales (sin semántica
operativa). Los valores se conservan literalmente, incluso vacíos, con espacios o
con caracteres suplementarios. Deben contener sólo escalares Unicode: se rechazan
los sustitutos U+D800–U+DFFF, aislados o en pares. Así un escalar suplementario
no puede compartir representación canónica JSON con un par explícito de sustitutos.
No se recorta ni normaliza el texto. Duplicados exactos se consolidan; definiciones distintas de un mismo
record_id son error de contrato. Esta entrega no define el formato de una futura
hoja ni el origen real de esos registros.

## Decisión pura y procedencia

1. Agrupar por (origen, ID de ejecución), deduplicar observaciones canónicas exactas
   y retener todas las distintas con su hora y procedencia. Ordenar por una clave
   canónica, sin usar el orden de entrada.
2. Marcar conflicto si discrepan trabajo, inicio o fin conocidos, estado conocido,
   o el par unidad/valor de una misma métrica. No se fusionan campos parciales
   para fabricar una lectura completa. Se modelan instantáneas de hechos estables:
   incluso una transición entre dos estados conocidos se retiene como conflicto;
   una futura política de eventos o precedencia requiere otra especificación.
3. En ausencia de conflicto, exigir que todas las observaciones del instante de
   adquisición más reciente sean suficientes. Una adquisición posterior con error
   no hereda la calidad de una anterior.
4. Filtrar por origen y trabajo exactos. El inicio debe estar en el intervalo
   semiabierto [inicio esperado − tolerancia temprana, fin esperado + tolerancia
   tardía). Ambas tolerancias se pasan explícitamente; ninguna es regla real.
   Cero candidatos: no encontrada; más de uno: ambigua; uno: coincidencia única
   salvo que otra ejecución del lote también tenga ese registro como candidato.
   En ese caso se retiene la propuesta única como conflicto sin asignarlo.
5. Devolver una propuesta por ejecución con resultado, candidatos ordenados,
   motivos, observaciones y, si procede, identidades que disputan el registro.

El identificador SHA-256 de propuesta incluye dominio de versión, identidad de
ejecución, resultado, motivos, rivales, tolerancias, evidencia canónica y registros
candidatos. Repetir exactamente la entrada en otro orden da la misma propuesta;
una observación nueva de la misma ejecución no crea otra ejecución, pero puede
crear otra versión de la propuesta. No es firma, reserva ni garantía de entrega
exactamente una vez. No se compara con ejecuciones ausentes del lote.

## Fronteras futuras

Adquisición (protocolo) → normalización (valida y tipa) → conciliación pura
(decide) → propuesta (dato inmutable). Un futuro adaptador deberá acreditar
identidad estable, la calidad observada y comportamiento ante errores. El destino
es únicamente un protocolo candidato: no se instancia ni se invoca. No se
selecciona transporte, lenguaje para Windows, política real de coincidencias,
almacenamiento, automatización ni acciones sobre un registro.

Las pruebas de este directorio son las únicas nuevas. Ninguna acredita Windows,
la integral DP-003, hojas reales, transacciones, RTF ni accesibilidad. No se añaden
workflows. Véase EVIDENCIA.md para el entorno y los resultados de la entrega.
