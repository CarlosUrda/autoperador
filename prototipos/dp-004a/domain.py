from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import StrEnum


class ContractError(ValueError):
    """Entrada fuera del contrato; no es una decisión de conciliación."""


class State(StrEnum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    UNKNOWN = "unknown"


class Quality(StrEnum):
    COMPLETE = "complete"
    INCOMPLETE = "incomplete"
    ERROR = "error"
    UNKNOWN = "unknown"


def identifier(value, field):
    if (type(value) is not str or not value or value != value.strip()
            or any(ord(c) < 32 or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF
                   for c in value)):
        raise ContractError(f"{field}: identificador inválido")
    return value


def utc(value, field, optional=False):
    if optional and value is None:
        return None
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ContractError(f"{field}: se requiere fecha con zona")
    try:
        # Guardar un datetime base, canónico e independiente de su tzinfo original.
        v = value.astimezone(timezone.utc)
        return datetime(v.year, v.month, v.day, v.hour, v.minute, v.second,
                        v.microsecond, tzinfo=timezone.utc)
    except (ValueError, OverflowError) as exc:
        raise ContractError(f"{field}: instante no representable en UTC") from exc


@dataclass(frozen=True, slots=True)
class Metric:
    name: str
    unit: str
    value: int

    def __post_init__(self):
        identifier(self.name, "metric.name")
        identifier(self.unit, "metric.unit")
        if type(self.value) is not int or not -(2**63) <= self.value < 2**63:
            raise ContractError("metric.value: se requiere entero de 64 bits")


@dataclass(frozen=True, slots=True)
class Observation:
    source: str
    execution_id: str
    job_id: str
    observed_at: datetime
    state: State
    quality: Quality
    started_at: datetime | None = None
    finished_at: datetime | None = None
    metrics: tuple[Metric, ...] = ()
    version: int = 1

    def __post_init__(self):
        if type(self.version) is not int or self.version != 1:
            raise ContractError("versión de observación no soportada")
        for field in ("source", "execution_id", "job_id"):
            identifier(getattr(self, field), field)
        if type(self.state) is not State or type(self.quality) is not Quality:
            raise ContractError("estado o calidad no normalizados")
        for field in ("observed_at", "started_at", "finished_at"):
            object.__setattr__(self, field, utc(getattr(self, field), field,
                                               optional=field != "observed_at"))
        if any(t is not None and t > self.observed_at
               for t in (self.started_at, self.finished_at)):
            raise ContractError("la ejecución no puede ser posterior a la observación")
        if self.started_at and self.finished_at and self.finished_at < self.started_at:
            raise ContractError("fin anterior al inicio")
        if self.state is State.RUNNING and self.finished_at is not None:
            raise ContractError("ejecución en curso con fin")
        if type(self.metrics) is not tuple or any(type(m) is not Metric for m in self.metrics):
            raise ContractError("metrics: tupla de métricas")
        if len({m.name for m in self.metrics}) != len(self.metrics):
            raise ContractError("nombres de métricas duplicados")
        object.__setattr__(self, "metrics", tuple(sorted(self.metrics, key=lambda m: m.name)))

    @property
    def execution(self):
        return self.source, self.execution_id


@dataclass(frozen=True, slots=True)
class Expected:
    record_id: str
    source: str
    job_id: str
    window_start: datetime
    window_end: datetime
    fields: tuple[tuple[str, str], ...] = ()

    def __post_init__(self):
        for field in ("record_id", "source", "job_id"):
            identifier(getattr(self, field), field)
        for field in ("window_start", "window_end"):
            object.__setattr__(self, field, utc(getattr(self, field), field))
        if self.window_start >= self.window_end:
            raise ContractError("intervalo esperado vacío o invertido")
        if type(self.fields) is not tuple:
            raise ContractError("fields: se requiere tupla")
        for pair in self.fields:
            if type(pair) is not tuple or len(pair) != 2 or type(pair[1]) is not str:
                raise ContractError("fields: pares nombre y texto")
            identifier(pair[0], "fields.name")
            if any(0xD800 <= ord(char) <= 0xDFFF for char in pair[1]):
                raise ContractError("fields.value: se requieren escalares Unicode")
        if len(dict(self.fields)) != len(self.fields):
            raise ContractError("nombres de campos duplicados")
        object.__setattr__(self, "fields", tuple(sorted(self.fields)))


@dataclass(frozen=True, slots=True)
class Policy:
    early: timedelta
    late: timedelta

    def __post_init__(self):
        for tolerance in (self.early, self.late):
            if type(tolerance) is not timedelta or tolerance < timedelta(0):
                raise ContractError("tolerancia inválida")
