#Requires AutoHotkey v2.0 64-bit

; DP003-ID-01: se usan ventanas Win32 nuevas del propio proceso de ensayo.
; DP003-TREE-01: se invocan las proyecciones REALES de Uia con propiedades,
; hijos y patrones de un proveedor modelado. No se habla con UIA nativa.
RegresionesDP() {
    casos := [
        ["titulo-256-exacto", () => CasoTituloDP("exacto")],
        ["titulo-257-no-es-prefijo", () => CasoTituloDP("exceso")],
        ["titulo-mayor-truncado-no-es-prefijo", () => CasoTituloDP("truncado")],
        ["titulo-exacto-y-largo-no-son-ambiguos", () => CasoTituloDP("mixto")],
        ["titulo-dos-exactos-si-son-ambiguos", () => CasoTituloDP("ambiguo")],
        ["arbol-vacio-real", () => CasoTopologiaDP("arbol-vacio")],
        ["arbol-item-con-decoracion", () => CasoTopologiaDP("arbol-valido")],
        ["arbol-item-y-dataitem", () => CasoTopologiaDP("arbol-mixto")],
        ["arbol-solo-dataitem", () => CasoTopologiaDP("arbol-data")],
        ["arbol-dataitem-anidado", () => CasoTopologiaDP("arbol-anidado")],
        ["arbol-decoracion-con-contenido", () => CasoTopologiaDP("arbol-decoracion-contenido")],
        ["arbol-decoracion-con-hijo-de-datos", () => CasoTopologiaDP("arbol-decoracion-hijo")],
        ["pestanas-navegacion-sin-contenido", () => CasoTopologiaDP("tab-valido")],
        ["pestanas-grupo-no-se-omite", () => CasoTopologiaDP("tab-grupo")],
        ["pestanas-vacias-no-certifican", () => CasoTopologiaDP("tab-vacio")],
        ["gold-tercer-nivel", () => CasoGoldDP("nivel")],
        ["gold-celda-extra", () => CasoGoldDP("sobrante")],
        ["gold-celda-faltante", () => CasoGoldDP("faltante")],
        ["gold-estructura-extra", () => CasoGoldDP("estructura")],
        ["gold-tipo-celda", () => CasoGoldDP("tipo")],
        ["gold-estructura-valida", () => CasoGoldDP("valido")],
        ["texto-fixture-msftedit-exacto", () => AfirmarDP(ProveedorTextoDP()["dll"] == "msftedit.dll"
            && SelectoresDP()["texto"] == "RICHEDIT50W", "proveedor-normal")],
        ["texto-clasico-solo-explicito", () => AfirmarDP(ProveedorTextoDP(true)["dll"] == "riched20.dll"
            && SelectoresDP(true)["texto"] == "RichEdit20W", "proveedor-clasico")],
        ["texto-anuncio-variante-booleana", () => AfirmarDP(LectorUiaDP.EstadoAnuncioText(0, 11, -1) == "si"
            && LectorUiaDP.EstadoAnuncioText(0, 11, 0) == "no"
            && LectorUiaDP.EstadoAnuncioText(0, 11, 1) == "invalido", "variante-booleana")],
        ["texto-anuncio-ausente-o-error", () => AfirmarDP(LectorUiaDP.EstadoAnuncioText(0, 13, -1) == "tipo:13"
            && LectorUiaDP.EstadoAnuncioText(-2147467263, 11, -1) == "hr:80004001", "diagnostico-ausente-o-error")],
        ["grid-diagnostico-diferencia-hresult-y-puntero", () => CasoDiagnosticoGridDP()],
        ["grid-ausente-aunque-se-anuncie", () => EsperarErrorDP("patron-no-disponible",
            () => ContratoLectura.ComprobarPatron(0, 0, 10006))],
        ["grid-no-admite-puntero-en-error", () => EsperarErrorDP("proveedor-uia",
            () => ContratoLectura.ComprobarPatron(-2147467262, 1, 10006))],
        ["grid-wpf-oraculo-blanco-explicito", () => CasoMatrizWpfDP("valida")],
        ["grid-wpf-oraculo-blanco-alterado", () => CasoMatrizWpfDP("alterada")],
        ["grid-wpf-oraculo-rechaza-celda-omitida", () => CasoMatrizWpfDP("omitida")],
        ["lista-clasica-posiciones-no-orden-de-visita", () => CasoSondaListaDP("valida")],
        ["lista-clasica-coordenada-repetida", () => CasoSondaListaDP("duplicada")],
        ["lista-clasica-celda-omitida", () => CasoSondaListaDP("omitida")],
        ["lista-clasica-indice-no-valido", () => CasoSondaListaDP("fuera")],
        ["texto-clasico-oraculo-completo", () => GoldTextoDP(StrReplace(MuestraDP(), "`r`n", "`r"), MuestraDP())],
        ["texto-clasico-oraculo-rechaza-prefijo", () => EsperarErrorDP("asercion",
            () => GoldTextoDP(SubStr(MuestraDP(), 1, -3), MuestraDP()))]]
    fallos := 0
    for caso in casos {
        try {
            caso[2].Call()
            FileAppend(JsonDP(Map("estado", "ok", "regresion", caso[1])) "`n", "*", "UTF-8-RAW")
        } catch as errorCaso {
            fallos += 1
            FileAppend(JsonDP(Map("estado", "fallo", "regresion", caso[1], "codigo", errorCaso.Message,
                "detalle", String(errorCaso.Extra))) "`n", "**", "UTF-8-RAW")
        }
    }
    if fallos
        throw LecturaError("regresiones-no-superadas", fallos)
    FileAppend(JsonDP(Map("estado", "ok", "prueba", "regresiones-focales", "controles", casos.Length)) "`n", "*", "UTF-8-RAW")
}

