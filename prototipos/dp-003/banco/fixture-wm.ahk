#Requires AutoHotkey v2.0 64-bit
#SingleInstance Off
#Warn All, StdOut
#Include ../nucleo/contrato.ahk
#Include datos.ahk

if A_Args.Length != 3 || !RegExMatch(A_Args[1], "^DP-003-\{[0-9A-Fa-f-]{36}\}$") || !EsModoWmDP(A_Args[2])
    ExitApp(2)
try {
    modo := A_Args[2], listo := A_Args[3]
    if !DllCall("Kernel32\LoadLibraryExW", "Str", "riched20.dll", "Ptr", 0, "UInt", 0x800, "Ptr")
        throw Error("dll-no-disponible")
    guiWm := Gui(, A_Args[1])
    richWm := guiWm.Add("Custom", "ClassRichEdit20W +0x4 w410 h90")
    muestra := MuestraWmDP(modo)
    if StrLen(muestra) {
        set := Buffer(8, 0)
        NumPut("UInt", 1200, set, 4)
        if !DllCall("User32\SendMessageW", "Ptr", richWm.Hwnd, "UInt", 0x461,
            "Ptr", set.Ptr, "Ptr", StrPtr(muestra), "Ptr")
            throw Error("fixture-wm-no-escrito")
    }
    ; Oráculo independiente del canal probado: EM_GETTEXTEX con punteros
    ; confinados al proceso dueño del control, incluido el caso vacío.
    c := Buffer(32, 0), tmp := Buffer(2 * (StrLen(muestra) + 2), 0xFF)
    NumPut("UInt", tmp.Size, "UInt", 1, "UInt", 1200, c)
    n := DllCall("User32\SendMessageW", "Ptr", richWm.Hwnd, "UInt", 0x45E, "Ptr", c.Ptr, "Ptr", tmp.Ptr, "Ptr")
    if n != StrLen(muestra) || NumGet(tmp, 2*n, "UShort") != 0
        || StrCompare(n ? StrGet(tmp, n, "UTF-16") : "", muestra, true)
        throw Error("fixture-wm-oraculo-local-no-coincide")
    guiWm.Show("NA AutoSize")
    if modo = "wm-destruida"
        guiWm.Destroy()
    FileAppend("lista", listo, "UTF-8-RAW")
    if modo = "wm-bloqueo" {
        ; No bombea mensajes durante el intento del lector. Hijo sintético
        ; propio, acotado y limpiado por el supervisor.
        DllCall("Kernel32\Sleep", "UInt", 10000)
        ExitApp(0)
    }
    SetTimer(() => ExitApp(0), -90000)
    Persistent()
} catch as errorFixtureWmDP {
    try FileAppend("fixture-wm-fallo: " errorFixtureWmDP.Message, A_Args[3] ".error", "UTF-8-RAW")
    ExitApp(2)
}
