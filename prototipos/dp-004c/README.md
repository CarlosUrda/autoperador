# DP-004C · Aplicación atómica simulada en memoria

[Unidad #12](https://github.com/CarlosUrda/autoperador/issues/12). Banco cerrado de
pruebas, sobre DP-004A y DP-004B ya integrados. Python estándar, sin instalaciones.

## Reproducción desde la raíz

    PYTHONPATH=prototipos/dp-004a:prototipos/dp-004b python3 -B -m unittest discover -s prototipos/dp-004c -v
    PYTHONPATH=prototipos/dp-004a:prototipos/dp-004b python3 -B prototipos/dp-004c/demo.py

## Frontera de confianza

La interfaz admite sólo miembros de Fixture, no propuestas externas ni funciones
de adquisición suministradas por el llamador. El banco reconstruye las
observaciones a partir de datos ficticios y usa normalización y conciliación de
DP-004A. El plan recibido es un objeto en memoria de DP-004B. Se valida su
forma, pero no se presupone que sus decisiones sean fiables: se vuelven a
calcular con el mismo fixture y la instantánea actual. Se exige igualdad de la
revisión, decisiones, orden, identidades, estados y motivos. No se ofrece
deserialización, autentificación de propuestas, firma ni API externa.

## Estado y aplicación

MemoryState contiene una generación entera sin signo de 64 bits y enlaces
inmutables normalizados con DP-004B. La revisión es SHA-256 del JSON compacto
ASCII de una tupla versionada con la generación y los enlaces canónicos
(identidad de ejecución, proposal_id y record_id). El digest detecta diferencias
de instantánea en el modelo, no demuestra procedencia. Ordenar los mismos
enlaces no cambia la revisión; el contenido distinto sí, aun con igual generación.
La generación aumenta una vez por lote que produce altas, no una vez por enlace.

1. Rechazar revisión obsoleta antes de recalcular el plan o preparar altas.
2. Recalcular y comparar el plan completo. Una estructura inválida da
   ContractError; una diferencia con estructura válida da plan-mismatch.
3. Si cualquier decisión está retenida o en conflicto, bloquear todo el lote.
   No preparar ni siquiera las altas no disputadas del mismo lote.
4. Si el resto del lote no contiene altas, devolver no-change con el mismo
   objeto y revisión. Incluye el lote vacío y una replanificación de enlaces ya
   registrados. No se interpreta el estado anterior como una orden de actualizar.
5. Preparar las altas sobre una lista de trabajo privada y devolver un único
   valor MemoryState nuevo cuando estén completas. Si se activa la inyección
   cerrada de fallo tras preparar la primera alta, devolver el objeto anterior
   y un contador diagnóstico de 1, nunca el lote parcial. Rechazar antes de
   preparar si una alta desbordaría la generación.

Reaplicar el plan que generó un estado nuevo contra ese estado es obsoleto; en
cambio, un plan recalculado sobre la revisión actual con los mismos enlaces es
válido sin cambios. Evaluar la misma entrada inicial dos veces da el mismo
resultado inmutable, no dos escrituras. La demostración no contiene un almacén
mutable: muestra valores devueltos en memoria, no un commit real.

## Fuera de alcance

Sin persistencia, bloqueo, escritura, concurrencia real, garantías transaccionales,
red, hojas, aplicaciones o Windows. Quedan fuera las decisiones sobre destino,
integración operativa, transacciones reales, aislamiento e identidad verificable
entre procesos. No modifica DP-003, DP-004A/B ni incorpora la PR #1.
