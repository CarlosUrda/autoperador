"""Banco temporal DP-007. La autoridad es el fixture persistido, no el solicitante."""
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import timedelta
from enum import Enum
from pathlib import Path
import json
import sqlite3

from authorization_lab import (
    Approval, Decision, Intent, LabState, Outcome, Receipt, Request, apply_one,
    canonical, tick,
)
from domain import ContractError, identifier
from fixtures import example, expected_record, from_fictional_source, raw_observation
from registration_plan import Binding


SCHEMA = """
CREATE TABLE bank(
 id INTEGER PRIMARY KEY CHECK(id=1), destination TEXT NOT NULL,
 generation INTEGER NOT NULL CHECK(generation>=0), revision TEXT NOT NULL,
 clock INTEGER NOT NULL CHECK(clock>=0), fixture TEXT NOT NULL
) STRICT;
CREATE TABLE decisions(
 id TEXT PRIMARY KEY, payload BLOB NOT NULL,
 decision TEXT NOT NULL CHECK(decision IN ('approved','denied','revoked')),
 decided_at INTEGER NOT NULL CHECK(decided_at>=0),
 valid_from INTEGER NOT NULL CHECK(valid_from>=0), expires INTEGER NOT NULL,
 CHECK(expires>valid_from)
) STRICT;
CREATE TABLE links(
 attempt TEXT PRIMARY KEY REFERENCES receipts(attempt) DEFERRABLE INITIALLY DEFERRED,
 source TEXT NOT NULL, execution TEXT NOT NULL, proposal TEXT NOT NULL UNIQUE,
 record TEXT NOT NULL UNIQUE, UNIQUE(source,execution)
) STRICT;
CREATE TABLE receipts(
 attempt TEXT PRIMARY KEY REFERENCES links(attempt) DEFERRABLE INITIALLY DEFERRED,
 approval TEXT NOT NULL UNIQUE REFERENCES decisions(id),
 payload BLOB NOT NULL, committed_revision TEXT NOT NULL UNIQUE,
 applied_at INTEGER NOT NULL CHECK(applied_at>=0),
 applied_decision TEXT NOT NULL CHECK(applied_decision='approved'),
 decision_at INTEGER NOT NULL, valid_from INTEGER NOT NULL, expires INTEGER NOT NULL,
 CHECK(decision_at<=applied_at AND valid_from<=applied_at AND applied_at<expires)
) STRICT;
"""


class Lookup(Enum):
    FOUND = "receipt-only"
    NO_RECEIPT = "not-found-at-snapshot"
    BUSY = "busy"
    EXPIRED = "expired"
    WRONG_DESTINATION = "wrong-destination"
    MISMATCH = "attempt-mismatch"
    UNKNOWN = "unknown"


class Fault(Enum):
    AFTER_LINK = "after-link"
    AFTER_REVISION = "after-revision"
    AFTER_RECEIPT = "after-receipt"
    AFTER_COMMIT = "after-commit"