CasoTituloDP(modo) {
    ; Incluye un carácter no BMP: el contrato cuenta unidades UTF-16.
    prefijo := "DP-003-regresión-😀 "
    titulo := prefijo StrReplace(Format("{:" (256-StrLen(prefijo)) "}", ""), " ", "u")
    AfirmarDP(StrLen(titulo) = 256, "longitud-titulo")
    destino := Map("pid", DllCall("Kernel32\GetCurrentProcessId", "UInt"),
        "hilo", DllCall("Kernel32\GetCurrentThreadId", "UInt"),
        "creacion", CreacionDP(DllCall("Kernel32\GetCurrentProcess", "Ptr")), "titulo", titulo)
    ventanas := []
    try {
        nombres := modo = "exacto" ? [titulo] : modo = "exceso" ? [titulo "x"] :
            modo = "truncado" ? [titulo "xy"] : modo = "mixto" ? [titulo "x", titulo] : [titulo, titulo]
        for nombre in nombres {
            w := Gui(, nombre)
            ventanas.Push(w)
            w.Show("Hide w160 h40")
        }
        id := IdentidadDP(destino)
        if modo = "exacto" || modo = "mixto"
            AfirmarDP(id.Resolver() = ventanas[-1].Hwnd, "hwnd-exacto")
        else
            EsperarErrorDP(modo = "ambiguo" ? "destino-ambiguo" : "ventana-ausente",
                () => id.Resolver())
    } finally {
        for ventana in ventanas
            ventana.Destroy()
    }
}

class ProveedorModeladoDP extends LectorUiaDP {
    Hijos(el) => el["hijos"]
    Entero(el, slot) {
        switch slot {
            case 5: return el["expansion"]
            case 6: return el["seleccion"]
            case 21: return el["tipo"]
            case 34: return el["contenido"]
            default: throw LecturaError("propiedad-no-modelada", slot)
        }
    }
    Cadena(el, slot, args*) => el["nombre"]
    Patron(el, tipo) => el
}

NodoDP(tipo, anidados := [], nombre := "", contenido := 1, expansion := 3, seleccion := 0)
    => Map("tipo", tipo, "hijos", anidados, "nombre", nombre, "contenido", contenido,
        "expansion", expansion, "seleccion", seleccion)

