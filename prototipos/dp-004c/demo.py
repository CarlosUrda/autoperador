import json

from memory_bank import Fixture, MemoryState, apply_fixture, plan_fixture


def demo():
    start = MemoryState(0, ())
    plan = plan_fixture(Fixture.TWO, start)
    applied = apply_fixture(Fixture.TWO, start, plan)
    failure = apply_fixture(Fixture.TWO, start, plan, fail_after_first=True)
    stale = apply_fixture(Fixture.TWO, applied.state, plan)
    refreshed = plan_fixture(Fixture.TWO, applied.state)
    replay = apply_fixture(Fixture.TWO, applied.state, refreshed)
    return {
        label: {"outcome": result.outcome, "generation": result.state.generation,
                "revision": result.state.revision, "bindings": len(result.state.bindings),
                "prepared": result.prepared_count}
        for label, result in (("applied", applied), ("injected_failure", failure),
                              ("stale", stale), ("replanned_no_change", replay))
    }


if __name__ == "__main__":
    print(json.dumps(demo(), sort_keys=True))
