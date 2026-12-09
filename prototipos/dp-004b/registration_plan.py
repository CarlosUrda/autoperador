"""DP-004B: plan puro de altas; nunca ejecuta una escritura."""
from collections import defaultdict
from dataclasses import dataclass
from enum import StrEnum
import re

from domain import ContractError, Expected, Observation, identifier
from reconcile import Outcome, Proposal


def execution_key(value):
    if type(value) is not tuple or len(value) != 2:
        raise ContractError("execution: se requiere (origen, id de ejecución)")
    identifier(value[0], "execution.source")
    identifier(value[1], "execution.id")
    return value


def proposal_key(value):
    if type(value) is not str or re.fullmatch(r"[a-f0-9]{64}", value) is None:
        raise ContractError("proposal_id: SHA-256 hexadecimal canónico")
    return value


@dataclass(frozen=True, slots=True)
class Binding:
    execution: tuple[str, str]
    proposal_id: str
    record_id: str

    def __post_init__(self):
        execution_key(self.execution)
        proposal_key(self.proposal_id)
        identifier(self.record_id, "record_id")


@dataclass(frozen=True, slots=True)
class Snapshot:
    revision: str
    bindings: tuple[Binding, ...]

    def __post_init__(self):
        identifier(self.revision, "revision")
        if type(self.bindings) is not tuple:
            raise ContractError("bindings: se requiere tupla")
        by_execution, by_record, by_proposal = {}, {}, {}
        for binding in self.bindings:
            if type(binding) is not Binding:
                raise ContractError("binding previo inválido")
            for index, key in ((by_execution, binding.execution),
                               (by_record, binding.record_id),
                               (by_proposal, binding.proposal_id)):
                if key in index and index[key] != binding:
                    raise ContractError("identidades incompatibles en estado previo")
                index[key] = binding
        object.__setattr__(self, "bindings",
                           tuple(sorted(by_execution.values(), key=lambda b: b.execution)))


class DecisionKind(StrEnum):
    INSERT_INTENT = "insert-intent"
    ALREADY_RECORDED = "already-recorded"
    HELD = "held"
    CONFLICT = "conflict"


@dataclass(frozen=True, slots=True)
class Decision:
    execution: tuple[str, str]
    proposal_id: str
    record_id: str | None
    outcome: DecisionKind
    reason: str


@dataclass(frozen=True, slots=True)
class Plan:
    based_on_revision: str
    decisions: tuple[Decision, ...]


def validate_proposal(p):
    # Contrato en memoria: no constituye autenticación ni recálculo del hash.
    if type(p) is not Proposal or type(p.outcome) is not Outcome:
        raise ContractError("se requiere propuesta de DP-004A")
    execution_key(p.execution)
    proposal_key(p.proposal_id)
    if type(p.observations) is not tuple or not p.observations or any(
        type(o) is not Observation or o.execution != p.execution for o in p.observations
    ):
        raise ContractError("procedencia de ejecución inválida")
    if type(p.candidates) is not tuple or any(type(e) is not Expected for e in p.candidates):
        raise ContractError("candidatos inválidos")
    if any(e.source != p.execution[0] or any(o.job_id != e.job_id for o in p.observations)
           for e in p.candidates):
        raise ContractError("candidato de origen o trabajo ajeno")
    if len({e.record_id for e in p.candidates}) != len(p.candidates):
        raise ContractError("identidad de candidato repetida")
    n = len(p.candidates)
    if not ((p.outcome is Outcome.UNIQUE and n == 1) or
            (p.outcome is Outcome.AMBIGUOUS and n >= 2) or
            (p.outcome in (Outcome.INCOMPLETE, Outcome.NOT_FOUND) and n == 0) or
            (p.outcome is Outcome.CONFLICT and n <= 1)):
        raise ContractError("el resultado no concuerda con sus candidatos")
    if type(p.reasons) is not tuple or not p.reasons:
        raise ContractError("motivos inválidos")
    for reason in p.reasons:
        identifier(reason, "reason")
    if type(p.competing_executions) is not tuple:
        raise ContractError("rivales inválidos")
    if p.outcome is Outcome.UNIQUE and p.competing_executions:
        raise ContractError("una coincidencia única no puede declarar rivales")
    for rival in p.competing_executions:
        execution_key(rival)
        if rival == p.execution:
            raise ContractError("una ejecución no puede competir consigo misma")


def plan_registration(proposals, previous):
    """Crea un plan determinista a partir de propuestas y una revisión explícita."""
    if type(previous) is not Snapshot:
        raise ContractError("se requiere estado previo versionado")
    old_execution = {b.execution: b for b in previous.bindings}
    old_record = {b.record_id: b for b in previous.bindings}
    old_proposal = {b.proposal_id: b for b in previous.bindings}
    by_id, by_execution, contenders = {}, defaultdict(set), defaultdict(set)
    try:
        iterator = iter(proposals)
    except TypeError as exc:
        raise ContractError("propuestas: se requiere iterable") from exc

    for p in iterator:
        validate_proposal(p)
        if p.proposal_id in by_id:
            if by_id[p.proposal_id] != p:
                raise ContractError("mismo proposal_id con propuestas distintas")
            continue
        if p.proposal_id in old_proposal:
            b = old_proposal[p.proposal_id]
            if (p.execution != b.execution or p.outcome is not Outcome.UNIQUE
                    or p.candidates[0].record_id != b.record_id):
                raise ContractError("proposal_id incompatible con el estado previo")
        by_id[p.proposal_id] = p
        by_execution[p.execution].add(p.proposal_id)
        if p.execution not in old_execution:
            for candidate in p.candidates:
                contenders[candidate.record_id].add(p.execution)

    decisions = []
    for p in sorted(by_id.values(), key=lambda p: (p.execution, p.proposal_id)):
        record_id = p.candidates[0].record_id if len(p.candidates) == 1 else None
        if p.proposal_id in old_proposal:
            kind, reason = DecisionKind.ALREADY_RECORDED, "same-binding"
        elif p.execution in old_execution:
            kind, reason = DecisionKind.CONFLICT, "execution-already-recorded"
        elif len(by_execution[p.execution]) > 1:
            kind, reason = DecisionKind.CONFLICT, "multiple-proposals-for-execution"
        elif p.outcome is not Outcome.UNIQUE:
            kind, reason = DecisionKind.HELD, p.outcome.value
        elif record_id in old_record:
            kind, reason = DecisionKind.CONFLICT, "record-already-bound"
        elif len(contenders[record_id]) > 1:
            kind, reason = DecisionKind.CONFLICT, "record-disputed-in-batch"
        else:
            kind, reason = DecisionKind.INSERT_INTENT, "unique-uncontested-proposal"
        decisions.append(Decision(p.execution, p.proposal_id, record_id, kind, reason))
    return Plan(previous.revision, tuple(decisions))
