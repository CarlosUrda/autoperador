# Autooperador — definición del proyecto y arquitectura inicial

Fecha de definición inicial: 2026-12-08. Actualización documental: 2026-12-10. Estado: documento vivo de requisitos, diseño técnico no cerrado.

Este documento consolida la definición conceptual del proyecto. No acredita implementación, instalación, autorización de despliegue ni acceso a sistemas externos. No contiene datos, configuraciones, credenciales ni procedimientos internos de ninguna organización.

## 1. Finalidad y requisitos acordados

- Automatizar tareas repetitivas de un operador humano, manteniendo su capacidad de supervisión, identidad y responsabilidad operativa.
- Servidor central disponible permanentemente, con arranque como servicio sin inicio de sesión interactivo. Las funciones gráficas requieren un contexto gráfico autorizado y operativo; su ejecución desatendida está pendiente de validación.
- Una única IA local actúa como cerebro de decisión: recibe acontecimientos, interpreta el contexto y determina qué actuación corresponde según los procedimientos vigentes. Los monitorizadores y ejecutores no requieren otras IA.
- Arquitectura orientada a eventos, modular, extensible, con contratos estables entre componentes y adaptadores intercambiables.
- Dimensionamiento inicial del producto: aproximadamente diez cuentas individuales y uno a tres operadores simultáneos. Evitar complejidad distribuida innecesaria; dimensionar el consumo de la IA y el resto de procesos después de medir el hardware.
- API común, documentada y versionada; los clientes no duplican reglas de negocio ni acceden directamente a la persistencia. Prever interfaz web, TUI interactiva y CLI de automatización.
- Separar desarrollo y pruebas del entorno de ejecución real. No instalar ChatGPT ni agentes externos de desarrollo en el servidor operativo. La IA de decisión será local. Distribuir únicamente código y artefactos autorizados y auditados mediante control de versiones; no transferir secretos, capturas sensibles, datos ni configuraciones operativas al entorno de desarrollo.
- Inicio incremental por una tarea de revisión de resultados de copias de seguridad y registro en hoja de cálculo. No construir toda la plataforma antes de validar esa primera capacidad.

## 2. Arquitectura lógica

```mermaid
flowchart TD
    S[Sistemas externos] --> M[Monitorizadores y adaptadores de entrada]
    M --> E[Gestor de eventos]
    O[Operador y clientes] --> API[API común]
    A[Administrador] --> API
    API --> E
    API --> P[Procedimientos y configuración versionados]
    E --> C[IA local: decisión]
    P --> C
    C --> V[Validación determinista de órdenes y permisos]
    V -->|Válida| H{Autorización según política vigente}
    V -->|Inválida| Q[Rechazo o retención]
    H -->|Corrección de parámetros| V
    H -->|Rechazo o pendiente| Q
    H -->|Autorización efectiva válida| F[Revalidación de orden y precondiciones]
    F -->|Vigentes| X[Ejecutores deterministas]
    F -->|No vigentes| Q
    Q --> E
    Q --> R
    X --> S
    X --> E
    E --> R[Persistencia y registro de actividad]
    C --> R
    V --> R
    H --> R
    X --> R
    P --> R
```

El cerebro interpreta y propone órdenes estructuradas. No necesita conocer el mecanismo técnico concreto con que se materializan. La validación no es una segunda IA: comprueba esquemas, precondiciones, identidad, permisos, configuración, límites y autorización. La respuesta de un ejecutor vuelve al gestor de eventos, permitiendo al cerebro decidir la siguiente actuación. Una corrección humana vuelve a la validación y exige autorización correspondiente a los parámetros efectivos; no se ejecuta una orden rechazada, pendiente o que haya perdido alguna precondición. La rama de revalidación representa un requisito lógico, no una garantía de atomicidad entre sistemas externos.

## 3. Monitorizadores, ejecutores y adaptadores

Los monitorizadores observan acontecimientos de sistemas externos, del propio Autooperador y de los operadores. Deben conservar procedencia y distinguir observación, error de observación y ausencia de acontecimientos. Los ejecutores materializan operaciones concretas y retornan resultados verificables. Los adaptadores encapsulan mecanismos de acceso.

