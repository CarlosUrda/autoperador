import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass
from enum import StrEnum

from domain import ContractError, Expected, Observation, Policy, Quality, State


class Outcome(StrEnum):
    UNIQUE = "unique"
    NOT_FOUND = "not-found"
    AMBIGUOUS = "ambiguous"
    INCOMPLETE = "incomplete"
    CONFLICT = "conflict"


def canonical(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def timestamp(value):
    return None if value is None else value.isoformat(timespec="microseconds")


def observed_key(o):
    return (o.version, o.source, o.execution_id, o.job_id, timestamp(o.observed_at),
            o.state.value, o.quality.value, timestamp(o.started_at), timestamp(o.finished_at),
            tuple((m.name, m.unit, m.value) for m in o.metrics))


def expected_key(e):
    return (e.record_id, e.source, e.job_id, timestamp(e.window_start),
            timestamp(e.window_end), e.fields)


def microseconds(delta):
    return (delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds


@dataclass(frozen=True, slots=True)
class Proposal:
    proposal_id: str
    execution: tuple[str, str]
    outcome: Outcome
    candidates: tuple[Expected, ...]
    reasons: tuple[str, ...]
    observations: tuple[Observation, ...]
    competing_executions: tuple[tuple[str, str], ...]


def contradictions(group):
    problems = []
    for field in ("job_id", "started_at", "finished_at", "state"):
        values = {getattr(o, field) for o in group}
        values.discard(None)
        if field == "state":
            values.discard(State.UNKNOWN)
        if len(values) > 1:
            problems.append(field)
    metrics = defaultdict(set)
    for o in group:
        for m in o.metrics:
            metrics[m.name].add((m.unit, m.value))
    if any(len(values) > 1 for values in metrics.values()):
        problems.append("metrics")
    return tuple(problems)


def decide(group, records, policy):
    problems = contradictions(group)
    if problems:
        return Outcome.CONFLICT, (), problems
    most_recent = max(o.observed_at for o in group)
    latest = tuple(o for o in group if o.observed_at == most_recent)
    if any(o.quality is not Quality.COMPLETE for o in latest):
        return Outcome.INCOMPLETE, (), ("acquisition-quality",)
    if any(o.state is State.UNKNOWN or o.started_at is None or
           (o.state in (State.SUCCEEDED, State.FAILED) and o.finished_at is None)
           for o in latest):
        return Outcome.INCOMPLETE, (), ("missing-execution-data",)
    observation = latest[0]
    start = observation.started_at
    candidates = tuple(
        e for e in records
        if start - e.window_start >= -policy.early and start - e.window_end < policy.late
    )
    if not candidates:
        return Outcome.NOT_FOUND, (), ("no-record-in-window",)
    if len(candidates) > 1:
        return Outcome.AMBIGUOUS, candidates, ("overlapping-candidate-windows",)
    return Outcome.UNIQUE, candidates, ("same-source-job-and-window",)


def reconcile(observations, expected, policy):
    """Devuelve propuestas inmutables, ordenadas por identidad de ejecución."""
    if type(policy) is not Policy:
        raise ContractError("se requiere una política explícita")
    by_id = {}
    for e in expected:
        if type(e) is not Expected:
            raise ContractError("registro esperado inválido")
        if e.record_id in by_id and by_id[e.record_id] != e:
            raise ContractError("un record_id tiene definiciones distintas")
        by_id[e.record_id] = e
    records = defaultdict(list)
    for e in sorted(by_id.values(), key=lambda e: e.record_id):
        records[(e.source, e.job_id)].append(e)
    groups = defaultdict(set)
    for o in observations:
        if type(o) is not Observation:
            raise ContractError("observación no normalizada")
        groups[o.execution].add(o)
    decisions = []
    contenders = defaultdict(set)
    for execution, items in sorted(groups.items()):
        group = tuple(sorted(items, key=lambda o: canonical(observed_key(o))))
        index_key = group[0].source, group[0].job_id
        status, candidates, reasons = decide(group, records.get(index_key, ()), policy)
        decisions.append((execution, group, status, candidates, reasons))
        for candidate in candidates:
            contenders[candidate.record_id].add(execution)

    output = []
    for execution, group, status, candidates, reasons in decisions:
        rivals = ()
        if status is Outcome.UNIQUE:
            rivals = tuple(sorted(contenders[candidates[0].record_id] - {execution}))
            if rivals:
                status, reasons = Outcome.CONFLICT, ("record-claimed-by-other-executions",)
        evidence = ("dp-004a/proposal-v1", execution, status.value, reasons, rivals,
                    microseconds(policy.early), microseconds(policy.late),
                    tuple(observed_key(o) for o in group),
                    tuple(expected_key(e) for e in candidates))
        proposal_id = hashlib.sha256(canonical(evidence).encode("ascii")).hexdigest()
        output.append(Proposal(proposal_id, execution, status, candidates, reasons, group, rivals))
    return tuple(output)
