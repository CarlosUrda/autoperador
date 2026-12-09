# Autooperador · DP-003 · Banco sintético de lectura entre procesos

Prototipo de [#4](https://github.com/CarlosUrda/autoperador/issues/4). No abre aplicaciones reales, no automatiza acciones ni se instala en el HP. Parte de `063c299bb1b0967426642667a1e68296be5712b3`, que integra DP-002. No cambia DP-002 ni incorpora la rama documental #1.

## Windows x64: una línea desde PowerShell

En una sesión gráfica interactiva no elevada de un Windows de pruebas autorizado, utilizar [AutoHotkey v2.0.33 x64 portátil](https://github.com/AutoHotkey/AutoHotkey/releases/tag/v2.0.33) o una versión v2 x64 verificada. No se necesitan bibliotecas externas. Desde la raíz de la copia revisada, ajustar la ruta del intérprete:

```powershell
$ahk='C:\ruta\AutoHotkey64.exe'; $script=(Resolve-Path '.\prototipos\dp-003\banco\ejecutar.ahk').Path; $modo='integral'; $logs=Join-Path ([System.IO.Path]::GetTempPath()) ('auto-dp003-logs-' + [guid]::NewGuid().ToString('N')); New-Item -ItemType Directory -Path $logs -ErrorAction Stop | Out-Null; $o=Join-Path $logs 'stdout.ndjson'; $e=Join-Path $logs 'stderr.ndjson'; $p=Start-Process -FilePath $ahk -ArgumentList @('/ErrorStdOut', ('"{0}"' -f $script), $modo) -RedirectStandardOutput $o -RedirectStandardError $e -Wait -PassThru -ErrorAction Stop; Get-Content -LiteralPath $o -Encoding UTF8; Get-Content -LiteralPath $e -Encoding UTF8; "Registros: $logs"; if ($p.ExitCode -ne 0) { throw "DP-003: código $($p.ExitCode)" }; $fin=Get-Content -LiteralPath $o -Encoding UTF8 | Select-Object -Last 1 | ConvertFrom-Json; if ($fin.estado -ne 'ok' -or $fin.prueba -ne $modo) { throw 'Falta el marcador final del modo solicitado' }
```

Dot no accede al HP. Si el propietario decide hacer el ensayo en ese equipo, únicamente él puede autorizarlo y ejecutarlo personalmente, bajo una sesión no elevada y con este fixture exclusivamente sintético. No se autoriza el acceso de Dot ni de otros agentes al equipo de destino. Conservar stdout y stderr: en un proceso GUI sin stderr utilizable el supervisor intenta conservar el diagnóstico en el canal de depuración y devuelve 1, nunca éxito por falta de registros.

- **integral**: contrato, identidad incorrecta, destino ambiguo, ventana cerrada, proceso terminado, timeout, 100 lecturas completas, control ausente y patrón no disponible. Código 0 solo si pasa todo; 1 si hay fallo o el proveedor no lo permite. Los errores esperados aparecen como mensaje de trabajador seguido de una confirmación `estado: ok` con `escenario`. Esas líneas no son lecturas completas.
- **regresiones**: las comprobaciones focales de DP003-ID-01 y DP003-TREE-01, además del contrato. Usa ventanas propias para identidad y un proveedor modelado para topologías, sin llamadas a UIA.
- **contrato**: ejecutar solo los controles modelados (cambiar `$modo`). No usa el proveedor UIA.
- **sonda**: ejecutar contrato y guardas Win32, y diagnosticar una lectura UIA. En este modo el marcador final solo acredita que la sonda produjo una respuesta, no que la lectura fuese favorable.

Medidas: el supervisor separa el arranque del fixture y el tiempo total de su lector; el trabajador separa su preparación de la lectura + aserciones y registra CPU, conjunto de trabajo y pico. Los errores que devuelven respuesta también dejan pared/CPU/memoria; el ensayo de trabajador bloqueado solo mide pared y confirma terminación. Las 100 iteraciones usan un trabajador y una ventana, sin reiniciar por iteración; el presupuesto total de lectura/arranque del trabajador es 30 s. No usar estos datos como límite de producción ni compararlos causalmente con el perfil nativo de DP-002.

## Incidencia nativa DP-003: Text (10014)

El ensayo Windows x64 del HEAD `df149676e8390fdd049d59e81a032c960aff4c44` llegó al selector Rich Edit, pero no obtuvo Text. No alcanzó `DocumentRange` ni acreditó 100 lecturas. El resultado original no diferenciaba `HRESULT` ni puntero nulo: por sí solo no prueba que `RichEdit20W` nunca exponga Text. El IID, los índices `GetCurrentPatternAs`, `DocumentRange` y `GetText` se cotejaron con el [encabezado de Microsoft](https://github.com/microsoft/win32metadata/blob/main/generation/WinSDK/RecompiledIdlHeaders/um/UIAutomationClient.h).

La suite integral solicita el proveedor de Microsoft Rich Edit 4.1 (`System32\msftedit.dll` y `RICHEDIT50W`). El fixture acredita clase Unicode y texto completo en su propio proceso antes de anunciar que está listo. La lectura entre procesos sigue exigiendo Text / DocumentRange por UIA y la igualdad completa en cada una de las 100 lecturas. No hay sustitución por Value, MSAA, lectura Win32 entre procesos ni éxito ante ausencia del patrón. El negativo con botón sin Text permanece.

Si falla Text, el trabajador devuelve la clase y el tipo UIA, el anuncio Text sin valores por defecto, y el HRESULT/presencia de puntero de las consultas tipada y sin tipar. La segunda es sólo diagnóstico y nunca habilita una lectura. No imprime texto de los controles, el nombre de la ventana ni la descripción del proveedor, que podría incluir rutas. Sigue bajo el presupuesto y limpieza del supervisor.

Contraste auxiliar opcional: repetir el comando anterior con `$modo='texto-clasico'`. Selecciona sólo `riched20.dll` / `RichEdit20W`, con las mismas guardas y una única lectura de Text/DocumentRange comparada con el oráculo íntegro de texto largo. No consulta la tabla ni Grid. No sustituye a `integral`. Si el fixture local falla, investigar carga/clase/texto. Si el fixture pasa y ninguna consulta devuelve Text, investigar disponibilidad del proveedor. Si se anuncia o aparece sin tipar pero falla la consulta tipada, investigar la adquisición de la interfaz. Si Text pasa pero falla la igualdad, no se acredita la lectura. Acreditar aceptación sólo con salida 0, siete negativos y el normal de 100 iteraciones en Windows nativo.

## Incidencia nativa DP-003: Grid (10006)

En Windows x64, el HEAD `84618b8a47a86b55edb75850e53dc7aea7bc1837` superó Text y avanzó hasta la tabla. El método tipado no entregó Grid; esto no acredita que el elemento no lo anuncie. El fixture fija y comprueba la vista de informe (`LVS_REPORT`), la matriz de 2 × 2 y los cuatro textos locales, incluida la celda vacía. Esta comprobación se limita al proceso propietario; no sustituye la extracción UIA.

En un rechazo de Grid se registran el HRESULT y la presencia de puntero de la consulta tipada y de la consulta sólo diagnóstica, más los anuncios booleanos Grid, Table, MultipleView, Scroll y LegacyIAccessible. Los anuncios se consultan sin valor por defecto. Un resultado sin interfaz, con error o con otras capacidades no habilita una lectura. Si Grid pasa y falla Value en una celda, ese rechazo también discrimina ambas consultas y los anuncios, sin imprimir el contenido. El comando de validación sigue siendo `integral`; el contraste clásico Rich Edit sigue aparte y pendiente.

Microsoft documenta un [proxy nativo de ListView](https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-clientsideprovider). El [proxy gestionado de WPF](https://source.dot.net/UIAutomationClientSideProviders/MS/Internal/AutomationProxies/WindowsListView.cs.html) ofrece Grid en vista de detalle; su código no demuestra qué expone el proxy COM efectivo del banco. Su [código de subelementos](https://source.dot.net/UIAutomationClientSideProviders/MS/Internal/AutomationProxies/WindowsListViewSubItem.cs.html) también condiciona Value. No hay un fallback acreditado: Table no sustituye la interfaz Grid usada por el lector; una descripción MSAA de fila no acredita posiciones o celdas vacías; Name puede ser una etiqueta o estar truncado. No se incorpora ninguna de estas rutas ni se accede a memoria remota.

## Módulos y contrato candidato

| Módulo | Responsabilidad |
| --- | --- |
| `nucleo/contrato.ahk` | Validar identidad/selección y tamaños; errores explícitos y serialización NDJSON de la evidencia. No importa Win32 ni el fixture. |
| `windows/identidad.ahk` | Comprobar PID y fecha de creación con HANDLE de consulta/sincronización, enumerar solo ventanas del hilo acreditado, cotejar título exacto y HWND. |
| `windows/uia.ahk` | Enlazar `IUIAutomation` con el HWND verificado; lectura por propiedades y patrones; vuelve a verificar proceso/ventana al concluir. |
| `windows/procesos.ahk` | Lanzamiento de hijos, vigilancia, reloj y mediciones. Puede reutilizarse sin el fixture. |
| `banco/` | Datos y expectativas sintéticas, aplicación anfitriona, lector trabajador y supervisor. No es un adaptador de aplicaciones reales ni parte del contrato de biblioteca. |

Entrada pública candidata: `ContratoLectura.Leer(backend, destino, selectores)`. `destino` lleva PID, identificador del hilo GUI, marca de creación y título exacto (máximo 256 unidades UTF-16). Los títulos Win32 más largos no son candidatos, aunque compartan el prefijo entero con el título buscado. Los selectores son cuatro clases únicas agrupadas como árbol, tabla, pestañas y texto; el backend UIA los coteja con `CurrentClassName` en la vista de controles del HWND acreditado. El resultado v1 devuelve identidad, backend, capacidades realmente usadas y datos. Un error lanza `LecturaError` con código y detalle y no devuelve una lectura parcial. El contrato es provisional: la estabilidad del modelo de selector, el comportamiento de otros proveedores y la semántica de instantánea necesitan validación nativa antes de extraerlo.

| Clase del fixture | Patrón / criterio | Resultado |
| --- | --- | --- |
| `SysTreeView32` | `Tree` / `TreeItem`, ControlView, Name y ExpandCollapse | Preorden, texto, padre y profundidad. Una rama colapsada o parcialmente expandida se rechaza. Los DataItem y otras ramas no soportadas generan un error, aunque también haya nodos legibles; no se abre la rama desde el lector. |
| `SysListView32` en detalles | Grid en contenedor, Value en celdas, PID comprobado | Matriz ordenada y dimensiones, valor vacío distinguido de patrón ausente. |
| `SysTabControl32` | Tab / TabItem, Name y SelectionItem | Títulos de cabeceras directas en el orden de ControlView y selección 1-based (0 si ninguna). Rechaza grupos de cabeceras, topologías no soportadas, contenedores sin cabeceras y selecciones múltiples; no representa contenidos de páginas. |
| `RICHEDIT50W` (normal), `RichEdit20W` (contraste explícito) | Text / DocumentRange | Cadena UTF-16 íntegra dentro del límite. El banco coteja literal salvo equivalencia de fin de línea del proveedor; no normaliza acentos ni caracteres combinantes. |

En árboles y pestañas solo son auxiliares descartables las barras de desplazamiento fuera de la vista de contenido (con posibles botones terminales también fuera de esa vista) y, dentro de un TreeItem, su imagen o botón auxiliar terminal fuera de la vista de contenido. Los demás tipos o descendientes inesperados se rechazan con `topologia-uia-no-soportada`, sin afirmar una lectura completa. Véanse las estructuras documentadas de [Tree](https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-supporttreecontroltype), [TreeItem](https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-supporttreeitemcontroltype) y [Tab](https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-supporttabcontroltype).

No hay compatibilidad prometida con proveedores que no expongan esos patrones, listas virtuales, escritorios seguros, ventanas de otras sesiones o niveles de integridad, UIA personalizada o clientes x86. No se ejecutan desplazamiento, expansión, selección, invocación o escritura. Se rechazan elementos con PID distinto o no demostrable. La lectura multipropiedad no es una instantánea transaccional: una modificación a mitad de lectura puede no ser detectable; el fixture es estable y se comprueba por igualdad completa. Se limitan recorrido, profundidad, dimensiones, unidades de texto y tiempo; un programa que suministre un proveedor defectuoso todavía puede bloquear COM, por lo que la defensa de tiempo permanece fuera de ese proceso.

## Identidad, aislamiento y recuperación

El lector y el fixture son distintos procesos; un tercer proceso liviano supervisa el presupuesto. El supervisor inicia ambos por rutas fijas del banco con `CreateProcessW`, registra los identificadores y la creación desde el HANDLE del proceso devuelto, y crea un directorio temporal de resultado con nombre único. Cada hijo nace suspendido, se adjunta a un Job no heredable con `KILL_ON_JOB_CLOSE` y solo entonces se ejecuta. Si el host impide asignarlo a un Job, no se continúa. Vencimiento: se termina únicamente el HANDLE del hijo propio y se espera el cierre; no se mata por nombre ni por PID reutilizable. Se limpia también el fixture y su directorio. Un cierre abrupto del supervisor queda cubierto para los procesos por el Job, no garantiza el borrado del directorio temporal.

El trabajador no tiene GUI de usuario, no instala manejadores UIA ni automatiza su propio hilo. AutoHotkey mantiene infraestructura interna y no se presume que este trabajador ejecute en un apartamento MTA sin ventanas; se documenta como una desviación conservadora de la [recomendación de hilos UIA](https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-threading). Las llamadas se hacen a un fixture de otro proceso y los bloqueos se aíslan; antes de una extracción productiva debe validarse nativamente y considerar un cliente MTA dedicado si el modelo de hilos resulta insuficiente. El modo `bloqueo` usa una espera no cooperativa conocida, **no** afirma que se haya colgado un proveedor real. El ejecutable de trabajo es una entrada interna, no una API para entregar argumentos de otro origen. El cliente no abre memoria remota: solo consulta identidad; no se introducen hooks, inyección, escritura remota ni elevación.

## Alternativas y extracción futura

- **AutoHotkey v2 + UIA COM documentada:** reutiliza el intérprete y el montaje Win32 de DP-002, introduce cero dependencias, sin servidor residente ni carga de código dentro del destino. Los slots GUID/vtable requieren revisión técnica y la cobertura depende del proveedor.
- **Win32 directo:** aporta PID, raíz y título. Los mensajes de controles comunes con punteros usados por DP-002 se quedan dentro de su proceso; [SendMessageTimeoutW](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendmessagetimeoutw) no aporta marshalling general para mensajes a partir de WM_USER. No es un sustituto general de UIA ni se introduce un lector Win32 adicional.
- **Cliente .NET/C++ o biblioteca externa:** un cliente con tipos del SDK y MTA dedica menos esfuerzo a los slots y puede mejorar cacheado de UIA, a cambio de un ciclo de herramientas, distribución o dependencias por evaluar con mediciones nativas. No se incorpora ahora.

Futura extracción autorizada: conservar `nucleo → nada del banco`, `windows → nucleo` y `banco → nucleo + windows`. Congelar versión y errores del contrato solo tras reproducir las 100 lecturas y negativos en Windows x64, verificar características de al menos dos proveedores sintéticos y evaluar cierre/recursos con el producto. Mantener adaptadores, fixtures y evidencias fuera de la biblioteca pública según su finalidad. No se crea repositorio WindowsApplicationAPI en este encargo.

Referencias: [guía del cliente UI Automation](https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-clientportal), [patrones de control](https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-controlpatternsoverview) y [Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects).

## Banco alternativo de matriz: `grid-wpf` (Windows x64)

En el comando PowerShell de este documento, usar `$modo='grid-wpf'`. Este modo no ejecuta la integral clásica. El fixture alternativo abre una ventana WPF sintética de sólo lectura con `DataGrid` de 2 × 2, sin filas adicionales, ordenación, reordenación ni virtualización. Usa Windows PowerShell 5.1 y WPF del sistema, no se instala nada ni se cambia la política de ejecución. Si no están disponibles o la política impide cargar el script, este modo no se acredita.

Los [peers de DataGrid](https://source.dot.net/PresentationFramework/System/Windows/Automation/Peers/DataGridAutomationPeer.cs.html) y [de sus celdas](https://source.dot.net/PresentationFramework/System/Windows/Automation/Peers/DataGridCellItemAutomationPeer.cs.html) documentan Grid e IValueProvider. El lector resuelve el único DataGrid con el AutomationId fijado, dentro de la ventana con título, PID, hilo y creación cotejados. Para cada posición usa el mismo extractor tipado Grid/GetItem y Value, vuelve a comprobar dimensiones y exige el mismo oráculo exacto que el banco de cuatro controles, incluido el vacío y los caracteres Unicode. Un BSTR nulo no representa una celda acreditada. El supervisor inicia ambos procesos dentro de Job, conserva sus HANDLE y mantiene los límites y el timeout. El recibo del fixture aporta un HWND para resolver el hilo, pero se contrasta su PID y el trabajador comprueba de nuevo la ventana y el proceso. No se lee el contenido del fixture mediante el recibo.

Se exigen **100 lecturas de tabla** y dos negativos propios: ausencia del DataGrid y matriz del mismo tamaño con una celda alterada. El modo no acredita los cuatro controles ni `SysListView32`. El clásico y el contraste RichEdit20W siguen separados; no se sustituye ningún resultado fallido de `integral` por una acreditación WPF.

### Rutas para SysListView32 clásico

- La UIA documenta un proxy para la clase, no la exposición universal de Grid/Value. En el proveedor probado, el Grid tipado y sin tipar devolvieron puntero nulo; MSAA no certifica por sí solo ni cada subelemento ni los vacíos.
- [LVM_GETITEMTEXT](https://learn.microsoft.com/en-us/windows/win32/controls/lvm-getitemtext) permite índices explícitos de fila/subelemento, pero usa un puntero a estructura y un buffer. [SendMessage](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendmessagew) sólo realiza automáticamente el marshalling de mensajes de sistema por debajo de WM_USER. No pasarlo desde el lector entre procesos, y no usar alloc/read/write de memoria ajena. Una futura vía cooperativa podría consultar la matriz en el propio proceso propietario y exponer un proveedor UIA por celda o una exportación estructurada documentada. Eso sería una capacidad optativa de la aplicación, no compatibilidad genérica con aplicaciones existentes.
- Si otro proveedor clásico ofrece de forma acreditada Grid y un valor íntegro por celda, puede ensayarse sin cambiar de mecanismo. No se ha acreditado un método universal, ni se ha probado WPF en el equipo de destino por parte de Dot.


### Ensayo focal `lista-clasica`: no es fallback de la integral

El banco local verifica su propia matriz de dos filas por dos columnas. El lector resuelve primero de forma unívoca el ListView de la ventana sintética con identidad de proceso ya comprobada y enumera solo su subárbol Raw View, bajo los mismos límites y watchdog. Para cada candidato consulta GridItem. Sólo una interfaz tipada válida ofrece fila y columna explícitas: comprobar PID, `ContainingGrid` mediante `CompareElements`, extensión 1×1, posiciones únicas y completas y Value tipado no nulo; comparar los cuatro valores con el oráculo. Se registra sólo recuento de nodos, anuncios, resultados tipados y posiciones inequívocas, nunca contenidos ni direcciones. Si no existen cuatro celdas acreditadas, la sonda rechaza, no incorpora una compatibilidad parcial al lector.

[Raw View](https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-treeoverview) puede exponer elementos no seleccionados por Control View, pero no garantiza celdas. La coordenada contractual procede de [GridItem](https://learn.microsoft.com/en-us/windows/win32/api/uiautomationclient/nn-uiautomationclient-iuiautomationgriditempattern), no de orden de recorrido, geometría, PositionInSet ni texto de la descripción. [ItemContainer](https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-implementingitemcontainer) localiza elementos, pero por sí solo no certifica subcolumnas ni totalidad. En [MSAA ListView](https://learn.microsoft.com/en-us/windows/win32/winauto/list-view-control), la descripción concatena columnas posteriores con comas; no es una representación inequívoca de vacíos o valores con comas. No se convierte en matriz.

Ejecutar `texto-clasico` y `lista-clasica` por separado en el nuevo HEAD. La primera no invoca Grid; la segunda no invoca Text. No repetir `grid-wpf` ni presentar un positivo focal como la integral. Si falla el proveedor clásico, no habilitar lectura parcial: una eventual cooperación explícita del proceso propietario necesitaría aprobación separada. No exige ni propone memoria remota, inyección o elevación.

## Ensayo focal `wm-texto`: RichEdit20W plano y acotado

En el comando de Windows, usar `$modo='wm-texto'`. No ejecuta WPF, UIA clásica, SysListView32 ni TOM. Construye sólo controles sintéticos propios y usa el supervisor existente. No está integrado como fallback del lector.

El lector resuelve título exacto, PID, hilo, creación y un único hijo Unicode de clase RichEdit20W. Revalida el control entre mensajes y el destino al terminar. Sólo envía `WM_GETTEXTLENGTH` y `WM_GETTEXT` Unicode mediante [SendMessageTimeoutW](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendmessagetimeoutw), con tope de 400 ms por mensaje dentro del presupuesto externo. El sistema transfiere el búfer local; no se pasan mensajes específicos de RichEdit con punteros entre procesos. Bloqueo, timeout, denegación, cambio de identidad, longitud inconsistente, NUL interior o falta de terminador provocan un rechazo. No se toca foco, selección ni portapapeles.

El límite de aceptación de este ensayo es estrictamente inferior a 64.000 unidades UTF-16. No es una afirmación de que cada RichEdit soporte ese máximo ni una solución para textos por encima de 64K. En Windows, comprobar:

- Vacío, Unicode (suplementario y combinante, CR/LF y línea vacía), y caso de 63.999 unidades con testigo final. Comparación exacta, incluidos los saltos de línea, tras cotejo independiente dentro del fixture.
- La muestra larga anterior se carga íntegra en el fixture y se espera un rechazo de longitud antes de copiar; no se reemplaza por una corta.
- Ventana destruida antes de resolverla y GUI sintética sin procesar mensajes, dentro de un Job. No se simula destrucción a mitad de una llamada.
- Ocho comprobaciones modeladas, tres lecturas positivas, tres rechazos dedicados, marcador `prueba=wm-texto` y salida 0. Si Windows devuelve otra representación o una longitud incompatible se mantiene el rechazo; no se acepta un prefijo ni se declara cobertura por encima del límite.

La igualdad de longitud no detecta por sí sola sustituciones concurrentes de igual tamaño: éste es un banco con contenido inmutable y oráculo conocido, no un lector transaccional de aplicaciones arbitrarias. No prueba RTF, objetos incrustados ni destinos con otra sesión o integridad. SysListView32 sigue pendiente. TOM queda como propuesta aparte.

Tras el fallo de asignación de `c65eb5c`, puede ejecutarse únicamente `wm-texto-positivos` para comprobar los tres casos pendientes y la nueva regresión del búfer. No repite los tres rechazos que ya se observaron en el HEAD anterior, ni equivale a volver a validar la integral.

## Sonda independiente `tom-clasico`: interfaz publicada y muestra larga

En el comando de Windows usar exclusivamente `$modo='tom-clasico'`. Se reutiliza sin cambios el fixture RichEdit20W de la muestra larga; no se cambia el proveedor, la configuración, la selección ni el contenido durante la lectura. La única entrada es [AccessibleObjectFromWindow con OBJID_NATIVEOM](https://learn.microsoft.com/en-us/windows/win32/winauto/using-objid-nativeom-to-expose-a-native-interface-for-a-window), solicitando IDispatch y comprobando por QueryInterface ITextDocument, tal como distingue el [proxy de Microsoft](https://source.dot.net/UIAutomationClientSideProviders/MS/Internal/AutomationProxies/WindowsRichEdit.cs.html). Si no está publicado o no es TOM, devuelve fase y HRESULT sin buscar ROT, EM_GETOLEINTERFACE, UIA o WM_GETTEXT alternativos.

La ventana y el único hijo Unicode se cotejan con PID, hilo, título y creación, antes de consultar, durante la lectura y al retornar. Sólo se opera sobre un rango, no sobre la selección del usuario. La sonda pide el texto plano completo de la historia activa según sus límites y vuelve a cotejarlos. Comprueba longitud del BSTR, ausencia de NUL interior y oráculo largo completo. Tal como documenta [ITextRange::GetText](https://learn.microsoft.com/en-us/windows/win32/api/tom/nf-tom-itextrange-gettext), sólo se equiparan representaciones de párrafo (CR, CRLF y U+2029 hacia LF). Para esta muestra, que acaba en un testigo no separador, se admite como máximo una marca final [propia de TOM](https://learn.microsoft.com/en-us/windows/win32/api/tom/nn-tom-itextrange) y se informa de si estaba presente. No se suprimen otros caracteres ni se tolera un prefijo. Timeout externo de 6 s para el trabajador, con limpieza del supervisor.

Modo exclusivamente sintético: no prueba RTF íntegro, otras historias, aplicaciones reales, lectura transaccional ni compatibilidad general. No amplía el alcance de WM_GETTEXT ni implementa fallback. Se verifica por separado de WPF, UIA clásica y ListView.

## Ensayos clásicos independientes de árbol y pestañas

Usar `arbol-focal` y `pestanas-focal` como dos invocaciones distintas. Cada modo usa sólo el control sintético correspondiente, el lector real de ese control y el mismo oráculo estructural de la integral; no consulta Grid, Rich Edit o el otro control.

- Árbol: tres nodos Unicode en orden, niveles y parentescos exactos. El negativo contiene la región plegada desde el fixture y se espera `rama-no-accesible`; el lector no expande nada. Un error ajeno no cuenta como negativo satisfactorio.
- Pestañas: dos cabeceras Unicode en orden, selección única y posición 2. El negativo exige que la posición sea realmente 1, con las etiquetas correctas; luego rechaza el resultado respecto del oráculo de posición 2.

Cada modo realiza tres verificaciones focales modeladas, un positivo y su negativo nativo. Debe devolver marcador exacto y salida 0. No representa 100 lecturas ni una integral conjunta. La identidad, el watchdog externo y la limpieza por HANDLE/Job se conservan. No incluye Text moderna ni amplía la compatibilidad con SysListView32.