Un mismo contrato funcional puede disponer de implementaciones alternativas mediante interfaz de escritorio, interfaz web, API autorizada o archivos. Una API habilitada posteriormente podrá sustituir una implementación gráfica sin cambiar la semántica de la orden. No acceder a interfaces no autorizadas ni eludir controles. La disponibilidad de cada integración y sus permisos efectivos se verifican en el entorno autorizado.

### 3.1. Inventario funcional de integraciones previstas

| Capacidad | Mecanismo inicial de referencia | Alternativa o límite |
|---|---|---|
| Copias de seguridad | Aplicación de escritorio; automatización de controles | No depender de una API o comandos remotos no disponibles. |
| Monitorización de alertas | Web autenticada | Adaptador API solo si se habilita y autoriza. |
| Gestión de incidencias | API HTTP con identidad y permisos del operador cuando esté disponible | Equivalencia funcional con acciones ordinarias permitidas al usuario. |
| Correo electrónico | Cliente de correo y adaptador autorizado | Método concreto pendiente. |
| Hojas de cálculo y archivos | Sesión autorizada de edición del documento local o compartido para las operaciones de actualización | Comprobación y modificación dentro de la misma sesión editable; exclusión efectiva, guardado, preservación de formato y recuperación por validar. |
| Otros sistemas de supervisión y procedimientos de reinicio | Adaptadores futuros | Fuera de la primera entrega; autorización y controles específicos. |

Esta tabla define capacidades y restricciones de diseño genéricas, no inventaría accesos efectivos de una organización. Un cambio de mecanismo (web a API, por ejemplo) no modifica los contratos consumidos por el cerebro.

## 4. Usuarios, turnos y supervisión

- Identidad individual de cada operador, autenticación, inicio y fin de turno, asignación de actuaciones y relevo.
- Cada actuación se atribuye al operador responsable y se ejecuta con la identidad y los permisos autorizados para el sistema de destino. Si el destino usa una cuenta compartida, distinguir la identidad externa de la identidad individual registrada internamente.
- La ejecución inicial de operaciones que modifican sistemas debe estar supervisada: presentar actuación y parámetros al operador, permitir su autorización, corrección o rechazo; no ejecutar sin autorización válida.
- Tres modos funcionales: observación sin actuación, ejecución supervisada con permiso individual (modo inicial de modificación) y ejecución automática previamente autorizada. Evolución progresiva por actuación o procedimiento, sin convertir la fiabilidad observada en permiso implícito. Mantener posibilidad de suspender y volver a supervisión. El operador puede solicitar la automatización cuando esté permitida por la política administrativa; no equivale a elevación de privilegios. Si una propuesta se modifica, la autorización debe corresponder a sus parámetros efectivos.
- Si no hay responsable autorizado, el servidor puede observar donde sea viable y conservar trabajo pendiente; no atribuir actuaciones a un operador ausente. Definir explícitamente el alcance desatendido.
- La autorización administrativa interna no amplía los privilegios de acceso a sistemas externos.

## 5. Administración y procedimientos configurables

Un panel de administración permitirá modificar qué actuación corresponde a una condición o acontecimiento, así como parámetros de módulos, procedimientos y modos de supervisión. No debe requerir reprogramar los ejecutores o reentrenar la IA para un cambio de procedimiento dentro de las capacidades disponibles.

Distinguir configuración técnica de adaptadores, configuración funcional de procedimientos y políticas de autorización. Un procedimiento puede encadenar varias operaciones. Las modificaciones deben conservar versiones, autor, instante, vigencia e historial; una actuación debe referenciar la versión aplicada. Definir validación, activación y recuperación de configuraciones. No permitir que texto no confiable de un evento modifique las políticas o conceda permisos.

### 5.1. Ejemplo de cambio de procedimiento

