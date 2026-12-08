# Autooperador · DP-002 · Banco de controles Win32

Prototipo de lectura estructurada sobre una ventana que el propio banco crea con datos sintéticos. No lee otras aplicaciones, no automatiza acciones, no requiere permisos de administrador y no usa capturas, OCR, hooks, acceso a memoria de otros procesos ni servicios residentes.

## Reproducción en Windows x64

Se necesita únicamente [AutoHotkey v2 x64](https://github.com/AutoHotkey/AutoHotkey/releases/tag/v2.0.33); la versión usada en el ensayo fue 2.0.33. Puede extraerse el ZIP oficial sin instalar. Win32, los controles comunes y `riched20.dll` proceden del sistema. Ejecutar desde la raíz de la copia revisada, en PowerShell (ajustar la ruta del ejecutable):

```powershell
$ahk = 'C:\ruta\AutoHotkey64.exe'
$script = (Resolve-Path '.\prototipos\dp-002\banco.ahk').Path
$p = Start-Process -FilePath $ahk -ArgumentList @('/ErrorStdOut', ('"{0}"' -f $script), '100') -NoNewWindow -Wait -PassThru
$p.ExitCode
```

El resultado esperado es una serie de `OK`, una línea `MEDICION`, `OK DP-002` y código 0. Un fallo tiene código 1. El argumento de 1 a 1000 fija el número de lecturas medidas (100 por defecto). El banco usa ventanas ocultas y finaliza sin guardar datos ni dejar procesos propios residentes. Para revisar el binario, el ZIP oficial comprobado tiene SHA-256 `6764462eef507850500c372453841512da503d9bfdabe0130f8fb6ddc8af6b49`, y AutoHotkey64.exe dentro de ese ZIP tiene SHA-256 `b16d6e9ae90ac154a0940139cfeb0874ebab7eec4e4972fb181be42282ab57e9`.

## Contrato de lectura

`BancoWin32.Leer(tituloExacto, presupuestoMs)` obtiene en cada llamada la ventana por título exacto y PID propio. Rechaza títulos ambiguos. Enumera sus controles y los agrupa por clase real; no usa posiciones de pantalla, números de orden, ClassNN ni identificadores fijos. El ejemplo recrea la ventana con un control extra y verifica que el resultado sigue siendo exacto.

| Clase Win32 | Resultado por control |
| --- | --- |
| `SysTreeView32` | Lista en preorden de mapas `texto`, `padre` (índice 1-based, 0 en raíces), `nivel` |
| `SysListView32` | Mapa con número de columnas y lista de filas; las celdas vacías se conservan |
| `SysTabControl32` | Mapa con los títulos en orden físico y la pestaña seleccionada (1-based, 0 si ninguna) |
| `RichEdit20W` | Texto Unicode íntegro como cadena, sin formato RTF; párrafos de RichEdit en su representación canónica CR |

El banco comprueba igualdad completa, jerarquía, orden y selección, celdas de 200 unidades UTF-16 y texto RichEdit de 138.005 unidades con 6.000 párrafos, emoji, acentos, caracteres CJK, griegos y una marca combinante. La lectura no recodifica ni normaliza Unicode. Una ventana inexistente, un HWND cerrado, un título duplicado o una clase requerida que falta no devuelven un éxito parcial. Se limitan presupuesto, número de elementos, profundidad y tamaño de búfer; el presupuesto global se comprueba antes y después de cada mensaje.

**Límite importante:** un control Win32 del mismo hilo ejecuta el mensaje en línea. El presupuesto no interrumpe por la fuerza un procedimiento de ventana bloqueado en ese hilo. Por separado, el banco inicia un hijo sintético identificado por su PID retornado y título único, comprueba que el lector rechaza ese HWND y verifica un timeout Win32 real con un mensaje escalar, sin punteros remotos. El hijo se cierra al terminar y tiene autocierre si falla el padre. Tanto esta separación como el límite de punteros de mensajes >= WM_USER se apoyan en la [documentación de SendMessageTimeoutW](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendmessagetimeoutw). La lectura RichEdit usa [EM_GETTEXTLENGTHEX](https://learn.microsoft.com/en-us/windows/win32/controls/em-gettextlengthex) y EM_GETTEXTEX/UTF-16.

No se evalúan lectores de otros procesos, listas virtuales/owner-data, controles personalizados, límites de almacenamiento propios de cada widget, formatos ricos ni sesiones elevadas. Un futuro lector entre procesos necesita un diseño y autorización separados. No ejecutar este banco en el HP.

## Evidencia obtenida

Dos ejecuciones completas de 100 lecturas y sus aserciones, ambas código 0, en Slimbook x86-64, Wine 10.0 ya instalado, prefijo nuevo y sesión Xvfb aislada. El ejecutable de AutoHotkey x64 fue el oficial, verificado por SHA-256. Es una prueba Win32 bajo Wine, **no una certificación de Windows nativo**.

| Muestra | Tiempo de pared | CPU del proceso | Memoria residente antes/después | Pico residente | Timeout de 60 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 463 ms | 440 ms | 78.204.928 / 78.204.928 B | 78.491.648 B | 61 ms |
| 2 | 467 ms | 430 ms | 78.331.904 / 78.331.904 B | 78.589.952 B | 61 ms |

Las mediciones de pared y CPU incluyen las lecturas repetidas y sus comprobaciones, no el arranque, la creación de la GUI ni el ensayo del hijo. Memoria medida con GetProcessMemoryInfo: conjunto de trabajo del proceso AHK y pico de su vida, no memoria exclusiva ni memoria de todo Wine. Código AHK: 16.346 B; ejecutable portátil: 1.096.704 B; stdout capturado: 406 B por ejecución. El prefijo Wine del laboratorio ocupó ~1,27 GB y no es una dependencia ni se distribuye. No se fija un umbral de rendimiento para el HP a partir de estas muestras. Queda por repetir el comando en un Windows x64 autorizado distinto del HP para contrastar resultados nativos.

## Subsanación DP002-TEXT-01

[Microsoft documenta](https://learn.microsoft.com/en-us/windows/win32/controls/tcm-getitem) que `TCM_GETITEMW` puede cambiar `pszText`, incluso a NULL, aunque el mensaje termine con éxito. Este banco lee únicamente el búfer propio, dentro de su capacidad. Si cambia el puntero o vuelve NULL, devuelve `pestana-puntero-no-soportado` sin desreferenciarlo. Un texto vacío en el búfer original sí es válido. No cambia la frontera de proceso/hilo.

El propio banco inyecta respuestas sintéticas con búfer original (vacío, Unicode y largo), puntero sustituido con contenido no vacío, NULL, dirección no válida y resultado FALSE. Esos casos prueban el tratamiento de la respuesta en la ruta real de lectura; no afirman que el control nativo devuelva esas variantes bajo Wine. El fixture de los cuatro controles y las comprobaciones anteriores siguen intactos.

Dos repeticiones de 100 lecturas con el binario AHK 2.0.33 x64 verificado, Wine 10.0 y Xvfb aislado: código 0, caso de 138.005 unidades UTF-16 íntegro, timeout del hijo sintético 61 ms, 473/477 ms de pared, 440/450 ms de CPU del proceso y picos de 78.778.368/78.663.680 B. El banco nuevo con el lector anterior falló justo en `tcm-getitem-sustituido`. Pendiente Windows x64 nativo en laboratorio distinto del HP.
