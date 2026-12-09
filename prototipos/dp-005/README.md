# DP-005 · Revisión de copias de seguridad en seco

[Unidad #18](https://github.com/CarlosUrda/autoperador/issues/18). Banco de
política funcional exclusivamente ficticio, sobre el cierre de contratos
sintéticos de DP-004. No es Data Protector operativo y no registra éxitos.

## Reproducción desde la raíz

    export PYTHONPATH=prototipos/dp-004a:prototipos/dp-004b
    python3 -B -m unittest discover -s prototipos/dp-005 -v
    python3 -B prototipos/dp-005/render_report.py
    python3 -B prototipos/dp-005/render_report.py --json

El adaptador del fixture separa adquisición de política. Produjo estados
normalizados e instantes UTC mediante DP-004A. Warning y otros estados
textuales no reconocidos del fixture se dejan como desconocidos, nunca
como éxitos. Las entradas estructurales inválidas y las versiones no
admitidas levantan ContractError y no devuelven un informe parcial.

## Oráculo y precedencia

1. Conciliar toda la evidencia con DP-004A y planificar con DP-004B antes de
   seleccionar éxitos, sin filtrar fallos ni observaciones parciales. La
   intención genérica de alta de DP-004B no acredita éxito.
2. Si el historial del intento sigue incierto, retener aunque la última
   consulta fuese busy, expired o destino erróneo. Un recibo marcado como
   confirmado sólo se admite si el enlace coincide con la instantánea
   sintética. También se retiene un identificador ocupado por una historia
   pendiente de otra ejecución, aun sin observación contemporánea.
3. Enlace incompatible: conflicto, sin sobrescritura. Coincidencia ambigua,
   contradicción o disputa: retención. Una observación insuficiente, en
   curso o desconocida no genera propuestas de éxito.
4. Si el fallo terminal es inequívoco, indicar revisión humana; incluso
   sin candidato, el resultado de conciliación queda visible por separado.
   Un enlace previo exacto de un éxito ya observado se informa como presente
   en el fixture, no como una escritura del banco.
5. Proponer un éxito sólo si la evidencia del último instante de observación
   es suficiente y terminal, hay candidato único, no hay disputa y el plan
   usa la revisión vigente de la instantánea. El ID debe estar libre según
   el plan y no existir otra ejecución en la ventana o sin hora que impida
   descartar una disputa. No se asigna ni se marca como registrado un éxito
   sólo propuesto. Esto no es una reserva transaccional.

## Cobertura e informes

La cobertura de registros esperados se calcula en esta fase, no en DP-004A.
Se cruza origen, trabajo e inicio con la ventana semiabierta y tolerancias
explícitas del fixture. Evidencia con inicio desconocido queda aparte. No
observado significa que no hay evidencia temporal correspondiente en la
entrada, no que la copia no se ejecutó ni que la cobertura es completa.
Observado sin candidato significa que sí hubo evidencia de una ejecución
pero no un registro candidato. Un fallo sin candidato conserva tanto el
hallazgo de fallo como la ausencia de candidato.

El informe conserva revisión de partida/observada, versión de regla,
tolerancias ficticias, propuestas/decisiones de A/B y observaciones con
origen, identidad, tiempos, estado, calidad y métricas. La vista legible
separa motivos y revisión humana. Una métrica ausente sigue ausente y cero
sigue siendo cero. El banco no avisa ni reejecuta nada.

Sin persistencia, hojas, aplicaciones, IA local real, Windows, servicios,
instalaciones o despliegue. Los horarios, tolerancias y estados del ejemplo
no son reglas de ninguna organización. No modifica DP-003, DP-004A–E ni PR #1,
ni acredita capacidades pendientes de DP-003. Véase EVIDENCIA.md.