CasoTopologiaDP(modo) {
    modelo := ProveedorModeladoDP()
    data := NodoDP(50029, , "No se puede perder")
    imagen := NodoDP(50006, , "", 0)
    hoja := NodoDP(50024, [imagen], "Visible")
    controlDesplazar := NodoDP(50014, [NodoDP(50000, , "", 0)], "", 0)
    tab := NodoDP(50019, , "Pestaña", 1, 3, 1)
    switch modo {
        case "arbol-vacio":
            AfirmarDP(modelo.Arbol(NodoDP(50023)).Length = 0, "arbol-legitimamente-vacio")
        case "arbol-valido":
            d := modelo.Arbol(NodoDP(50023, [hoja, controlDesplazar]))
            AfirmarDP(d.Length = 1 && d[1]["texto"] == "Visible", "solo-hoja")
        case "arbol-mixto":
            EsperarErrorDP("topologia-uia-no-soportada", () => modelo.Arbol(NodoDP(50023, [hoja, data])))
        case "arbol-data":
            EsperarErrorDP("topologia-uia-no-soportada", () => modelo.Arbol(NodoDP(50023, [data])))
        case "arbol-anidado":
            EsperarErrorDP("topologia-uia-no-soportada",
                () => modelo.Arbol(NodoDP(50023, [NodoDP(50024, [data], "Padre", 1, 1)])))
        case "arbol-decoracion-contenido":
            EsperarErrorDP("topologia-uia-no-soportada",
                () => modelo.Arbol(NodoDP(50023, [NodoDP(50024, [NodoDP(50006)], "Hoja")])))
        case "arbol-decoracion-hijo":
            EsperarErrorDP("topologia-uia-no-soportada",
                () => modelo.Arbol(NodoDP(50023, [NodoDP(50014, [data], "", 0)])))
        case "tab-valido":
            d := modelo.Pestanas(NodoDP(50018, [tab, controlDesplazar]))
            AfirmarDP(d["nombres"].Length = 1 && d["nombres"][1] == "Pestaña" && d["seleccion"] = 1, "tab-orden")
        case "tab-grupo":
            grupo := NodoDP(50026, [NodoDP(50019, , "No se puede perder")])
            EsperarErrorDP("topologia-uia-no-soportada", () => modelo.Pestanas(NodoDP(50018, [tab, grupo])))
        case "tab-vacio":
            EsperarErrorDP("topologia-uia-no-soportada", () => modelo.Pestanas(NodoDP(50018, [controlDesplazar])))
    }
}

CasoGoldDP(modo) {
    u := UnicodeDP(), largo := MuestraDP()
    d := Map("arbol", [
        Map("padre", 0, "nivel", 0, "texto", "Raíz " u),
        Map("padre", 1, "nivel", 1, "texto", "Hijo " u),
        Map("padre", 0, "nivel", 0, "texto", "Otra " u)],
        "tabla", Map("columnas", 2, "filas", [["Fila " u, u], ["", "Final " u]]),
        "pestanas", Map("nombres", ["Resumen " u, "Detalle " u], "seleccion", 2), "texto", largo)
    switch modo {
        case "nivel": d["arbol"][3]["nivel"] := 1
        case "sobrante": d["tabla"]["filas"][1].Push("extra")
        case "faltante": d["tabla"]["filas"][2].Pop()
        case "estructura": d["pestanas"]["extra"] := "no pertenece al esquema"
        case "tipo": d["tabla"]["filas"][2][1] := []
        case "valido":
            GoldDP(Map("datos", d), largo)
            return
    }
    EsperarErrorDP("asercion", () => GoldDP(Map("datos", d), largo))
}


CasoDiagnosticoGridDP() {
    d := LectorUiaDP.PropiedadesDiagnostico(10006)
    AfirmarDP(d.Count = 5 && d["Grid"] = 30030 && d["Table"] = 30038
        && d["MultipleView"] = 30032 && d["Scroll"] = 30034
        && d["LegacyIAccessible"] = 30090, "propiedades-grid")
    AfirmarDP(LectorUiaDP.EstadoConsultaPatron(0, 0) == "00000000/0"
        && LectorUiaDP.EstadoConsultaPatron(0, 256) == "00000000/1"
        && LectorUiaDP.EstadoConsultaPatron(-2147220988, 0) == "80040204/0", "estados-consulta")
}


CasoMatrizWpfDP(modo) {
    u := UnicodeDP()
    segunda := modo = "omitida" ? ["Final " u] : [modo = "alterada" ? "no-vacia" : "", "Final " u]
    matriz := Map("columnas", 2, "filas", [["Fila " u, u], segunda])
    if modo = "valida"
        GoldTablaDP(matriz)
    else
        EsperarErrorDP("asercion", () => GoldTablaDP(matriz))
}


CasoSondaListaDP(modo) {
    u := UnicodeDP()
    matriz := [[1, 1, "Final " u], [0, 0, "Fila " u], [1, 0, ""], [0, 1, u]]
    if modo = "valida" {
        GoldTablaDP(LectorUiaDP.MatrizSonda2x2(matriz))
    } else if modo = "duplicada" {
        matriz[4] := [1, 0, u]
        EsperarErrorDP("coordenada-duplicada", () => LectorUiaDP.MatrizSonda2x2(matriz))
    } else if modo = "omitida" {
        matriz.Pop()
        EsperarErrorDP("matriz-incompleta", () => LectorUiaDP.MatrizSonda2x2(matriz))
    } else {
        matriz[4] := [2, 1, u]
        EsperarErrorDP("celda-invalida", () => LectorUiaDP.MatrizSonda2x2(matriz))
    }
}