Un administrador cambia la respuesta asociada a una alerta concreta de «crear incidencia» a «notificar al operador» mediante el panel, sin cambiar el código del ejecutor. El cerebro consulta la configuración vigente y selecciona operaciones del catálogo disponible; el validador comprueba las condiciones y permisos. La modificación no cambia las autorizaciones de las aplicaciones externas.

La interfaz del operador mostrará las actuaciones propuestas, sus parámetros, motivo, estado y resultado; la del administrador gestionará procedimientos, módulos y políticas. Ambas utilizarán la API común.

## 6. Registro de actividad y seguridad

Toda actuación queda registrada bajo la identidad del operador responsable: identificador, instantes, evento de origen, orden propuesta, justificación operativa comunicable, procedimiento y versión, autorización, ejecutor y versión, identidad de destino cuando proceda, resultado, evidencias y estado. Conservar transiciones, errores, incertidumbre y cambios administrativos sin sobrescribir la historia.

Usar únicamente interfaces, identidades y permisos autorizados; no realizar pruebas masivas contra sistemas reales ni modificar sus políticas. Controlar frecuencia, concurrencia, errores y reintentos. Mantener credenciales y datos operativos exclusivamente en el entorno autorizado. No publicarlos en el repositorio ni enviarlos a servicios externos. Desarrollar con simuladores y datos sintéticos; validaciones reales mínimas y controladas. La instalación de componentes requiere autorización aplicable. Diseñar registro de actividad, protección de datos, integridad, acceso y retención; detalles de telemetría pendientes.

### 6.1. Requisito permanente de publicación segura

Por decisión expresa del propietario (08/12/2026), Autooperador mantendrá su repositorio público en GitHub. El producto es software de propósito general, independiente de cualquier organización concreta. La publicación del repositorio no implica autorización para publicar información de sus instalaciones ni determina por sí sola la licencia de distribución, que queda pendiente de elección. Solo contendrá código genérico, contratos, documentación pública de productos, esquemas, plantillas vacías y datos sintéticos. No incorporar información privada de organizaciones, incluidos procedimientos internos, diagramas, horarios, reglas de escalado, categorías operativas, listados, capturas reales, nombres de recursos, direcciones, identificadores, credenciales, correos, configuraciones de producción, registros ni documentos reales. La restricción alcanza archivos, historial Git, ramas, PR, issues, comentarios, artefactos, pruebas y registros de CI.

Mantener las configuraciones y procedimientos particulares fuera del repositorio, en almacenamiento autorizado del entorno de ejecución. Diseñar esquemas versionados para su carga local. Las plantillas y ejemplos públicos serán ficticios e independientes de las reglas reales. Revisar el contenido antes de cada publicación; archivos ignorados por Git o borrados en un commit posterior no sustituyen el control preventivo de publicación. No trasladar documentación interna a servicios externos sin autorización.

## 7. Primera capacidad funcional (identificador provisional DP-001)

Revisión de resultados de copias de seguridad mediante una interfaz de usuario autorizada y registro en una hoja de cálculo. Separar adquisición de datos, normalización, interpretación, persistencia/exportación y tratamiento de errores. Mantener idempotencia para evitar duplicados. El caso inicial consiste en consultar políticas de copia, extraer sus resultados de la interfaz, registrar las que terminan correctamente en la hoja de cálculo y evaluar fallos conforme al procedimiento establecido, con aviso al operador cuando corresponda. No interpretar un resultado desconocido o una lectura incompleta como éxito. Se ha identificado la necesidad de procedimientos condicionales configurables para el tratamiento de fallos. En la definición inicial del 08/12 quedaban pendientes la especificación de interfaces, los contratos de datos, la validación con ejemplos sintéticos y la configuración local autorizada; el estado de los bancos integrados al 10/12 se distingue en §7.2. Los procedimientos reales no forman parte del repositorio. El módulo inicial deberá poder ejecutarse y probarse independientemente del cerebro y del servidor completo, mediante un contrato integrable posteriormente.

