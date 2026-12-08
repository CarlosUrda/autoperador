#Requires AutoHotkey v2.0 64-bit
#SingleInstance Off
#Warn All, StdOut
#Include ../nucleo/contrato.ahk
#Include datos.ahk

if A_Args.Length != 3 || !RegExMatch(A_Args[1], "^DP-003-\{[0-9A-Fa-f-]{36}\}$")
    ExitApp(2)
try {
    titulo := A_Args[1], modo := A_Args[2], ready := A_Args[3]
    u := UnicodeDP(), largo := MuestraDP()
    if !DllCall("Kernel32\LoadLibraryW", "Str", A_WinDir "\System32\riched20.dll", "Ptr")
        throw OSError()
    gui1 := FixtureDP(titulo, modo, u, largo)
    if modo = "cerrada" || modo = "proceso-cerrado"
        gui1.Destroy()
    if modo = "proceso-cerrado"
        ExitApp(0)
    if modo = "ambigua"
        gui2 := FixtureDP(titulo, "normal", u, largo)
    FileAppend("lista", ready, "UTF-8-RAW")
    SetTimer(() => ExitApp(0), -90000)
    Persistent()
} catch as err {
    try FileAppend("error-fixture: " err.Message, A_Args[3] ".error", "UTF-8-RAW")
    ExitApp(2)
}

FixtureDP(titulo, modo, u, largo) {
    w := Gui(, titulo)
    w.OnEvent("Close", (*) => ExitApp(0))
    w.Add("Text", , "Datos de prueba sintéticos")
    tab := w.Add("Tab3", "w410", ["Resumen " u, "Detalle " u])
    tab.Choose(2)
    tab.UseTab()
    tree := w.Add("TreeView", "w410 r5")
    r := tree.Add("Raíz " u, , "Expand")
    tree.Add("Hijo " u, r)
    tree.Modify(r, "Expand")
    tree.Add("Otra " u)
    list := w.Add("ListView", "w410 r5", ["Nombre", "Valor"])
    list.Add(, "Fila " u, u)
    list.Add(, "", "Final " u)
    if modo = "sin-patron" {
        w.Add("Button", "w410", "Control sin patrón de edición")
    } else if modo != "ausente" {
        rich := w.Add("Custom", "ClassRichEdit20W +0x4 w410 h90")
        spec := Buffer(8, 0)
        NumPut("UInt", 1200, spec, 4)
        if !DllCall("User32\SendMessageW", "Ptr", rich.Hwnd, "UInt", 0x461,
            "Ptr", spec.Ptr, "Ptr", StrPtr(largo), "Ptr")
            throw Error("texto-de-fixture-no-escrito")
    }
    ; Ventanas no activadas; evita interferir con foco y permite al proveedor
    ; materializar controles, a diferencia de ocultar toda la ventana.
    w.Show("NA AutoSize")
    return w
}
