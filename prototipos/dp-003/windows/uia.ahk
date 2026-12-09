#Requires AutoHotkey v2.0 64-bit

; Interfaces documentadas IUIAutomation*. Índices incluyen los tres slots
; de IUnknown. Ningún mensaje WM_USER ni puntero cruza una frontera de procesos.
class LectorUiaDP {
    static IID := Map(
        10002, "{a94cd8b1-0844-4cd6-9d2d-640537ab39e9}", ; Value
        10005, "{619be086-1f4e-4ee4-bafa-210128738730}", ; ExpandCollapse
        10006, "{414c3cdc-856b-4f5b-8538-3131c6302550}", ; Grid
        10007, "{78f8ef57-66c3-4e09-bd7c-e79b2004894d}", ; GridItem
        10010, "{a8efa66a-0fda-421a-9194-38021f3578ea}", ; SelectionItem
        10014, "{32eba289-3583-42c9-9c59-3b6d9a1e9b6a}") ; Text

    DesdeHwnd(hwnd) {
        try {
            if !this.HasOwnProp("uia")
                this.uia := ComObject("{ff48dba4-60ef-4201-aa87-54103eef594e}", "{30cbe57d-d9d0-452a-ab13-7ac5ac4825ee}")
            raiz := ComValue(13, 0)
            ComCall(6, this.uia, "Ptr", hwnd, "Ptr*", raiz)
            if !raiz.Ptr
                throw LecturaError("uia-sin-raiz")
            return raiz
        } catch OSError as e {
            throw LecturaError("uia-no-disponible", Format("{:08X}", e.Number & 0xFFFFFFFF))
        }
    }

    Leer(destino, selectores) {
        ident := IdentidadDP(destino)
        hwnd := ident.Resolver()
        this.pid := destino["pid"]
        this.total := 0
        raiz := this.DesdeHwnd(hwnd)
        fase := "pid-raiz"
        try {
            this.VerificarPid(raiz)
            fase := "ControlViewWalker"
            this.walker := ComValue(13, 0)
            ComCall(14, this.uia, "Ptr*", this.walker) ; ControlViewWalker
            if !this.walker.Ptr
                throw LecturaError("uia-sin-visor")
            fase := "buscar-controles"
            todos := this.Buscar(raiz, selectores)
            fase := "leer-texto"
            texto := this.Texto(todos["texto"])
            fase := "leer-arbol"
            arbol := this.Arbol(todos["arbol"])
            fase := "leer-tabla"
            tabla := this.Tabla(todos["tabla"])
            fase := "leer-pestanas"
            pestanas := this.Pestanas(todos["pestanas"])
        } catch OSError as e {
            ident.Comprobar(hwnd)
            if (e.Number & 0xFFFFFFFF) = 0x80040201
                throw LecturaError("elemento-no-disponible", "UIA_E_ELEMENTNOTAVAILABLE")
            throw LecturaError("proveedor-uia", fase ":" Format("{:08X}", e.Number & 0xFFFFFFFF))
        }
        ident.Comprobar(hwnd)
        if ident.Resolver() != hwnd
            throw LecturaError("ventana-cambiada")
        return Map("version", ContratoLectura.Version, "backend", "uia", "destino", destino,
            "capacidades", Map("arbol", "ControlView/Name/ExpandCollapse", "tabla", "Grid/Value",
                "pestanas", "ControlView/SelectionItem", "texto", "Text/DocumentRange"),
            "datos", Map("arbol", arbol, "tabla", tabla, "pestanas", pestanas, "texto", texto))
    }

    LeerSoloTabla(destino, clase, id) {
        if !(id is String) || StrLen(id) < 1 || StrLen(id) > 128
            throw LecturaError("selector-tabla-invalido")
        return this.LeerSoloControl(destino, clase, el => this.TablaIdentificada(el, id))
    }

    TablaIdentificada(el, id) {
        if StrCompare(this.Cadena(el, 29), id, true) != 0
            throw LecturaError("identidad-control-no-acreditada")
        return this.Tabla(el)
    }

