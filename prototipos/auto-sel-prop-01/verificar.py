"""Portable integrity check only: does not run AutoHotkey or prove UIA."""
import hashlib
from pathlib import Path
import re
import sys
import unittest

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
FILES = (
    "auto-sel-prop-01/README.md",
    "auto-sel-prop-01/comun.ahk",
    "auto-sel-prop-01/ejecutar.ahk",
    "auto-sel-prop-01/fixture.ahk",
    "auto-sel-prop-01/lector.ahk",
    "auto-sel-prop-01/verificar.py",
    "dp-003/nucleo/contrato.ahk",
    "dp-003/windows/identidad.ahk",
    "dp-003/windows/procesos.ahk",
    "dp-003/windows/uia.ahk",
)
DEPS = {
    "dp-003/nucleo/contrato.ahk": "d37e6436e02504a700c945233ea957eddc407a29",
    "dp-003/windows/identidad.ahk": "708747095fb3b4754b72bb3aa4d7c923491e0e95",
    "dp-003/windows/procesos.ahk": "7d084c98dec1a0203d05ed41fcdf7d69c30b8ede",
    "dp-003/windows/uia.ahk": "ba5cba14a7c45df0e325c22c947cca3dd5168ccf",
}


class Paquete(unittest.TestCase):
    def source(self, name):
        return (HERE / name).read_text(encoding="utf-8")

    def test_exact_manifest(self):
        manifest = (HERE / "SHA256SUMS").read_text(encoding="ascii").splitlines()
        self.assertEqual(len(manifest), len(FILES))
        for line, name in zip(manifest, FILES, strict=True):
            hexdigest, path = line.split("  ", 1)
            self.assertEqual(path, name)
            self.assertEqual(hexdigest, hashlib.sha256((BASE / name).read_bytes()).hexdigest())

    def test_exact_dp003_blobs(self):
        for name, hexdigest in DEPS.items():
            data = (BASE / name).read_bytes()
            self.assertEqual(hexdigest, hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest())

    def test_private_oracle_and_includes(self):
        expected = {
            "ejecutar.ahk": {"comun.ahk", "../dp-003/windows/procesos.ahk"},
            "fixture.ahk": {"comun.ahk"},
            "lector.ahk": {"comun.ahk", "../dp-003/windows/uia.ahk"},
            "comun.ahk": {"../dp-003/windows/identidad.ahk", "../dp-003/nucleo/contrato.ahk"},
        }
        for file, includes in expected.items():
            self.assertEqual(set(re.findall(r"^#Include %A_ScriptDir%/(.+)$", self.source(file), re.M)), includes)
        worker = self.source("lector.ahk")
        self.assertNotRegex(worker, r"\besperado\b|[\"']escenario[\"']|SIM-SPEC")
        self.assertIn("A_Args.Length != 5", worker)
        self.assertIn("f.pid, f.hilo, f.creacion", self.source("ejecutar.ahk"))

    def test_host_scope_guards_present(self):
        for name in ("ejecutar.ahk", "fixture.ahk", "lector.ahk"):
            self.assertIn("#SingleInstance Off", self.source(name))
        supervisor = self.source("ejecutar.ahk")
        for guard in ("A_IsAdmin", "GetDriveTypeW", "0x400", "SetFileInformationByHandle",
                      "75000", "5000", "2000", 'SetWorkingDir(A_ScriptDir)', 'l.Resultado() != 124'):
            self.assertIn(guard, supervisor)
        self.assertNotIn("A_Temp", supervisor)
        self.assertNotIn("ProcessClose", supervisor)

    def test_eight_cases_and_identity_subcases_declared(self):
        oracle = self.source("ejecutar.ahk").split("esperado := [", 1)[1].split("]", 1)[0]
        self.assertEqual(oracle.count(",") + 1, 8)
        reader = self.source("comun.ahk")
        for reason in ("id-y-origen-ausentes", "id-ausente", "origen-ausente",
                       "dialogo-obsoleto", "detalle-cambiado", "seleccion-cambiada"):
            self.assertIn(reason, reader)
        self.assertIn("dialogo-cerrado", self.source("lector.ahk"))


    def patron_temporal(self):
        src = self.source("comun.ahk")
        found = re.findall(r'RegExMatch\(instante, "D\)([^"]+)"\)', src)
        self.assertEqual(len(found), 1)
        return re.compile(found[0])

    def test_horas_con_oraculo_aritmetico(self):
        pattern = self.patron_temporal()
        for hour in range(100):
            value = f"2030-01-02T{hour:02d}:00:00Z"
            self.assertEqual(bool(pattern.fullmatch(value)), hour <= 23, value)

    def test_offsets_con_oraculo_aritmetico(self):
        pattern = self.patron_temporal()
        for sign in "+-":
            for hour in range(16):
                for minute in range(61):
                    value = f"2030-01-02T12:34:56{sign}{hour:02d}:{minute:02d}"
                    valid = minute <= 59 and (hour * 60 + minute <= 840)
                    valid &= (sign, hour, minute) != ("-", 0, 0)
                    self.assertEqual(bool(pattern.fullmatch(value)), valid, value)

    def test_fronteras_y_rechazo_antes_de_publicar(self):
        pattern = self.patron_temporal()
        for stamp in ("2030-01-02T00:00:00Z", "2030-01-02T23:59:59+14:00",
                      "2030-01-02T23:59:59-14:00", "2030-01-02T01:00:00+01:00",
                      "2030-01-02T01:00:00+00:00"):
            self.assertIsNotNone(pattern.fullmatch(stamp), stamp)
        for stamp in ("2030-01-02T24:00:00Z", "2030-01-02T29:00:00Z",
                      "2030-01-02T01:00:00+14:59", "2030-01-02T01:00:00-14:01",
                      "2030-01-02T01:00:00-00:00", "2030-01-02T01:00:00",
                      "2030-01-02T01:60:00Z", "2030-01-02T01:59:60Z",
                      "2030-01-03T01:00:00Z", "2030-01-02T01:00:00Z\n"):
            self.assertIsNone(pattern.fullmatch(stamp), stamp)
        source = self.source("comun.ahk")
        guard = source.index('throw LecturaError("tiempo-sin-zona-o-invalido")')
        self.assertLess(source.index("for instante in tiempos"), guard)
        self.assertLess(guard, source.index("return d[4]"))
        worker = self.source("lector.ahk")
        self.assertLess(worker.index("valor := ResultadoSP"),
                        worker.index('EscribirSP(dir, "resultado", "ok|" valor)'))
        self.assertIn('EscribirSP(dir, "resultado", e.Message)', worker)


if __name__ == "__main__":
    if sys.argv[1:] == ["--emitir-manifiesto"]:
        for name in FILES:
            print(f"{hashlib.sha256((BASE / name).read_bytes()).hexdigest()}  {name}")
    else:
        unittest.main()
