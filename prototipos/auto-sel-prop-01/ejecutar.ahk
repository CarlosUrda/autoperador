#Requires AutoHotkey v2.0 64-bit
#SingleInstance Off
#Include %A_ScriptDir%/comun.ahk
#Include %A_ScriptDir%/../dp-003/windows/procesos.ahk

; Rechaza rutas UNC, unidades remotas, segmentos anómalos y todos los reparse points.
; No certifica ausencia de un sincronizador de terceros ni protege frente a otro
; escritor malicioso con los permisos del operador: son precondiciones externas.
LocalSP(ruta, directorio := true) {
    if !RegExMatch(ruta, "D)^[A-Za-z]:\\[^:/]+$") || StrLen(ruta) > 200
        throw LecturaError("ruta-no-local")
    raiz := SubStr(ruta, 1, 3)
    if DllCall("Kernel32\GetDriveTypeW", "Str", raiz, "UInt") != 3
        throw LecturaError("unidad-no-fija")
    actual := SubStr(raiz, 1, 2)
    segmentos := StrSplit(SubStr(ruta, 4), "\")
    for n, segmento in segmentos {
        if segmento == "" || RegExMatch(segmento, "[. ]$") || InStr(segmento, "~")
            throw LecturaError("segmento-no-admitido")
        actual .= "\" segmento
        a := DllCall("Kernel32\GetFileAttributesW", "Str", actual, "UInt")
        if a = 0xFFFFFFFF || (a & 0x400) || ((n < segmentos.Length || directorio) && !(a & 16))
            || (n = segmentos.Length && !directorio && (a & 16))
            throw LecturaError("ruta-sin-custodia")
    }
    return ruta
}

GuidSP() {
    b := Buffer(16), s := Buffer(80)
    if DllCall("Ole32\CoCreateGuid", "Ptr", b.Ptr, "Int") != 0
        throw OSError()
    if !DllCall("Ole32\StringFromGUID2", "Ptr", b.Ptr, "Ptr", s.Ptr, "Int", 40, "Int")
        throw OSError()
    return RegExReplace(StrGet(s, "UTF-16"), "[{}-]")
}

PropiedadSP(h) {
    b := Buffer(52, 0)
    if !DllCall("Kernel32\GetFileInformationByHandle", "Ptr", h, "Ptr", b.Ptr, "Int")
        throw OSError()
    if !(NumGet(b, 0, "UInt") & 16) || (NumGet(b, 0, "UInt") & 0x400)
        throw LecturaError("directorio-no-acreditado")
    return Format("{:08X}:{:08X}:{:08X}", NumGet(b, 28, "UInt"),
        NumGet(b, 44, "UInt"), NumGet(b, 48, "UInt"))
}

class DirectorioPropioSP {
    __New(dir) {
        this.h := 0, this.dir := dir
        if !DllCall("Kernel32\CreateDirectoryW", "Str", dir, "Ptr", 0, "Int")
            throw LecturaError("carpeta-no-exclusiva")
        LocalSP(dir)
        ; DELETE | FILE_READ_ATTRIBUTES, sin FILE_SHARE_DELETE, no seguir reparse.
        h := DllCall("Kernel32\CreateFileW", "Str", dir, "UInt", 0x10080, "UInt", 3, "Ptr", 0,
            "UInt", 3, "UInt", 0x02200000, "Ptr", 0, "Ptr")
        if h = -1
            throw OSError()
        this.h := h, this.id := PropiedadSP(h)
    }
    __Delete() {
        if this.h
            DllCall("Kernel32\CloseHandle", "Ptr", this.h)
    }
    Retirar() {
        LocalSP(this.dir)
        if PropiedadSP(this.h) !== this.id
            throw LecturaError("directorio-cambiado")
        d := Buffer(1, 0)
        NumPut("UChar", 1, d)
        if !DllCall("Kernel32\SetFileInformationByHandle", "Ptr", this.h, "Int", 4,
            "Ptr", d.Ptr, "UInt", d.Size, "Int")
            throw LecturaError("directorio-no-retirado")
        if !DllCall("Kernel32\CloseHandle", "Ptr", this.h, "Int")
            throw OSError()
        this.h := 0
        if DirExist(this.dir)
            throw LecturaError("directorio-no-retirado")
    }
}

EsperarSP(h, dir, marca, hasta) {
    while RelojDP() < hasta {
        if FileExist(dir "\" marca)
            return ObtenerSP(dir, marca) == "1"
        if h.Espera(0)
            return false
        Sleep(5)
    }
    return false
}

LimpiarSP(propio) {
    dir := LocalSP(propio.dir)
    if PropiedadSP(propio.h) !== propio.id
        throw LecturaError("directorio-cambiado")
    for nombre in ["escenario","preparado","leido","avanza","continua","resultado"] {
        for sufijo in ["", ".tmp"] {
            p := dir "\" nombre sufijo
            if FileExist(p) {
                LocalSP(p, false)
                FileDelete(p)
            }
        }
    }
    propio.Retirar() ; no recursivo: ante entradas inesperadas, conservar y fallar
}

MarcaSP(datos) => FileAppend(JsonDP(datos) "`n", "*", "UTF-8-RAW")

CasoSP(n, raiz, globalHasta, esperado) {
    inicio := RelojDP()
    if globalHasta - inicio < 13000
        throw LecturaError("margen-insuficiente")
    token := GuidSP()
    dir := raiz "\" token
    f := 0, l := 0, listo := false
    propio := DirectorioPropioSP(dir)
    try {
        EscribirSP(dir, "escenario", String(n))
        f := HijoDP(A_ScriptDir "\fixture.ahk", dir, token)
        if !EsperarSP(f, dir, "preparado", inicio + 5000)
            throw LecturaError("preparacion-no-confirmada")
        hasta := Min(RelojDP() + 2000, globalHasta - 6000)
        l := HijoDP(A_ScriptDir "\lector.ahk", dir, token, f.pid, f.hilo, f.creacion)
        if !EsperarSP(l, dir, "leido", hasta)
            throw LecturaError("barrera-lector-no-confirmada")
        if n != 8
            EscribirSP(dir, "avanza", "1")
        ms := Max(0, hasta - RelojDP())
        termino := l.Espera(ms)
        if n = 8 {
            if termino || FileExist(dir "\resultado") || f.Espera(0) || RelojDP() < hasta
                throw LecturaError("timeout-no-acreditado")
            l.Detener()
            if !l.Espera(0) || l.Resultado() != 124 || FileExist(dir "\resultado")
                throw LecturaError("timeout-sin-cierre")
            observado := "timeout-controlado"
        } else {
            if !termino || RelojDP() > hasta
                throw LecturaError("timeout-inesperado")
            if l.Resultado() != (n = 1 ? 0 : 1)
                throw LecturaError("salida-inesperada")
            observado := ObtenerSP(dir, "resultado")
        }
        if !IgualSP(observado, esperado)
            throw LecturaError("oraculo-discrepante")
        listo := true
    } finally {
        ; Estos son HANDLEs propios. Aunque falle el cierre de uno, probar el otro.
        try {
            if l
                l.Detener()
        } finally {
            if f
                f.Detener()
        }
        l := 0, f := 0
        LimpiarSP(propio)
    }
    if !listo || RelojDP() >= globalHasta
        throw LecturaError("cierre-no-acreditado-en-plazo")
    MarcaSP(Map("caso", n, "estado", "ok", "causa", n = 1 ? "registro-integro" : observado,
        "ms", RelojDP() - inicio))
}

inicio := RelojDP(), hasta := inicio + 75000, raiz := "", base := "", lote := 0
try {
    if A_Args.Length != 1 || A_Args[1] !== "AUTORIZADO-PARA-ENSAYO-FICTICIO" || A_IsAdmin
        throw LecturaError("falta-operador-no-elevado-y-autorizacion")
    base := LocalSP(EnvGet("LOCALAPPDATA") "\Temp")
    LocalSP(A_ScriptDir), LocalSP(A_AhkPath, false)
    if !RegExMatch(A_AhkVersion, "D)^2\.0\.[0-9]+$")
        throw LecturaError("interprete-fuera-de-alcance")
    if !IgualSP(StrLower(SubStr(A_ScriptDir, 1, StrLen(base) + 1)), StrLower(base "\"))
        throw LecturaError("paquete-fuera-de-temporal")
    for ruta in ["fixture.ahk","lector.ahk","comun.ahk"]
        LocalSP(A_ScriptDir "\" ruta, false)
    deps := LocalSP(SubStr(A_ScriptDir, 1, InStr(A_ScriptDir, "\",, -1)) "dp-003")
    for ruta in ["nucleo\contrato.ahk","windows\identidad.ahk","windows\procesos.ahk","windows\uia.ahk"]
        LocalSP(deps "\" ruta, false)
    prefijo := GuidSP()
    raiz := base "\auto-sp-" prefijo
    lote := DirectorioPropioSP(raiz)
    SetWorkingDir(A_ScriptDir)
    MarcaSP(Map("estado","inicio","interprete",A_AhkVersion,"bits",A_PtrSize*8))
    ; Oráculo independiente: no incluye el fixture y nunca se pasa al lector.
    campos := "SIM-A|F-101|copia|Correcto|SIM-SPEC-01|2030-01-02T01:00:00+01:00/2030-01-02T01:01:00+01:00"
    esperado := ["ok|" campos, "dialogo-obsoleto", "seleccion-cambiada", "seleccion-cambiada",
        "id-y-origen-ausentes", "tiempo-sin-zona-o-invalido", "dialogo-cerrado", "timeout-controlado"]
    for n, valor in esperado
        CasoSP(n, raiz, hasta, valor)
    SetWorkingDir(base)
    lote.Retirar()
    raiz := ""
    if RelojDP() >= hasta
        throw LecturaError("plazo-global")
    MarcaSP(Map("estado","ok","casos",8,"limpieza","confirmada","ms",RelojDP()-inicio))
    ExitApp(0)
} catch Error as e {
    if raiz != "" && lote && DirExist(raiz) {
        try {
            SetWorkingDir(base)
            lote.Retirar()
            raiz := ""
        }
    }
    causa := e is LecturaError ? e.Message : "error-infraestructura"
    MarcaSP(Map("estado","aborto","causa",causa,"limpieza",raiz = "" ? "sin-restos-conocidos" : "no-confirmada"))
    ExitApp(1)
}
