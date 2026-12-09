"""Adaptador e inventario ficticios; no consultan un destino."""
from dataclasses import replace
from datetime import datetime, timedelta

from domain import ContractError, Expected, Policy, State, identifier
from registration_plan import Snapshot
from review import Case
from synthetic import normalize


def raw_observation(**changes):
    return {
        "version": 1, "source": "fuente-ficticia", "execution_id": "copia-01",
        "job_id": "trabajo-ficticio", "started_at": "2038-02-20T23:59:30Z",
        "finished_at": "2038-02-21T00:00:00Z", "observed_at": "2038-02-21T00:00:05Z",
        "state": "succeeded", "quality": "complete",
    } | changes


def from_fictional_source(raw):
    if type(raw) is not dict:
        raise ContractError("la fila ficticia debe ser un objeto")
    state = raw.get("state")
    if type(state) is str and state not in {s.value for s in State}:
        identifier(state, "estado ficticio no normalizado")
        # No se inventa una equivalencia productiva de warning u otros estados.
        raw = raw | {"state": State.UNKNOWN.value}
    return normalize(raw)


def expected_record(record_id="registro-ficticio-01", **changes):
    row = Expected(record_id, "fuente-ficticia", "trabajo-ficticio",
                   datetime.fromisoformat("2038-02-20T23:58:00+00:00"),
                   datetime.fromisoformat("2038-02-21T00:00:00+00:00"))
    return replace(row, **changes)


def example():
    return Case(1, (from_fictional_source(raw_observation()),), (expected_record(),),
                Policy(timedelta(0), timedelta(0)), Snapshot("rev-ficticia-00", ()),
                "rev-ficticia-00")
