#Requires AutoHotkey v2.0 64-bit

RelojDP() => DllCall("Kernel32\GetTickCount64", "UInt64")

QpcDP() {
    ticks := 0, frecuencia := 0
    if !DllCall("Kernel32\QueryPerformanceCounter", "Int64*", &ticks, "Int")
        || !DllCall("Kernel32\QueryPerformanceFrequency", "Int64*", &frecuencia, "Int")
        throw OSError()
    return ticks * 1000.0 / frecuencia
}

CreacionDP(h) {
    datos := Buffer(32, 0)
    if !DllCall("Kernel32\GetProcessTimes", "Ptr", h, "Ptr", datos.Ptr,
        "Ptr", datos.Ptr+8, "Ptr", datos.Ptr+16, "Ptr", datos.Ptr+24, "Int")
        throw OSError()
    return NumGet(datos, 0, "Int64")
}

HwndValidoDP(hwnd, destino) {
    pid := 0
    hilo := DllCall("User32\GetWindowThreadProcessId", "Ptr", hwnd, "UInt*", &pid, "UInt")
    return hilo = destino["hilo"] && pid = destino["pid"]
}

class IdentidadDP {
    __New(destino) {
        this.h := 0
        this.destino := destino
        ; SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION. Sin acceso a memoria.
        this.h := DllCall("Kernel32\OpenProcess", "UInt", 0x101000, "Int", 0, "UInt", destino["pid"], "Ptr")
        if !this.h
            throw LecturaError(A_LastError = 87 ? "destino-cerrado" : "identidad-no-verificable")
        if CreacionDP(this.h) != destino["creacion"]
            throw LecturaError("identidad-incorrecta", "creacion")
        this.Vivo()
    }

    __Delete() {
        if this.h
            DllCall("Kernel32\CloseHandle", "Ptr", this.h)
    }

    Vivo() {
        estado := DllCall("Kernel32\WaitForSingleObject", "Ptr", this.h, "UInt", 0, "UInt")
        if estado != 258
            throw LecturaError(estado = 0 ? "destino-cerrado" : "identidad-no-verificable")
    }

    Consultar(hwnd, lParam) {
        if !HwndValidoDP(hwnd, this.destino)
            return 1
        ; Unidades UTF-16: máximo admisible + testigo de exceso + NUL.
        ; GetWindowTextW devuelve nMaxCount-1 al truncar. Con el testigo,
        ; ni ese caso ni un título íntegro fuera de límite pueden coincidir.
        maximo := ContratoLectura.MaxTitulo
        capacidad := maximo + 2
        titulo := Buffer(capacidad * 2, 0)
        n := DllCall("User32\GetWindowTextW", "Ptr", hwnd, "Ptr", titulo.Ptr, "Int", capacidad, "Int")
        if n > 0 && n <= maximo && n = StrLen(this.destino["titulo"])
            && StrCompare(StrGet(titulo, n, "UTF-16"), this.destino["titulo"], true) = 0
            this.hallazgos.Push(hwnd)
        return this.hallazgos.Length < 2
    }

    Resolver() {
        this.Vivo()
        this.hallazgos := []
        cb := CallbackCreate(ObjBindMethod(this, "Consultar"), "Fast", 2)
        try DllCall("User32\EnumThreadWindows", "UInt", this.destino["hilo"], "Ptr", cb, "Ptr", 0)
        finally CallbackFree(cb)
        this.Vivo()
        if this.hallazgos.Length != 1
            throw LecturaError(this.hallazgos.Length ? "destino-ambiguo" : "ventana-ausente")
        return this.hallazgos[1]
    }

    Comprobar(hwnd) {
        this.Vivo()
        if !HwndValidoDP(hwnd, this.destino)
            throw LecturaError("ventana-cerrada")
    }
}
