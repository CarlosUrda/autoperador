#Requires AutoHotkey v2.0 64-bit
#SingleInstance Off
#Include %A_ScriptDir%/comun.ahk
#Include %A_ScriptDir%/../dp-003/windows/uia.ahk

ValorSP(destino, identidad, hwnd) {
    identidad.Comprobar(hwnd)
    if identidad.Resolver() != hwnd
        throw LecturaError("ventana-cambiada")
    lector := LectorUiaDP()
    return lector.LeerSoloControl(destino, "Edit",
        el => lector.LeerCadena(lector.Patron(el, 10002), 4, true))
}

if A_Args.Length != 5
    ExitApp(2)
dir := A_Args[1], token := TokenSP(A_Args[2])
ds := DestinoSP(A_Args[3], A_Args[4], A_Args[5], token, "SELECCION")
dd := DestinoSP(A_Args[3], A_Args[4], A_Args[5], token, "PROPIEDADES")
try {
    si := IdentidadDP(ds), di := IdentidadDP(dd)
    hs := si.Resolver(), hd := di.Resolver()
    s0 := ValorSP(ds, si, hs)
    EscribirSP(dir, "leido", "1")
    while !FileExist(dir "\continua")
        Sleep(5) ; plazo y cierre a cargo del supervisor externo
    try {
        di.Comprobar(hd)
    } catch LecturaError as e {
        if e.Message == "ventana-cerrada"
            throw LecturaError("dialogo-cerrado")
        throw e
    }
    d0 := ValorSP(dd, di, hd), d1 := ValorSP(dd, di, hd)
    s1 := ValorSP(ds, si, hs)
    si.Comprobar(hs), di.Comprobar(hd)
    valor := ResultadoSP(token, s0, d0, d1, s1)
    EscribirSP(dir, "resultado", "ok|" valor)
    ExitApp(0)
} catch LecturaError as e {
    EscribirSP(dir, "resultado", e.Message)
    ExitApp(1)
} catch Error {
    EscribirSP(dir, "resultado", "error-infraestructura")
    ExitApp(2)
}
