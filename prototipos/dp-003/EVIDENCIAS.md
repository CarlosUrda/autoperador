# Autooperador · DP-003 · Evidencia de ejecución

## Verificado en laboratorio

- Slimbook x86-64, Wine 10.0 y Xvfb ya disponibles. Sesión gráfica aislada del escritorio del usuario; se crearon únicamente ventanas del fixture. AutoHotkey v2.0.33 x64 portátil del ZIP oficial, SHA-256 del intérprete `b16d6e9ae90ac154a0940139cfeb0874ebab7eec4e4972fb181be42282ab57e9`. Sin instalaciones ni acceso al HP.
- `contrato`: 16 controles modelados; código 0. Se cubren rechazo de identidad/selectores, ambigüedad/ausencia, rango de texto, serialización Unicode, HRESULT de patrones y oráculo de igualdad (rechazo de texto truncado, selección errónea y celda que dejó de estar vacía).
- `integral`: cinco guardas Win32 acreditadas, con fixture y lector creados en procesos independientes. Identidad de creación alterada, dos ventanas del propio fixture con igual título, ventana ya destruida y proceso terminado se distinguieron. La espera deliberada del lector (10 s) se interrumpió a 1.700,577 ms con presupuesto de 1.700 ms, exit code 124 confirmado; no es una simulación de reloj ni una medición de proveedor colgado.
- `integral`: código 1 por tres casos no acreditados. En las tres variantes UIA creó el cliente, obtuvo el elemento desde la ventana propia y cotejó el PID de la raíz, pero `IUIAutomation::get_ControlViewWalker` devolvió `E_NOTIMPL` (`0x80004001`). Se devolvió `proveedor-uia` con detalle `ControlViewWalker:80004001` y sin datos parciales. No se alcanzó la extracción, el control ausente ni el patrón ausente reales.
- Las ventanas de la muestra normal se iniciaron realmente con el texto de 6.000 párrafos, el árbol, dos filas y dos pestañas; las 16 comprobaciones modeladas no se presentan como una prueba de extracción Win32.

En la ejecución integral registrada, los cuatro escenarios de guardas con respuesta tuvieron arranque del fixture de 268,551 a 350,003 ms, tiempo total externo del trabajador de 169,814 a 174,197 ms y entre 0 y 10 ms de CPU interna por error. En los tres rechazos del proveedor: pared interna 17,433 a 17,775 ms, CPU interna 10–20 ms, pico de conjunto de trabajo 39.755.776–39.985.152 B. Las cifras excluyen el consumo total de Wine/Xvfb y no equivalen a los tiempos esperados en Windows. Las mediciones están redondeadas por la resolución efectiva del host.

## Pendiente antes de aceptar la capacidad

Repetir `integral` en un Windows x64 autorizado. Si el propietario elige el HP, solo puede autorizar y ejecutar personalmente el banco sintético; Dot y otros agentes no acceden. Colectar cien lecturas confirmadas por igualdad estructural, Unicode extenso exacto, y dos diagnósticos reales distintos para control ausente y patrón no disponible. Conservar código de retorno y ambos flujos. No hay dato medido de CPU/RAM ni latencia para cien lecturas UIA completas; los rechazos bajo Wine no se usan como sustituto. Tampoco se ha probado UIA nativa en un contexto elevado, otra sesión, una aplicación real ni procesadores x86.

La PR contiene únicamente los scripts y documentos del banco. DP-002 no se repitió porque su árbol no cambia; sus evidencias ya publicadas siguen siendo independientes. No se añadieron tests automáticos remotos, dependencias, binarios ni entornos.

### Repetición Win32 bajo Wine (opcional, solo en laboratorio autorizado)

Con el intérprete portable y un prefijo previamente preparado para pruebas sintéticas: entrar en `prototipos/dp-003/banco` y ejecutar `WINEDEBUG=-all xvfb-run -a wine /ruta/AutoHotkey64.exe /ErrorStdOut ejecutar.ahk integral`. Usar un prefijo y sesión virtual separados y capturar ambos flujos por separado. El límite descrito solo se observó en la combinación de versiones documentada.

## Subsanación de #6: identidad exacta y topología completa

