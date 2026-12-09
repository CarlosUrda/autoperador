"""Supervisor local superviviente; no persiste un segundo diario."""
from dataclasses import dataclass, replace
from enum import StrEnum
import os
from pathlib import Path
import selectors
import subprocess
import sys
from time import monotonic

from sqlite_bank import Request, Result, ResultKind
from wire import (
    MAX_DIAGNOSTIC, MAX_RESPONSE, ProtocolError, decode_response, encode_request,
)


class Disposition(StrEnum):
    CONFIRMED = "confirmed"
    BUSY = "busy"
    EXPIRED = "expired"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class Prepared:
    request: Request
    frame: bytes

    def __post_init__(self):
        if type(self.frame) is not bytes or self.frame != encode_request(self.request):
            raise ProtocolError("encargo original no canónico")


@dataclass(frozen=True, slots=True)
class Exchange:
    prepared: Prepared
    disposition: Disposition
    result: Result | None
    detail: str
    child_pid: int | None
    origin_directory: Path
    historical_pending: bool


@dataclass(frozen=True, slots=True)
class Capture:
    stdout: bytes
    stderr: bytes
    returncode: int
    reason: str | None
    pid: int


def prepare(request):
    return Prepared(request, encode_request(request))


def _command(directory):
    return (sys.executable, "-B", str(Path(__file__).with_name("applier.py")), os.fspath(directory))


def _capture(command, frame, timeout):
    """I/O no bloqueante con tres tuberías y cotas independientes."""
    end = monotonic() + timeout
    child = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, bufsize=0)
    stdout, stderr = bytearray(), bytearray()
    sent = 0
    reason = None
    try:
        with selectors.DefaultSelector() as mux:
            def watch(stream, event, role):
                os.set_blocking(stream.fileno(), False)
                mux.register(stream, event, role)

            def done(stream):
                mux.unregister(stream)
                stream.close()

            if frame:
                watch(child.stdin, selectors.EVENT_WRITE, "write")
            else:
                child.stdin.close()
            watch(child.stdout, selectors.EVENT_READ, "stdout")
            watch(child.stderr, selectors.EVENT_READ, "stderr")
            while mux.get_map() and reason is None:
                remaining = end - monotonic()
                if remaining <= 0:
                    reason = "timeout"
                    break
                events = mux.select(remaining)
                if not events:
                    reason = "timeout"
                    break
                for key, _ in events:
                    stream, role = key.fileobj, key.data
                    if role == "write":
                        try:
                            sent += os.write(key.fd, frame[sent:sent + 4096])
                        except BlockingIOError:
                            continue
                        except BrokenPipeError:
                            done(stream)
                            continue
                        if sent == len(frame):
                            done(stream)
                        continue

                    buffer, cap = ((stdout, MAX_RESPONSE) if role == "stdout"
                                   else (stderr, MAX_DIAGNOSTIC))
                    try:
                        chunk = os.read(key.fd, min(4096, cap - len(buffer) + 1))
                    except BlockingIOError:
                        continue
                    if not chunk:
                        done(stream)
                    elif len(buffer) + len(chunk) > cap:
                        reason = f"{role}-limit"
                        break
                    else:
                        buffer.extend(chunk)
        if reason is None and monotonic() >= end:
            reason = "timeout"
        if reason is None:
            try:
                child.wait(timeout=max(0.0, end - monotonic()))
            except subprocess.TimeoutExpired:
                reason = "timeout"
    finally:
        if child.poll() is None:
            child.kill()
        for stream in (child.stdin, child.stdout, child.stderr):
            stream.close()
        child.wait(timeout=2)
    return Capture(bytes(stdout), bytes(stderr), child.returncode, reason, child.pid)


def exchange(directory, prepared, *, timeout=4.0):
    """Ejecuta una sola vez. No interpreta ausencia de respuesta como rollback."""
    if type(prepared) is not Prepared or type(timeout) not in (int, float) or not 0 < timeout <= 10:
        raise ProtocolError("operación o límite externo no admitido")
    origin = Path(os.path.abspath(directory))

    def uncertain(detail, child_pid=None):
        return Exchange(prepared, Disposition.UNKNOWN, None, detail, child_pid, origin, True)

    try:
        capture = _capture(_command(origin), prepared.frame, timeout)
    except OSError:
        return uncertain("launch-or-io")
    except subprocess.TimeoutExpired:
        return uncertain("child-cleanup-unconfirmed")
    if capture.reason is not None or capture.returncode != 0:
        detail = capture.reason or "child-exit"
        return uncertain(detail, capture.pid)
    try:
        result = decode_response(capture.stdout, prepared.request)
    except ProtocolError:
        return uncertain("invalid-response", capture.pid)
    disposition = {ResultKind.BUSY: Disposition.BUSY,
                   ResultKind.EXPIRED: Disposition.EXPIRED}.get(result.outcome, Disposition.CONFIRMED)
    return Exchange(prepared, disposition, result, "valid-response", capture.pid, origin, False)


def reconcile_unknown(directory, previous, *, timeout=4.0):
    """Reenvío explícito; conserva exactamente intento y bytes del supervisor."""
    if type(previous) is not Exchange or not previous.historical_pending:
        raise ProtocolError("se requiere un resultado histórico aún incierto")
    if Path(os.path.abspath(directory)) != previous.origin_directory:
        return Exchange(previous.prepared, Disposition.UNKNOWN, None, "wrong-local-directory",
                        None, previous.origin_directory, True)
    attempt = exchange(previous.origin_directory, previous.prepared, timeout=timeout)
    # El estado de la consulta no equivale al resultado de la operación anterior.
    # DP-004D comprueba el identificador real del destino antes de leer el recibo;
    # un eco de ese identificador en el mensaje no hace esa comprobación.
    definitive = {
        ResultKind.APPLIED, ResultKind.NO_CHANGE, ResultKind.REPLAY, ResultKind.STALE,
        ResultKind.PLAN_MISMATCH, ResultKind.BLOCKED, ResultKind.ATTEMPT_MISMATCH,
    }
    if attempt.result is not None and attempt.result.outcome is ResultKind.WRONG_DESTINATION:
        return replace(attempt, disposition=Disposition.UNKNOWN, historical_pending=True)
    resolved = attempt.result is not None and attempt.result.outcome in definitive
    return replace(attempt, historical_pending=not resolved)
