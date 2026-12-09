#Requires AutoHotkey v2.0 64-bit

; Controla sólo hijos propios mediante el HANDLE retenido de CreateProcess.
; No termina por nombre, ventana o PID (que se puede reutilizar).
class HijoDP {
    Comando(script) => [A_AhkPath, "/ErrorStdOut", script]

    __New(script, args*) {
        this.h := 0, this.job := 0
        campos := this.Comando(script)
        for arg in args
            campos.Push(String(arg))
        cmd := ""
        for campo in campos {
            if InStr(campo, '"') || SubStr(campo, -1) = "\"
                throw LecturaError("argumento-invalido")
            cmd .= (cmd = "" ? "" : " ") '"' campo '"'
        }
        inicio := Buffer(104, 0), info := Buffer(24, 0)
        NumPut("UInt", inicio.Size, inicio)
        linea := Buffer(StrPut(cmd, "UTF-16")*2)
        StrPut(cmd, linea, "UTF-16")
        this.job := DllCall("Kernel32\CreateJobObjectW", "Ptr", 0, "Ptr", 0, "Ptr")
        if !this.job
            throw OSError()
        j := Buffer(144, 0)
        NumPut("UInt", 0x2000, j, 16) ; JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if !DllCall("Kernel32\SetInformationJobObject", "Ptr", this.job, "Int", 9,
            "Ptr", j.Ptr, "UInt", j.Size, "Int")
            throw OSError()
        if !DllCall("Kernel32\CreateProcessW", "Str", campos[1], "Ptr", linea.Ptr,
            "Ptr", 0, "Ptr", 0, "Int", 0, "UInt", 0x08000004, "Ptr", 0,
            "Ptr", 0, "Ptr", inicio.Ptr, "Ptr", info.Ptr, "Int")
            throw OSError()
        this.h := NumGet(info, 0, "Ptr")
        hiloHandle := NumGet(info, 8, "Ptr")
        try {
            if !DllCall("Kernel32\AssignProcessToJobObject", "Ptr", this.job, "Ptr", this.h, "Int")
                throw OSError()
            if DllCall("Kernel32\ResumeThread", "Ptr", hiloHandle, "UInt") = 0xFFFFFFFF
                throw OSError()
        } finally DllCall("Kernel32\CloseHandle", "Ptr", hiloHandle)
        this.pid := NumGet(info, 16, "UInt")
        this.hilo := NumGet(info, 20, "UInt")
        this.creacion := CreacionDP(this.h)
    }

    __Delete() {
        if this.h {
            try this.Detener()
            DllCall("Kernel32\CloseHandle", "Ptr", this.h)
        }
        if this.job
            DllCall("Kernel32\CloseHandle", "Ptr", this.job)
    }

    Espera(ms) {
        v := DllCall("Kernel32\WaitForSingleObject", "Ptr", this.h, "UInt", ms, "UInt")
        if v != 0 && v != 258
            throw OSError()
        return v = 0
    }

    Resultado() {
        if !this.Espera(0)
            throw LecturaError("hijo-aun-vivo")
        rc := 0
        if !DllCall("Kernel32\GetExitCodeProcess", "Ptr", this.h, "UInt*", &rc, "Int")
            throw OSError()
        return rc
    }

    Detener() {
        if this.Espera(0)
            return
        if !DllCall("Kernel32\TerminateProcess", "Ptr", this.h, "UInt", 124, "Int") && !this.Espera(0)
            throw OSError()
        if !this.Espera(2000)
            throw LecturaError("limpieza-hijo-no-confirmada")
    }
}

MedirDP() {
    h := DllCall("Kernel32\GetCurrentProcess", "Ptr")
    t := Buffer(32, 0)
    if !DllCall("Kernel32\GetProcessTimes", "Ptr", h, "Ptr", t.Ptr,
        "Ptr", t.Ptr+8, "Ptr", t.Ptr+16, "Ptr", t.Ptr+24, "Int")
        throw OSError()
    m := Buffer(72, 0)
    NumPut("UInt", m.Size, m)
    if !DllCall("Psapi\GetProcessMemoryInfo", "Ptr", h, "Ptr", m.Ptr, "UInt", m.Size, "Int")
        throw OSError()
    return [(NumGet(t, 16, "UInt64") + NumGet(t, 24, "UInt64")) / 10000,
        NumGet(m, 16, "UPtr"), NumGet(m, 8, "UPtr")]
}

CarpetaDP() {
    b := Buffer(16), s := Buffer(80)
    DllCall("Ole32\CoCreateGuid", "Ptr", b.Ptr, "HRESULT")
    if !DllCall("Ole32\StringFromGUID2", "Ptr", b.Ptr, "Ptr", s.Ptr, "Int", 40, "Int")
        throw OSError()
    ruta := A_Temp "\autooperador-dp003-" StrGet(s, "UTF-16")
    if !DllCall("Kernel32\CreateDirectoryW", "Str", ruta, "Ptr", 0, "Int")
        throw OSError()
    return ruta
}
