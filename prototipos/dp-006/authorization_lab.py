"""Aplicación de una sola propuesta DP-005 en un banco ficticio e inmutable."""
from dataclasses import dataclass, replace
from enum import Enum
from hashlib import sha256
import json

from domain import ContractError, identifier
from registration_plan import Binding, Snapshot
from render_report import structured
from review import Case, FindingKind, review


OPERATION = "dp-006/registrar-exito-ficticio/v1"


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)


def tick(value):
    if type(value) is not int or value < 0:
        raise ContractError("instante simulado inválido")


@dataclass(frozen=True, slots=True)
class Intent:
    operation: str
    destination: str
    revision: str
    binding: Binding
    rule: str
    evidence: str

    def __post_init__(self):
        for value in (self.operation, self.destination, self.revision, self.rule):
            identifier(value, "intent")
        if type(self.binding) is not Binding or type(self.evidence) is not str:
            raise ContractError("propuesta funcional no tipada")


@dataclass(frozen=True, slots=True)
class Request:
    attempt: str
    approval_id: str
    approver: str
    intent: Intent

    def __post_init__(self):
        for value in (self.attempt, self.approval_id, self.approver):
            identifier(value, "request")
        if type(self.intent) is not Intent:
            raise ContractError("se requiere un encargo individual")


class Decision(Enum):
    APPROVED = "approved"
    DENIED = "denied"
    REVOKED = "revoked"


@dataclass(frozen=True, slots=True)
class Approval:
    request: Request
    decision: Decision
    valid_from: int
    expires: int

    def __post_init__(self):
        if type(self.request) is not Request or type(self.decision) is not Decision:
            raise ContractError("decisión ficticia no tipada")
        tick(self.valid_from)
        tick(self.expires)
        if self.expires <= self.valid_from:
            raise ContractError("intervalo ficticio vacío")


@dataclass(frozen=True, slots=True)
class Receipt:
    request: Request
    committed_revision: str
    applied_at: int


@dataclass(frozen=True, slots=True)
class LabState:
    destination: str
    generation: int = 0
    bindings: tuple[Binding, ...] = ()
    receipts: tuple[Receipt, ...] = ()

    def __post_init__(self):
        identifier(self.destination, "destination")
        tick(self.generation)
        object.__setattr__(self, "bindings", Snapshot("synthetic", self.bindings).bindings)
        if type(self.receipts) is not tuple:
            raise ContractError("recibos no inmutables")
        attempts, approvals = set(), set()
        for row in self.receipts:
            if type(row) is not Receipt or type(row.request) is not Request:
                raise ContractError("recibo no tipado")
            tick(row.applied_at)
            identifier(row.committed_revision, "receipt.revision")
            q = row.request
            if (q.attempt in attempts or q.approval_id in approvals
                    or q.intent.destination != self.destination
                    or q.intent.operation != OPERATION or q.intent.binding not in self.bindings):
                raise ContractError("recibo duplicado o incompatible con el destino")
            attempts.add(q.attempt)
            approvals.add(q.approval_id)

    @property
    def revision(self):
        rows = [(b.execution, b.proposal_id, b.record_id) for b in self.bindings]
        return sha256(canonical(("dp-006/snapshot-v1", self.destination,
                                 self.generation, rows)).encode("ascii")).hexdigest()

    def snapshot(self):
        return Snapshot(self.revision, self.bindings)


class Outcome(Enum):
    APPLIED = "applied"
    REPLAY = "receipt-only"
    ATTEMPT_MISMATCH = "attempt-mismatch"
    APPROVAL_MISSING = "approval-missing"
    APPROVAL_MISMATCH = "approval-mismatch"
    APPROVAL_DENIED = "approval-denied"
    APPROVAL_REVOKED = "approval-revoked"
    APPROVAL_OUTSIDE_WINDOW = "approval-outside-window"
    WRONG_DESTINATION = "wrong-destination"
    STALE = "revision-stale"
    NOT_ELIGIBLE = "not-eligible"
    EVIDENCE_MISMATCH = "evidence-mismatch"


@dataclass(frozen=True, slots=True)
class Result:
    outcome: Outcome
    state: LabState
    receipt: Receipt | None = None


def make_intent(case, state, execution):
    """Sólo a partir de DP-005 recalculado con destino actual y sin filtrar rivales."""
    if type(case) is not Case or type(state) is not LabState:
        raise ContractError("se requiere un banco sintético tipado")
    report = review(replace(case, destination=state.snapshot()))
    finding = next((f for f in report.findings if f.execution == execution), None)
    if finding is None or finding.kind is not FindingKind.PROPOSE_SUCCESS:
        return None
    return Intent(OPERATION, state.destination, state.revision,
                  Binding(finding.execution, finding.reconciliation.proposal_id, finding.record_id),
                  report.rule_version, structured(report))


def apply_one(case, state, request, approvals, now):
    """Devuelve estado nuevo sólo para un alta. El tiempo es del fixture, no del sistema."""
    if type(state) is not LabState or type(request) is not Request or type(case) is not Case:
        raise ContractError("aplicación sintética no tipada")
    tick(now)
    intent = request.intent
    if intent.destination != state.destination:
        return Result(Outcome.WRONG_DESTINATION, state)
    for row in state.receipts:
        if row.request.attempt == request.attempt:
            if row.request == request:
                return Result(Outcome.REPLAY, state, row)
            return Result(Outcome.ATTEMPT_MISMATCH, state)

    if type(approvals) is not tuple or any(type(a) is not Approval for a in approvals):
        raise ContractError("registro de decisiones ficticias inválido")
    by_id = {a.request.approval_id: a for a in approvals}
    if len(by_id) != len(approvals):
        raise ContractError("decisiones ficticias contradictorias o repetidas")
    approval = by_id.get(request.approval_id)
    if approval is None:
        return Result(Outcome.APPROVAL_MISSING, state)
    if approval.request != request or any(
        r.request.approval_id == request.approval_id for r in state.receipts
    ):
        return Result(Outcome.APPROVAL_MISMATCH, state)
    if approval.decision is Decision.DENIED:
        return Result(Outcome.APPROVAL_DENIED, state)
    if approval.decision is Decision.REVOKED:
        return Result(Outcome.APPROVAL_REVOKED, state)
    if not approval.valid_from <= now < approval.expires:
        return Result(Outcome.APPROVAL_OUTSIDE_WINDOW, state)
    if intent.revision != state.revision:
        return Result(Outcome.STALE, state)

    current = make_intent(case, state, intent.binding.execution)
    if current is None:
        return Result(Outcome.NOT_ELIGIBLE, state)
    if current != intent:
        return Result(Outcome.EVIDENCE_MISMATCH, state)
    if any(b.record_id == intent.binding.record_id or b.execution == intent.binding.execution
           or b.proposal_id == intent.binding.proposal_id for b in state.bindings):
        return Result(Outcome.NOT_ELIGIBLE, state)

    prepared = replace(state, generation=state.generation + 1,
                       bindings=state.bindings + (intent.binding,))
    receipt = Receipt(request, prepared.revision, now)
    return Result(Outcome.APPLIED, replace(prepared, receipts=state.receipts + (receipt,)), receipt)
