# DP-004B · Plan de registro sintético sin escritura

[Unidad #10](https://github.com/CarlosUrda/autoperador/issues/10). Este banco
consume el contrato integrado de DP-004A (PR #8) tal como está. No incorpora
PR #1 ni modifica DP-002/003/004A. Python estándar, sin dependencias.

## Reproducción desde la raíz del repositorio

    PYTHONPATH=prototipos/dp-004a python3 -B -m unittest discover -s prototipos/dp-004b -v
    PYTHONPATH=prototipos/dp-004a python3 -B prototipos/dp-004b/demo.py

El programa de demostración usa sólo fixtures inventados. Construye el estado
simulado de repetición por separado: no aplica una intención para obtenerlo.

## Entradas, salidas y decisiones

- Entrada: iterable de propuestas de DP-004A y un Snapshot inmutable con
  revisión opaca no vacía y enlaces ficticios previos. Cada enlace identifica
  ejecución (origen, identificador estable), proposal_id y record_id. En este
  prototipo record_id identifica un registro en todo el lote y en el estado previo.
- Salida: Plan inmutable con la revisión de partida copiada sin inferirla y
  decisiones ordenadas por ejecución y proposal_id. Cada decisión conserva la
  identidad de ejecución y propuesta, el ID de registro si el candidato es
  singular, el resultado y el motivo. El plan puede estar vacío.
- Una coincidencia única no disputada produce insert-intent, nunca una escritura.
  No significa que la ejecución observada haya terminado con éxito.
- La repetición exacta de un enlace devuelve already-recorded. Se colapsan
  propuestas o enlaces idénticos. Otra propuesta para una ejecución ya enlazada,
  incluso si propone el mismo registro, queda como conflicto y no sustituye el
  enlace anterior. Varias propuestas para una ejecución nueva también quedan
  retenidas. No se elige por antigüedad ni por orden de entrada.
- Un registro ocupado por otra ejecución no se reserva ni se actualiza. Dos
  ejecuciones nuevas con el mismo candidato no producen ninguna alta sobre él.
  Si se combinan propuestas de conciliaciones separadas, un candidato ya
  declarado ambiguo o conflictivo por otra ejecución nueva también impide el
  alta de una propuesta única sobre él. Una ejecución ya enlazada no reclama
  candidatos nuevos con evidencia distinta.
- Las propuestas incompletas, ausentes, ambiguas o conflictivas no producen
  intención. Si existen varias para una ejecución nueva, todas quedan como
  conflicto; si la ejecución estaba registrada, rige la regla de no sustitución.
- ContractError identifica entradas inválidas: revisión ausente, incoherencia
  estructural, identidad de propuesta repetida con objetos distintos o enlaces
  previos incompatibles por ejecución, registro o propuesta. No se devuelve
  un plan parcial en esos casos.

## Límites

El banco comprueba coherencia estructural de propuestas de DP-004A en memoria,
no autentica sus hashes ni acepta fuentes externas. La revisión de partida
informa a un eventual destino sobre la lectura usada: no se comprueba ni se
cambia ninguna revisión en un almacén. No se promete concurrencia, transacción
ni entrega exactamente una vez. No hay un aplicador, base de datos, hojas,
Windows, red o servicios en el banco. Los comandos imprimen salidas sintéticas
de prueba y demostración, sin cambiar el estado de entrada.
