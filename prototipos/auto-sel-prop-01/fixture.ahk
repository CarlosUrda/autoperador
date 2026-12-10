#Requires AutoHotkey v2.0 64-bit
#SingleInstance Off
#Include %A_ScriptDir%/comun.ahk

if A_Args.Length != 2
    ExitApp(2)
dir := A_Args[1], token := TokenSP(A_Args[2])
sel := Gui("+ToolWindow", "AUTO-SEL-PROP-01 SELECCION " token)
prop := Gui("+ToolWindow", "AUTO-SEL-PROP-01 PROPIEDADES " token)
filas := sel.AddListBox("w260 r2 Disabled", ["Lote F-101", "Lote F-110"])
s := sel.AddEdit("w520 ReadOnly", "")
d := prop.AddEdit("w520 ReadOnly", "")
A := ["SIM-A","F-101","copia","Correcto","SIM-SPEC-01","2030-01-02T01:00:00+01:00/2030-01-02T01:01:00+01:00"]
B := ["SIM-B","F-110","verificacion","Fallido","SIM-SPEC-02","2030-01-02T02:00:00Z/2030-01-02T02:02:00Z"]
ElegirSP(control, lista, token, sello, fila, n) {
    lista.Choose(n)
    control.Value := token "|" sello "|" fila[1] "|" fila[2]
}
DetalleSP(control, token, sello, fila) {
    control.Value := token "|D1|" sello
    for v in fila
        control.Value := control.Value "|" v
}
modo := ObtenerSP(dir, "escenario")
if !RegExMatch(modo, "D)^[1-8]$")
    ExitApp(2)
if modo = 5
    A[1] := "", A[2] := ""
if modo = 6
    A[6] := "2030-01-02T01:00:00/2030-01-02T01:01:00"
ElegirSP(s, filas, token, 1, A, 1)
DetalleSP(d, token, 1, A)
if modo = 2
    ElegirSP(s, filas, token, 2, B, 2)
sel.Show("NA")
prop.Show("NA")
EscribirSP(dir, "preparado", "1")
limite := RelojDP() + 12000
while !FileExist(dir "\avanza") && RelojDP() < limite
    Sleep(10)
if !FileExist(dir "\avanza")
    ExitApp(125)
if modo = 3 || modo = 4
    ElegirSP(s, filas, token, 2, B, 2)
if modo = 4
    ElegirSP(s, filas, token, 3, A, 1)
if modo = 7
    prop.Destroy()
EscribirSP(dir, "continua", "1")
while RelojDP() < limite
    Sleep(20)
ExitApp(0)
