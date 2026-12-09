#Requires AutoHotkey v2.0 64-bit

; Sólo para el RichEdit20W sintético con identidad exacta y ya autorizado.
class LectorWmTextoDP {
    static Limite := 64000 ; unidades UTF-16, deliberadamente conservador

    Leer(destino, fin) {
        ContratoLectura.ValidarDestino(destino)
        ident := IdentidadDP(destino)
        raiz := ident.Resolver()
        control := this.ResolverControl(raiz, destino)
        antes := this.Enviar(control, 0x000E, 0, 0, fin, "longitud-inicial") ; WM_GETTEXTLENGTH
        destinoTexto := LectorWmTextoDP.ReservarTexto(antes)
        capacidad := destinoTexto.Size // 2
        ident.Comprobar(raiz)
        if this.ResolverControl(raiz, destino) != control
            throw LecturaError("control-wm-cambiado")
        copiado := this.Enviar(control, 0x000D, capacidad, destinoTexto.Ptr, fin, "texto") ; WM_GETTEXT
        ident.Comprobar(raiz)
        if this.ResolverControl(raiz, destino) != control
            throw LecturaError("control-wm-cambiado")
        despues := this.Enviar(control, 0x000E, 0, 0, fin, "longitud-final")
        ident.Comprobar(raiz)
        if ident.Resolver() != raiz || this.ResolverControl(raiz, destino) != control
            throw LecturaError("control-wm-cambiado")
        return LectorWmTextoDP.Integridad(destinoTexto, antes, copiado, despues)
    }

    ResolverControl(raiz, destino) {
        encontrados := [], vistos := 0, errorEnumeracionWmDP := ""
        visita(hwnd, _) {
            vistos += 1
            if vistos > ContratoLectura.MaxControles {
                errorEnumeracionWmDP := "limite-controles"
                return 0
            }
            if !HwndValidoDP(hwnd, destino)
                return 1
            clase := Buffer(256, 0)
            n := DllCall("User32\GetClassNameW", "Ptr", hwnd, "Ptr", clase, "Int", 128, "Int")
            if n < 1 || n >= 127
                return 1
            if StrCompare(StrGet(clase, n, "UTF-16"), "RichEdit20W", true) = 0 {
                if !DllCall("User32\IsWindowUnicode", "Ptr", hwnd, "Int") {
                    errorEnumeracionWmDP := "control-no-unicode"
                    return 0
                }
                encontrados.Push(hwnd)
                if encontrados.Length > 1
                    return 0
            }
            return 1
        }
        cb := CallbackCreate(visita, "Fast", 2)
        try DllCall("User32\EnumChildWindows", "Ptr", raiz, "Ptr", cb, "Ptr", 0, "Int")
        finally CallbackFree(cb)
        if errorEnumeracionWmDP
            throw LecturaError(errorEnumeracionWmDP)
        return ContratoLectura.ExigirUna(encontrados, "RichEdit20W")
    }

    Enviar(hwnd, mensaje, wParam, lParam, fin, fase) {
        ms := Min(400, fin - RelojDP())
        if ms <= 0
            throw LecturaError("tiempo-agotado")
        if mensaje != 0x000E && mensaje != 0x000D
            throw LecturaError("mensaje-no-autorizado")
        valor := 0
        DllCall("Kernel32\SetLastError", "UInt", 0)
        ; SMTO_BLOCK | SMTO_ABORTIFHUNG | SMTO_ERRORONEXIT. Sólo mensajes de
        ; sistema con marshalling automático; el búfer es local al lector.
        ok := DllCall("User32\SendMessageTimeoutW", "Ptr", hwnd, "UInt", mensaje,
            "UPtr", wParam, "Ptr", lParam, "UInt", 0x23, "UInt", ms, "UPtr*", &valor, "Ptr")
        codigo := A_LastError
        if !ok
            throw LecturaError(codigo = 5 ? "wm-denegado" : "wm-sin-respuesta", fase ":" codigo)
        return valor
    }

    static ValidarLongitud(n) {
        if n < 0 || n >= this.Limite
            throw LecturaError("wm-fuera-limite")
    }

    static ReservarTexto(n) {
        this.ValidarLongitud(n)
        ; Terminador más una unidad de testigo. No llamar "buffer" a la
        ; variable local: AutoHotkey no distingue mayúsculas de minúsculas.
        return Buffer(2 * (n + 2), 0xFF)
    }

    static Integridad(destinoTexto, antes, copiado, despues) {
        this.ValidarLongitud(antes)
        if antes != despues || copiado != antes || 2 * (copiado + 1) > destinoTexto.Size
            throw LecturaError("wm-longitud-no-coincide")
        if NumGet(destinoTexto, 2 * copiado, "UShort") != 0
            throw LecturaError("wm-sin-terminador")
        loop copiado
            if NumGet(destinoTexto, 2 * (A_Index - 1), "UShort") = 0
                throw LecturaError("wm-texto-incompleto")
        texto := copiado ? StrGet(destinoTexto, copiado, "UTF-16") : ""
        if StrLen(texto) != copiado
            throw LecturaError("wm-texto-incompleto")
        return texto
    }
}
