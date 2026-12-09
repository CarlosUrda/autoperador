"""Contrato cerrado de adquisición ficticia. Ningún efecto, ni siquiera en el fixture."""
from collections import Counter, defaultdict
from dataclasses import dataclass, replace

from domain import ContractError, Expected, Policy, identifier
from reconcile import contradictions
from registration_plan import Binding, Snapshot
from review import Case, Report, review
from synthetic import instant, normalize


from capture_contract import (
    Capture, Closure, DESTINATION, ExpectedRead, Manifest, MAX_PAGES, MAX_PAGE_ROWS, ORIGIN,
    Page, Reference, SCHEMAS, Scope,
)


@dataclass(frozen=True, slots=True)
class Evidence:
    expected_identity: str
    observed_identity: str
    schema: str
    provenance: str
    scope: Scope
    marker_before: str
    marker_after: str
    total_rows: int
    page_sizes: tuple[int, ...]
    repeated_pages: int
    claimed_complete: bool


@dataclass(frozen=True, slots=True)
class Outcome:
    status: str
    diagnostics: tuple[str, ...]
    needs_human: bool
    source_evidence: Evidence | None = None
    destination_evidence: Evidence | None = None
    report: Report | None = None
    coverage_scope: Scope | None = None


def require(condition, reason):
    if not condition:
        raise ContractError(reason)


def _verify_manifest(m, e):
    require(type(m) is Manifest, "manifiesto-ausente")
    require(type(m.identity) is str and m.identity == e.identity, "identidad-incorrecta")
    require(type(m.schema) is str and m.schema == e.schema, "esquema-o-version-incorrectos")
    require(type(m.provenance) is str and m.provenance == e.provenance, "procedencia-incorrecta")
    require(type(m.scope) is Scope and m.scope == e.scope, "alcance-incorrecto")
    identifier(m.marker, "marcador")
    require(type(m.total) is int and m.total >= 0 and type(m.page_sizes) is tuple,
            "manifiesto-total-invalido")
    require(len(m.page_sizes) <= MAX_PAGES and all(type(n) is int and 0 < n <= MAX_PAGE_ROWS
            for n in m.page_sizes), "manifiesto-paginas-invalidas")
    require(sum(m.page_sizes) == m.total, "manifiesto-total-incoherente")


def validate_capture(cap, expected):
    require(type(cap) is Capture, "captura-ausente")
    require(type(cap.accessible) is bool and type(cap.claims_complete) is bool, "indicadores-invalidos")
    require(cap.accessible, "captura-inaccesible")
    _verify_manifest(cap.before, expected)
    _verify_manifest(cap.after, expected)
    require(cap.before == cap.after, "evidencia-cambio-durante-captura")
    require(cap.claims_complete, "captura-declarada-incompleta")
    require(type(cap.pages) is tuple and len(cap.pages) <= MAX_PAGES * 2,
            "paginas-invalidas-o-fuera-de-limite")
    m = cap.before
    schema = SCHEMAS[expected.schema]
    found = {}
    repeats = 0
    for p in cap.pages:
        require(type(p) is Page and type(p.number) is int and
                0 <= p.number < len(m.page_sizes), "pagina-fuera-de-cobertura")
        require(type(p.marker) is str and p.marker == m.marker, "pagina-de-otra-revision")
        require(type(p.columns) is tuple and len(p.columns) == len(schema)
                and all(type(x) is str for x in p.columns) and set(p.columns) == set(schema),
                "columnas-obligatorias-ausentes-duplicadas-o-ajenas")
        require(type(p.rows) is tuple and len(p.rows) == m.page_sizes[p.number],
                "pagina-con-total-incorrecto")
        ordered = tuple(p.columns.index(field) for field in schema)
        rows = []
        for raw in p.rows:
            require(type(raw) is tuple and len(raw) == len(schema), "fila-con-forma-incorrecta")
            require(all(type(v) in (str,int,type(None)) for v in raw), "tipo-de-celda-invalido")
            rows.append(tuple(raw[i] for i in ordered))
        data = tuple(rows)
        if p.number in found:
            require(found[p.number] == data, "pagina-repetida-incompatible")
            repeats += 1
        else:
            found[p.number] = data
    require(len(found) == len(m.page_sizes), "paginacion-incompleta")
    rows = tuple(dict(zip(schema,row,strict=True)) for i in range(len(found)) for row in found[i])
    require(len(rows) == m.total, "cobertura-total-incompleta")
    return rows, Evidence(expected.identity,m.identity,m.schema,m.provenance,m.scope,
                          m.marker,cap.after.marker,m.total,m.page_sizes,repeats,cap.claims_complete)


