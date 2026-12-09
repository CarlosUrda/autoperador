from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol

from domain import ContractError, Expected, Metric, Observation, Policy, Quality, State
from reconcile import Proposal, reconcile


class Acquisition(Protocol):
    def collect(self) -> Iterable[Mapping[str, object]]: ...


class ProposalDestination(Protocol):
    """Frontera candidata, no invocada ni implementada por el prototipo."""
    def receive(self, proposals: tuple[Proposal, ...]) -> None: ...


def instant(value, field, optional=False):
    if optional and value is None:
        return None
    if type(value) is not str or "T" not in value:
        raise ContractError(f"{field}: se requiere texto ISO con T y zona")
    try:
        return datetime.fromisoformat(value)
    except ValueError as exc:
        raise ContractError(f"{field}: fecha inválida") from exc


REQUIRED = {"version", "source", "execution_id", "job_id", "observed_at", "state", "quality"}
OPTIONAL = {"started_at", "finished_at", "metrics"}


def normalize(raw: Mapping[str, object]) -> Observation:
    if not isinstance(raw, Mapping) or not REQUIRED <= raw.keys() <= REQUIRED | OPTIONAL:
        raise ContractError("campos de observación ausentes o desconocidos")
    items = raw.get("metrics", [])
    if type(items) is not list:
        raise ContractError("metrics debe ser una lista")
    metrics = []
    for item in items:
        if not isinstance(item, Mapping) or item.keys() != {"name", "unit", "value"}:
            raise ContractError("campos de métrica inválidos")
        metrics.append(Metric(item["name"], item["unit"], item["value"]))
    try:
        state, quality = State(raw["state"]), Quality(raw["quality"])
    except (ValueError, TypeError) as exc:
        raise ContractError("estado o calidad no reconocidos; declarar unknown explícitamente") from exc
    return Observation(
        source=raw["source"], execution_id=raw["execution_id"], job_id=raw["job_id"],
        observed_at=instant(raw["observed_at"], "observed_at"), state=state, quality=quality,
        started_at=instant(raw.get("started_at"), "started_at", True),
        finished_at=instant(raw.get("finished_at"), "finished_at", True),
        metrics=tuple(metrics), version=raw["version"],
    )


@dataclass(frozen=True)
class SyntheticAcquisition:
    def collect(self):
        return ({
            "version": 1, "source": "inventado-a", "execution_id": "ej-001",
            "job_id": "tarea-ficticia", "state": "succeeded", "quality": "complete",
            "started_at": "2032-04-04T00:01:00+02:00",
            "finished_at": "2032-04-04T00:01:05+02:00",
            "observed_at": "2032-04-04T00:01:06+02:00",
            "metrics": [{"name": "errores", "unit": "eventos", "value": 0}],
        },)


def propose(acquisition: Acquisition, expected: Iterable[Expected], policy: Policy):
    return reconcile((normalize(raw) for raw in acquisition.collect()), expected, policy)


def demo():
    expected = Expected("reg-01", "inventado-a", "tarea-ficticia",
                        datetime.fromisoformat("2032-04-03T22:00:00+00:00"),
                        datetime.fromisoformat("2032-04-03T22:02:00+00:00"))
    return propose(SyntheticAcquisition(), (expected,), Policy(timedelta(0), timedelta(0)))


if __name__ == "__main__":
    import json
    from dataclasses import asdict

    print(json.dumps([asdict(p) for p in demo()], default=datetime.isoformat,
                     ensure_ascii=False, sort_keys=True))
