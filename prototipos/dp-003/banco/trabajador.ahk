#Requires AutoHotkey v2.0 64-bit
#SingleInstance Off
#Warn All, StdOut
#Include ../nucleo/contrato.ahk
#Include ../windows/identidad.ahk
#Include ../windows/procesos.ahk
#Include ../windows/uia.ahk
#Include ../windows/wmtexto.ahk
#Include ../windows/tomsonda.ahk
#Include datos.ahk

if A_Args.Length != 8
    ExitApp(2)
out := A_Args[1], inicio := QpcDP(), datos := 0
preWorker := MedirDP()
try {
    modo := A_Args[2], n := Integer(A_Args[3]), fin := Integer(A_Args[8])
    if n < 1 || n > 100 || !RegExMatch(A_Args[7], "^DP-003-\{[0-9A-Fa-f-]{36}\}$")
        throw LecturaError("entrada-invalida")
    destino := Map("pid", Integer(A_Args[4]), "hilo", Integer(A_Args[5]), "creacion", Integer(A_Args[6]), "titulo", A_Args[7])
    if modo = "bloqueo" {
        ; No supone una llamada COM real colgada. Verifica el supervisor con
        ; una espera deliberadamente no cooperativa, sin leer otra aplicación.
        FileAppend("entrado", out ".entrado", "UTF-8-RAW")
        DllCall("Kernel32\Sleep", "UInt", 10000)
        throw LecturaError("trabajador-no-interrumpido")
    }
    selectores := SelectoresDP(modo = "texto-clasico")
    if modo = "sin-patron"
        selectores["texto"] := "Button"
    largo := MuestraDP()
    wm := EsModoWmDP(modo), tom := modo = "tom-clasico"
    backend := tom ? LectorTomSondaDP() : wm ? LectorWmTextoDP() : LectorUiaDP(), pre := MedirDP(), inicioLectura := QpcDP()
    wpf := modo = "grid-wpf" || modo = "grid-wpf-ausente" || modo = "grid-wpf-alterada"
    loop n {
        if RelojDP() >= fin
            throw LecturaError("tiempo-agotado")
        if modo = "arbol-focal" || modo = "arbol-plegado" {
            nodosFocal := backend.LeerSoloControl(destino, "SysTreeView32", el => backend.Arbol(el))
            GoldArbolDP(nodosFocal)
            if modo = "arbol-plegado"
                throw LecturaError("negativo-devolvio-exito")
        } else if modo = "pestanas-focal" || modo = "pestanas-otra-seleccion" {
            tabsFocal := backend.LeerSoloControl(destino, "SysTabControl32", el => backend.Pestanas(el))
            if modo = "pestanas-otra-seleccion"
                GoldPestanasDP(tabsFocal, 1) ; debe diferir sólo la selección
            try GoldPestanasDP(tabsFocal)
            catch LecturaError as errorOraculoTabsDP {
                if modo = "pestanas-otra-seleccion" && errorOraculoTabsDP.Message = "asercion" && errorOraculoTabsDP.Extra = "seleccion"
                    throw LecturaError("pestanas-seleccion-alterada")
                throw errorOraculoTabsDP
            }
            if modo = "pestanas-otra-seleccion"
                throw LecturaError("negativo-devolvio-exito")
        } else if tom {
            historia := backend.Leer(destino)
            marcadorFin := GoldTomDP(historia["texto"], largo)
        } else if wm {
            texto := backend.Leer(destino, fin)
            if modo = "wm-largo" || modo = "wm-destruida" || modo = "wm-bloqueo"
                throw LecturaError("negativo-devolvio-exito")
            if StrCompare(texto, MuestraWmDP(modo), true)
                throw LecturaError("wm-oraculo-no-coincide")
        } else if modo = "texto-clasico" {
            texto := backend.LeerSoloControl(destino, "RichEdit20W", el => backend.Texto(el))
            GoldTextoDP(texto, largo)
        } else if modo = "lista-clasica" {
            lista := backend.LeerSoloControl(destino, "SysListView32", el => backend.SondearListaClasica(el))
            GoldTablaDP(lista["tabla"])
        } else if wpf {
            matriz := backend.LeerSoloTabla(destino, "DataGrid", "DP003-Matriz")
            try GoldTablaDP(matriz)
            catch LecturaError as f {
                if modo = "grid-wpf-alterada" && f.Message = "asercion" && f.Extra = "vacio"
                    throw LecturaError("matriz-alterada-detectada", "vacio")
                throw f
            }
            if modo != "grid-wpf"
                throw LecturaError("negativo-devolvio-exito")
        } else {
            datos := ContratoLectura.Leer(backend, destino, selectores)
            if modo != "normal" && modo != "texto-clasico"
                throw LecturaError("negativo-devolvio-exito")
            GoldDP(datos, largo)
        }
    }
    lectura := QpcDP() - inicioLectura, post := MedirDP()
    resultado := Map("estado", "ok", "modo", modo, "iteraciones", n, "inicio_interno_ms", inicioLectura-inicio,
        "lectura_pared_ms", lectura, "lectura_cpu_ms", post[1]-pre[1], "residente_antes", pre[2],
        "residente_despues", post[2], "pico_residente", post[3])
    if modo = "arbol-focal" {
        resultado["alcance"] := "solo-SysTreeView32"
        resultado["nodos"] := nodosFocal.Length
    } else if modo = "pestanas-focal" {
        resultado["alcance"] := "solo-SysTabControl32"
        resultado["etiquetas"] := tabsFocal["nombres"].Length
        resultado["seleccion"] := tabsFocal["seleccion"]
    } else if tom {
        resultado["alcance"] := "solo-TOM-OBJID_NATIVEOM"
        resultado["longitud_bstr_utf16"] := StrLen(historia["texto"])
        resultado["longitud_historia"] := historia["longitud_historia"]
        resultado["marca_final_tom"] := marcadorFin
    } else if wm {
        resultado["alcance"] := "WM_GETTEXT-plano-UTF16-menos-de-64000"
        resultado["longitud_utf16"] := StrLen(texto)
    } else if modo = "texto-clasico" {
        resultado["alcance"] := "solo-Text/DocumentRange"
        resultado["longitud_utf16"] := StrLen(texto)
    } else if modo = "lista-clasica" {
        resultado["alcance"] := "solo-SysListView32/GridItem/Value"
        resultado["diagnostico"] := lista["diagnostico"]
    } else if wpf {
        resultado["alcance"] := "solo-tabla-Grid/Value"
        resultado["celdas_por_lectura"] := matriz["filas"].Length * matriz["columnas"]
    } else {
        resultado["longitud_utf16"] := StrLen(datos["datos"]["texto"])
        resultado["capacidades"] := datos["capacidades"]
    }
    rc := 0
} catch LecturaError as e {
    resultado := Map("estado", "error", "codigo", e.Message, "detalle", String(e.Extra),
        "trabajador_pared_ms", QpcDP()-inicio)
    rc := 1
} catch as e {
    resultado := Map("estado", "error", "codigo", "error-trabajador", "detalle", e.Message
        " linea=" e.Line " extra=" String(e.Extra), "trabajador_pared_ms", QpcDP()-inicio)
    rc := 2
}
postWorker := MedirDP()
resultado["trabajador_cpu_ms"] := postWorker[1]-preWorker[1]
resultado["trabajador_rss_antes"] := preWorker[2]
resultado["trabajador_rss_despues"] := postWorker[2]
resultado["trabajador_rss_pico"] := postWorker[3]
FileAppend(JsonDP(resultado) "`n", out, "UTF-8-RAW")
if rc
    FileAppend(resultado["codigo"], out ".codigo", "UTF-8-RAW")
ExitApp(rc)
