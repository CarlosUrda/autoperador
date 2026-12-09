#Requires AutoHotkey v2.0 64-bit
#SingleInstance Off
#Warn All, StdOut
#Include ../nucleo/contrato.ahk
#Include ../windows/identidad.ahk
#Include ../windows/procesos.ahk
#Include datos.ahk
#Include ../windows/uia.ahk
#Include ../windows/wmtexto.ahk
#Include ../windows/tomsonda.ahk
#Include regresiones.ahk

try {
    modo := A_Args.Length ? A_Args[1] : "integral"
    if A_Args.Length > 1 || !(modo = "integral" || modo = "contrato" || modo = "sonda" || modo = "regresiones" || modo = "texto-clasico" || modo = "grid-wpf" || modo = "lista-clasica" || modo = "wm-texto" || modo = "wm-texto-positivos" || modo = "tom-clasico" || modo = "arbol-focal" || modo = "pestanas-focal")
        throw LecturaError("uso", "ejecutar.ahk [integral|contrato|sonda|regresiones|texto-clasico|grid-wpf|lista-clasica|wm-texto|wm-texto-positivos|tom-clasico|arbol-focal|pestanas-focal]")
    PruebasModeloDP()
    if modo = "regresiones" || modo = "integral"
        RegresionesDP()
    if modo = "arbol-focal" || modo = "pestanas-focal"
        EjecutarFocalClasicoDP(modo)
    if modo = "tom-clasico" {
        RegresionesTomDP()
        EscenarioDP("tom-clasico", "")
    }
    if modo = "wm-texto" || modo = "wm-texto-positivos" {
        if modo = "wm-texto"
            RegresionesWmDP()
        RegresionReservaWmDP()
        fallosWmDP := 0
        escenariosWmDP := [["wm-vacio", ""], ["wm-unicode", ""], ["wm-frontera", ""]]
        if modo = "wm-texto"
            escenariosWmDP.Push(["wm-largo", "wm-fuera-limite"],
                ["wm-destruida", "ventana-ausente"], ["wm-bloqueo", "wm-sin-respuesta"])
        for escenarioWmDP in escenariosWmDP {
            try EscenarioDP(escenarioWmDP[1], escenarioWmDP[2])
            catch as errorWmDP {
                fallosWmDP += 1
                FileAppend(JsonDP(Map("estado", "error-escenario", "escenario", escenarioWmDP[1],
                    "codigo", errorWmDP.Message, "detalle", String(errorWmDP.Extra))) "`n", "**", "UTF-8-RAW")
            }
        }
        if fallosWmDP
            throw LecturaError("wm-texto-no-acreditado", fallosWmDP)
    }
    if modo = "grid-wpf" {
        RegresionesDP()
        fallosWpf := 0
        for escenarioWpfDP in [["grid-wpf", ""], ["grid-wpf-ausente", "control-ausente"],
            ["grid-wpf-alterada", "matriz-alterada-detectada"]] {
            try EscenarioDP(escenarioWpfDP[1], escenarioWpfDP[2])
            catch as errorWpfDP {
                fallosWpf += 1
                FileAppend(JsonDP(Map("estado", "error-escenario", "escenario", escenarioWpfDP[1],
                    "codigo", errorWpfDP.Message, "detalle", String(errorWpfDP.Extra))) "`n", "**", "UTF-8-RAW")
            }
        }
        if fallosWpf
            throw LecturaError("matriz-wpf-no-acreditada", fallosWpf)
    }
    if modo = "texto-clasico" || modo = "lista-clasica"
        EscenarioDP(modo, "") ; ensayos aislados, no reemplazan la integral
    if modo = "integral" || modo = "sonda" {
        ; Guardas independientes de la disponibilidad de UIA.
        EscenarioDP("incorrecta", "identidad-incorrecta")
        EscenarioDP("ambigua", "destino-ambiguo")
        EscenarioDP("cerrada", "ventana-ausente")
        EscenarioDP("proceso-cerrado", "destino-cerrado")
        EscenarioDP("bloqueo", "tiempo-agotado")
        if modo = "sonda" {
            EscenarioDP("normal", "", true)
        } else {
            ; Todos los escenarios se intentan incluso si el host no expone UIA.
            fallosIntegrales := 0
            for casoIntegral in [["normal", ""], ["ausente", "control-ausente"], ["sin-patron", "patron-no-disponible"]] {
                try EscenarioDP(casoIntegral[1], casoIntegral[2])
                catch as errorIntegral {
                    fallosIntegrales += 1
                    FileAppend(JsonDP(Map("estado", "error-escenario", "escenario", casoIntegral[1],
                        "codigo", errorIntegral.Message, "detalle", String(errorIntegral.Extra))) "`n", "**", "UTF-8-RAW")
                }
            }
            if fallosIntegrales
                throw LecturaError("suite-integral-no-superada", fallosIntegrales)
        }
    }
    FileAppend(JsonDP(Map("estado", "ok", "prueba", modo, "ahk", A_AhkVersion)) "`n", "*", "UTF-8-RAW")
    ExitApp(0)
} catch as errorIntegral {
    registro := JsonDP(Map("estado", "error", "codigo", errorIntegral.Message, "detalle", String(errorIntegral.Extra),
        "linea", errorIntegral.Line))
    ; Igual que DP-002: si un GUI no tiene stderr válido, no sustituir el
    ; diagnóstico ni abrir un diálogo para informar de un error previo.
    try FileAppend(registro "`n", "**", "UTF-8-RAW")
    catch OSError {
        try OutputDebug(registro)
    }
    ExitApp(1)
}

