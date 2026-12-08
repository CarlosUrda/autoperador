#Requires AutoHotkey v2.0 64-bit
#SingleInstance Off
#Include lector.ahk

if A_Args.Length && A_Args[1] = "--hijo" {
    if A_Args.Length != 2 || !RegExMatch(A_Args[2], "^DP-002-hijo-[0-9]+-[0-9]+$")
        ExitApp(2)
    hijo := Gui(, A_Args[2])
    hijo.OnEvent("Close", (*) => ExitApp(0))
    OnMessage(0x8001, EsperaSintetica)
    hijo.Show("Hide w160 h80")
    SetTimer(() => ExitApp(0), -9000)  ; límite absoluto aun si falla el padre
    Persistent()
    return
}

try {
    repeticiones := A_Args.Length ? Integer(A_Args[1]) : 100
    if A_Args.Length > 1 || repeticiones < 1 || repeticiones > 1000
        throw ValueError("uso: banco.ahk [1..1000 repeticiones]")
    Ejecutar(repeticiones)
    ExitApp(0)
} catch as err {
    FileAppend("FALLO: " err.Message " (" err.What ":" err.Line ")=" err.Extra "`n", "**", "UTF-8-RAW")
    ExitApp(1)
}

EsperaSintetica(*) {
    DllCall("Kernel32\Sleep", "UInt", 750)
    return 17
}

Repetir(texto, cantidad) {
    salida := ""
    loop cantidad
        salida .= texto
    return salida
}

CrearFixture(titulo, unicode, largo, invertir := false) {
    ventana := Gui(, titulo)
    ; La geometría da forma a la GUI, pero nunca interviene en la búsqueda.
    ventana.Add("Text", , "Banco Win32; datos completamente sintéticos")
    if invertir
        ventana.Add("Edit", "w150", "Control irrelevante")
    pestanas := ventana.Add("Tab3", "w340", ["Resumen " unicode, "Detalle " unicode])
    pestanas.Choose(2)
    pestanas.UseTab()
    arbol := ventana.Add("TreeView", "w340 r4")
    raiz := arbol.Add("Raíz " unicode)
    arbol.Add("Hijo " unicode, raiz)
    arbol.Add("Otra " unicode)
    lista := ventana.Add("ListView", "w340 r4", ["Nombre", "Valor"])
    lista.Add(, "Fila " unicode, Repetir("ó漢", 100))
    lista.Add(, "", "Final " unicode)
    rich := ventana.Add("Custom", "ClassRichEdit20W +0x4 w340 h80")
    ; EM_SETTEXTEX, Unicode; el búfer sólo vive dentro del proceso.
    spec := Buffer(8, 0)
    NumPut("UInt", 1200, spec, 4)
    if !BancoWin32.Enviar(rich.Hwnd, 0x461, spec.Ptr, StrPtr(largo), BancoWin32.Reloj()+1000)
        throw Error("fixture-richedit-no-escrito")
    ventana.Show("Hide AutoSize")
    return ventana
}

Igual(valor, esperado, nombre) {
    if Type(valor) = "String" || Type(esperado) = "String" {
        if StrCompare(valor, esperado, true) = 0
            return
    } else if valor = esperado
        return
    if Type(valor) = "String" && Type(esperado) = "String" {
        i := 1
        while i <= Min(StrLen(valor), StrLen(esperado)) && StrCompare(SubStr(valor, i, 1), SubStr(esperado, i, 1), true) = 0
            i += 1
        throw Error(nombre, , Format("UTF16: recibido {} / esperado {}; primera diferencia {}: {} / {}",
            StrLen(valor), StrLen(esperado), i, Ord(SubStr(valor, i, 1) " "), Ord(SubStr(esperado, i, 1) " ")))
    }
    throw Error(nombre, , "resultado-distinto")
}

Excepcion(nombre, funcion, codigo) {
    try funcion.Call()
    catch as caught {
        Igual(caught.Message, codigo, nombre)
        FileAppend("OK " nombre "`n", "*", "UTF-8-RAW")
        return
    }
    throw Error("no-fallo: " nombre)
}

