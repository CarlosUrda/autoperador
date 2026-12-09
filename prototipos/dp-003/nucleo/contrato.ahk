#Requires AutoHotkey v2.0 64-bit

; Contrato candidato v1. El modelo no depende de la GUI de prueba ni de Win32.
class LecturaError extends Error {
    __New(codigo, detalle := "") {
        super.__New(codigo, -1, detalle)
    }
}

class ContratoLectura {
    static Version := 1
    static MaxTitulo := 256
    static MaxControles := 4096
    static MaxElementos := 2048
    static MaxTexto := 262144
    static MaxTextoTotal := 524288

    static Leer(backend, destino, selectores) {
        this.Validar(destino, selectores)
        return backend.Leer(destino, selectores)
    }

    static ValidarDestino(destino) {
        if !(destino is Map)
            throw LecturaError("entrada-invalida")
        for propiedad in ["pid", "hilo", "creacion"]
            if !destino.Has(propiedad) || !(destino[propiedad] is Integer) || destino[propiedad] <= 0
                throw LecturaError("identidad-invalida", propiedad)
        if !destino.Has("titulo") || !(destino["titulo"] is String)
            || StrLen(destino["titulo"]) < 1 || StrLen(destino["titulo"]) > this.MaxTitulo
            throw LecturaError("identidad-invalida", "titulo")
    }

    static Validar(destino, selectores) {
        if !(destino is Map) || !(selectores is Map)
            throw LecturaError("entrada-invalida")
        this.ValidarDestino(destino)
        if selectores.Count != 4
            throw LecturaError("selectores-invalidos")
        vistos := Map()
        vistos.CaseSense := true
        for clave in ["arbol", "tabla", "pestanas", "texto"] {
            if !selectores.Has(clave) || !(selectores[clave] is String)
                || StrLen(selectores[clave]) < 1 || StrLen(selectores[clave]) > 128
                || vistos.Has(selectores[clave])
                throw LecturaError("selectores-invalidos", clave)
            vistos[selectores[clave]] := true
        }
    }

    static ExigirUna(candidatos, identificador) {
        if candidatos.Length = 0
            throw LecturaError("control-ausente", identificador)
        if candidatos.Length != 1
            throw LecturaError("control-ambiguo", identificador)
        return candidatos[1]
    }

    static ComprobarPatron(hr, presente, id) {
        if (hr & 0xFFFFFFFF) = 0x80040204 || (hr >= 0 && !presente)
            throw LecturaError("patron-no-disponible", id)
        if hr < 0
            throw LecturaError("proveedor-uia", Format("{:08X}", hr & 0xFFFFFFFF))
    }

    static ValidarTexto(texto) {
        if StrLen(texto) > this.MaxTexto
            throw LecturaError("limite-texto")
        return texto
    }
}

JsonDP(valor) {
    if valor is Map {
        partes := []
        for k, v in valor
            partes.Push(JsonDP(String(k)) ":" JsonDP(v))
        return "{" UnirDP(partes) "}"
    }
    if valor is Array {
        partes := []
        for v in valor
            partes.Push(JsonDP(v))
        return "[" UnirDP(partes) "]"
    }
    if valor is Integer
        return String(valor)
    if valor is Float
        return Format("{:.3f}", valor)
    if !(valor is String)
        throw LecturaError("serializacion-tipo")
    ; JSON conserva UTF-16 y escapa controles (no deja saltos en la línea).
    s := StrReplace(StrReplace(valor, "\", "\\"), '"', '\"')
    loop 32 {
        n := A_Index - 1
        if n
            s := StrReplace(s, Chr(n), Format("\u{:04X}", n))
    }
    return '"' s '"'
}

UnirDP(partes) {
    salida := ""
    for i, valor in partes
        salida .= (i = 1 ? "" : ",") valor
    return salida
}
