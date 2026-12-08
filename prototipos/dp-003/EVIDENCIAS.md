# Autooperador · DP-003 · Evidencia de ejecución

## Verificado en laboratorio

- Slimbook x86-64, Wine 10.0 y Xvfb ya disponibles. Sesión gráfica aislada del escritorio del usuario; se crearon únicamente ventanas del fixture. AutoHotkey v2.0.33 x64 portátil del ZIP oficial, SHA-256 del intérprete `b16d6e9ae90ac154a0940139cfeb0874ebab7eec4e4972fb181be42282ab57e9`. Sin instalaciones ni acceso al HP.
- `contrato`: 16 controles modelados; código 0. Se cubren rechazo de identidad/selectores, ambigüedad/ausencia, rango de texto, serialización Unicode, HRESULT de patrones y oráculo de igualdad (rechazo de texto truncado, selección errónea y celda que dejó de estar vacía).
- `integral`: cinco guardas Win32 acreditadas, con fixture y lector creados en procesos independientes. Identidad de creación alterada, dos ventanas del propio fixture con igual título, ventana ya destruida y proceso terminado se distinguieron. La espera deliberada del lector (10 s) se interrumpió a 1.700,577 ms con presupuesto de 1.700 ms, exit code 124 confirmado; no es una simulación de reloj ni una medición de proveedor colgado.
- `integral`: código 1 por tres casos no acreditados. En las tres variantes UIA creó el cliente, obtuvo el elemento desde la ventana propia y cotejó el PID de la raíz, pero `IUIAutomation::get_ControlViewWalker` devolvió `E_NOTIMPL` (`0x80004001`). Se devolvió `proveedor-uia` con detalle `ControlViewWalker:80004001` y sin datos parciales. No se alcanzó la extracción, el control ausente ni el patrón ausente reales.
- Las ventanas de la muestra normal se iniciaron realmente con el texto de 6.000 párrafos, el árbol, dos filas y dos pestañas; las 16 comprobaciones modeladas no se presentan como una prueba de extracción Win32.

En la ejecución integral registrada, los cuatro escenarios de guardas con respuesta tuvieron arranque del fixture de 268,551 a 350,003 ms, tiempo total externo del trabajador de 169,814 a 174,197 ms y entre 0 y 10 ms de CPU interna por error. En los tres rechazos del proveedor: pared interna 17,433 a 17,775 ms, CPU interna 10–20 ms, pico de conjunto de trabajo 39.755.776–39.985.152 B. Las cifras excluyen el consumo total de Wine/Xvfb y no equivalen a los tiempos esperados en Windows. Las mediciones están redondeadas por la resolución efectiva del host.

## Pendiente antes de aceptar la capacidad

Repetir `integral` en Windows x64 autorizado distinto del HP. Colectar cien lecturas confirmadas por igualdad estructural, Unicode extenso exacto, y dos diagnósticos reales distintos para control ausente y patrón no disponible. Conservar código de retorno y ambos flujos. No hay dato medido de CPU/RAM ni latencia para cien lecturas UIA completas; los rechazos bajo Wine no se usan como sustituto. Tampoco se ha probado UIA nativa en un contexto elevado, otra sesión, una aplicación real ni procesadores x86.

La PR contiene solo ocho scripts y dos documentos del banco. DP-002 no se repitió porque su árbol no cambia; sus evidencias ya publicadas siguen siendo independientes. No se añadieron tests automáticos remotos, dependencias, binarios ni entornos.

### Repetición Win32 bajo Wine (opcional, solo en laboratorio autorizado)

Con el intérprete portable y un prefijo previamente preparado para pruebas sintéticas: entrar en `prototipos/dp-003/banco` y ejecutar `WINEDEBUG=-all xvfb-run -a wine /ruta/AutoHotkey64.exe /ErrorStdOut ejecutar.ahk integral`. Usar un prefijo y sesión virtual separados y capturar ambos flujos por separado. El límite descrito solo se observó en la combinación de versiones documentada.
