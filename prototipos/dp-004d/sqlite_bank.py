"""DP-004D: destino experimental, para fixtures y directorios privados locales."""
from contextlib import contextmanager
from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import sqlite3
import stat
from time import monotonic
from uuid import uuid4

from domain import ContractError, identifier
from memory_bank import Fixture, MemoryState, Outcome, apply_fixture
from registration_plan import Binding, Decision, DecisionKind, Plan, execution_key, proposal_key


_FILENAME = "dp-004d-synthetic.sqlite3"
_MAX_WAIT_MS = 5000
_APPLICATION_ID = 0x44503444  # DP4D, sólo marcador de esquema experimental.
_SCHEMA = (
    "CREATE TABLE state (singleton INTEGER PRIMARY KEY CHECK(singleton=1), "
    "destination TEXT NOT NULL, generation TEXT NOT NULL, revision TEXT NOT NULL)",
    "CREATE TABLE receipts (attempt TEXT PRIMARY KEY NOT NULL, request BLOB NOT NULL, "
    "result TEXT NOT NULL CHECK(result IN ('applied','no-change')), "
    "before_revision TEXT NOT NULL, after_revision TEXT NOT NULL, added INTEGER NOT NULL, "
    "CHECK ((result='applied' AND added>0 AND before_revision<>after_revision) OR "
    "(result='no-change' AND added=0 AND before_revision=after_revision)))",
    "CREATE TABLE bindings (source TEXT NOT NULL, execution_id TEXT NOT NULL, "
    "proposal TEXT UNIQUE NOT NULL, record TEXT UNIQUE NOT NULL, "
    "attempt TEXT NOT NULL REFERENCES receipts(attempt) DEFERRABLE INITIALLY DEFERRED, "
    "PRIMARY KEY(source, execution_id))",
)


class ResultKind(StrEnum):
    APPLIED = "applied"
    NO_CHANGE = "no-change"
    REPLAY = "replay"
    STALE = "stale"
    PLAN_MISMATCH = "plan-mismatch"
    BLOCKED = "blocked"
    ATTEMPT_MISMATCH = "attempt-mismatch"
    WRONG_DESTINATION = "wrong-destination"
    BUSY = "busy"
    EXPIRED = "expired"
    INJECTED_FAILURE = "injected-failure"


class InjectedFailure(RuntimeError):
    """Sólo punto de ensayo, no una API de inyección de comportamiento."""


@dataclass(frozen=True, slots=True)
class Request:
    attempt: str
    destination: str
    fixture: Fixture
    expected_revision: str
    plan: Plan

    def __post_init__(self):
        identifier(self.attempt, "attempt")
        identifier(self.destination, "destination")
        proposal_key(self.expected_revision)
        if type(self.fixture) is not Fixture or type(self.plan) is not Plan:
            raise ContractError("fixture y plan deben estar tipados")
        proposal_key(self.plan.based_on_revision)
        if type(self.plan.decisions) is not tuple:
            raise ContractError("plan.decisions debe ser tupla")
        for d in self.plan.decisions:
            if type(d) is not Decision or type(d.outcome) is not DecisionKind:
                raise ContractError("decisión no tipada")
            execution_key(d.execution)
            proposal_key(d.proposal_id)
            if d.record_id is not None:
                identifier(d.record_id, "record_id")
            identifier(d.reason, "reason")


@dataclass(frozen=True, slots=True)
class Observation:
    destination: str
    revision: str
    state: MemoryState


@dataclass(frozen=True, slots=True)
class Receipt:
    attempt: str
    outcome: ResultKind
    before_revision: str
    after_revision: str
    added: int


@dataclass(frozen=True, slots=True)
class Result:
    outcome: ResultKind
    current_revision: str | None = None
    receipt: Receipt | None = None