def _prove_closure(rows, evidence, reference):
    require(type(reference) is Reference, "prueba-de-cierre-ausente")
    require((reference.identity, reference.schema, reference.provenance, reference.marker) ==
            (evidence.expected_identity, evidence.schema, evidence.provenance, evidence.marker_after),
            "prueba-de-cierre-no-corresponde-a-lectura")
    schema = SCHEMAS[evidence.schema]
    require(type(reference.rows) is tuple and len(reference.rows) <= MAX_PAGES * MAX_PAGE_ROWS
            and all(type(r) is tuple and len(r) == len(schema)
                    and all(type(v) in (str,int,type(None)) for v in r) for r in reference.rows),
            "universo-de-referencia-invalido")
    # Multiconjuntos físicos completos; no basta con un total ni un hash.
    captured = Counter(tuple(row[k] for k in schema) for row in rows)
    require(captured == Counter(reference.rows), "universo-de-evidencia-no-cerrado")


def _observations(rows, scope):
    histories = defaultdict(list)
    by_stamp = {}
    for raw in rows:
        require(type(raw["errors"]) is int and raw["errors"] >= 0, "valor-de-metrica-invalido")
        require(type(raw["errors_unit"]) is str and raw["errors_unit"] == "eventos",
                "unidad-de-metrica-invalida")
        fields = {k:v for k,v in raw.items() if k not in ("errors","errors_unit")}
        obs = normalize(fields | {"version":1,"metrics":[
            {"name":"errores","unit":raw["errors_unit"],"value":raw["errors"]}]})
        require(obs.quality.value == "complete", "calidad-de-observacion-insuficiente")
        key = (*obs.execution,obs.observed_at)
        # Exactitud del duplicado tras resolver el orden de columnas, no por hash.
        if key in by_stamp:
            require(by_stamp[key] == raw, "observacion-duplicada-contradictoria")
        else:
            by_stamp[key] = raw
            histories[obs.execution].append(obs)
    relevant = {key: items for key, items in histories.items()
                if any((o.source,o.job_id) == (scope.source,scope.job) for o in items)}
    require(not any(contradictions(items) for items in relevant.values()),
            "historia-de-ejecucion-contradictoria")
    return tuple(obs for key in sorted(relevant) for obs in
                 sorted(relevant[key], key=lambda item:item.observed_at))


def _records(rows, revision):
    seen = {}
    expected, bindings = [], []
    for r in rows:
        row = Expected(r["record_id"],r["source"],r["job_id"],
                       instant(r["window_start"],"window_start"),instant(r["window_end"],"window_end"))
        if row.record_id in seen:
            require(seen[row.record_id] == r, "candidato-duplicado-contradictorio")
            continue
        seen[row.record_id] = r
        expected.append(row)
        link = (r["linked_source"],r["linked_execution"],r["linked_proposal"])
        if any(x is not None for x in link):
            require(all(type(x) is str for x in link) and link[0] == row.source,
                    "enlace-incompleto-o-ajeno")
            bindings.append(Binding((link[0],link[1]),link[2],row.record_id))
    return tuple(sorted(expected,key=lambda row:row.record_id)), Snapshot(revision,tuple(bindings))


def analyze(origin, destination, origin_plan, destination_plan, planned_revision, policy, *, closure=None):
    """No invoca DP-005 si falla uno de los requisitos de adquisición."""
    source_evidence = dest_evidence = None
    phase = "plan"
    try:
        require(type(origin_plan) is ExpectedRead and origin_plan.schema == ORIGIN and
                type(destination_plan) is ExpectedRead and destination_plan.schema == DESTINATION and
                type(policy) is Policy and origin_plan.scope == destination_plan.scope,
                "planes-o-politica-incompatibles")
        identifier(planned_revision,"planned_revision")
        require(type(closure) is Closure, "prueba-de-cierre-ausente")
        phase = "origen"
        o, source_evidence = validate_capture(origin.read(),origin_plan)
        observations = _observations(o,origin_plan.scope)
        _prove_closure(o,source_evidence,closure.origin)
        phase = "destino"
        d, dest_evidence = validate_capture(destination.read(),destination_plan)
        require(dest_evidence.marker_after == planned_revision,"revision-de-partida-obsoleta")
        expected, snapshot = _records(d,dest_evidence.marker_after)
        _prove_closure(d,dest_evidence,closure.destination)
        phase = "composicion"
        report = review(Case(1,observations,expected,policy,snapshot,planned_revision))
        # Limit only published coverage. DP-005 needed every candidate and binding
        # for conflict decisions; these are not filtered before reviewing.
        scope = origin_plan.scope
        coverage = tuple(c for c in report.coverage
                         if (c.record.source,c.record.job_id) == (scope.source,scope.job))
        report = replace(report,coverage=coverage)
    except ContractError as error:
        return Outcome("adquisicion-retenida",(f"{phase}: {error}",),True,
                       source_evidence,dest_evidence)
    except OSError:
        if phase not in ("origen", "destino"):
            raise
        return Outcome("adquisicion-retenida",(f"{phase}: captura-inaccesible",),True,
                       source_evidence,dest_evidence)
    return Outcome("revision-en-seco",(),any(f.review_human for f in report.findings),
                   source_evidence,dest_evidence,report,coverage_scope=scope)
