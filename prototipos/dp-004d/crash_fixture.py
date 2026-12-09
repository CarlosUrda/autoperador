"""Proceso auxiliar exclusivo del banco de pruebas, no es un destino utilizable."""
import os
import sys
from unittest.mock import patch

from memory_bank import Fixture, plan_fixture
from sqlite_bank import Request, observe, submit


def run(directory, phase):
    exit_codes = {"after-first-insert": 73, "after-commit": 74}
    code = exit_codes[phase]
    snapshot = observe(directory)
    request = Request("proceso-ficticio", snapshot.destination, Fixture.TWO,
                      snapshot.revision, plan_fixture(Fixture.TWO, snapshot.state))

    def stop(point):
        if point == phase:
            os._exit(code)  # Termina sólo este subproceso, sin cerrar la conexión.

    with patch("sqlite_bank._checkpoint", side_effect=stop):
        submit(directory, request)
    raise RuntimeError("no se alcanzó el punto de interrupción")


if __name__ == "__main__":
    run(*sys.argv[1:])
