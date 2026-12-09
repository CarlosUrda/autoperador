# DP-006 · Autorización explícita de un registro ficticio

[Unidad #20](https://github.com/CarlosUrda/autoperador/issues/20).

Banco en memoria, sin interfaz de red ni de entrada externa. Una propuesta
funcional de éxito de DP-005, no una intención de alta de DP-004B, es la única
operación aplicable. DP-004 y DP-005 se reutilizan sin modificaciones.

## Contrato de laboratorio

- **Solicitar:** se recalcula DP-005 con la instantánea del destino y la
  revisión de partida recibida. No se filtran fallos, rivales ni observaciones
  parciales. La solicitud individual vincula intento, aprobación, identidad
  del aprobador ficticio, operación, destino, revisión de negocio, origen e
  ID de ejecución, ID de propuesta, candidato, versión de regla y evidencia
  completa. La evidencia es la representación estructurada DP-005, con
  procedencia, cobertura, historia y tolerancias efectivas. Vincular todo el
  informe es conservador: también bloquea cambios no relevantes al candidato.
- **Aplicar:** la decisión del registro ficticio debe corresponder al encargo
  exacto, ser aprobatoria y encontrarse en el intervalo simulado semiabierto
  `[valid_from, expires)`. Se consulta su estado actual en esta invocación.
  Se rechaza una revisión de negocio obsoleta; sobre una válida se recalculan
  elegibilidad y contenido completo antes de comprobar identidades libres.
  Sólo entonces se devuelve un nuevo estado con un enlace y un recibo.
  Resultados negativos conservan el objeto original y no emiten recibo.
  Entradas estructuralmente inválidas levantan ContractError.
- **Reconciliar:** el mismo intento con contenido íntegramente idéntico
  recupera su recibo sólo en el destino identificado, aunque el estado haya
  avanzado o la autorización haya caducado o sido revocada después. Es
  una consulta histórica, no una nueva autorización. Un intento confirmado
  con otro contenido se rechaza; tampoco se reutiliza el identificador de
  autorización de un alta confirmada. La revisión del recibo es histórica,
  distinta de la actual. No se registra el historial de intentos fallidos.
- **Revisión:** SHA-256 de una representación determinista de la versión,
  identidad del destino, generación y enlaces ordenados. Queda fuera el
  historial de recibos; toda nueva aplicación incrementa la generación,
  mientras una recuperación no altera nada. No se usa un hash del remitente
  como sustituto de la comparación del contenido.

## Frontera de confianza

Fixtures tipados de DP-005, reloj, aprobador, registro de decisiones,
estado y recibos están bajo control del banco. Los identificadores son
etiquetas, no credenciales; construir objetos Python no autentica a nadie.
La decisión y el estado son instantáneas inmutables de un único paso
simulado; no se prueban carreras, concurrencia, transacciones reales,
persistencia, resistencia ante caídas, Data Protector, Windows, hojas ni
permisos reales. No se resuelven las limitaciones de DP-003. **No desplegar.**

## Reproducir desde la raíz

```sh
export PYTHONPATH=prototipos/dp-004a:prototipos/dp-004b:prototipos/dp-005:prototipos/dp-006
python3 -B -m unittest discover -s prototipos/dp-006 -v
python3 -B -m unittest discover -s prototipos/dp-005 -v
```
