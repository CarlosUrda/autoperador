#Requires AutoHotkey v2.0 64-bit

UnicodeDP() => "á é ñ 漢字 Ω 😀 e" Chr(0x0301)

MuestraDP() {
    u := UnicodeDP(), s := ""
    loop 6000
        s .= "Texto " u "`r`n"
    return s "⟦fin⟧"
}

ProveedorTextoDP(clasico := false) => clasico
    ? Map("dll", "riched20.dll", "clase", "RichEdit20W")
    : Map("dll", "msftedit.dll", "clase", "RICHEDIT50W")

SelectoresDP(clasico := false) => Map("arbol", "SysTreeView32", "tabla", "SysListView32",
    "pestanas", "SysTabControl32", "texto", ProveedorTextoDP(clasico)["clase"])

CanonTextoDP(s) => StrReplace(StrReplace(s, "`r`n", "`n"), "`r", "`n")

AfirmarDP(prueba, codigo) {
    if !prueba
        throw LecturaError("asercion", codigo)
}

CamposGoldDP(objeto, campos, nombre) {
    AfirmarDP(objeto is Map && objeto.Count = campos.Length, nombre "-mapa")
    for campo in campos
        AfirmarDP(objeto.Has(campo), nombre "-" campo)
}

ListaGoldDP(lista, longitud, nombre) {
    AfirmarDP(lista is Array && lista.Length = longitud, nombre "-longitud")
    loop longitud
        AfirmarDP(lista.Has(A_Index), nombre "-hueco")
}

GoldDP(r, largo) {
    AfirmarDP(r is Map && r.Has("datos"), "resultado")
    d := r["datos"]
    CamposGoldDP(d, ["arbol", "tabla", "pestanas", "texto"], "datos")
    GoldArbolDP(d["arbol"])
    GoldTablaDP(d["tabla"])
    GoldPestanasDP(d["pestanas"])
    ; UIA RichEdit puede representar párrafos de otra forma. Normalizar sólo EOL
    ; en la comparación: el resultado conserva literal del proveedor.
    GoldTextoDP(d["texto"], largo)
}

GoldArbolDP(a) {
    u := UnicodeDP()
    ListaGoldDP(a, 3, "nodos")
    for nodo in a {
        CamposGoldDP(nodo, ["padre", "nivel", "texto"], "nodo")
        AfirmarDP(nodo["padre"] is Integer && nodo["nivel"] is Integer && nodo["texto"] is String, "nodo-tipos")
    }
    AfirmarDP(a[1]["padre"] = 0 && a[1]["nivel"] = 0 && a[1]["texto"] == "Raíz " u, "raiz")
    AfirmarDP(a[2]["padre"] = 1 && a[2]["nivel"] = 1 && a[2]["texto"] == "Hijo " u, "hijo")
    AfirmarDP(a[3]["padre"] = 0 && a[3]["nivel"] = 0 && a[3]["texto"] == "Otra " u, "hermano")
}

GoldPestanasDP(p, seleccionEsperada := 2) {
    u := UnicodeDP()
    CamposGoldDP(p, ["nombres", "seleccion"], "pestanas")
    ListaGoldDP(p["nombres"], 2, "nombres")
    AfirmarDP(p["seleccion"] is Integer && p["seleccion"] = seleccionEsperada, "seleccion")
    AfirmarDP(p["nombres"][1] is String && p["nombres"][2] is String
        && p["nombres"][1] == "Resumen " u && p["nombres"][2] == "Detalle " u, "orden-pestanas")
}

GoldTablaDP(t) {
    u := UnicodeDP()
    CamposGoldDP(t, ["columnas", "filas"], "tabla")
    AfirmarDP(t["columnas"] is Integer && t["columnas"] = 2, "dimensiones-tabla")
    ListaGoldDP(t["filas"], 2, "filas")
    for fila in t["filas"] {
        ListaGoldDP(fila, t["columnas"], "celdas")
        for valor in fila
            AfirmarDP(valor is String, "celda-tipo")
    }
    AfirmarDP(t["filas"][1][1] == "Fila " u && t["filas"][1][2] == u, "orden-fila")
    AfirmarDP(t["filas"][2][1] == "" && t["filas"][2][2] == "Final " u, "vacio")
}

GoldTextoDP(texto, largo) => AfirmarDP(texto is String && StrCompare(CanonTextoDP(texto), CanonTextoDP(largo), true) = 0, "texto-integro")

EsModoWmDP(modo) => modo = "wm-vacio" || modo = "wm-unicode" || modo = "wm-frontera"
    || modo = "wm-largo" || modo = "wm-destruida" || modo = "wm-bloqueo"

MuestraWmDP(modo) {
    if modo = "wm-vacio"
        return ""
    if modo = "wm-largo"
        return MuestraDP()
    if modo = "wm-frontera" {
        fin := UnicodeDP() "⟦fin⟧"
        return StrReplace(Format("{:" (63999-StrLen(fin)) "}", ""), " ", "x") fin
    }
    return "Inicio " UnicodeDP() "`r`n`r`nÚltima línea " UnicodeDP()
}


GoldTomDP(texto, esperado) {
    ; Sólo equivalencias de marca de párrafo según TOM. La muestra acaba en
    ; un testigo no separador: aceptar, como mucho, la marca final de historia.
    canonTom(v) => CanonTextoDP(StrReplace(v, Chr(0x2029), "`n"))
    observado := canonTom(texto), objetivo := canonTom(esperado)
    if StrCompare(observado, objetivo, true) = 0
        return 0
    if StrCompare(observado, objetivo "`n", true) = 0
        return 1
    throw LecturaError("tom-oraculo-no-coincide",
        "unidades_observadas=" StrLen(observado) "; unidades_esperadas=" StrLen(objetivo))
}