Corte comparado: HEAD auditado `67c2f749e15921d988de8198d58cf3df55c885a5`. El mismo arnés focal se ejecutó sobre las implementaciones auditada y corregida, con el intérprete AHK y el entorno Wine ya descritos. Los controles de contrato (16) no se cuentan de nuevo como regresiones focales.

| Grupo | Naturaleza | Antes | Después |
| --- | --- | ---: | ---: |
| Título Win32: 256 exacto, exceso de una unidad o más, prefijo coexistente y ambigüedad real | Ventanas sintéticas Win32, incluido un carácter suplementario | 2/5 | 5/5 |
| Árbol/pestañas: DataItem único, mixto o anidado, decoraciones, grupos y cabecera vacía | Proyecciones reales con proveedor de propiedades y nodos modelado, sin COM/UIA nativa | 3/10 | 10/10 |
| Oráculo Gold: estructura exacta y alteraciones de nivel, celdas, tipos y campos | Modelado | 2/6 | 6/6 |
| **Total** | | **7/21, código 1** | **21/21, código 0** |

En la ejecución conjunta posterior volvieron a pasar las cinco guardas sintéticas Win32. La fase UIA llegó de nuevo a `ControlViewWalker:80004001` y la ejecución integral mantuvo código 1: sigue sin acreditarse extracción, patrón o control ausente reales ni cien lecturas nativas. No se repitió DP-002 ni se intervino sobre el HP. El resultado modelado de topología no se presenta como certificación de un proveedor real.

## Subsanación de Text (10014): proveedor controlado y diagnóstico

- Ensayo nativo comunicado sobre `df149676e8390fdd049d59e81a032c960aff4c44`: 16/16 contrato, 21/21 regresiones, 7/7 negativos; normal rechazado como `patron-no-disponible`, detalle `10014`. Pared 2.377,065 ms, CPU 62,5 ms y pico residente 26.955.776 bytes corresponden al intento rechazado, no a 100 lecturas. Integral código 1. No se conoce aún la causa precisa en ese Windows.
- Se cotejaron los IID y slots COM del lector con el encabezado oficial de Microsoft. El dato antiguo no distingue HRESULT de puntero nulo: no permite concluir que el proveedor no anuncia Text ni que el lector ha adquirido la interfaz correcta en Windows. El nuevo diagnóstico distingue anuncio, consulta tipada y consulta sin tipar, sin aceptar ésta como lectura.
- El escenario normal usa explícitamente el proveedor Unicode Rich Edit 4.1 de Windows; la prueba auxiliar conserva el clásico. Ambos verifican en el fixture, antes de notificar disponibilidad, la DLL cargada desde System32, la clase Unicode y el texto entero mediante un mensaje local. El lector conserva adquisición tipada, identidad, límites, resolución única, `DocumentRange`, cotejo completo y watchdog. Un negativo sin Text no cambia de código de error.
- AHK 2.0.33 x64 / Wine 10.0 / Xvfb: contrato **16/16** y regresiones **25/25** (21 + cuatro nuevas) con salida 0. La integral prueba los siete negativos y pasa las cinco guardas Win32, incluyendo timeout y limpieza. El normal y los dos negativos que dependen de UIA alcanzan `ControlViewWalker:80004001`; el contraste clásico también se detiene ahí. Ambos fixtures llegaron a la fase UIA tras aprobar su cotejo local, sin certificar tampoco el proveedor nativo. Integral código 1; Wine no permite determinar si el cambio resuelve Text ni acreditar 100 lecturas.
- Falta el contraste Windows x64 del nuevo HEAD: contrato 16/16, regresiones 25/25, siete negativos y 100 iteraciones normales, salida 0 y marcador `prueba=integral`. Si Text falla, entregar el diagnóstico ampliado. El contraste clásico es auxiliar; no sustituye ni invalida la exigencia de integral. No se repitió DP-002 ni se intervino sobre el HP.

## Subsanación de Grid (10006): vista de informe y discriminación de capacidades

