"""DP-005: política funcional sintética sobre conciliación genérica, sin escritura."""
from collections import defaultdict
from dataclasses import dataclass
from enum import StrEnum

from domain import ContractError, Expected, Observation, Policy, State, identifier
from reconcile import Outcome as Match, Proposal, microseconds, reconcile
from registration_plan import (
    Binding, DecisionKind, Snapshot, execution_key, plan_registration,
)


RULE_VERSION = "dp-005/synthetic-backup-review-v1"


class Query(StrEnum):
    UNKNOWN = "unknown"
    BUSY = "busy"
    EXPIRED = "expired"
    WRONG_DESTINATION = "wrong-destination"
    NO_RECEIPT_CONFIRMED = "synthetic-no-receipt-confirmed"
    RECEIPT_CONFIRMED = "synthetic-receipt-confirmed"


@dataclass(frozen=True, slots=True)
class SyntheticHistory:
    execution: tuple[str, str]
    record_id: str
    lookup: Query
    receipt: Binding | None = None

    def __post_init__(self):
        execution_key(self.execution)
        identifier(self.record_id, "history.record_id")
        if type(self.lookup) is not Query:
            raise ContractError("consulta histórica no tipada")
        if self.lookup is Query.RECEIPT_CONFIRMED:
            if (type(self.receipt) is not Binding or self.receipt.execution != self.execution
                    or self.receipt.record_id != self.record_id):
                raise ContractError("recibo sintético incompatible con la historia")
        elif self.receipt is not None:
            raise ContractError("una consulta sin confirmación no contiene recibo")

    @property
    def pending(self):
        return self.lookup not in (Query.RECEIPT_CONFIRMED, Query.NO_RECEIPT_CONFIRMED)


@dataclass(frozen=True, slots=True)
class Case:
    version: int
    observations: tuple[Observation, ...]
    expected: tuple[Expected, ...]
    policy: Policy
    destination: Snapshot
    planned_revision: str
    histories: tuple[SyntheticHistory, ...] = ()


class FindingKind(StrEnum):
    PROPOSE_SUCCESS = "proponer-registro-de-exito"
    REVIEW_FAILURE = "revisar-fallo-observado"
    HELD = "retenido"
    NO_CANDIDATE = "observado-sin-candidato"
    ALREADY_RECORDED = "ya-registrado-en-fixture"
    CONFLICT = "conflicto-no-sobrescribir"
    PENDING = "pendiente-reconciliacion"
    STALE = "revision-no-vigente"


@dataclass(frozen=True, slots=True)
class Finding:
    execution: tuple[str, str]
    kind: FindingKind
    reason: str
    reconciliation: Proposal
    plan_outcome: DecisionKind
    record_id: str | None
    review_human: bool


@dataclass(frozen=True, slots=True)
class Coverage:
    record: Expected
    in_window: tuple[tuple[str, str], ...]
    unknown_time: tuple[tuple[str, str], ...]

    @property
    def status(self):
        return "observacion-en-ventana" if self.in_window else "no-observado"


@dataclass(frozen=True, slots=True)
class Report:
    rule_version: str
    planned_revision: str
    actual_revision: str
    early_tolerance_us: int
    late_tolerance_us: int
    findings: tuple[Finding, ...]
    coverage: tuple[Coverage, ...]
    histories: tuple[SyntheticHistory, ...]


def _validate(case):
    if type(case) is not Case or type(case.version) is not int or case.version != 1:
        raise ContractError("caso o versión no admitidos")
    if type(case.destination) is not Snapshot:
        raise ContractError("se requiere un estado de destino sintético")
    identifier(case.planned_revision, "planned_revision")
    if any(type(x) is not tuple for x in (case.observations, case.expected, case.histories)):
        raise ContractError("las colecciones del caso deben ser inmutables")
    histories = {}
    bindings = {binding.execution: binding for binding in case.destination.bindings}
    for history in case.histories:
        if type(history) is not SyntheticHistory:
            raise ContractError("historia no sintética o inválida")
        if history.execution in histories and histories[history.execution] != history:
            raise ContractError("historia sintética contradictoria")
        if history.receipt is not None and bindings.get(history.execution) != history.receipt:
            raise ContractError("recibo sintético no respaldado por la instantánea")
        histories[history.execution] = history
    return histories