def _wire(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def _revision(destination, state):
    return sha256(_wire(("dp-004d/revision-v1", destination, state.revision))).hexdigest()


def _request_bytes(request):
    return _wire(("dp-004d/request-v1", request.attempt, request.destination,
                  request.fixture.value, request.expected_revision, request.plan.based_on_revision,
                  tuple((d.execution, d.proposal_id, d.record_id, d.outcome.value, d.reason)
                        for d in request.plan.decisions)))


def _path(directory):
    directory = Path(directory)
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ContractError("se requiere un directorio sintético, privado y propio")
    return directory.resolve() / _FILENAME


@contextmanager
def _connection(path, wait_ms, *, bootstrap=False):
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
            or info.st_mode & 0o077 or info.st_nlink != 1):
        raise ContractError("archivo sintético no admitido")
    con = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, autocommit=True,
                          timeout=wait_ms / 1000)
    try:
        # FULL como mínimo, incluso si el valor de fábrica fuese NORMAL.
        if con.execute("PRAGMA synchronous").fetchone()[0] < 2:
            con.execute("PRAGMA synchronous=FULL")
        con.execute("PRAGMA foreign_keys=ON")
        if (con.execute("PRAGMA synchronous").fetchone()[0] < 2 or
                con.execute("PRAGMA journal_mode").fetchone()[0] != "delete" or
                con.execute("PRAGMA foreign_keys").fetchone()[0] != 1):
            raise ContractError("configuración SQLite fuera del banco admitido")
        if not bootstrap and (con.execute("PRAGMA application_id").fetchone()[0] != _APPLICATION_ID
                              or con.execute("PRAGMA user_version").fetchone()[0] != 1):
            raise ContractError("destino no inicializado por el banco DP-004D")
        yield con
    finally:
        try:
            if con.in_transaction:
                con.execute("ROLLBACK")
        finally:
            con.close()


def initialize(directory):
    path = _path(directory)
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    destination = uuid4().hex
    start = MemoryState(0, ())
    with _connection(path, 0, bootstrap=True) as con:
        con.execute("BEGIN IMMEDIATE")
        con.execute(f"PRAGMA application_id={_APPLICATION_ID}")
        con.execute("PRAGMA user_version=1")
        for statement in _SCHEMA:
            con.execute(statement)
        con.execute("INSERT INTO state VALUES (1, ?, '0', ?)",
                    (destination, _revision(destination, start)))
        con.execute("COMMIT")
    return observe(directory)


def _read(con):
    row = con.execute("SELECT destination, generation, revision FROM state WHERE singleton=1").fetchone()
    if row is None:
        raise ContractError("estado sintético ausente")
    destination, encoded, stored_revision = row
    identifier(destination, "destination")
    if len(encoded) > 20 or not encoded.isascii() or not encoded.isdecimal():
        raise ContractError("generación almacenada inválida")
    generation = int(encoded)
    if str(generation) != encoded:
        raise ContractError("generación almacenada no canónica")
    bindings = tuple(Binding((source, execution), proposal, record)
                     for source, execution, proposal, record in con.execute(
                         "SELECT source, execution_id, proposal, record FROM bindings"))
    state = MemoryState(generation, bindings)
    if stored_revision != _revision(destination, state):
        raise ContractError("revisión almacenada no concuerda con estado")
    return Observation(destination, stored_revision, state)


def observe(directory):
    with _connection(_path(directory), 250) as con:
        con.execute("BEGIN")
        return _read(con)


def configuration(directory):
    with _connection(_path(directory), 250) as con:
        return {"sqlite": sqlite3.sqlite_version,
                "journal_mode": con.execute("PRAGMA journal_mode").fetchone()[0],
                "synchronous": con.execute("PRAGMA synchronous").fetchone()[0],
                "foreign_keys": con.execute("PRAGMA foreign_keys").fetchone()[0],
                "busy_timeout_ms": con.execute("PRAGMA busy_timeout").fetchone()[0]}


def _checkpoint(phase):
    """Punto neutro; sólo el proceso de ensayo sustituye esta función."""


def _expired(deadline):
    return deadline is not None and monotonic() >= deadline


