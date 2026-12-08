# Autooperador — definición del proyecto y arquitectura inicial

Fecha: 2026-12-08. Estado: documento vivo de requisitos, diseño técnico no cerrado.

Este documento consolida la definición conceptual del proyecto. No acredita implementación, instalación, autorización de despliegue ni acceso a sistemas externos. No contiene datos, configuraciones, credenciales ni procedimientos internos de ninguna organización.

## 1. Finalidad y requisitos acordados

- Automatizar tareas repetitivas de un operador humano, manteniendo su capacidad de supervisión, identidad y responsabilidad operativa.
- Servidor central disponible permanentemente, con arranque como servicio sin inicio de sesión interactivo. Las funciones gráficas requieren un contexto gráfico autorizado y operativo; su ejecución desatendida está pendiente de validación.
- Una única IA local actúa como cerebro de decisión: recibe acontecimientos, interpreta el contexto y determina qué actuación corresponde según los procedimientos vigentes. Los monitorizadores y ejecutores no requieren otras IA.
- Arquitectura orientada a eventos, modular, extensible, con contratos estables entre componentes y adaptadores intercambiables.
- Pocos usuarios simultáneos; evitar complejidad distribuida innecesaria.
- API común, documentada y versionada; los clientes no duplican reglas de negocio ni acceden directamente a la persistencia. Prever interfaz web, TUI interactiva y CLI de automatización.
- Separar desarrollo y pruebas del entorno de ejecución real. La operación no dependerá de ChatGPT, agentes externos de desarrollo ni servicios de IA remotos.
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
    V --> H[Autorización humana cuando corresponda]
    H --> X[Ejecutores deterministas]
    X --> S
    X --> E
    E --> R[Persistencia y registro de actividad]
    C --> R
    V --> R
    H --> R
    X --> R
    P --> R