Validar(datos, u, largo) {
    a := datos["SysTreeView32"][1]
    Igual(a.Length, 3, "arbol-cantidad")
    Igual(a[1]["texto"], "Raíz " u, "arbol-raiz")
    Igual(a[2]["texto"], "Hijo " u, "arbol-hijo")
    Igual(a[2]["padre"], 1, "arbol-padre")
    Igual(a[2]["nivel"], 1, "arbol-nivel")
    Igual(a[3]["texto"], "Otra " u, "arbol-hermano")
    Igual(a[3]["padre"], 0, "arbol-hermano-raiz")
    l := datos["SysListView32"][1]
    Igual(l["columnas"], 2, "lista-columnas")
    Igual(l["filas"].Length, 2, "lista-filas")
    Igual(l["filas"][1][1], "Fila " u, "lista-unicode")
    Igual(l["filas"][1][2], Repetir("ó漢", 100), "lista-extensa")
    Igual(l["filas"][2][1], "", "lista-vacio")
    Igual(l["filas"][2][2], "Final " u, "lista-fin")
    tab := datos["SysTabControl32"][1]
    Igual(tab["nombres"].Length, 2, "pestanas-cantidad")
    Igual(tab["nombres"][1], "Resumen " u, "pestana-unicode")
    Igual(tab["nombres"][2], "Detalle " u, "pestana-final")
    Igual(tab["seleccion"], 2, "pestana-activa")
    Igual(datos["RichEdit20W"][1], largo, "rich-integro")
}

Recursos() {
    h := DllCall("Kernel32\GetCurrentProcess", "Ptr")
    tiempos := Buffer(32, 0)
    if !DllCall("Kernel32\GetProcessTimes", "Ptr", h, "Ptr", tiempos.Ptr,
        "Ptr", tiempos.Ptr+8, "Ptr", tiempos.Ptr+16, "Ptr", tiempos.Ptr+24, "Int")
        throw OSError()
    m := Buffer(72, 0)
    NumPut("UInt", m.Size, m)
    if !DllCall("Psapi\GetProcessMemoryInfo", "Ptr", h, "Ptr", m.Ptr, "UInt", m.Size, "Int")
        throw OSError()
    return [(NumGet(tiempos, 16, "UInt64") + NumGet(tiempos, 24, "UInt64")) / 10000,
        NumGet(m, 16, "UPtr"), NumGet(m, 8, "UPtr")]
}

ProbarTimeout() {
    titulo := Format("DP-002-hijo-{}-{}", DllCall("Kernel32\GetCurrentProcessId", "UInt"), BancoWin32.Reloj())
    cmd := Format('"{1}" /ErrorStdOut "{2}" --hijo {3}', A_AhkPath, A_ScriptFullPath, titulo)
    pid := 0
    Run(cmd, , "Hide", &pid)
    hwnd := 0
    try {
        hwnd := WinWait(titulo " ahk_pid " pid, , 5)
        if !hwnd || WinGetTitle("ahk_id " hwnd) != titulo || WinGetPID("ahk_id " hwnd) != pid
            throw Error("hijo-sintetico-no-encontrado")
        Excepcion("lector-no-cruza-procesos", () => BancoWin32.Enviar(hwnd, 0, 0, 0, BancoWin32.Reloj()+1000), "ventana-ajena")
        inicio := BancoWin32.Reloj()
        Excepcion("timeout-ventana-sintetica", () => BancoWin32.Mensaje(hwnd, 0x8001, 0, 0, inicio+60), "tiempo-agotado")
        elapsed := BancoWin32.Reloj() - inicio
        if elapsed >= 750
            throw Error("timeout-no-interrumpio-espera")
        FileAppend("OK timeout observado_ms=" elapsed "`n", "*", "UTF-8-RAW")
        PostMessage(0x10, 0, 0, , "ahk_id " hwnd)
        if ProcessWaitClose(pid, 4)
            throw Error("hijo-no-cerro")
    } finally {
        ; No terminar procesos por un PID potencialmente reutilizado.
        ; El hijo también se autocierra aun si el padre falla.
        if hwnd && WinExist("ahk_id " hwnd " ahk_pid " pid)
            try if WinGetTitle("ahk_id " hwnd) == titulo
                PostMessage(0x10, 0, 0, , "ahk_id " hwnd " ahk_pid " pid)
    }
}

; Control determinista de la respuesta al mensaje; no supone que el
; control nativo reproduzca todas las alternativas en este entorno.
class RespuestaPestanaSintetica extends BancoWin32 {
    static Modo := ""
    static Entrada := ""
    static Alternativo := Buffer(128, 0)
    static Llamadas := 0

