#Requires AutoHotkey v2.0 64-bit

UnicodeDP() => "á é ñ 漢字 Ω 😀 e" Chr(0x0301)

MuestraDP() {
    u := UnicodeDP(), s := ""
    loop 6000
        s .= "Texto " u "`r`n"
    return s "⟦fin⟧"
}

SelectoresDP() => Map("arbol", "SysTreeView32", "tabla", "SysListView32",
    "pestanas", "SysTabControl32", "texto", "RichEdit20W")

AfirmarDP(prueba, codigo) {
    if !prueba
        throw LecturaError("asercion", codigo)
}

GoldDP(r, largo) {
    u := UnicodeDP(), d := r["datos"], a := d["arbol"]
    AfirmarDP(a.Length = 3, "nodos")
    AfirmarDP(a[1]["padre"] = 0 && a[1]["nivel"] = 0 && a[1]["texto"] == "Raíz " u, "raiz")
    AfirmarDP(a[2]["padre"] = 1 && a[2]["nivel"] = 1 && a[2]["texto"] == "Hijo " u, "hijo")
    AfirmarDP(a[3]["padre"] = 0 && a[3]["texto"] == "Otra " u, "hermano")
    t := d["tabla"]
    AfirmarDP(t["columnas"] = 2 && t["filas"].Length = 2, "dimensiones-tabla")
    AfirmarDP(t["filas"][1][1] == "Fila " u && t["filas"][1][2] == u, "orden-fila")
    AfirmarDP(t["filas"][2][1] == "" && t["filas"][2][2] == "Final " u, "vacio")
    p := d["pestanas"]
    AfirmarDP(p["nombres"].Length = 2 && p["seleccion"] = 2, "seleccion")
    AfirmarDP(p["nombres"][1] == "Resumen " u && p["nombres"][2] == "Detalle " u, "orden-pestanas")
    ; UIA RichEdit puede representar párrafos de otra forma. Normalizar sólo EOL
    ; en la comparación: el resultado conserva literal del proveedor.
    canon(s) => StrReplace(StrReplace(s, "`r`n", "`n"), "`r", "`n")
    AfirmarDP(StrCompare(canon(d["texto"]), canon(largo), true) = 0, "texto-integro")
}