```

El cerebro interpreta y propone órdenes estructuradas. No necesita conocer el mecanismo técnico concreto con que se materializan. La validación no es una segunda IA: comprueba esquemas, precondiciones, identidad, permisos, configuración, límites y autorización. La respuesta de un ejecutor vuelve al gestor de eventos, permitiendo al cerebro decidir la siguiente actuación.

## 3. Monitorizadores, ejecutores y adaptadores

Los monitorizadores observan acontecimientos de sistemas externos, del propio Autooperador y de los operadores. Deben conservar procedencia y distinguir observación, error de observación y ausencia de acontecimientos. Los ejecutores materializan operaciones concretas y retornan resultados verificables. Los adaptadores encapsulan mecanismos de acceso.

Un mismo contrato funcional puede disponer de implementaciones alternativas mediante interfaz de escritorio, interfaz web, API autorizada o archivos. Una API habilitada posteriormente podrá sustituir una implementación gráfica sin cambiar la semántica de la orden. No acceder a interfaces no autorizadas ni eludir controles. La disponibilidad de cada integración y sus permisos efectivos se verifican en el entorno autorizado.

## 4. Usuarios, turnos y supervisión

- Identidad individual de cada operador, autenticación, inicio y fin de turno, asignación de actuaciones y relevo.
- Cada actuación se atribuye al operador responsable y se ejecuta con la identidad y los permisos autorizados para el sistema de destino. Si el destino usa una cuenta compartida, distinguir la identidad externa de la identidad individual registrada internamente.
- La ejecución inicial de operaciones que modifican sistemas debe estar supervisada: presentar actuación y parámetros al operador, permitir su autorización, corrección o rechazo; no ejecutar sin autorización válida.
- Evolución progresiva por actuación o procedimiento hacia automatización previamente autorizada, sin convertir la fiabilidad observada en permiso implícito. Mantener posibilidad de suspender y volver a supervisión.
- Si no hay responsable autorizado, el servidor puede observar donde sea viable y conservar trabajo pendiente; no atribuir actuaciones a un operador ausente. Definir explícitamente el alcance desatendido.
- La autorización administrativa interna no amplía los privilegios de acceso a sistemas externos.

## 5. Administración y procedimientos configurables

Un panel de administración permitirá modificar qué actuación corresponde a una condición o acontecimiento, así como parámetros de módulos, procedimientos y modos de supervisión. No debe requerir reprogramar los ejecutores o reentrenar la IA para un cambio de procedimiento dentro de las capacidades disponibles.

Distinguir configuración técnica de adaptadores, configuración funcional de procedimientos y políticas de autorización. Un procedimiento puede encadenar varias operaciones. Las modificaciones deben conservar versiones, autor, instante, vigencia e historial; una actuación debe referenciar la versión aplicada. Definir validación, activación y recuperación de configuraciones. No permitir que texto no confiable de un evento modifique las políticas o conceda permisos.

## 6. Registro de actividad y seguridad

Toda actuación queda registrada bajo la identidad del operador responsable: identificador, instantes, evento de origen, orden propuesta, justificación operativa comunicable, procedimiento y versión, autorización, ejecutor y versión, identidad de destino cuando proceda, resultado, evidencias y estado. Conservar transiciones, errores, incertidumbre y cambios administrativos sin sobrescribir la historia.

Usar únicamente interfaces, identidades y permisos autorizados; no realizar pruebas masivas contra sistemas reales ni modificar sus políticas. Controlar frecuencia, concurrencia, errores y reintentos. Mantener credenciales y datos operativos exclusivamente en el entorno autorizado. No publicarlos en el repositorio ni enviarlos a servicios externos. Desarrollar con simuladores y datos sintéticos; validaciones reales mínimas y controladas. La instalación de componentes requiere autorización aplicable. Diseñar registro de actividad, protección de datos, integridad, acceso y retención; detalles de telemetría pendientes.

## 7. Primera capacidad funcional (identificador provisional DP-001)

Revisión de resultados de copias de seguridad mediante una interfaz de usuario autorizada y registro en una hoja de cálculo. Separar adquisición de datos, normalización, interpretación, persistencia/exportación y tratamiento de errores. Mantener idempotencia para evitar duplicados. Las reglas reales ante fallos, formato de entrada y salida, interfaz y horarios se definirán en el entorno autorizado. El módulo inicial deberá poder ejecutarse y probarse independientemente del cerebro y del servidor completo, mediante un contrato integrable posteriormente.

No almacenar información operativa real ni ejemplos identificables de terceros en el repositorio. Usar ejemplos ficticios para pruebas y documentación.

## 8. Propuestas técnicas pendientes de validación

- Python como lenguaje principal; bibliotecas de automatización gráfica (por ejemplo pywinauto) o AutoHotkey como adaptadores; automatización web con herramientas adecuadas y cliente HTTP para APIs expresamente autorizadas.
- Monolito modular con procesos separados cuando las exigencias de ejecución lo justifiquen. Evaluar persistencia local, framework de API, herramienta de pruebas, integración de hojas de cálculo y mecanismo de servicio de Windows.
- Separar el servicio central, disponible desde el arranque, del contexto interactivo necesario para automatización gráfica. No usar mecanismos que eludan restricciones de sesión.
- Seleccionar modelo de IA local y motor de inferencia tras verificar hardware, requisitos, seguridad y licencias.
- Definir contratos de eventos, órdenes, resultados, registro de capacidades, autorización, concurrencia, idempotencia, recuperación y observabilidad; concretar interfaz de operador y administrador y política de relevo.

## 9. Continuidad del diseño

Registrar incrementalmente las nuevas decisiones de diseño en documentación versionada, diferenciando requisitos acordados, propuestas y cuestiones abiertas. Conservar antecedentes y no asumir que el diseño histórico está recuperado en su totalidad. Mantener el desarrollo incremental, revisión independiente y cambios mediante PR. Esta primera consolidación no autoriza implementación ni despliegue adicionales.
