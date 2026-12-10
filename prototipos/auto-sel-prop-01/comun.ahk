#Requires AutoHotkey v2.0 64-bit
#Include %A_ScriptDir%/../dp-003/nucleo/contrato.ahk
#Include %A_ScriptDir%/../dp-003/windows/identidad.ahk

TokenSP(s) {
    if !RegExMatch(s, "D)^[0-9A-Fa-f]{32}$")
        throw LecturaError("token-invalido")
    return s
}

DestinoSP(pid, hilo, creacion, token, clase) =>
    Map("pid", Integer(pid), "hilo", Integer(hilo), "creacion", Integer(creacion),
        "titulo", "AUTO-SEL-PROP-01 " clase " " TokenSP(token))

PartesSP(valor, n) {
    if StrLen(valor) > 1024 || InStr(valor, "`n") || InStr(valor, "`r")
        throw LecturaError("formato-invalido")
    p := StrSplit(valor, "|")
    if p.Length != n
        throw LecturaError("formato-invalido")
    return p
}

EscribirSP(dir, nombre, valor) {
    p := dir "\" nombre
    if FileExist(p) || FileExist(p ".tmp")
        throw LecturaError("canal-reutilizado")
    FileAppend(valor, p ".tmp", "UTF-8-RAW")
    FileMove(p ".tmp", p, false)
}

ObtenerSP(dir, nombre) {
    ruta := dir "\" nombre
    if !FileExist(ruta)
        throw LecturaError("barrera-ausente")
    if FileGetSize(ruta) > 4096
        throw LecturaError("limite-canal")
    return FileRead(ruta, "UTF-8")
}

IgualSP(a, b) => StrCompare(a, b, true) = 0

ResultadoSP(token, seleccion0, detalle0, detalle1, seleccion1) {
    s0 := PartesSP(seleccion0, 4), s1 := PartesSP(seleccion1, 4)
    d := PartesSP(detalle0, 9)
    if !IgualSP(s0[1], token) || !IgualSP(s1[1], token) || !IgualSP(d[1], token)
        throw LecturaError("ejecucion-ajena")
    if !RegExMatch(s0[2], "D)^[1-9][0-9]{0,8}$") || !RegExMatch(s1[2], "D)^[1-9][0-9]{0,8}$")
        || !RegExMatch(d[2], "D)^D[1-9][0-9]{0,8}$") || !RegExMatch(d[3], "D)^[1-9][0-9]{0,8}$")
        throw LecturaError("testigo-no-trazable")
    if !IgualSP(seleccion0, seleccion1)
        throw LecturaError("seleccion-cambiada")
    if !IgualSP(detalle0, detalle1)
        throw LecturaError("detalle-cambiado")
    idAusente := d[5] == "" || s0[4] == "", origenAusente := d[4] == "" || s0[3] == ""
    if idAusente || origenAusente
        throw LecturaError(idAusente && origenAusente ? "id-y-origen-ausentes"
            : idAusente ? "id-ausente" : "origen-ausente")
    if !IgualSP(s0[2], d[3]) || !IgualSP(s0[3], d[4]) || !IgualSP(s0[4], d[5])
        throw LecturaError("dialogo-obsoleto")
    if d[6] == "" || d[7] == "" || d[8] == "" || d[9] == ""
        throw LecturaError("campo-ausente")
    tiempos := StrSplit(d[9], "/")
    if tiempos.Length != 2
        throw LecturaError("formato-tiempo")
    for instante in tiempos
        if !RegExMatch(instante, "D)^2030-01-02T(?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9](?:Z|(?!-00:00)[+-](?:(?:0[0-9]|1[0-3]):[0-5][0-9]|14:00))$")
            throw LecturaError("tiempo-sin-zona-o-invalido")
    return d[4] "|" d[5] "|" d[6] "|" d[7] "|" d[8] "|" d[9]
}
