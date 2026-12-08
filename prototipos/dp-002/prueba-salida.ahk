#Requires AutoHotkey v2.0 64-bit
#SingleInstance Off
#Include salida.ahk

; Prueba aislada: solo modifica los manejadores de este proceso sintético.
; Con dos salidas redirigidas por el llamante, "sin-salidas" debe devolver 1
; igualmente, sin emitir texto por ellas ni pedir interacción.
if A_Args.Length != 1
    ExitApp(2)
switch A_Args[1] {
    case "redirigida":
        FalloBanco(Error("fallo-sintetico"))
    case "sin-salidas":
        for canal in [-11, -12] {
            if !DllCall("Kernel32\SetStdHandle", "Int", canal, "Ptr", 0, "Int")
                ExitApp(2)
            if DllCall("Kernel32\GetStdHandle", "Int", canal, "Ptr") != 0
                ExitApp(2)
        }
        FalloBanco(Error("fallo-sintetico-sin-salidas"))
    default:
        ExitApp(2)
}
