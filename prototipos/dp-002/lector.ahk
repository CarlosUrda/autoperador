#Requires AutoHotkey v2.0 64-bit

; Solo ventanas propias de este hilo GUI. Los mensajes WM_USER con punteros
; NO se pueden trasladar directamente a otro proceso.
class BancoWin32 {
    static Clases := ["SysTreeView32", "SysListView32", "SysTabControl32", "RichEdit20W"]
    static MaxItems := 10000
    static MaxText := 1048576

    static Reloj() => DllCall("Kernel32\GetTickCount64", "UInt64")

    static Restante(limite) {
        restante := limite - this.Reloj()
        if restante <= 0
            throw Error("tiempo-agotado")
        return restante
    }

    static Ventana(titulo) {
        pid := DllCall("Kernel32\GetCurrentProcessId", "UInt")
        anteriores := A_DetectHiddenWindows
        DetectHiddenWindows(true)
        encontrado := 0
        try {
            for hwnd in WinGetList("ahk_pid " pid) {
                try nombre := WinGetTitle("ahk_id " hwnd)
                catch TargetError
                    continue
                if StrCompare(nombre, titulo, true) != 0
                    continue
                if encontrado
                    throw Error("ventana-ambigua")
                encontrado := hwnd
            }
        } finally DetectHiddenWindows(anteriores)
        if !encontrado
            throw Error("ventana-inexistente")
        return encontrado
    }

    static Propia(hwnd) {
        pid := 0
        hilo := DllCall("User32\GetWindowThreadProcessId", "Ptr", hwnd, "UInt*", &pid, "UInt")
        if !hilo
            throw Error("ventana-cerrada")
        if pid != DllCall("Kernel32\GetCurrentProcessId", "UInt")
            || hilo != DllCall("Kernel32\GetCurrentThreadId", "UInt")
            throw Error("ventana-ajena")
    }

    static Leer(titulo, presupuestoMs := 2000) {
        if presupuestoMs < 1 || presupuestoMs > 30000
            throw ValueError("presupuesto-fuera-de-rango")
        limite := this.Reloj() + presupuestoMs
        hwnd := this.Ventana(titulo)
        this.Propia(hwnd)
        salida := Map()
        for clase in this.Clases
            salida[clase] := []
        try controles := WinGetControlsHwnd("ahk_id " hwnd)
        catch TargetError
            throw Error("ventana-cerrada")
        for control in controles {
            this.Restante(limite)
            this.Propia(control)
            tipo := Buffer(512, 0)
            n := DllCall("User32\GetClassNameW", "Ptr", control, "Ptr", tipo.Ptr, "Int", 256, "Int")
            if !n
                throw Error("ventana-cerrada")
            clase := StrGet(tipo, n, "UTF-16")
            if !salida.Has(clase)
                continue
            switch clase {
                case "SysTreeView32": elemento := this.Arbol(control, limite)
                case "SysListView32": elemento := this.Lista(control, limite)
                case "SysTabControl32": elemento := this.Pestanas(control, limite)
                case "RichEdit20W": elemento := this.Rich(control, limite)
            }
            salida[clase].Push(elemento)
        }
        for clase in this.Clases
            if !salida[clase].Length
                throw Error("control-inexistente: " clase)
        this.Restante(limite)
        return salida
    }

    static Enviar(h, msg, w, l, fin) {
        this.Propia(h)
        return this.Mensaje(h, msg, w, l, fin)
    }

    ; Utilizado también por la sonda de timeout, exclusivamente con mensaje
    ; sin punteros y con el PID del hijo sintético comprobado por el llamante.
    static Mensaje(h, msg, w, l, fin) {
        ms := this.Restante(fin)
        salida := 0
        DllCall("Kernel32\SetLastError", "UInt", 0)
        ok := DllCall("User32\SendMessageTimeoutW", "Ptr", h, "UInt", msg,
            "Ptr", w, "Ptr", l, "UInt", 0x23, "UInt", ms, "UPtr*", &salida, "Ptr")
        err := A_LastError
        if !ok {
            if !DllCall("User32\IsWindow", "Ptr", h, "Int")
                throw Error("ventana-cerrada")
            if err = 1460 || this.Reloj() >= fin
                throw Error("tiempo-agotado")
            throw Error("mensaje-no-entregado", , err)
        }
        this.Restante(fin)
        return salida
    }

    static Cantidad(n) {
        if n < 0 || n > this.MaxItems
            throw Error("demasiados-elementos")
        return n
    }