class Injected(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class Historical:
    receipt: Receipt
    decided_at: int
    valid_from: int
    expires: int


@dataclass(frozen=True, slots=True)
class Reply:
    outcome: Outcome | Lookup
    current_revision: str | None = None
    historical: Historical | None = None
    attempt: Request | None = None


def _wire(request):
    if type(request) is not Request:
        raise ContractError("solicitud individual tipada requerida")
    i = request.intent
    b = i.binding
    return canonical([1, request.attempt, request.approval_id, request.approver, i.operation,
                      i.destination, i.revision, i.rule, i.evidence,
                      list(b.execution), b.proposal_id, b.record_id]).encode("ascii")


def _request(payload):
    version,a,p,h,op,d,r,rule,ev,ex,proposal,rec = json.loads(payload)
    request = Request(a, p, h, Intent(op,d,r,Binding(tuple(ex),proposal,rec),rule,ev))
    if type(version) is not int or version != 1 or _wire(request) != payload:
        raise ContractError("registro autoritativo no canónico")
    return request


def fictional_case(fixture, state):
    case = example()
    o = case.observations[0]
    if fixture == "changed":
        o = replace(o, observed_at=o.observed_at + timedelta(seconds=1))
    elif fixture == "alternate":
        o = from_fictional_source(raw_observation(execution_id="copia-02"))
    elif fixture == "other-record":
        o = from_fictional_source(raw_observation(execution_id="copia-02"))
        case = replace(case, expected=(expected_record("registro-ficticio-02"),))
    elif fixture != "initial":
        raise ContractError("fixture desconocido")
    return replace(case, observations=(o,), planned_revision=state.revision, destination=state.snapshot())


class Bank:
    """Sólo para rutas privadas del laboratorio; los métodos de fixture no son una API."""
    def __init__(self, path, *, wait_ms=40):
        tick(wait_ms)
        if wait_ms > 2000:
            raise ContractError("espera no acotada")
        self.path = Path(path).resolve()
        self.wait_ms = wait_ms

    @classmethod
    def create(cls, path, destination):
        state = LabState(destination)
        bank = cls(path)
        # Excluir bases preexistentes y no crear archivos con permisos amplios.
        import os
        fd = os.open(bank.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        with bank._connection() as db:
            db.executescript(SCHEMA)
            db.execute("INSERT INTO bank VALUES(1,?,0,?,0,'initial')",
                       (destination,state.revision))
        return bank

    @contextmanager
    def _connection(self, readonly=False):
        db = sqlite3.connect(self.path.as_uri()+("?mode=ro" if readonly else "?mode=rw"),
                             uri=True, isolation_level=None, timeout=self.wait_ms/1000)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            if not readonly:
                db.execute("PRAGMA synchronous=FULL")
            yield db
        finally:
            db.close()

    @staticmethod
    def _historical(row):
        request = _request(row[0])
        return Historical(Receipt(request,row[1],row[2]),row[3],row[4],row[5])

    def _snapshot(self, db):
        d,g,r,clock,mode = db.execute(
            "SELECT destination,generation,revision,clock,fixture FROM bank WHERE id=1"
        ).fetchone()
        bindings = tuple(Binding((s,e),p,v) for s,e,p,v in
                         db.execute("SELECT source,execution,proposal,record FROM links"))
        receipts = []
        for row in db.execute("""SELECT r.payload,r.committed_revision,r.applied_at,
                          r.decision_at,r.valid_from,r.expires,r.attempt,r.approval,
                          l.source,l.execution,l.proposal,l.record,
                          d.payload,d.decided_at,d.valid_from,d.expires
                          FROM receipts r JOIN links l ON r.attempt=l.attempt
                          JOIN decisions d ON d.id=r.approval"""):
            h = self._historical(row)
            q = h.receipt.request
            if (q.attempt,q.approval_id,*q.intent.binding.execution,q.intent.binding.proposal_id,
                q.intent.binding.record_id) != tuple(row[6:12]) or (row[0],*row[3:6]) != tuple(row[12:]):
                raise ContractError("recibo no concuerda con enlace o identidad")
            receipts.append(h.receipt)
        state = LabState(d,g,bindings,tuple(receipts))
        if g != len(bindings) or len(bindings) != len(receipts) or state.revision != r:
            raise ContractError("estado histórico incoherente")
        return state,clock,mode

    def snapshot_fixture(self):
        with self._connection(readonly=True) as db:
            db.execute("BEGIN")
            state,_,mode = self._snapshot(db)
            return state,fictional_case(mode,state)

    def set_fixture(self, *, now, fixture="initial"):
        """Control independiente del banco. Comparte frontera de serialización con apply."""
        tick(now)
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            state,old,_ = self._snapshot(db)
            fictional_case(fixture,state)
            if now < old:
                raise ContractError("el reloj del fixture no retrocede")
            db.execute("UPDATE bank SET clock=?,fixture=? WHERE id=1",(now,fixture))
            db.commit()

    def authorize_fixture(self, approval):
        """Crear una decisión sólo desde el banco de prueba, no desde apply."""
        if type(approval) is not Approval:
            raise ContractError("decisión ficticia requerida")
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            state,clock,_ = self._snapshot(db)
            if approval.request.intent.destination != state.destination:
                raise ContractError("aprobación para otro banco")
            db.execute("INSERT INTO decisions VALUES(?,?,?,?,?,?)",
                       (approval.request.approval_id,_wire(approval.request),
                        approval.decision.value,clock,approval.valid_from,approval.expires))
            db.commit()

    def revoke_fixture(self, approval_id):
        identifier(approval_id,"approval_id")
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("UPDATE decisions SET decision='revoked' WHERE id=?",(approval_id,))
            if row.rowcount != 1:
                raise ContractError("decisión ficticia inexistente")
            db.commit()

    def _lookup(self, db, state, request, payload):
        if request.intent.destination != state.destination:
            return Reply(Lookup.WRONG_DESTINATION,attempt=request)
        row = db.execute("""SELECT payload,committed_revision,applied_at,decision_at,valid_from,expires
                            FROM receipts WHERE attempt=?""",(request.attempt,)).fetchone()
        if row is None:
            return Reply(Lookup.NO_RECEIPT,state.revision,attempt=request)
        if row[0] != payload:
            return Reply(Lookup.MISMATCH,state.revision,attempt=request)
        return Reply(Lookup.FOUND,state.revision,self._historical(row),request)

    @staticmethod
    def _busy(error):
        return getattr(error,"sqlite_errorcode",0) & 255 in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)

    def lookup(self, request, *, expired=False):
        """Lectura sin escritura. BUSY/EXPIRED/UNKNOWN conservan el encargo original."""
        payload = _wire(request)
        if type(expired) is not bool:
            raise ContractError("señal temporal de prueba no tipada")
        if expired:
            return Reply(Lookup.EXPIRED,attempt=request)
        try:
            with self._connection(readonly=True) as db:
                db.execute("BEGIN")
                state,_,_ = self._snapshot(db)
                return self._lookup(db,state,request,payload)
        except (ContractError, ValueError, TypeError):
            return Reply(Lookup.UNKNOWN,attempt=request)
        except sqlite3.Error as error:
            status = Lookup.BUSY if self._busy(error) else Lookup.UNKNOWN
            return Reply(status,attempt=request)

    def apply(self, request, *, fault=None):
        """Un intento. La solicitud no lleva autoridad, sólo su identidad y contenido."""
        payload = _wire(request)
        if fault is not None and type(fault) is not Fault:
            raise ContractError("punto de fallo desconocido")
        def trip(point):
            if fault is point:
                raise Injected(point.value)
        committed = False
        try:
            with self._connection() as db:
                db.execute("BEGIN IMMEDIATE")
                # El reloj, la revisión, el fixture y la decisión se leen tras adquirir el lock.
                state,clock,fixture = self._snapshot(db)
                prior = self._lookup(db,state,request,payload)
                if prior.outcome is not Lookup.NO_RECEIPT:
                    return prior
                row = db.execute("""SELECT payload,decision,decided_at,valid_from,expires
                                    FROM decisions WHERE id=?""",(request.approval_id,)).fetchone()
                if row is not None and row[2] > clock:
                    raise ContractError("decisión posterior al reloj autoritativo")
                approvals = () if row is None else (
                    Approval(_request(row[0]),Decision(row[1]),row[3],row[4]),)
                result = apply_one(fictional_case(fixture,state),state,request,approvals,clock)
                if result.outcome is not Outcome.APPLIED:
                    return Reply(result.outcome,state.revision,attempt=request)
                b = request.intent.binding
                db.execute("INSERT INTO links VALUES(?,?,?,?,?)",
                           (request.attempt,*b.execution,b.proposal_id,b.record_id))
                trip(Fault.AFTER_LINK)
                db.execute("UPDATE bank SET generation=?,revision=? WHERE id=1",
                           (result.state.generation,result.state.revision))
                trip(Fault.AFTER_REVISION)
                db.execute("INSERT INTO receipts VALUES(?,?,?,?,?,?,?,?,?)",
                           (request.attempt,request.approval_id,payload,result.state.revision,
                            clock,Decision.APPROVED.value,row[2],row[3],row[4]))
                trip(Fault.AFTER_RECEIPT)
                db.commit()
                committed = True
                trip(Fault.AFTER_COMMIT)
                return Reply(Outcome.APPLIED,result.state.revision,
                             Historical(result.receipt,row[2],row[3],row[4]),request)
        except sqlite3.Error as error:
            # Una respuesta fallida no certifica el estado del intento histórico.
            status = Lookup.BUSY if not committed and self._busy(error) else Lookup.UNKNOWN
            return Reply(status,attempt=request)