EjecutarFocalClasicoDP(modo) {
    arbol := modo = "arbol-focal"
    RegresionesFocalClasicoDP(arbol)
    negativo := arbol ? ["arbol-plegado", "rama-no-accesible"]
        : ["pestanas-otra-seleccion", "pestanas-seleccion-alterada"]
    fallos := 0
    for casoFocal in [[modo, ""], negativo] {
        try EscenarioDP(casoFocal[1], casoFocal[2])
        catch as falloFocal {
            fallos += 1
            FileAppend(JsonDP(Map("estado", "error-escenario", "escenario", casoFocal[1],
                "codigo", falloFocal.Message, "detalle", String(falloFocal.Extra))) "`n", "**", "UTF-8-RAW")
        }
    }
    if fallos
        throw LecturaError("focal-clasico-no-acreditado", modo ":" fallos)
}

class BackendModeloDP {
    Leer(destino, selectores) => Map("estado", "modelo", "pid", destino["pid"])
}

EsperarErrorDP(codigo, fn) {
    try fn.Call()
    catch LecturaError as excepcion {
        AfirmarDP(excepcion.Message == codigo, "esperado:" codigo ";recibido:" excepcion.Message)
        return
    }
    throw LecturaError("faltaba-error", codigo)
}

PruebasModeloDP() {
    d := Map("pid", 1, "hilo", 2, "creacion", 3, "titulo", "sintetico")
    m := BackendModeloDP()
    AfirmarDP(ContratoLectura.Leer(m, d, SelectoresDP())["pid"] = 1, "modelo-retorno")
    EsperarErrorDP("identidad-invalida", () => ContratoLectura.Leer(m, Map(), SelectoresDP()))
    malo := SelectoresDP()
    malo["arbol"] := malo["tabla"]
    EsperarErrorDP("selectores-invalidos", () => ContratoLectura.Leer(m, d, malo))
    EsperarErrorDP("control-ausente", () => ContratoLectura.ExigirUna([], "x"))
    EsperarErrorDP("control-ambiguo", () => ContratoLectura.ExigirUna([1, 2], "x"))
    AfirmarDP(ContratoLectura.ExigirUna([7], "x") = 7, "control-unico")
    EsperarErrorDP("limite-texto", () => ContratoLectura.ValidarTexto(StrReplace(Format("{:262145}", ""), " ", "x")))
    AfirmarDP(JsonDP(Map("a", "a" Chr(10) "😀")) == '{"a":"a\u000A😀"}', "json-unicode")
    AfirmarDP(JsonDP('a"\z') == '"a\"\\z"', "json-escape")
    EsperarErrorDP("patron-no-disponible", () => ContratoLectura.ComprobarPatron(-2147220988, 0, 10014))
    EsperarErrorDP("patron-no-disponible", () => ContratoLectura.ComprobarPatron(0, 0, 10014))
    EsperarErrorDP("proveedor-uia", () => ContratoLectura.ComprobarPatron(-2147467263, 0, 10014))
    u := UnicodeDP(), largo := MuestraDP()
    gold := Map("datos", Map("arbol", [
        Map("padre", 0, "nivel", 0, "texto", "Raíz " u),
        Map("padre", 1, "nivel", 1, "texto", "Hijo " u),
        Map("padre", 0, "nivel", 0, "texto", "Otra " u)],
        "tabla", Map("columnas", 2, "filas", [["Fila " u, u], ["", "Final " u]]),
        "pestanas", Map("nombres", ["Resumen " u, "Detalle " u], "seleccion", 2),
        "texto", StrReplace(largo, "`r`n", "`r")))
    GoldDP(gold, largo)
    gold["datos"]["texto"] := SubStr(largo, 1, -3)
    EsperarErrorDP("asercion", () => GoldDP(gold, largo))
    gold["datos"]["texto"] := largo
    gold["datos"]["pestanas"]["seleccion"] := 1
    EsperarErrorDP("asercion", () => GoldDP(gold, largo))
    gold["datos"]["pestanas"]["seleccion"] := 2
    gold["datos"]["tabla"]["filas"][2][1] := "no-vacia"
    EsperarErrorDP("asercion", () => GoldDP(gold, largo))
    FileAppend('{"estado":"ok","prueba":"contrato-modelado","controles":16}' "`n", "*", "UTF-8-RAW")
}

