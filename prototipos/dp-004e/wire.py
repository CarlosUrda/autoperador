"""Protocolo cerrado DP-004E: un objeto JSON UTF-8 acotado y EOF."""
import json

from domain import ContractError, identifier
from memory_bank import Fixture
from registration_plan import Decision, DecisionKind, Plan, proposal_key
from sqlite_bank import Receipt, Request, Result, ResultKind


VERSION = 1
MAX_REQUEST = 16384
MAX_RESPONSE = 4096
MAX_DIAGNOSTIC = 1024
MAX_DECISIONS = 32


class ProtocolError(ValueError):
    pass


def read_frame(stream, cap):
    data = stream.read(cap + 1)
    if len(data) > cap:
        raise ProtocolError("frame demasiado grande")
    return data


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ProtocolError("clave JSON duplicada")
        result[key] = value
    return result


def _non_integer(_):
    raise ProtocolError("número no permitido")


def _integer(raw):
    if len(raw) > 3:
        raise ProtocolError("entero fuera del protocolo")
    return int(raw)


def _parse(frame, cap):
    if type(frame) is not bytes or not 0 < len(frame) <= cap:
        raise ProtocolError("tamaño de frame inválido")
    try:
        return json.loads(frame.decode("utf-8", errors="strict"), object_pairs_hook=_pairs,
                          parse_constant=_non_integer, parse_float=_non_integer,
                          parse_int=_integer)
    except (UnicodeError, RecursionError, json.JSONDecodeError) as exc:
        raise ProtocolError("JSON UTF-8 inválido") from exc


def _object(value, *keys):
    if type(value) is not dict or set(value) != set(keys):
        raise ProtocolError("esquema de objeto no admitido")
    return value


def _version(data):
    if type(data["version"]) is not int or data["version"] != VERSION:
        raise ProtocolError("versión no admitida")


def _enum(enum, value):
    if type(value) is not str:
        raise ProtocolError("variante no textual")
    try:
        return enum(value)
    except ValueError as exc:
        raise ProtocolError("variante no admitida") from exc


def _emit(data, cap):
    try:
        payload = json.dumps(data, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":"), allow_nan=False).encode("utf-8", "strict")
    except (UnicodeError, TypeError, ValueError, RecursionError) as exc:
        raise ProtocolError("objeto no serializable") from exc
    if len(payload) > cap:
        raise ProtocolError("frame demasiado grande")
    return payload


def _decision_wire(d):
    return {"execution": list(d.execution), "proposal_id": d.proposal_id,
            "record_id": d.record_id, "outcome": d.outcome.value, "reason": d.reason}


def encode_request(request):
    if type(request) is not Request:
        raise ProtocolError("encargo no tipado")
    frame = _emit({"version": VERSION, "attempt": request.attempt,
                   "destination": request.destination, "fixture": request.fixture.value,
                   "expected_revision": request.expected_revision,
                   "plan": {"based_on_revision": request.plan.based_on_revision,
                            "decisions": [_decision_wire(d) for d in request.plan.decisions]}},
                  MAX_REQUEST)
    if decode_request(frame) != request:
        raise ProtocolError("encargo no reversible")
    return frame


def decode_request(frame):
    data = _object(_parse(frame, MAX_REQUEST), "version", "attempt", "destination",
                   "fixture", "expected_revision", "plan")
    _version(data)
    plan = _object(data["plan"], "based_on_revision", "decisions")
    if type(plan["decisions"]) is not list or len(plan["decisions"]) > MAX_DECISIONS:
        raise ProtocolError("lista de decisiones no admitida")
    decisions = []
    try:
        for d in plan["decisions"]:
            _object(d, "execution", "proposal_id", "record_id", "outcome", "reason")
            if type(d["execution"]) is not list or len(d["execution"]) != 2:
                raise ProtocolError("identidad de ejecución no admitida")
            decisions.append(Decision(tuple(d["execution"]), d["proposal_id"], d["record_id"],
                                      _enum(DecisionKind, d["outcome"]), d["reason"]))
        return Request(data["attempt"], data["destination"], _enum(Fixture, data["fixture"]),
                       data["expected_revision"], Plan(plan["based_on_revision"], tuple(decisions)))
    except ContractError as exc:
        raise ProtocolError("encargo fuera del contrato tipado") from exc


def encode_response(request, result):
    r = result.receipt
    receipt = None if r is None else {
        "attempt": r.attempt, "outcome": r.outcome.value, "before_revision": r.before_revision,
        "after_revision": r.after_revision, "added": r.added,
    }
    return _emit({"version": VERSION, "attempt": request.attempt, "destination": request.destination,
                  "outcome": result.outcome.value, "current_revision": result.current_revision,
                  "receipt": receipt}, MAX_RESPONSE)


def decode_response(frame, request):
    data = _object(_parse(frame, MAX_RESPONSE), "version", "attempt", "destination",
                   "outcome", "current_revision", "receipt")
    _version(data)
    if data["attempt"] != request.attempt or data["destination"] != request.destination:
        raise ProtocolError("respuesta no correlacionada")
    outcome = _enum(ResultKind, data["outcome"])
    current = data["current_revision"]
    receipt = data["receipt"]
    try:
        if current is not None:
            proposal_key(current)
        if outcome in (ResultKind.APPLIED, ResultKind.NO_CHANGE, ResultKind.REPLAY):
            proposal_key(current)
            r = _object(receipt, "attempt", "outcome", "before_revision", "after_revision", "added")
            if r["attempt"] != request.attempt or r["before_revision"] != request.expected_revision:
                raise ProtocolError("recibo no correlacionado con el encargo")
            proposal_key(r["before_revision"])
            proposal_key(r["after_revision"])
            historical = _enum(ResultKind, r["outcome"])
            added = r["added"]
            if type(added) is not int or not (
                (historical is ResultKind.APPLIED and 0 < added <= MAX_DECISIONS
                 and r["before_revision"] != r["after_revision"]) or
                (historical is ResultKind.NO_CHANGE and added == 0
                 and r["before_revision"] == r["after_revision"])
            ):
                raise ProtocolError("recibo histórico incoherente")
            intents = sum(d.outcome is DecisionKind.INSERT_INTENT for d in request.plan.decisions)
            if added != intents:
                raise ProtocolError("recibo no concuerda con las altas del plan")
            if outcome is not ResultKind.REPLAY and (
                historical is not outcome or current != r["after_revision"]
            ):
                raise ProtocolError("respuesta y recibo no coinciden")
            return Result(outcome, current, Receipt(r["attempt"], historical,
                                                   r["before_revision"], r["after_revision"], added))
        if receipt is not None:
            raise ProtocolError("resultado no exitoso con recibo")
        if outcome in (ResultKind.STALE, ResultKind.PLAN_MISMATCH, ResultKind.BLOCKED,
                       ResultKind.ATTEMPT_MISMATCH, ResultKind.WRONG_DESTINATION):
            proposal_key(current)
    except ContractError as exc:
        raise ProtocolError("revisión inválida") from exc
    return Result(outcome, current)
