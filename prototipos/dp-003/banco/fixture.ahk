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
    if modo = "arbol-focal" || modo = "arbol-plegado" {
        AgregarArbolFocalDP(w, u, modo = "arbol-plegado", true)
        w.Show("NA AutoSize")
        return w
    }
    if modo = "pestanas-focal" || modo = "pestanas-otra-seleccion" {
        AgregarPestanasFocalDP(w, u, modo = "pestanas-otra-seleccion" ? 1 : 2, true)
        w.Show("NA AutoSize")
        return w
    }
    AgregarPestanasFocalDP(w, u, 2)
    AgregarArbolFocalDP(w, u)
    list := w.Add("ListView", "Report w410 r5", ["Nombre", "Valor"])
    list.Add(, "Fila " u, u)
    list.Add(, "", "Final " u)
    ; Acreditación interna del fixture. No se envían mensajes a otro proceso.
    estiloTabla := DllCall("User32\GetWindowLongPtrW", "Ptr", list.Hwnd, "Int", -16, "Ptr")
    if (estiloTabla & 0x3) != 0x1 || list.GetCount() != 2 || list.GetCount("Column") != 2
        throw Error("tabla-local-no-esta-en-modo-informe-o-dimensiones")
    if list.GetText(1, 1) !== "Fila " u || list.GetText(1, 2) !== u
        || list.GetText(2, 1) !== "" || list.GetText(2, 2) !== "Final " u
        throw Error("tabla-local-no-integra")
    if modo = "sin-patron" {
        w.Add("Button", "w410", "Control sin patrón de edición")
    } else if modo != "ausente" {
        proveedor := ProveedorTextoDP(modo = "texto-clasico")
        ; Mantener la DLL cargada mientras viva el fixture. No buscar bibliotecas
        ; en el proyecto ni en el PATH. Seleccionar explícitamente la clase.
        if !DllCall("Kernel32\LoadLibraryExW", "Str", proveedor["dll"], "Ptr", 0, "UInt", 0x800, "Ptr")
            throw Error("dll-sintetica-no-cargada: " proveedor["dll"],, A_LastError)
        rich := w.Add("Custom", "Class" proveedor["clase"] " +0x4 w410 h90")
        clase := Buffer(256, 0)
        if !DllCall("User32\GetClassNameW", "Ptr", rich.Hwnd, "Ptr", clase, "Int", 128, "Int")
            || StrCompare(StrGet(clase, "UTF-16"), proveedor["clase"], false)
            || !DllCall("User32\IsWindowUnicode", "Ptr", rich.Hwnd, "Int")
            throw Error("clase-unicode-del-fixture-no-acreditada")
        spec := Buffer(8, 0)
        NumPut("UInt", 1200, spec, 4)
        if !DllCall("User32\SendMessageW", "Ptr", rich.Hwnd, "UInt", 0x461,
            "Ptr", spec.Ptr, "Ptr", StrPtr(largo), "Ptr")
            throw Error("texto-de-fixture-no-escrito")
        ; Asegurar que el fixture realmente contiene el texto, antes de UIA.
        ; EM_GETTEXTEX usa punteros sólo DENTRO del proceso propietario.
        texto := Buffer(2 * (StrLen(largo) + 2), 0)
        consulta := Buffer(32, 0) ; GETTEXTEX x64, sin carácter alternativo
        NumPut("UInt", texto.Size, "UInt", 1, "UInt", 1200, consulta)
        n := DllCall("User32\SendMessageW", "Ptr", rich.Hwnd, "UInt", 0x45E,
            "Ptr", consulta.Ptr, "Ptr", texto.Ptr, "Ptr")
        if n < 1 || n > StrLen(largo)+1 || StrCompare(
            CanonTextoDP(StrGet(texto, n, "UTF-16")), CanonTextoDP(largo), true)
            throw Error("texto-local-del-fixture-no-integro")
    }
    ; Ventanas no activadas; evita interferir con foco y permite al proveedor
    ; materializar controles, a diferencia de ocultar toda la ventana.
    w.Show("NA AutoSize")
    return w
}


AgregarArbolFocalDP(w, u, plegado := false, comprobar := false) {
    controlArbol := w.Add("TreeView", "w410 r5")
    raizArbol := plegado ? controlArbol.Add("Raíz " u) : controlArbol.Add("Raíz " u, , "Expand")
    controlArbol.Add("Hijo " u, raizArbol)
    controlArbol.Modify(raizArbol, plegado ? "-Expand" : "Expand")
    controlArbol.Add("Otra " u)
    if comprobar {
        ; TVM_GETITEMSTATE con TVIS_EXPANDED, sólo en el proceso dueño.
        estado := DllCall("User32\SendMessageW", "Ptr", controlArbol.Hwnd,
            "UInt", 0x1127, "Ptr", raizArbol, "Ptr", 0x20, "Ptr")
        if ((estado & 0x20) != 0) = plegado
            throw Error("fixture-estado-rama-no-acreditado")
    }
}

AgregarPestanasFocalDP(w, u, seleccion, comprobar := false) {
    controlTab := w.Add("Tab3", "w410", ["Resumen " u, "Detalle " u])
    controlTab.Choose(seleccion)
    if comprobar && controlTab.Value != seleccion
        throw Error("fixture-seleccion-pestana-no-acreditada")
    controlTab.UseTab()
}