    LeerSoloControl(destino, clase, lectura) {
        ContratoLectura.ValidarDestino(destino)
        if !(clase is String) || StrLen(clase) < 1 || StrLen(clase) > 128
            throw LecturaError("selector-control-invalido")
        ident := IdentidadDP(destino)
        hwnd := ident.Resolver()
        this.pid := destino["pid"], this.total := 0
        raiz := this.DesdeHwnd(hwnd)
        this.VerificarPid(raiz)
        this.walker := ComValue(13, 0)
        fase := "ControlViewWalker"
        try {
            ComCall(14, this.uia, "Ptr*", this.walker)
            if !this.walker.Ptr
                throw LecturaError("uia-sin-visor")
            fase := "buscar-control-focal"
            el := this.Buscar(raiz, Map("focal", clase))["focal"]
            fase := "leer-control-focal"
            resultado := lectura.Call(el)
        } catch OSError as e {
            ident.Comprobar(hwnd)
            if (e.Number & 0xFFFFFFFF) = 0x80040201
                throw LecturaError("elemento-no-disponible", "UIA_E_ELEMENTNOTAVAILABLE")
            throw LecturaError("proveedor-uia", fase ":" Format("{:08X}", e.Number & 0xFFFFFFFF))
        }
        ident.Comprobar(hwnd)
        if ident.Resolver() != hwnd
            throw LecturaError("ventana-cambiada")
        return resultado
    }

    VerificarPid(el) {
        pid := 0
        hr := ComCall(20, el, "Int*", &pid, "Int") ; CurrentProcessId
        if (hr & 0xFFFFFFFF) = 0x80004001 {
            ; Vía alternativa también documentada: la misma propiedad, sin
            ; valor por defecto. Nunca se relaja el cotejo de identidad.
            v := Buffer(24, 0)
            try {
                alternativo := ComCall(11, el, "Int", 30002, "Int", 1, "Ptr", v.Ptr, "Int")
                if alternativo < 0
                    throw LecturaError("proveedor-pid-no-disponible",
                        "CurrentProcessId=80004001; GetCurrentPropertyValueEx=" Format("{:08X}", alternativo & 0xFFFFFFFF))
                if NumGet(v, 0, "UShort") != 3 ; VT_I4
                    throw LecturaError("proveedor-pid-no-disponible")
                pid := NumGet(v, 8, "Int")
            } finally DllCall("OleAut32\VariantClear", "Ptr", v.Ptr, "HRESULT")
        } else if hr < 0 {
            throw LecturaError("proveedor-pid-no-disponible", Format("{:08X}", hr & 0xFFFFFFFF))
        }
        if pid != this.pid
            throw LecturaError("proveedor-destino-distinto")
    }

    Entero(el, slot) {
        n := 0
        ComCall(slot, el, "Int*", &n)
        return n
    }

    Cadena(el, slot, args*) => this.LeerCadena(el, slot, false, args*)

    LeerCadena(el, slot, estricta, args*) {
        bstr := 0
        args.Push("Ptr*", &bstr)
        try {
            args.Push("Int")
            hr := ComCall(slot, el, args*)
            if hr < 0
                throw LecturaError("proveedor-cadena-no-disponible", Format("slot={};hr={:08X}", slot, hr & 0xFFFFFFFF))
            if !bstr {
                if estricta
                    throw LecturaError("valor-celda-no-disponible")
                return ""
            }
            n := DllCall("OleAut32\SysStringLen", "Ptr", bstr, "UInt")
            if n > ContratoLectura.MaxTexto
                throw LecturaError("limite-texto")
            s := n ? StrGet(bstr, n, "UTF-16") : ""
            if StrLen(s) != n
                throw LecturaError("texto-nul-no-admitido")
            this.total += n
            if this.total > ContratoLectura.MaxTextoTotal
                throw LecturaError("limite-texto-total")
            return s
        } finally {
            if bstr
                DllCall("OleAut32\SysFreeString", "Ptr", bstr)
        }
    }

    Hijos(el) {
        primero := ComValue(13, 0)
        ComCall(4, this.walker, "Ptr", el, "Ptr*", primero)
        hijos := []
        while primero.Ptr {
            this.VerificarPid(primero)
            hijos.Push(primero)
            if hijos.Length > ContratoLectura.MaxElementos
                throw LecturaError("limite-elementos")
            siguiente := ComValue(13, 0)
            ComCall(6, this.walker, "Ptr", primero, "Ptr*", siguiente)
            primero := siguiente
        }
        return hijos
    }