Para actualizar un destino documental, adquirir una sesión autorizada que permita editar y guardar; comprobar en esa misma sesión la identidad del documento, su contenido vigente, el dominio de claves y las precondiciones de la operación. La autorización válida corresponde a los parámetros efectivos de la modificación. Una apertura de solo lectura no cumple la tarea ni habilita una escritura posterior basada en esa captura. Mantener la frontera efectiva de edición durante la comprobación, modificación y guardado, conservar fórmulas, formato, metadatos y datos ajenos a la operación, y verificar la persistencia del resultado. Si no se obtiene o se pierde la capacidad de edición, retener la modificación; no forzar el acceso ni sobrescribir. Si el guardado o su respuesta son inciertos, reconciliar el resultado con el mismo identificador de operación y evidencia persistida antes de cualquier nueva actuación, sin reintento automático. La frontera de edición y su cobertura de los escritores efectivos, así como las garantías de persistencia y recuperación, deberán acreditarse para el proveedor elegido; no se presupone un mecanismo de bloqueo, transacción distribuida o recibo atómico. No se autoriza por este requisito ningún acceso o ensayo real.

No almacenar información operativa real ni ejemplos identificables de terceros en el repositorio. Usar ejemplos ficticios para pruebas y documentación.

### 7.1. Capacidades genéricas para procedimientos ante fallos

El contrato funcional deberá admitir observaciones de estados de ejecución, clasificación de errores mediante configuración local, condiciones sobre metadatos de políticas y calendarios configurables, excepciones, actuaciones alternativas y escalado. El cerebro seleccionará el procedimiento vigente y propondrá órdenes; el ejecutor implementará operaciones concretas, no reglas particulares de una organización.

Prever capacidades de consulta de resultado y métricas, solicitud autorizada de reejecución, seguimiento de una ejecución identificable, comunicación de resultados y alarmas, y actualización de registros documentales. No considerar una operación en curso, no observada o de resultado incierto como éxito. Los límites de reintento, condiciones de cierre y mecanismos de escalado deberán ser configurables, autorizados y verificables. Aplicar supervisión humana inicial a operaciones que modifican sistemas; no automatizar reintentos reales por el solo hecho de disponer de esta capacidad.

Las reglas, precedencias, valores y secuencias de navegación específicos se introducirán y validarán localmente por personal autorizado. Los escenarios publicados de prueba serán sintéticos y no reproducirán procedimientos privados. La primera entrega puede limitarse a la adquisición y registro de resultados y a la detección de casos que requieren intervención, sin implementar todavía todas las actuaciones.

### 7.2. Estado de la primera capacidad al 10/12/2026

