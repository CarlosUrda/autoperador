# AUTO-SEL-PROP-01 — Asociación selección → diálogo (ficticia)

Paquete para auditoría, no autorización de ejecución. El objetivo es exigir identidad, vínculo y continuidad de una selección frente a sus propiedades. No opera Data Protector, no usa datos oficiales, no accede al libro de trabajo, no mide compatibilidad productiva y no repite la integral DP-003.

## Paquete y arquitectura

El manifiesto SHA-256 enumera exactamente las fuentes y referencias necesarias, relativo a la carpeta prototipos/. Los cuatro archivos de DP-003 permanecen sin cambios respecto a 759966e0c8a2ee57ffa51275f9304f21f1327cd3. Se reutilizan HijoDP (HANDLE real de CreateProcess + Job, suspensión hasta asignación), IdentidadDP (PID, hilo GUI, marca de creación y HWND), el tratamiento focal de UIA con comprobación del proveedor y los errores/NDJSON existentes. No se toca el núcleo. El lector no recibe expectativas ni modo; sólo la identidad del proceso propio, la carpeta de barreras y el token neutro de ejecución. No lee el archivo de escenario.

- ejecutar.ahk: supervisor, barreras, reloj, oráculo y salida.
- fixture.ahk: dos filas y un diálogo ficticios. El diálogo tiene generación D1 e instantánea inmutable hasta cierre; no se reutiliza ninguna generación ni ventana entre casos.
- lector.ahk y comun.ahk: lecturas UIA sólo en dos HWND verificados y comparación estricta. Refresca el proveedor y el control en cada lectura. La selección expone token, origen, ID y sello creciente. El diálogo expone su generación, el sello original y todos los datos como un valor de sólo lectura. El lector comprueba los valores antes y después, unicidad de ventanas y cierre. No escucha teclado, no activa ventanas, no cambia la selección, no lee archivos del fixture para extraer propiedades.

## Matriz de aceptación (ocho ejecuciones)

| Caso | Inyección por el supervisor | Exigencia |
|---|---|---|
| 1 | Registro A estable, dos filas similares | Igualdad literal de origen, ID, tipo, estado, especificación e instantes con zona |
| 2 | Selección B, diálogo antiguo A | Diálogo obsoleto; sin registro |
| 3 | Transición A→B tras la primera lectura | Selección cambiada; sin registro |
| 4 | Transición A→B→A tras la primera lectura | Selección cambiada, aunque coincida el ID; sin registro |
| 5 | Origen e ID ausentes | Detectar ambos, sin datos parciales; la lógica distingue también cada ausencia aislada, no son otras ejecuciones nativas acreditadas |
| 6 | Instantes ficticios sin zona | Rechazo explícito, sin inferir zona |
| 7 | Cierre del diálogo tras la primera lectura | Cierre, distinto de timeout |
| 8 | El supervisor no libera la barrera, tras recibir evidencia de primera lectura | Timeout controlado, cierre del HANDLE propio con salida 124 y ningún resultado del lector |

Dominio temporal del fixture: fecha literal 2030-01-02, hora 00–23, minutos y segundos 00–59, y zona explícita Z o un desplazamiento numérico entre −14:00 y +14:00. Los extremos sólo admiten minutos 00. Se excluye −00:00 porque no acredita un desplazamiento local conocido; +00:00 y Z sí se admiten. No es un validador general de calendarios, zonas IANA ni segundos intercalares. Una discrepancia temporal impide emitir el registro antes de que el lector escriba el resultado.

El caso 8 no es un bloqueo COM reproducido. Dos lecturas iguales no certifican por sí solas una instantánea: el fixture cooperativo exige un sello que cubre todas las transiciones y un valor inmutable por generación. No extrapolar a proveedores sin esas propiedades.

## Precondiciones de una ejecución futura

Auditoría de este commit y autorización nativa separada. Operador Carlos, sesión Windows x64 interactiva, sin elevar, herramientas existentes, sin instalación ni cambiar configuración. Antes de iniciar, comprobar políticas, ausencia de interferencia con el trabajo, procedencia, versión e integridad del AutoHotkey v2 x64 ya disponible, y cotejar las huellas del manifiesto con el commit auditado. La verificación portátil del manifiesto no sustituye este control independiente **antes de que AHK cargue los includes**. Preparar una copia temporal nueva con ambas subcarpetas relativas, en LOCALAPPDATA\Temp, en volumen fijo, no sincronizado o redirigido. El supervisor comprueba tipo de unidad y componentes sin reparse; no puede certificar herramientas corporativas de sincronización ni proteger contra otro proceso que escriba con los mismos permisos. Sin rutas UNC, unidades remotas, red, aplicaciones operativas o archivos reales. No lanzar si no puede verificarse todo lo anterior.

El directorio de trabajo se fija a la copia local verificada antes de crear hijos. Cada ejecución crea una carpeta impredecible propia y conserva su HANDLE sin compartir borrado; la retirada del directorio afecta al HANDLE original, no a una ruta sustituida. El borrado no es recursivo: ante entradas inesperadas, el banco informa de restos. Nunca se finaliza por nombre o PID. Presupuesto monotónico de 75 s, con preparación de 5 s, lector de 2 s y margen de limpieza; si no cabe otro caso o no se acredita la limpieza en plazo, no hay 8/8. Los plazos no prometen interrumpir una llamada del sistema de archivos que se bloquee en el propio supervisor. No extraer datos del puesto ni registrar rutas, nombres de usuario o textos de producción.

La entrada del supervisor exige el argumento literal de confirmación, que es sólo una guarda técnica local, no una autorización. No hay comandos de ejecución para el operador en esta entrega. La salida NDJSON final sólo declara éxito con los ocho casos y la limpieza confirmada. La autenticidad y el hash del intérprete forman parte de la comprobación externa, no de la salida generada por el propio intérprete.

## Verificación en desarrollo

Cotejo portable: python3 prototipos/auto-sel-prop-01/verificar.py. Ocho controles portables: los cinco de integridad estática originales y tres controles focales del dominio temporal (horas y offsets contrastados con oráculo aritmético; límites y orden de rechazo antes de publicar). Se usa el patrón literal de comun.ahk en el motor de Python y se inspecciona el flujo del lector; no se ejecuta ResultadoSP ni se acredita sintaxis AHK o Windows. Sin resultados nativos en esta entrega.
