from dataclasses import asdict, replace
import json

from domain import Policy
from datetime import timedelta
from reconcile import reconcile
from synthetic import demo as demo_observations
from registration_plan import Binding, Snapshot, plan_registration


def scenarios():
    p, = demo_observations()
    o, = p.observations
    rival, = reconcile([replace(o, execution_id="ej-002")], p.candidates,
                       Policy(timedelta(0), timedelta(0)))
    empty = Snapshot("rev-inicial", ())
    # Estado simulado de una ejecución anterior, no ejecutamos el plan.
    previous = Snapshot("rev-simulada", (Binding(p.execution, p.proposal_id,
                                                 p.candidates[0].record_id),))
    return {
        "alta_propuesta": plan_registration([p], empty),
        "repeticion": plan_registration([p, p], previous),
        "disputa": plan_registration([rival, p], empty),
    }


if __name__ == "__main__":
    print(json.dumps({key: asdict(value) for key, value in scenarios().items()},
                     ensure_ascii=False, sort_keys=True))