    Buscar(raiz, selectores) {
        encontrados := Map()
        for k, clase in selectores
            encontrados[k] := []
        pendientes := [raiz], n := 0
        while pendientes.Length {
            el := pendientes.Pop()
            n += 1
            if n > ContratoLectura.MaxControles
                throw LecturaError("limite-controles")
            clase := this.Cadena(el, 30) ; CurrentClassName
            for k, candidato in selectores
                if StrCompare(clase, candidato, true) = 0
                    encontrados[k].Push(el)
            for hijo in this.Hijos(el)
                pendientes.Push(hijo)
        }
        for k, candidato in selectores
            encontrados[k] := ContratoLectura.ExigirUna(encontrados[k], candidato)
        return encontrados
    }

    Patron(el, tipo) {
        guid := Buffer(16)
        DllCall("Ole32\CLSIDFromString", "Str", LectorUiaDP.IID[tipo], "Ptr", guid, "HRESULT")
        p := ComValue(13, 0)
        hr := ComCall(14, el, "Int", tipo, "Ptr", guid.Ptr, "Ptr*", p, "Int")
        try ContratoLectura.ComprobarPatron(hr, p.Ptr, tipo)
        catch LecturaError as e {
            if tipo != 10014 && tipo != 10006 && tipo != 10002
                throw e
            ; Diagnóstico únicamente. No se acepta un puntero sin tipar ni
            ; otro patrón como prueba de una interfaz o matriz completa.
            try detalle := this.DiagnosticoPatron(el, tipo, hr, p.Ptr)
            catch
                detalle := tipo "; tipado=" LectorUiaDP.EstadoConsultaPatron(hr, p.Ptr)
            throw LecturaError(e.Message, detalle)
        }
        return p
    }

    static EstadoAnuncioText(hr, vt, valor) {
        if hr < 0
            return "hr:" Format("{:08X}", hr & 0xFFFFFFFF)
        if vt != 11 ; VT_BOOL; no aceptar valor por defecto ni otra VARIANT.
            return "tipo:" vt
        return valor = -1 ? "si" : valor = 0 ? "no" : "invalido"
    }

    static EstadoConsultaPatron(hr, puntero) => Format("{:08X}/{}", hr & 0xFFFFFFFF, puntero ? 1 : 0)

    static PropiedadesDiagnostico(tipo) {
        switch tipo {
            case 10006: return Map("Grid", 30030, "Table", 30038, "MultipleView", 30032,
                "Scroll", 30034, "LegacyIAccessible", 30090)
            case 10002: return Map("Value", 30043, "LegacyIAccessible", 30090)
            case 10014: return Map("Text", 30040)
            default: throw LecturaError("patron-diagnostico-no-admitido", tipo)
        }
    }

    AnuncioPatron(el, propiedad) {
        v := Buffer(24, 0)
        try {
            hp := ComCall(11, el, "Int", propiedad, "Int", 1, "Ptr", v.Ptr, "Int")
            return LectorUiaDP.EstadoAnuncioText(hp, NumGet(v, 0, "UShort"), NumGet(v, 8, "Short"))
        } finally DllCall("OleAut32\VariantClear", "Ptr", v.Ptr, "HRESULT")
    }

    DiagnosticoPatron(el, tipo, hr, tipado) {
        detalle := tipo "; tipado=" LectorUiaDP.EstadoConsultaPatron(hr, tipado)
        ; Consultar el mismo ID sin tipar, sólo para saber si el proveedor
        ; devuelve un objeto; nunca se usa su puntero para obtener datos.
        sinTipo := ComValue(13, 0)
        try {
            hb := ComCall(16, el, "Int", tipo, "Ptr*", sinTipo, "Int")
            detalle .= "; no-tipado=" LectorUiaDP.EstadoConsultaPatron(hb, sinTipo.Ptr)
        }
        for nombre, id in LectorUiaDP.PropiedadesDiagnostico(tipo) {
            estado := "error-consulta"
            try estado := this.AnuncioPatron(el, id)
            detalle .= "; " nombre "=" estado
        }
        ; Sin nombres de ventanas, texto, descripciones de proveedor ni
        ; valores numéricos de punteros. Este bloque no cambia el error.
        try detalle .= "; clase=" this.Cadena(el, 30) "; tipo=" this.Entero(el, 21)
        return detalle
    }

