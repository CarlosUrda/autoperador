"""Fallos controlados del banco, seleccionados fuera del mensaje del encargo."""
from dataclasses import replace
import os
import sys
from time import monotonic, sleep
from unittest.mock import patch

import applier
from wire import MAX_DIAGNOSTIC, MAX_RESPONSE


def _after_commit(fault):
    if fault == "after-commit":
        os._exit(74)
    if fault == "truncated":
        os.write(1, b'{"version":1,"attempt":')
        os._exit(0)
    if fault == "output-limit":
        os.write(1, b"x" * (MAX_RESPONSE + 1))
        os._exit(0)
    if fault == "diagnostic-limit":
        os.write(2, b"x" * (MAX_DIAGNOSTIC + 1))
        os._exit(0)
    if fault == "timeout":
        sleep(30)  # Se interrumpe desde el supervisor; no hay otros procesos.


def main(directory, fault):
    if fault == "bad-correlation":
        original = applier.encode_response

        def encode(request, result):
            return original(replace(request, attempt="identidad-distinta"), result)
        with patch("applier.encode_response", side_effect=encode):
            return applier.main(directory)
    if fault == "expired":
        original_submit = applier.submit
        with patch("applier.submit",
                   side_effect=lambda d, r, **_: original_submit(d, r, deadline=monotonic()-1)):
            return applier.main(directory)
    if fault not in {"before-commit", "after-commit", "truncated", "output-limit",
                     "diagnostic-limit", "timeout"}:
        raise ValueError("fixture no admitido")

    def hook(phase):
        if phase == "after-first-insert" and fault == "before-commit":
            os._exit(73)
        if phase == "after-commit":
            _after_commit(fault)

    with patch("sqlite_bank._checkpoint", side_effect=hook):
        return applier.main(directory)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