La prioridad original DP-001 se mantiene como objetivo funcional. A la fecha de actualización, el corte de `main` [759966e0c8a2](https://github.com/CarlosUrda/autoperador/tree/759966e0c8a2ee57ffa51275f9304f21f1327cd3) contiene bancos sintéticos integrados que desarrollan partes de sus contratos:

- [DP-005](https://github.com/CarlosUrda/autoperador/blob/759966e0c8a2ee57ffa51275f9304f21f1327cd3/prototipos/dp-005/README.md) (PR #19): revisión funcional en seco; una propuesta de éxito no es una escritura ni una reserva de destino.
- [DP-006](https://github.com/CarlosUrda/autoperador/blob/759966e0c8a2ee57ffa51275f9304f21f1327cd3/prototipos/dp-006/README.md) (PR #21): aplicación supervisada con autorización individual en un banco sintético en memoria.
- [DP-007](https://github.com/CarlosUrda/autoperador/blob/759966e0c8a2ee57ffa51275f9304f21f1327cd3/prototipos/dp-007/README.md) (PR #23): registro y recibo duraderos en un banco SQLite local de laboratorio, bajo su frontera transaccional y sus supuestos explícitos. No acredita un documento compartido real.
- [DP-008](https://github.com/CarlosUrda/autoperador/blob/759966e0c8a2ee57ffa51275f9304f21f1327cd3/prototipos/dp-008/README.md) (PR #25): adquisición y validación en seco de fuentes ficticias con universos de referencia; no acredita autenticidad, cobertura ni revisión autoritativa de proveedores reales, ni integra la aplicación de DP-007.

Estos bancos acreditan únicamente su alcance sintético documentado. Quedan pendientes la adquisición nativa y la comprobación de identidad, cobertura y estabilidad de fuentes reales; la validación del destino y de la sesión editable con un mecanismo autorizado; y la composición verificable entre la evidencia adquirida y la operación autorizada. DP-003 permanece como banco parcial de investigación, con sus límites consignados en [el expediente de cierre](https://github.com/CarlosUrda/autoperador/blob/759966e0c8a2ee57ffa51275f9304f21f1327cd3/prototipos/dp-003/CIERRE-INVESTIGACION.md). No se declara DP-001 operativa ni se autoriza producción por la integración de los prototipos.

## 8. Propuestas técnicas pendientes de validación

- Python 3.13 como entorno objetivo inicial a validar; pywinauto (backends win32/UIA) como candidato para automatización estructurada de escritorio, AutoHotkey como alternativa o complemento si los controles no son accesibles. Confirmar compatibilidad de dependencias y versión de AutoHotkey. Automatización web con Playwright como candidato, cliente HTTP para APIs autorizadas; no presupone instalación ni acceso. Evaluar openpyxl o integración autorizada con el editor de hojas de cálculo según formato y uso compartido, como candidatos no seleccionados. La posibilidad de leer o modificar un fichero por una biblioteca no acredita por sí sola la sesión editable ni la exclusión, preservación y guardado exigidos en §7; descartar para la escritura cualquier vía que no demuestre esas garantías.
- Monolito modular con procesos separados cuando las exigencias de ejecución lo justifiquen. Evaluar SQLite, FastAPI y pytest como candidatos, sin imponerlos antes del diseño detallado. Evaluar integración de hojas de cálculo y mecanismo de servicio de Windows. Considerar entorno de desarrollo Windows para comprobar adaptadores de escritorio, además del desarrollo personal Linux.
- Separar el servicio central, disponible desde el arranque, del contexto interactivo necesario para automatización gráfica. No usar mecanismos que eludan restricciones de sesión.
- Seleccionar modelo de IA local y motor de inferencia tras verificar hardware, requisitos, seguridad y licencias.
- Definir contratos de eventos, órdenes, resultados, registro de capacidades, autorización, concurrencia, idempotencia, recuperación y observabilidad; concretar interfaz de operador y administrador y política de relevo.

## 9. Cuestiones abiertas y secuencia de trabajo

- Completar la recuperación del diseño histórico y contrastarla con la definición actual.
- Inventariar hardware, sistema operativo, herramientas y compatibilidad real en el entorno autorizado; decidir instalación y modelo de IA local más adelante.
- Definir alcance de monitorización sin sesión interactiva, disponibilidad de escritorio, identidad de ejecución y comportamiento ante bloqueo, desconexión o relevo.
- Formalizar el registro central de tareas y capacidades, disparadores por evento y tiempo, planificación, estados, alarmas, telemetría y supervisión; no anticipar el diseño de telemetría antes de recoger los requisitos del propietario.
- Definir tratamiento de fallos, confirmación de actuaciones, operaciones inciertas, exclusión de duplicados y coordinación de operadores. Probar primero en simulación; realizar validaciones reales mínimas durante tareas ordinarias autorizadas.
- Prioridad histórica (08/12): especificar y validar DP-001. Estado al 10/12: bancos sintéticos integrados según §7.2, aún sin aceptación operativa. Continuar por las brechas concretas de adquisición, destino editable y composición verificable, con ensayos separados y autorizados cuando proceda. Posponer la implementación del cerebro y la plataforma completa, las demás integraciones y la automatización de reinicios hasta sus fases correspondientes.

## 10. Continuidad del diseño

Registrar incrementalmente las nuevas decisiones de diseño en documentación versionada, diferenciando requisitos acordados, propuestas y cuestiones abiertas. Conservar antecedentes y no asumir que el diseño histórico está recuperado en su totalidad. Mantener el desarrollo incremental, revisión independiente y cambios mediante PR. Esta primera consolidación no autoriza implementación ni despliegue adicionales.