    ; Experimento con el único ListView sintético 2x2. Esta ruta no se usa
    ; como fallback en Tabla() ni convierte un subconjunto en una matriz.
    SondearListaClasica(lista) {
        walkerAnterior := this.walker, this.walker := ComValue(13, 0)
        obs := Map("nodos", 0, "anuncian_griditem", 0, "griditem_tipado", 0,
            "griditem_no_disponible", Map(), "celdas_inequivocas", 0)
        celdas := []
        try {
            ComCall(16, this.uia, "Ptr*", this.walker) ; RawViewWalker
            if !this.walker.Ptr
                throw LecturaError("vista-raw-no-disponible")
            pendientes := this.Hijos(lista)
            while pendientes.Length {
                elemento := pendientes.Pop()
                obs["nodos"] += 1
                if obs["nodos"] > ContratoLectura.MaxControles
                    throw LecturaError("limite-controles")
                for hijo in this.Hijos(elemento)
                    pendientes.Push(hijo)
                if this.AnuncioPatron(elemento, 30029) = "si"
                    obs["anuncian_griditem"] += 1
                guid := Buffer(16)
                DllCall("Ole32\CLSIDFromString", "Str", LectorUiaDP.IID[10007], "Ptr", guid, "HRESULT")
                item := ComValue(13, 0)
                hr := ComCall(14, elemento, "Int", 10007, "Ptr", guid, "Ptr*", item, "Int")
                if !item.Ptr || hr < 0 {
                    k := LectorUiaDP.EstadoConsultaPatron(hr, item.Ptr)
                    obs["griditem_no_disponible"][k] := obs["griditem_no_disponible"].Get(k, 0) + 1
                    continue
                }
                obs["griditem_tipado"] += 1
                matriz := ComValue(13, 0)
                ComCall(3, item, "Ptr*", matriz) ; CurrentContainingGrid
                if !matriz.Ptr
                    throw LecturaError("griditem-sin-matriz")
                this.VerificarPid(matriz)
                igual := 0
                ComCall(3, this.uia, "Ptr", lista, "Ptr", matriz, "Int*", &igual)
                if !igual || this.Entero(item, 6) != 1 || this.Entero(item, 7) != 1
                    throw LecturaError("griditem-matriz-o-extension-no-acreditada")
                f := this.Entero(item, 4), c := this.Entero(item, 5)
                if f < 0 || f >= 2 || c < 0 || c >= 2 || celdas.Length >= 4
                    throw LecturaError("griditem-posicion-incompatible")
                ; Sólo Value tipado, sin Name ni descripción MSAA.
                valor := this.LeerCadena(this.Patron(elemento, 10002), 4, true)
                celdas.Push([f, c, valor])
                obs["celdas_inequivocas"] += 1
            }
        } catch LecturaError as errorSondaDP {
            obs["rechazo"] := errorSondaDP.Message
            obs["detalle"] := String(errorSondaDP.Extra)
            throw LecturaError("lista-clasica-no-acreditada", JsonDP(obs))
        } finally this.walker := walkerAnterior
        try resultado := LectorUiaDP.MatrizSonda2x2(celdas)
        catch LecturaError as errorMatrizDP {
            obs["rechazo"] := errorMatrizDP.Message
            throw LecturaError("lista-clasica-no-acreditada", JsonDP(obs))
        }
        return Map("tabla", resultado, "diagnostico", obs)
    }

    static MatrizSonda2x2(celdas) {
        if !(celdas is Array) || celdas.Length != 4
            throw LecturaError("matriz-incompleta")
        vistos := Map(), filas := [[0, 0], [0, 0]]
        for x in celdas {
            if !(x is Array) || x.Length != 3 || !(x[1] is Integer) || !(x[2] is Integer)
                || !(x[3] is String) || x[1] < 0 || x[1] > 1 || x[2] < 0 || x[2] > 1
                throw LecturaError("celda-invalida")
            k := 2*x[1] + x[2]
            if vistos.Has(k)
                throw LecturaError("coordenada-duplicada")
            vistos[k] := true
            filas[x[1]+1][x[2]+1] := x[3]
        }
        return Map("filas", filas, "columnas", 2)
    }

    Arbol(el) {
        if this.Entero(el, 21) != 50023
            throw LecturaError("tipo-uia-incompatible", "Tree")
        filas := []
        this.Rama(el, 0, 0, filas)
        return filas
    }