def _coverage(observations, records, policy):
    """Evidencia temporal, no coincidencia, estado de copia ni cobertura completa."""
    by_job = defaultdict(set)
    for o in observations:
        by_job[(o.source, o.job_id)].add(o)
    output = []
    for row in sorted(set(records), key=lambda e: e.record_id):
        within, undated = set(), set()
        for o in by_job[(row.source, row.job_id)]:
            if o.started_at is None:
                undated.add(o.execution)
            elif (o.started_at - row.window_start >= -policy.early and
                  o.started_at - row.window_end < policy.late):
                within.add(o.execution)
        output.append(Coverage(row, tuple(sorted(within)), tuple(sorted(undated))))
    return tuple(output)


def _decide(proposal, decision, histories, pending_records, coverage_by_id, is_current):
    prior = histories.get(proposal.execution)
    if prior and prior.pending:
        return FindingKind.PENDING, prior.lookup.value
    if decision.outcome is DecisionKind.CONFLICT:
        return FindingKind.CONFLICT, decision.reason
    if proposal.outcome in (Match.INCOMPLETE, Match.AMBIGUOUS, Match.CONFLICT):
        return FindingKind.HELD, proposal.outcome.value

    latest_at = max(o.observed_at for o in proposal.observations)
    latest = tuple(o for o in proposal.observations if o.observed_at == latest_at)
    if any(o.state not in (State.SUCCEEDED, State.FAILED) for o in latest):
        return FindingKind.HELD, "no-terminal"
    if latest[0].state is State.FAILED:
        return FindingKind.REVIEW_FAILURE, "fallo-terminal-observado"
    if decision.outcome is DecisionKind.ALREADY_RECORDED:
        return FindingKind.ALREADY_RECORDED, "enlace-exacto-en-fixture"
    if proposal.outcome is Match.NOT_FOUND:
        return FindingKind.NO_CANDIDATE, "sin-candidato-en-ventana"
    if not is_current:
        return FindingKind.STALE, "revision-de-partida-distinta"
    if decision.record_id in pending_records:
        return FindingKind.PENDING, "identificador-en-reconciliacion"
    if decision.outcome is DecisionKind.INSERT_INTENT and proposal.outcome is Match.UNIQUE:
        coverage = coverage_by_id[decision.record_id]
        if set(coverage.in_window) - {proposal.execution}:
            return FindingKind.HELD, "otra-ejecucion-observada-en-ventana"
        if set(coverage.unknown_time) - {proposal.execution}:
            return FindingKind.HELD, "otra-ejecucion-sin-hora-de-inicio"
        return FindingKind.PROPOSE_SUCCESS, "exito-terminal-inequivoco-identificador-libre"
    raise ContractError("composición inesperada de conciliación y plan")


def review(case):
    """Valida las entradas antes de devolver cualquier informe completo."""
    histories = _validate(case)
    # No filtrar fallos ni observaciones parciales antes de A/B.
    proposals = reconcile(case.observations, case.expected, case.policy)
    plan = plan_registration(proposals, case.destination)
    by_execution = {d.execution: d for d in plan.decisions}
    pending_records = {h.record_id for h in histories.values() if h.pending}
    current = case.planned_revision == plan.based_on_revision
    coverage = _coverage(case.observations, case.expected, case.policy)
    coverage_by_id = {c.record.record_id: c for c in coverage}
    output = []
    for p in proposals:
        d = by_execution[p.execution]
        kind, reason = _decide(p, d, histories, pending_records, coverage_by_id, current)
        output.append(Finding(p.execution, kind, reason, p, d.outcome, d.record_id,
                              kind not in (FindingKind.PROPOSE_SUCCESS, FindingKind.ALREADY_RECORDED)))
    return Report(RULE_VERSION, case.planned_revision, plan.based_on_revision,
                  microseconds(case.policy.early), microseconds(case.policy.late), tuple(output), coverage,
                  tuple(histories[key] for key in sorted(histories)))
