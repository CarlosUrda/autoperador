"""Aplicador local: stdin/stdout son protocolo y el destino viene de argv fiable."""
import sys
from time import monotonic

from sqlite_bank import submit
from wire import MAX_REQUEST, ProtocolError, decode_request, encode_response, read_frame


def main(directory):
    try:
        request = decode_request(read_frame(sys.stdin.buffer, MAX_REQUEST))
    except ProtocolError:
        print("encargo fuera de protocolo", file=sys.stderr)
        return 2
    try:
        result = submit(directory, request, wait_ms=250, deadline=monotonic() + 1)
        frame = encode_response(request, result)
        sys.stdout.buffer.write(frame)
        sys.stdout.buffer.flush()
    except Exception:
        # No se revela la entrada, la ruta ni una excepción potencialmente privada.
        print("no se pudo confirmar la respuesta", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("invocación local inválida", file=sys.stderr)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