    Rama(el, padre, nivel, filas) {
        if nivel > 64
            throw LecturaError("limite-profundidad")
        for hijo in this.Hijos(el) {
            tipo := this.Entero(hijo, 21)
            if tipo != 50024 { ; TreeItem
                if !this.Decoracion(hijo, tipo, nivel = 0 ? "raiz-arbol" : "item-arbol")
                    this.Topologia(nivel = 0 ? "raiz-arbol" : "item-arbol", tipo)
                continue
            }
            estado := this.Entero(this.Patron(hijo, 10005), 5)
            if estado != 1 && estado != 3 ; Expanded | LeafNode
                throw LecturaError("rama-no-accesible", estado)
            filas.Push(Map("padre", padre, "nivel", nivel, "texto", this.Cadena(hijo, 23)))
            if filas.Length > ContratoLectura.MaxElementos
                throw LecturaError("limite-elementos")
            this.Rama(hijo, filas.Length, nivel+1, filas)
        }
    }

    Tabla(el) {
        m := this.Patron(el, 10006)
        nr := this.Entero(m, 4), nc := this.Entero(m, 5)
        if nr < 0 || nc < 1 || nr > ContratoLectura.MaxElementos || nc > 64 || nr*nc > ContratoLectura.MaxElementos
            throw LecturaError("limite-tabla")
        filas := []
        loop nr {
            i := A_Index - 1
            fila := []
            loop nc {
                celda := ComValue(13, 0)
                ComCall(3, m, "Int", i, "Int", A_Index-1, "Ptr*", celda)
                if !celda.Ptr
                    throw LecturaError("celda-no-disponible")
                this.VerificarPid(celda)
                fila.Push(this.LeerCadena(this.Patron(celda, 10002), 4, true))
            }
            filas.Push(fila)
        }
        if nr != this.Entero(m, 4) || nc != this.Entero(m, 5)
            throw LecturaError("tabla-cambiada")
        return Map("columnas", nc, "filas", filas)
    }

    Pestanas(el) {
        if this.Entero(el, 21) != 50018
            throw LecturaError("tipo-uia-incompatible", "Tab")
        nombres := [], seleccion := 0
        for hijo in this.Hijos(el) {
            tipo := this.Entero(hijo, 21)
            if tipo != 50019 { ; TabItem (solo cabeceras directas)
                if !this.Decoracion(hijo, tipo, "pestanas")
                    this.Topologia("pestanas", tipo)
                continue
            }
            nombres.Push(this.Cadena(hijo, 23))
            if this.Entero(this.Patron(hijo, 10010), 6) {
                if seleccion
                    throw LecturaError("seleccion-inconsistente")
                seleccion := nombres.Length
            }
        }
        if !nombres.Length
            this.Topologia("pestanas", "sin-cabeceras")
        return Map("nombres", nombres, "seleccion", seleccion)
    }

    Topologia(contexto, tipo) {
        throw LecturaError("topologia-uia-no-soportada", contexto ":" tipo)
    }

    Decoracion(el, tipo, contexto) {
        ; Se admiten solo auxiliares documentados, no contenido. Inspeccionar
        ; también sus ramas evita esconder datos bajo un tipo auxiliar.
        if (contexto = "raiz-arbol" || contexto = "pestanas") && tipo = 50014 { ; ScrollBar
            if this.Entero(el, 34) ; CurrentIsContentElement
                return false
            for hijo in this.Hijos(el) {
                if this.Entero(hijo, 21) != 50000 || this.Entero(hijo, 34) || this.Hijos(hijo).Length
                    return false
            }
            return true
        }
        ; Imagen / botón de expansión del TreeItem. CheckBox, DataItem, Group
        ; y cualquier otro tipo no se descartan ni siquiera sin marca content.
        return contexto = "item-arbol" && (tipo = 50006 || tipo = 50000)
            && !this.Entero(el, 34) && !this.Hijos(el).Length
    }

    Texto(el) {
        p := this.Patron(el, 10014)
        rango := ComValue(13, 0)
        ComCall(7, p, "Ptr*", rango)
        if !rango.Ptr
            throw LecturaError("texto-no-disponible")
        ; GetText solicita un carácter adicional para detectar el límite;
        ; la longitud se valida en UTF-16 antes de entregar resultado.
        return this.Cadena(rango, 12, "Int", ContratoLectura.MaxTexto+1)
    }
}
