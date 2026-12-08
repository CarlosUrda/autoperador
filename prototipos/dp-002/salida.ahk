#Requires AutoHotkey v2.0 64-bit

; El diagnóstico no puede sustituir el error original ni provocar un diálogo.
FalloBanco(err) {
    mensaje := "FALLO: " err.Message " (" err.What ":" err.Line ")=" err.Extra
    try FileAppend(mensaje "`n", "**", "UTF-8-RAW")
    catch OSError {
        ; En un proceso GUI los descriptores estándar pueden no existir.
        ; Usamos el canal de depuración si está presente, sin crear ficheros.
        try OutputDebug(mensaje)
    }
    ExitApp(1)
}
