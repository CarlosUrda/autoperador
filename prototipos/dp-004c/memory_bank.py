"""DP-004C: banco cerrado de aplicación simulada, sin adaptador de escritura."""
from dataclasses import dataclass, replace
from datetime import timedelta
from enum import StrEnum
from hashlib import sha256
import json

from domain import ContractError, Policy, identifier
from reconcile import reconcile
from registration_plan import (
    Binding, Decision, DecisionKind, Plan, Snapshot, execution_key, plan_registration,
    proposal_key,
)
from synthetic import SyntheticAcquisition, demo as observation_demo, normalize


class Fixture(StrEnum):
    EMPTY = "empty"
    ONE = "one"
    TWO = "two"
    CONFLICT_AND_INSERT = "conflict-and-insert"
    HELD_AND_INSERT = "held-and-insert"


def _proposals(fixture):
    if type(fixture) is not Fixture:
        raise ContractError("se requiere un fixture cerrado de DP-004C")
    if fixture is Fixture.EMPTY:
        return ()
    raw, = SyntheticAcquisition().collect()
    template, = observation_demo()
    first, = template.candidates
    second = replace(first, record_id="reg-02", job_id="tarea-distinta")
    observations = [normalize(raw)]
    rows = [first]
    if fixture in (Fixture.TWO, Fixture.CONFLICT_AND_INSERT, Fixture.HELD_AND_INSERT):
        observations.append(normalize(raw | {"job_id": second.job_id, "execution_id": "ej-002"}))
        rows.append(second)
    if fixture is Fixture.CONFLICT_AND_INSERT:
        observations.append(normalize(raw | {"execution_id": "ej-003"}))
    if fixture is Fixture.HELD_AND_INSERT:
        observations.append(normalize(raw | {"execution_id": "ej-003", "quality": "incomplete"}))
    policy = Policy(timedelta(0), timedelta(0))
    if fixture is Fixture.CONFLICT_AND_INSERT:
        # Simula propuestas previas independientes reunidas para su registro.
        return tuple(p for observation in observations
                     for p in reconcile((observation,), rows, policy))
    return reconcile(observations, rows, policy)


def _revision(generation, bindings):
    payload = ("dp-004c/state-v1", generation,
               tuple((b.execution, b.proposal_id, b.record_id) for b in bindings))
    wire = json.dumps(payload, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    return sha256(wire.encode("ascii")).hexdigest()


@dataclass(frozen=True, slots=True)
class MemoryState:
    generation: int
    bindings: tuple[Binding, ...]

    def __post_init__(self):
        if type(self.generation) is not int or not 0 <= self.generation < 2**64:
            raise ContractError("generación: se requiere entero sin signo de 64 bits")
        # DP-004B ya verifica identidades y fija el orden canónico de los enlaces.
        normalized = Snapshot("normalizacion-sintetica", self.bindings)
        object.__setattr__(self, "bindings", normalized.bindings)

    @property
    def revision(self):
        return _revision(self.generation, self.bindings)

    def snapshot(self):
        return Snapshot(self.revision, self.bindings)


class Outcome(StrEnum):
    APPLIED = "applied"
    NO_CHANGE = "no-change"
    STALE = "stale"
    PLAN_MISMATCH = "plan-mismatch"
    BLOCKED = "blocked"
    SIMULATED_FAILURE = "simulated-failure"


@dataclass(frozen=True, slots=True)
class ApplyResult:
    outcome: Outcome
    state: MemoryState
    prepared_count: int = 0


def _check_fixture_and_state(fixture, state):
    if type(fixture) is not Fixture or type(state) is not MemoryState:
        raise ContractError("se requieren un fixture conocido y estado sintético")


def plan_fixture(fixture, state):
    _check_fixture_and_state(fixture, state)
    return plan_registration(_proposals(fixture), state.snapshot())


def _check_decisions(plan):
    if type(plan.decisions) is not tuple:
        raise ContractError("las decisiones del plan deben formar una tupla")
    for d in plan.decisions:
        if type(d) is not Decision or type(d.outcome) is not DecisionKind:
            raise ContractError("decisión no tipada")
        execution_key(d.execution)
        proposal_key(d.proposal_id)
        if d.record_id is not None:
            identifier(d.record_id, "record_id")
        identifier(d.reason, "reason")


def apply_fixture(fixture, state, plan, *, fail_after_first=False):
    """Verifica y aplica en un valor nuevo o devuelve el mismo objeto intacto."""
    _check_fixture_and_state(fixture, state)
    if type(plan) is not Plan or type(plan.based_on_revision) is not str:
        raise ContractError("plan sin revisión textual explícita")
    if type(fail_after_first) is not bool:
        raise ContractError("fail_after_first debe ser booleano")
    if plan.based_on_revision != state.revision:
        return ApplyResult(Outcome.STALE, state)

    _check_decisions(plan)
    expected = plan_fixture(fixture, state)
    if expected != plan:
        return ApplyResult(Outcome.PLAN_MISMATCH, state)
    if any(d.outcome in (DecisionKind.HELD, DecisionKind.CONFLICT) for d in expected.decisions):
        return ApplyResult(Outcome.BLOCKED, state)

    intents = tuple(d for d in expected.decisions if d.outcome is DecisionKind.INSERT_INTENT)
    if not intents:
        return ApplyResult(Outcome.NO_CHANGE, state)
    if state.generation == 2**64 - 1:
        raise ContractError("generación sintética agotada")
    pending = []
    for decision in intents:
        pending.append(Binding(decision.execution, decision.proposal_id, decision.record_id))
        if fail_after_first:
            # Punto de fallo cerrado para el banco: no se expone el candidato parcial.
            return ApplyResult(Outcome.SIMULATED_FAILURE, state, len(pending))
    # No hay mutación ni estado compartido; el llamador recibe un valor completo.
    next_state = MemoryState(state.generation + 1, state.bindings + tuple(pending))
    return ApplyResult(Outcome.APPLIED, next_state, len(pending))
