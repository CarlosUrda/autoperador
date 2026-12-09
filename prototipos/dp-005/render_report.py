"""Representación de un informe ya calculado; no aplica el plan."""
from dataclasses import asdict
from datetime import datetime
import json
import sys

from fixtures import example
from review import review


def structured(report):
    data = asdict(report)
    for item, coverage in zip(data["coverage"], report.coverage, strict=True):
        item["status"] = coverage.status
    return json.dumps(data, ensure_ascii=False, sort_keys=True, default=_date)


def _date(value):
    if type(value) is not datetime:
        raise TypeError("tipo ajeno al informe")
    return value.isoformat()


def readable(report):
    rows = [f"Revisión en seco · {report.rule_version}",
            f"Revisión de partida: {report.planned_revision}; observada: {report.actual_revision}",
            f"Tolerancia ficticia: temprana {report.early_tolerance_us} µs; "
            f"tardía {report.late_tolerance_us} µs.",
            "Sin escrituras; las propuestas no son registros confirmados."]
    for item in report.findings:
        candidates = ", ".join(e.record_id for e in item.reconciliation.candidates) or "ninguno"
        rows.append(f"{item.execution[0]}/{item.execution[1]}: {item.kind.value} "
                    f"({item.reason}); candidatos: {candidates}"
                    + (" · revisión humana" if item.review_human else ""))
        for observation in item.reconciliation.observations:
            start = _date(observation.started_at) if observation.started_at is not None else "ausente"
            finish = _date(observation.finished_at) if observation.finished_at is not None else "ausente"
            metrics = ", ".join(f"{m.name}={m.value} {m.unit}" for m in observation.metrics) or "ausentes"
            rows.append(f"  {observation.job_id} · observado {_date(observation.observed_at)} · "
                        f"inicio {start} · fin {finish} · {observation.state.value}/{observation.quality.value}"
                        f" · métricas: {metrics}")
    for coverage in report.coverage:
        rows.append(f"{coverage.record.record_id}: {coverage.status}"
                    + (" (hay indicios sin hora de inicio)" if coverage.unknown_time else ""))
    for history in report.histories:
        rows.append(f"Historia sintética {history.execution[0]}/{history.execution[1]}: "
                    f"{history.record_id} · {history.lookup.value}"
                    + (" · pendiente de reconciliación" if history.pending else ""))
    return "\n".join(rows)


if __name__ == "__main__":
    if len(sys.argv) > 2 or (len(sys.argv) == 2 and sys.argv[1] != "--json"):
        raise SystemExit("uso: render_report.py [--json]")
    report = review(example())
    print(structured(report) if len(sys.argv) == 2 else readable(report))
