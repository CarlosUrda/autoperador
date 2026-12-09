"""Estructuras inmutables del protocolo ficticio de lectura."""
from dataclasses import dataclass

from domain import ContractError, identifier


ORIGIN = "ejecuciones/v1"
DESTINATION = "registro/v1"
SOURCE_FIELDS = ("source", "execution_id", "job_id", "observed_at", "state", "quality",
                 "started_at", "finished_at", "errors", "errors_unit")
RECORD_FIELDS = ("record_id", "source", "job_id", "window_start", "window_end",
                 "linked_source", "linked_execution", "linked_proposal")
SCHEMAS = {ORIGIN: SOURCE_FIELDS, DESTINATION: RECORD_FIELDS}
MAX_PAGES = 128
MAX_PAGE_ROWS = 1024


@dataclass(frozen=True, slots=True)
class Scope:
    # Selección funcional; no garantiza aislamiento de identidades.
    source: str
    job: str

    def __post_init__(self):
        identifier(self.source, "scope.source")
        identifier(self.job, "scope.job")


@dataclass(frozen=True, slots=True)
class ExpectedRead:
    identity: str
    schema: str
    provenance: str
    scope: Scope

    def __post_init__(self):
        identifier(self.identity, "identity")
        identifier(self.provenance, "provenance")
        if type(self.schema) is not str or self.schema not in SCHEMAS or type(self.scope) is not Scope:
            raise ContractError("plan-de-captura-invalido")


@dataclass(frozen=True, slots=True)
class Manifest:
    identity: str
    schema: str
    provenance: str
    scope: Scope
    marker: str
    total: int
    page_sizes: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class Page:
    number: int
    marker: str
    columns: tuple[str, ...]
    rows: tuple[tuple, ...]


@dataclass(frozen=True, slots=True)
class Capture:
    accessible: bool
    before: Manifest | None
    after: Manifest | None
    pages: tuple[Page, ...]
    claims_complete: bool


@dataclass(frozen=True, slots=True)
class Reference:
    """Universo completo del fixture, declarado por el banco fuera del lector."""
    identity: str
    schema: str
    provenance: str
    marker: str
    rows: tuple[tuple, ...]


@dataclass(frozen=True, slots=True)
class Closure:
    origin: Reference
    destination: Reference