def submit(directory, request, *, wait_ms=250, deadline=None):
    if type(request) is not Request:
        raise ContractError("se requiere Request")
    if type(wait_ms) is not int or not 0 <= wait_ms <= _MAX_WAIT_MS:
        raise ContractError("wait_ms fuera de rango")
    if deadline is not None and (type(deadline) not in (int, float)
                                 or not 0 <= deadline <= 1e15 or not math.isfinite(deadline)):
        raise ContractError("deadline monotónico inválido")
    if _expired(deadline):
        return Result(ResultKind.EXPIRED)
    if deadline is not None:
        wait_ms = min(wait_ms, max(0, int((deadline - monotonic()) * 1000)))

    payload = _request_bytes(request)
    try:
        with _connection(_path(directory), wait_ms) as con:
            con.execute("BEGIN IMMEDIATE")
            if _expired(deadline):
                return Result(ResultKind.EXPIRED)
            current = _read(con)
            rev = current.revision
            if request.destination != current.destination:
                return Result(ResultKind.WRONG_DESTINATION, rev)
            saved = con.execute(
                "SELECT request, result, before_revision, after_revision, added "
                "FROM receipts WHERE attempt=?", (request.attempt,)).fetchone()
            if saved is not None:
                if saved[0] != payload:
                    return Result(ResultKind.ATTEMPT_MISMATCH, rev)
                if _expired(deadline):
                    return Result(ResultKind.EXPIRED, rev)
                receipt = Receipt(request.attempt, ResultKind(saved[1]), *saved[2:])
                return Result(ResultKind.REPLAY, rev, receipt)
            if request.expected_revision != rev:
                return Result(ResultKind.STALE, rev)

            result = apply_fixture(request.fixture, current.state, request.plan)
            if result.outcome not in (Outcome.APPLIED, Outcome.NO_CHANGE):
                return Result({Outcome.STALE: ResultKind.STALE,
                               Outcome.PLAN_MISMATCH: ResultKind.PLAN_MISMATCH,
                               Outcome.BLOCKED: ResultKind.BLOCKED}[result.outcome], rev)
            if _expired(deadline):
                return Result(ResultKind.EXPIRED, rev)

            changed = result.outcome is Outcome.APPLIED
            next_revision = _revision(current.destination, result.state)
            prior_bindings = set(current.state.bindings)
            new = tuple(b for b in result.state.bindings if b not in prior_bindings)
            for i, binding in enumerate(new):
                con.execute("INSERT INTO bindings VALUES (?, ?, ?, ?, ?)",
                            (*binding.execution, binding.proposal_id, binding.record_id, request.attempt))
                if i == 0:
                    _checkpoint("after-first-insert")
            if changed:
                count = con.execute(
                    "UPDATE state SET generation=?, revision=? WHERE singleton=1 AND revision=?",
                    (str(result.state.generation), next_revision, rev)).rowcount
                if count != 1:
                    raise ContractError("no se pudo conservar la precondición de revisión")
            kind = ResultKind.APPLIED if changed else ResultKind.NO_CHANGE
            con.execute("INSERT INTO receipts VALUES (?, ?, ?, ?, ?, ?)",
                        (request.attempt, payload, kind.value, rev, next_revision, len(new)))
            if _expired(deadline):
                return Result(ResultKind.EXPIRED, rev)
            if deadline is not None:
                # Acota también la espera por lectores durante COMMIT.
                remaining_ms = max(0, int((deadline - monotonic()) * 1000))
                con.execute(f"PRAGMA busy_timeout={min(wait_ms, remaining_ms)}")
                if _expired(deadline):
                    return Result(ResultKind.EXPIRED, rev)
            con.execute("COMMIT")
            _checkpoint("after-commit")
            return Result(kind, next_revision,
                          Receipt(request.attempt, kind, rev, next_revision, len(new)))
    except InjectedFailure:
        return Result(ResultKind.INJECTED_FAILURE)
    except sqlite3.OperationalError as exc:
        code = getattr(exc, "sqlite_errorcode", None)
        if code is not None and code & 0xFF in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
            return Result(ResultKind.EXPIRED if _expired(deadline) else ResultKind.BUSY)
        # Otros errores no prometen un resultado; recuperar por el mismo intento.
        raise