- Windows x64, resultado aportado por Carlos sobre `84618b8a47a86b55edb75850e53dc7aea7bc1837`: 16/16 contrato, 25/25 regresiones, siete negativos. El normal supera Text y llega a Grid, donde se detiene; salida 1, sin resultado Gold conjunto ni 100 lecturas. El diagnóstico anterior de Grid no permitía separar anuncio, HRESULT y ausencia de puntero. No se repitió ese ensayo.
- En esta revisión se exige localmente `LVS_REPORT`, dos filas, dos columnas y cuatro celdas idénticas a lo insertado. El diagnóstico de fallo de Grid registra presencia de puntero (no su dirección), HRESULT tipado/sin tipar y cinco anuncios UIA. Los de Value y Text conservan el rechazo. No se cambia `Tabla`, la adquisición de patrones, el oráculo, los límites ni la supervisión. No se sustituye Grid por información parcial ni por acceso de memoria remota.
- AHK 2.0.33 x64 / Wine 10.0 / Xvfb: 16/16 contrato y 28/28 regresiones (tres nuevas: campos/HRESULT, ausencia de Grid y error con puntero), salida 0. En la integral de esta revisión pasaron cinco guardas Win32 y los fixtures requeridos alcanzaron UIA después del cotejo local, incluido el normal. El límite Wine `ControlViewWalker:80004001` bloquea normal y los dos negativos UIA; integral salida 1. No se presentan observaciones Wine como patrones nativos ni se repitió el contraste RichEdit20W clásico.
- En Windows nativo, ejecutar sólo la integral del nuevo HEAD: el estado definitivo requiere siete negativos, 100 iteraciones normales y código 0. Si falla, la evidencia útil es la línea del rechazo normal con los anuncios y estados de adquisición, no los datos de las celdas.

## Objetivos separados: extractor Grid frente a SysListView32 clásico

- Antecedente nativo no repetido: `fb34916a8580feee0d443c11e39bac79e5853833`, 16/16 contrato, 28/28 regresiones, siete negativos. Grid devolvió `S_OK` y puntero nulo en ambas consultas de ese proveedor clásico; integral salida 1, sin 100 lecturas. El contraste RichEdit20W clásico sigue pendiente.
- Se añadió `grid-wpf` como banco explícito de **sólo matriz** y sin fallback. Usa Windows PowerShell del sistema con una ventana WPF propia. Se comparte extractor tipado, límites, identidad y oráculo completo; ahora un BSTR nulo de Value se rechaza, no se confunde con un valor de longitud cero. Objetivo de aceptación del modo: 100 matrices completas y dos negativos (control ausente, celda cambiada sin cambiar dimensiones). No acredita el banco clásico ni la compatibilidad con aplicaciones existentes.
- AutoHotkey 2.0.33 x64 / Wine 10.0 / Xvfb: 16/16 contrato, **31/31 regresiones**, salida 0. Tres regresiones verifican el oráculo compartido con vacío auténtico, celda cambiada y celda omitida. La integral de esta revisión conserva cinco guardas Win32, incluido timeout, y el límite Wine `ControlViewWalker:80004001`. El fixture WPF y su contrato nativo no se ejecutaron en Wine ni en Windows de destino; no se declara éxito ni se infieren métricas. No se repitió el HEAD anterior en Windows.

## Ensayos focales clásicos, separados de WPF

