#Requires AutoHotkey v2.0 64-bit

; OBJID_NATIVEOM del único control sintético. No hay vías alternativas.
class LectorTomSondaDP {
    Leer(destino) {
        ContratoLectura.ValidarDestino(destino)
        ident := IdentidadDP(destino)
        raiz := ident.Resolver()
        resuelve := LectorWmTextoDP()
        control := resuelve.ResolverControl(raiz, destino)

        nativo := ComValue(13, 0)
        idDispatch := this.Guid("{00020400-0000-0000-C000-000000000046}")
        hr := DllCall("Oleacc\AccessibleObjectFromWindow", "Ptr", control, "UInt", 0xFFFFFFF0,
            "Ptr", idDispatch.Ptr, "Ptr*", nativo, "Int") ; OBJID_NATIVEOM
        LectorTomSondaDP.ExigirInterfaz("tom-nativeom-no-disponible", hr, nativo.Ptr)

        documento := ComValue(13, 0)
        idTom := this.Guid("{8CC497C0-A1DF-11CE-8098-00AA0047BE5D}")
        hr := ComCall(0, nativo, "Ptr", idTom.Ptr, "Ptr*", documento, "Int")
        LectorTomSondaDP.ExigirInterfaz("tom-documento-no-disponible", hr, documento.Ptr)
        this.Revalidar(ident, resuelve, raiz, control, destino)

        faseTomDP := "Range-inicio"
        try {
            inicio := ComValue(13, 0)
            ComCall(24, documento, "Int", 0, "Int", 0, "Ptr*", inicio)
            if !inicio.Ptr
                throw LecturaError("tom-rango-nulo")
            faseTomDP := "GetStoryLength"
            longitud := this.Entero(inicio, 22)
            if longitud < 1 || longitud > ContratoLectura.MaxTexto
                throw LecturaError("tom-longitud-no-admitida", longitud)

            faseTomDP := "Range-documento"
            rango := ComValue(13, 0)
            ComCall(24, documento, "Int", 0, "Int", longitud, "Ptr*", rango)
            if !rango.Ptr
                throw LecturaError("tom-rango-nulo")
            if this.Entero(rango, 14) != 0 || this.Entero(rango, 16) != longitud
                throw LecturaError("tom-rango-no-abarca-documento")
            this.Revalidar(ident, resuelve, raiz, control, destino)
            faseTomDP := "GetText"
            texto := this.LeerBstr(rango)
            if this.Entero(rango, 22) != longitud || this.Entero(rango, 14) != 0
                || this.Entero(rango, 16) != longitud
                throw LecturaError("tom-rango-cambiado")
        } catch OSError as errorComTomDP {
            throw LecturaError("tom-proveedor-error", faseTomDP ":" Format("{:08X}", errorComTomDP.Number & 0xFFFFFFFF))
        }
        this.Revalidar(ident, resuelve, raiz, control, destino)
        return Map("texto", texto, "longitud_historia", longitud)
    }

    Revalidar(ident, resuelve, raiz, control, destino) {
        ident.Comprobar(raiz)
        if ident.Resolver() != raiz || resuelve.ResolverControl(raiz, destino) != control
            throw LecturaError("control-tom-cambiado")
    }

    Guid(s) {
        id := Buffer(16, 0)
        DllCall("Ole32\CLSIDFromString", "Str", s, "Ptr", id.Ptr, "HRESULT")
        return id
    }

    Entero(el, slot) {
        n := 0
        ComCall(slot, el, "Int*", &n)
        return n
    }

    LeerBstr(rango) {
        bstr := 0
        try {
            ComCall(7, rango, "Ptr*", &bstr)
            if !bstr
                throw LecturaError("tom-texto-ausente")
            n := DllCall("OleAut32\SysStringLen", "Ptr", bstr, "UInt")
            if !n || n > ContratoLectura.MaxTexto
                throw LecturaError("tom-longitud-no-admitida", n)
            loop n
                if NumGet(bstr, 2 * (A_Index - 1), "UShort") = 0
                    throw LecturaError("tom-nul-interior")
            s := StrGet(bstr, n, "UTF-16")
            if StrLen(s) != n
                throw LecturaError("tom-texto-incompleto")
            return s
        } finally {
            if bstr
                DllCall("OleAut32\SysFreeString", "Ptr", bstr)
        }
    }

    static ExigirInterfaz(codigo, hr, puntero) {
        if hr != 0 || !puntero
            throw LecturaError(codigo, Format("HRESULT={:08X}; objeto={}", hr & 0xFFFFFFFF, puntero ? 1 : 0))
    }
}