RegresionesWmDP() {
    b := Buffer(8, 0)
    NumPut("UShort", 65, "UShort", 66, b)
    AfirmarDP(LectorWmTextoDP.Integridad(b, 2, 2, 2) == "AB", "wm-exacto")
    vacio := Buffer(4, 0)
    AfirmarDP(LectorWmTextoDP.Integridad(vacio, 0, 0, 0) == "", "wm-vacio-acreditado")
    EsperarErrorDP("wm-longitud-no-coincide", () => LectorWmTextoDP.Integridad(b, 2, 1, 2))
    EsperarErrorDP("wm-longitud-no-coincide", () => LectorWmTextoDP.Integridad(b, 2, 2, 3))
    NumPut("UShort", 88, b, 4)
    EsperarErrorDP("wm-sin-terminador", () => LectorWmTextoDP.Integridad(b, 2, 2, 2))
    NumPut("UShort", 0, "UShort", 66, "UShort", 0, b)
    EsperarErrorDP("wm-texto-incompleto", () => LectorWmTextoDP.Integridad(b, 2, 2, 2))
    EsperarErrorDP("wm-fuera-limite", () => LectorWmTextoDP.ValidarLongitud(64000))
    AfirmarDP(StrLen(MuestraWmDP("wm-frontera")) = 63999 && StrLen(MuestraWmDP("wm-largo")) > 65536,
        "wm-fronteras")
    FileAppend(JsonDP(Map("estado", "ok", "prueba", "regresiones-wm-texto", "controles", 8)) "`n", "*", "UTF-8-RAW")
}


RegresionReservaWmDP() {
    a := LectorWmTextoDP.ReservarTexto(0)
    z := LectorWmTextoDP.ReservarTexto(63999)
    AfirmarDP(a.Size = 4 && z.Size = 128002
        && NumGet(a, 2, "UShort") = 0xFFFF
        && NumGet(z, z.Size-2, "UShort") = 0xFFFF, "wm-bufer-real-y-testigo")
    EsperarErrorDP("wm-fuera-limite", () => LectorWmTextoDP.ReservarTexto(64000))
    FileAppend(JsonDP(Map("estado", "ok", "prueba", "regresion-reserva-wm", "controles", 2)) "`n", "*", "UTF-8-RAW")
}


RegresionesTomDP() {
    s := MuestraDP()
    AfirmarDP(StrLen(s) > 65536 && GoldTomDP(s, s) = 0, "tom-muestra-larga")
    conMarca := StrReplace(s, "`r`n", Chr(0x2029)) Chr(0x2029)
    AfirmarDP(GoldTomDP(conMarca, s) = 1, "tom-marca-final-documentada")
    EsperarErrorDP("tom-oraculo-no-coincide", () => GoldTomDP(SubStr(s, 1, -3), s))
    EsperarErrorDP("tom-oraculo-no-coincide", () => GoldTomDP(s "`n`n", s))
    EsperarErrorDP("tom-nativeom-no-disponible",
        () => LectorTomSondaDP.ExigirInterfaz("tom-nativeom-no-disponible", 0, 0))
    EsperarErrorDP("tom-documento-no-disponible",
        () => LectorTomSondaDP.ExigirInterfaz("tom-documento-no-disponible", -2147467262, 1))
    FileAppend(JsonDP(Map("estado", "ok", "prueba", "regresiones-tom-clasico", "controles", 6)) "`n", "*", "UTF-8-RAW")
}


RegresionesFocalClasicoDP(arbol) {
    u := UnicodeDP()
    if arbol {
        a := [Map("padre", 0, "nivel", 0, "texto", "Raíz " u),
            Map("padre", 1, "nivel", 1, "texto", "Hijo " u),
            Map("padre", 0, "nivel", 0, "texto", "Otra " u)]
        GoldArbolDP(a)
        a[2]["padre"] := 0
        EsperarErrorDP("asercion", () => GoldArbolDP(a))
        a[2]["padre"] := 1
        a[2]["texto"] := "Hijo " SubStr(u, 1, -1)
        EsperarErrorDP("asercion", () => GoldArbolDP(a))
    } else {
        p := Map("nombres", ["Resumen " u, "Detalle " u], "seleccion", 2)
        GoldPestanasDP(p)
        p["seleccion"] := 1
        EsperarErrorDP("asercion", () => GoldPestanasDP(p))
        p["seleccion"] := 2
        p["nombres"] := ["Detalle " u, "Resumen " u]
        EsperarErrorDP("asercion", () => GoldPestanasDP(p))
    }
    FileAppend(JsonDP(Map("estado", "ok", "prueba", arbol ? "regresiones-arbol-focal" : "regresiones-pestanas-focal",
        "controles", 3)) "`n", "*", "UTF-8-RAW")
}