class FixtureWpfDP extends HijoDP {
    Comando(script) {
        if script !== A_ScriptDir "\fixture-wpf.ps1"
            throw LecturaError("script-fixture-no-admitido")
        return [A_WinDir "\System32\WindowsPowerShell\v1.0\powershell.exe",
            "-NoLogo", "-NoProfile", "-NonInteractive", "-STA", "-File", script]
    }
}

HiloFixtureWpfDP(ready, pidEsperado) {
    if FileGetSize(ready) > 20
        throw LecturaError("recibo-fixture-invalido")
    raw := FileRead(ready, "UTF-8")
    if !RegExMatch(raw, "^[1-9][0-9]{0,17}$")
        throw LecturaError("recibo-fixture-invalido")
    pid := 0
    hilo := DllCall("User32\GetWindowThreadProcessId", "Ptr", Integer(raw), "UInt*", &pid, "UInt")
    if !hilo || pid != pidEsperado
        throw LecturaError("identidad-fixture-no-acreditada")
    return hilo
}

EscenarioDP(modo, esperado, sonda := false) {
    dir := CarpetaDP()
    titulo := "DP-003-" SubStr(dir, InStr(dir, "{"))
    fixture := 0, worker := 0, listo := dir "\fixture.ready", out := dir "\respuesta.json"
    try {
        t := QpcDP()
        wpf := modo = "grid-wpf" || modo = "grid-wpf-ausente" || modo = "grid-wpf-alterada"
        fixture := wpf ? FixtureWpfDP(A_ScriptDir "\fixture-wpf.ps1", titulo, modo, listo)
            : modo = "tom-clasico" ? HijoDP(A_ScriptDir "\fixture-wm.ahk", titulo, "wm-largo", listo)
            : HijoDP(A_ScriptDir (EsModoWmDP(modo) ? "\fixture-wm.ahk" : "\fixture.ahk"), titulo, modo, listo)
        if modo = "proceso-cerrado" {
            if !fixture.Espera(4000) || fixture.Resultado()
                throw LecturaError("fixture-no-cerro")
        } else {
            d := RelojDP() + (wpf ? 10000 : 4000)
            while !FileExist(listo) {
                if fixture.Espera(10)
                    throw LecturaError("fixture-fallo", FileExist(listo ".error") ? FileRead(listo ".error", "UTF-8") : fixture.Resultado())
                if RelojDP() >= d
                    throw LecturaError("fixture-no-listo")
            }
        }
        inicio := QpcDP(), demoraFixture := inicio-t
        presupuesto := (modo = "bloqueo" || modo = "wm-bloqueo") ? 1700 : modo = "tom-clasico" ? 6000 : 30000
        limite := RelojDP()+presupuesto
        hilo := wpf ? HiloFixtureWpfDP(listo, fixture.pid) : fixture.hilo
        worker := HijoDP(A_ScriptDir "\trabajador.ahk", out, modo, (modo = "normal" && !sonda) || modo = "grid-wpf" ? 100 : 1,
            fixture.pid, hilo, fixture.creacion + (modo = "incorrecta" ? 1 : 0), titulo, limite)
        if !worker.Espera(Max(0, limite-RelojDP())) || RelojDP() >= limite {
            tiempo := QpcDP()-inicio
            worker.Detener()
            if modo != "bloqueo" || esperado != "tiempo-agotado" || !FileExist(out ".entrado")
                throw LecturaError("tiempo-agotado", "sin-respuesta-confirmada")
            AfirmarDP(worker.Resultado() = 124, "estado-trabajador-terminado")
            FileAppend(JsonDP(Map("estado", "ok", "escenario", modo, "codigo", esperado,
                "trabajador_pared_ms", tiempo, "limpieza_confirmada", 1)) "`n", "*", "UTF-8-RAW")
            return
        }
        if !FileExist(out) || FileGetSize(out) > 16384
            throw LecturaError("respuesta-ausente-o-invalida", worker.Resultado())
        cadena := RTrim(FileRead(out, "UTF-8"), "`r`n")
        FileAppend(cadena "`n", "*", "UTF-8-RAW")
        if sonda
            return
        rc := worker.Resultado()
        if esperado {
            if rc != 1 || !FileExist(out ".codigo") || FileRead(out ".codigo", "UTF-8") != esperado
                throw LecturaError("negativo-no-acreditado", esperado ", rc=" rc)
        } else if rc
            throw LecturaError("lectura-no-acreditada", rc)
        FileAppend(JsonDP(Map("estado", "ok", "escenario", modo, "fixture_arranque_ms", demoraFixture,
            "trabajador_total_ms", QpcDP()-inicio, "bytes_respuesta", FileGetSize(out))) "`n", "*", "UTF-8-RAW")
    } finally {
        try {
            if worker
                worker.Detener()
        } finally {
            if fixture
                fixture.Detener()
            DirDelete(dir, true)
        }
    }
}