- La evidencia previa WPF se conserva en [el comentario verificado de la PR #5](https://github.com/CarlosUrda/autoperador/pull/5#issuecomment-7556284464): 100 matrices completas de cuatro celdas, 7.718,140 ms pared, 1.406,250 ms CPU, pico 26.972.160 bytes, AHK 2.0.26, 16/16, 31/31, 2/2, salida 0. No se repitió. No acredita los clásicos.
- `texto-clasico` usa únicamente Text/DocumentRange y compara el Unicode largo completo. `lista-clasica` comprueba si Raw View ofrece cuatro candidatos GridItem con posición y contenedor acreditados, y Value sin nulos. No es un fallback ni un éxito si faltan celdas. En un rechazo no expone texto, HWND ni rutas.
- Se corrigió el solapamiento de variables globales/locales del banco WPF renombrando el iterador y la variable de excepción globales; se mantiene `#Warn All, StdOut`. Se añadieron seis regresiones dirigidas (orden por posiciones, coordenada repetida, omisión, índice inválido, texto completo y truncamiento).
- Comprobadas estáticamente firmas ABI: diez posiciones de vtable consultadas, IID y propiedad GridItem. Sin cambios en el supervisor compartido, el fixture WPF ni las fronteras de acceso. `git diff --check` correcto. No se ejecutó Wine para este HEAD: el arranque en el entorno disponible habría requerido acceso fuera de su aislamiento y se respetó la prohibición de elevación. Queda pendiente ejecutar las regresiones nuevas y ambos modos focales en Windows de prueba. No declarar resultados de esos modos antes de obtenerlos.

## Ensayo acotado WM_GETTEXT, sin fallback

- Autorizado únicamente como ensayo sintético RichEdit20W plano. El modo `wm-texto` añade ocho comprobaciones modeladas y seis escenarios, usa los mensajes de sistema 000E/000D/000E, conserva supervisor, tiempo externo e identidad y no copia el caso fuera de límite.
- Comprobadas estáticamente la secuencia de mensajes permitidos, revalidación de identidad, invariantes de separación y `git diff --check`. No se ejecutó Wine fuera del aislamiento ni se accedió a Windows de destino; las ocho comprobaciones y seis escenarios requieren el contraste nativo de este HEAD.
- Sin volver a ejecutar WPF (evidencia favorable en la PR) o las dos pruebas clásicas que establecieron los límites UIA. Ninguna intervención sobre aplicaciones reales, memoria remota, inyección, elevación, TOM o SysListView32. No acredita texto superior a 64K.

### Contraste nativo y corrección focal de asignación

Carlos ejecutó `c65eb5ca1c60c3af80120fafd9b00a5f39eb7eb2` en Windows: ocho comprobaciones modeladas, tres rechazos correctos (muestra larga, ventana destruida y bloqueo, 405,099 ms con error 1460 en la longitud inicial). Los tres positivos llegaron a la reserva del búfer y fallaron antes de WM_GETTEXT por la variable local `buffer`, que oculta al constructor `Buffer` en AutoHotkey. El resultado integral fue 1 y no acredita esas lecturas.

La corrección separa `ReservarTexto`, evita la colisión, conserva `#Warn` y añade dos comprobaciones del punto real de reserva. No cambian los mensajes, el límite, el oráculo, el fixture, la identidad ni el watchdog. `wm-texto-positivos` ejecuta sólo la nueva comprobación de reserva y los tres casos pendientes; conserva por separado los rechazos ya verificados en el HEAD anterior. La integral original sigue disponible; no se afirma un único ensayo completo en el HEAD corregido. Comprobado estáticamente, pendiente contraste nativo focal.

## Sonda TOM publicada por OBJID_NATIVEOM

- WM_GETTEXT previo anotado por separado: [positivos del HEAD d34a535](https://github.com/CarlosUrda/autoperador/pull/5#issuecomment-7556813221) y [rechazos del HEAD c65eb5c](https://github.com/CarlosUrda/autoperador/pull/5#issuecomment-7556769368). No representan una integral conjunta. Tampoco se repiten WPF o los contrastes clásicos.
- `tom-clasico`: seis comprobaciones focales modeladas y una consulta nativa del fixture largo existente. IDispatch publicado, QueryInterface tipado y lectura del rango completo, o rechazo explícito. No es un fallback ni altera el proveedor.
- ABI e IID contrastados estáticamente con el SDK de Microsoft. `git diff --check` correcto. No se ejecutó Wine fuera del aislamiento ni se accedió a Windows; seis comprobaciones y disponibilidad/integridad TOM pendientes de ese contraste.
- Para SysListView32 se mantiene la decisión de no añadir un adaptador bajo la evidencia disponible: el proveedor observado no da Grid ni celdas GridItem, MSAA no conserva coordenadas y vacíos inequívocos, y el mensaje de extracción de subelementos no dispone de marshalling automático. Sólo considerar otro proveedor público completo o una interfaz cooperativa autorizada; no ensayar accesos externos a memoria.

## Árbol y pestañas: cierre focal de evidencia pendiente

- Según la matriz de la PR, SysTreeView32 retornó en Windows antes del fallo de Grid, sin alcanzar el oráculo, y SysTabControl32 no llegó a leerse. Se añaden modos independientes reutilizando el extractor sin cambios y el oráculo compartido. Los negativos se preparan en el fixture; no se amplían los permisos del lector.
- Validadas estáticamente la separación por control, las guardas compartidas, la identidad y los cambios de oráculo; `git diff --check` correcto. No se repitieron WPF, Rich Edit/WM/TOM, SysListView32 ni la integral. Los seis controles modelados y los cuatro escenarios focales requieren Windows de prueba para este HEAD. No se repite Wine fuera del aislamiento.