    static Enviar(h, msg, w, l, fin) {
        this.Restante(fin)
        if msg = 0x1304
            return 1
        if msg = 0x130B
            return 0
        Igual(msg, 0x133C, "mensaje-pestana")
        this.Llamadas += 1
        switch this.Modo {
            case "sustituido": NumPut("Ptr", this.Alternativo.Ptr, l + 16)
            case "nulo": NumPut("Ptr", 0, l + 16)
            case "fuera": NumPut("Ptr", 1, l + 16)
            case "fallido": return 0
            default:
                capacidad := NumGet(l + 24, "Int")
                destino := NumGet(l + 16, "Ptr")
                StrPut(SubStr(this.Entrada, 1, capacidad - 1), destino, capacidad, "UTF-16")
        }
        return 1
    }
}

ProbarRespuestasPestana(u) {
    s := RespuestaPestanaSintetica
    StrPut("Texto alternativo " u, s.Alternativo, "UTF-16")
    for modo in ["sustituido", "nulo", "fuera"] {
        s.Modo := modo
        s.Llamadas := 0
        Excepcion("tcm-getitem-" modo, () => s.Pestanas(0, s.Reloj()+1000), "pestana-puntero-no-soportado")
        Igual(s.Llamadas, 1, "sin-reintento-de-puntero")
    }
    s.Modo := "fallido"
    Excepcion("tcm-getitem-fallido", () => s.Pestanas(0, s.Reloj()+1000), "lectura-control-fallida")
    s.Modo := "original"
    for entrada in ["", u, Repetir(u, 30)] {
        s.Entrada := entrada
        s.Llamadas := 0
        tab := s.Pestanas(0, s.Reloj()+1000)
        Igual(tab["nombres"][1], entrada, "tcm-getitem-original-integro")
        Igual(tab["seleccion"], 1, "tcm-getitem-original-seleccion")
        if StrLen(entrada) > 64 && s.Llamadas <= 1
            throw Error("falta-crecimiento-del-buffer")
    }
    FileAppend("OK tcm-getitem búfer propio vacío, Unicode y largo`n", "*", "UTF-8-RAW")
}

Ejecutar(repeticiones) {
    DetectHiddenWindows(true)
    ProbarRespuestasPestana("ñ 漢 Ω 😀")
    if !DllCall("Kernel32\LoadLibraryW", "Str", A_WinDir "\System32\riched20.dll", "Ptr")
        throw OSError()
    u := "á é ñ 漢字 Ω 😀 e" Chr(0x0301)
    largo := Repetir("Línea " u "`r", 6000) "⟦fin⟧"
    titulo := "DP-002 fixture " BancoWin32.Reloj()
    ventana := CrearFixture(titulo, u, largo)
    Validar(BancoWin32.Leer(titulo), u, largo)
    FileAppend("OK " StrLen(largo) " unidades UTF-16 y cuatro controles`n", "*", "UTF-8-RAW")
    hwnd := ventana.Hwnd
    ventana.Destroy()
    Excepcion("handle-ventana-cerrada", () => BancoWin32.Propia(hwnd), "ventana-cerrada")
    Excepcion("titulo-ventana-cerrada", () => BancoWin32.Leer(titulo), "ventana-inexistente")
    parcial := Gui(, titulo)
    parcial.Show("Hide")
    Excepcion("control-inexistente", () => BancoWin32.Leer(titulo), "control-inexistente: SysTreeView32")
    segunda := Gui(, titulo)
    segunda.Show("Hide")
    Excepcion("titulo-ambiguo", () => BancoWin32.Leer(titulo), "ventana-ambigua")
    segunda.Destroy()
    parcial.Destroy()
    Excepcion("presupuesto-vencido", () => BancoWin32.Restante(BancoWin32.Reloj()), "tiempo-agotado")
    ventana := CrearFixture(titulo, u, largo, true)
    Validar(BancoWin32.Leer(titulo), u, largo)
    FileAppend("OK detección con controles reordenados`n", "*", "UTF-8-RAW")
    inicio := BancoWin32.Reloj()
    antes := Recursos()
    loop repeticiones
        Validar(BancoWin32.Leer(titulo), u, largo)
    despues := Recursos()
    transcurrido := BancoWin32.Reloj() - inicio
    ventana.Destroy()
    ProbarTimeout()
    FileAppend(Format("MEDICION AHK={} n={} pared_ms={} cpu_ms={:.2f} rss_antes={} rss_despues={} rss_pico={}`n",
        A_AhkVersion, repeticiones, transcurrido, despues[1]-antes[1], antes[2], despues[2], despues[3]), "*", "UTF-8-RAW")
    FileAppend("OK DP-002`n", "*", "UTF-8-RAW")
}