    static Texto(h, msg, w, item, ptrOffset, lenOffset, fin, validar := true) {
        capacidad := 64
        loop {
            buf := Buffer(2 * capacidad, 0)
            NumPut("Ptr", buf.Ptr, item, ptrOffset)
            NumPut("Int", capacidad, item, lenOffset)
            n := this.Enviar(h, msg, w, item.Ptr, fin)
            if validar && !n
                throw Error("lectura-control-fallida")
            ; TCM_GETITEMW puede devolver texto mediante otro pszText o NULL.
            ; Solo es admisible nuestro búfer: no leemos memoria ajena a él
            ; ni damos por válido un texto vacío cuando se cambió el puntero.
            if msg = 0x133C && NumGet(item, ptrOffset, "Ptr") != buf.Ptr
                throw Error("pestana-puntero-no-soportado")
            contenido := StrGet(buf, capacidad, "UTF-16")
            if StrLen(contenido) < capacidad - 1
                return contenido
            if capacidad >= this.MaxText + 2
                throw Error("texto-fuera-de-limite")
            capacidad := Min(capacidad * 2, this.MaxText + 2)
        }
    }

    static Arbol(h, fin) {
        ; TVM_GETNEXTITEM: ROOT=0, NEXT=1, CHILD=4.
        primero := this.Enviar(h, 0x110A, 0, 0, fin)
        pendientes := primero ? [[primero, 0, 0]] : []
        filas := [], visitados := Map()
        while pendientes.Length {
            actual := pendientes.Pop()
            itemH := actual[1], padre := actual[2], nivel := actual[3]
            this.Cantidad(filas.Length + 1)
            if visitados.Has(itemH) || nivel > 128
                throw Error("jerarquia-invalida")
            visitados[itemH] := true
            item := Buffer(56, 0)
            NumPut("UInt", 1, item, 0)  ; TVIF_TEXT
            NumPut("Ptr", itemH, item, 8)
            texto := this.Texto(h, 0x113E, 0, item, 24, 32, fin)
            filas.Push(Map("texto", texto, "padre", padre, "nivel", nivel))
            hermano := this.Enviar(h, 0x110A, 1, itemH, fin)
            hijo := this.Enviar(h, 0x110A, 4, itemH, fin)
            if hermano
                pendientes.Push([hermano, padre, nivel])
            if hijo
                pendientes.Push([hijo, filas.Length, nivel + 1])
        }
        if filas.Length != this.Enviar(h, 0x1105, 0, 0, fin)
            throw Error("arbol-inconsistente")
        return filas
    }

    static Lista(h, fin) {
        n := this.Cantidad(this.Enviar(h, 0x1004, 0, 0, fin))
        cabecera := this.Enviar(h, 0x101F, 0, 0, fin)
        if !cabecera
            throw Error("lista-sin-cabecera")
        columnas := this.Cantidad(this.Enviar(cabecera, 0x1200, 0, 0, fin))
        if columnas > 64 || n * columnas > this.MaxItems
            throw Error("demasiadas-celdas")
        filas := []
        loop n {
            fila := [], indice := A_Index - 1
            loop columnas {
                item := Buffer(88, 0)
                NumPut("Int", A_Index - 1, item, 8)
                ; Resultado cero es legítimo para una celda vacía.
                fila.Push(this.Texto(h, 0x1073, indice, item, 24, 32, fin, false))
            }
            filas.Push(fila)
        }
        return Map("columnas", columnas, "filas", filas)
    }

    static Pestanas(h, fin) {
        n := this.Cantidad(this.Enviar(h, 0x1304, 0, 0, fin))
        nombres := []
        loop n {
            item := Buffer(40, 0)
            NumPut("UInt", 1, item, 0)  ; TCIF_TEXT
            nombres.Push(this.Texto(h, 0x133C, A_Index - 1, item, 16, 24, fin))
        }
        seleccion := this.Enviar(h, 0x130B, 0, 0, fin)
        return Map("nombres", nombres, "seleccion", seleccion < n ? seleccion + 1 : 0)
    }

    static Rich(h, fin) {
        consulta := Buffer(8, 0)
        NumPut("UInt", 0xA, "UInt", 1200, consulta)  ; GTL_PRECISE | GTL_NUMCHARS
        n := this.Enviar(h, 0x45F, consulta.Ptr, 0, fin)
        if n > this.MaxText
            throw Error("texto-fuera-de-limite")
        texto := Buffer((n + 2) * 2, 0)
        peticion := Buffer(32, 0)
        NumPut("UInt", texto.Size, "UInt", 0, "UInt", 1200, peticion)
        leidos := this.Enviar(h, 0x45E, peticion.Ptr, texto.Ptr, fin)
        if leidos != n
            throw Error("richedit-longitud-inconsistente")
        return StrGet(texto, "UTF-16")
    }
}
