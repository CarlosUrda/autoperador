from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta, timezone
from itertools import permutations
import unittest

from domain import ContractError, Expected, Metric, Policy, Quality, State
from reconcile import Outcome, reconcile
from synthetic import SyntheticAcquisition, demo, normalize


ZERO = timedelta(0)
EXACT = Policy(ZERO, ZERO)


class DP004ATest(unittest.TestCase):
    def setUp(self):
        self.raw, = SyntheticAcquisition().collect()
        self.obs = normalize(self.raw)
        self.start = self.obs.started_at
        self.row = Expected("reg-01", self.obs.source, self.obs.job_id,
                            self.start - timedelta(minutes=1),
                            self.start + timedelta(minutes=1))
        self.positive, = reconcile([self.obs], [self.row], EXACT)

    def test_complete_proposal_and_demo(self):
        p = self.positive
        self.assertEqual(p.execution, (self.obs.source, self.obs.execution_id))
        self.assertEqual(p.outcome, Outcome.UNIQUE)
        self.assertEqual(p.candidates, (self.row,))
        self.assertEqual(p.reasons, ("same-source-job-and-window",))
        self.assertEqual(p.observations, (self.obs,))
        self.assertEqual(p.competing_executions, ())
        self.assertRegex(p.proposal_id, r"^[0-9a-f]{64}$")
        self.assertEqual(demo(), (p,))

    def test_missing_and_wrong_job(self):
        for rows in ([], [replace(self.row, job_id="otro")]):
            p, = reconcile([self.obs], rows, EXACT)
            self.assertEqual((p.outcome, p.candidates, p.reasons),
                             (Outcome.NOT_FOUND, (), ("no-record-in-window",)))

    def test_ambiguity_and_input_order(self):
        row_b = replace(self.row, record_id="reg-02")
        for rows in permutations((self.row, row_b)):
            p, = reconcile([self.obs], rows, EXACT)
            self.assertEqual((p.outcome, p.candidates), (Outcome.AMBIGUOUS, (self.row, row_b)))
            self.assertNotEqual(p.proposal_id, self.positive.proposal_id)

    def test_same_id_different_sources(self):
        obs2 = replace(self.obs, source="inventado-b")
        row2 = replace(self.row, source=obs2.source, record_id="reg-b")
        expected = (self.positive, reconcile([obs2], [row2], EXACT)[0])
        for batch in permutations((self.obs, obs2)):
            self.assertEqual(reconcile(batch, [row2, self.row], EXACT), expected)
        self.assertNotEqual(expected[0].proposal_id, expected[1].proposal_id)

    def test_duplicate_and_utc_identity(self):
        plus2 = timezone(timedelta(hours=2))
        same = normalize({**self.raw, "observed_at": self.obs.observed_at.astimezone(
            plus2).isoformat()})
        self.assertEqual(reconcile([same, self.obs, self.obs], [self.row, self.row], EXACT),
                         (self.positive,))

    def test_later_read_same_execution_not_another_execution(self):
        later = replace(self.obs, observed_at=self.obs.observed_at + timedelta(seconds=1))
        p, = reconcile([later, self.obs, later], [self.row], EXACT)
        self.assertEqual(p.execution, self.positive.execution)
        self.assertEqual(p.outcome, Outcome.UNIQUE)
        self.assertEqual(p.observations, (self.obs, later))
        self.assertNotEqual(p.proposal_id, self.positive.proposal_id)

    def test_new_execution_same_record_conflicts_not_silent_duplicate(self):
        other = replace(self.obs, execution_id="ej-002")
        p, q = reconcile([other, self.obs], [self.row], EXACT)
        for actual, rival in ((p, q), (q, p)):
            self.assertEqual(actual.outcome, Outcome.CONFLICT)
            self.assertEqual(actual.candidates, (self.row,))
            self.assertEqual(actual.reasons, ("record-claimed-by-other-executions",))
            self.assertEqual(actual.competing_executions, (rival.execution,))

    def test_conflicting_known_facts_and_arbitrary_job_id(self):
        changed = replace(self.obs, job_id="unknown", state=State.FAILED)
        for values in permutations((self.obs, changed)):
            p, = reconcile(values, [self.row], EXACT)
            self.assertEqual((p.outcome, p.candidates, p.reasons),
                             (Outcome.CONFLICT, (), ("job_id", "state")))

    def test_absence_zero_and_unit_conflict(self):
        empty = replace(self.obs, metrics=())
        self.assertEqual(empty.metrics, ())
        self.assertEqual(self.obs.metrics, (Metric("errores", "eventos", 0),))
        p, = reconcile([empty, self.obs], [self.row], EXACT)
        self.assertEqual(p.outcome, Outcome.UNIQUE)
        self.assertEqual(len(p.observations), 2)
        self.assertNotEqual(reconcile([empty], [self.row], EXACT)[0].proposal_id,
                            self.positive.proposal_id)
        changed = replace(self.obs, metrics=(Metric("errores", "milisegundos", 0),))
        p, = reconcile([self.obs, changed], [self.row], EXACT)
        self.assertEqual((p.outcome, p.reasons), (Outcome.CONFLICT, ("metrics",)))

    def test_unknown_incomplete_error_and_missing_finish(self):
        cases = (replace(self.obs, state=State.UNKNOWN),
                 replace(self.obs, quality=Quality.UNKNOWN),
                 replace(self.obs, quality=Quality.INCOMPLETE),
                 replace(self.obs, quality=Quality.ERROR),
                 replace(self.obs, started_at=None),
                 replace(self.obs, finished_at=None))
        for observation in cases:
            with self.subTest(observation=observation):
                p, = reconcile([observation], [self.row], EXACT)
                self.assertEqual((p.outcome, p.candidates), (Outcome.INCOMPLETE, ()))

    def test_newer_error_does_not_inherit_historical_success(self):
        error = replace(self.obs, state=State.UNKNOWN, quality=Quality.ERROR,
                        observed_at=self.obs.observed_at + timedelta(seconds=1))
        p, = reconcile([self.obs, error], [self.row], EXACT)
        self.assertEqual((p.outcome, p.reasons), (Outcome.INCOMPLETE, ("acquisition-quality",)))

    def test_tied_conflicting_quality_is_conservative(self):
        error = replace(self.obs, quality=Quality.ERROR)
        for observations in permutations((self.obs, error)):
            p, = reconcile(observations, [self.row], EXACT)
            self.assertEqual(p.outcome, Outcome.INCOMPLETE)

    def test_match_is_not_success(self):
        failed = replace(self.obs, state=State.FAILED)
        p, = reconcile([failed], [self.row], EXACT)
        self.assertEqual(p.outcome, Outcome.UNIQUE)
        self.assertIs(p.observations[0].state, State.FAILED)

    def test_tolerance_is_explicit_with_half_open_bounds(self):
        after = replace(self.row, window_start=self.start + timedelta(seconds=2))
        almost = Policy(timedelta(seconds=1), ZERO)
        early = Policy(timedelta(seconds=2), ZERO)
        self.assertEqual(reconcile([self.obs], [after], almost)[0].outcome, Outcome.NOT_FOUND)
        self.assertEqual(reconcile([self.obs], [after], early)[0].outcome, Outcome.UNIQUE)
        before = replace(self.row, window_end=self.start)
        self.assertEqual(reconcile([self.obs], [before], EXACT)[0].outcome, Outcome.NOT_FOUND)
        self.assertEqual(reconcile([self.obs], [before],
                                   Policy(ZERO, timedelta(microseconds=1)))[0].outcome,
                         Outcome.UNIQUE)

    def test_zone_and_calendar_day(self):
        self.assertEqual(self.obs.started_at, datetime.fromisoformat("2032-04-03T22:01:00Z"))
        self.assertEqual(self.positive.outcome, Outcome.UNIQUE)
        naive = self.start.replace(tzinfo=None)
        with self.assertRaises(ContractError):
            replace(self.row, window_start=naive)

    def test_invalid_wire_and_chronology(self):
        for changes in ({"version": True}, {"extra": "campo"}, {"version": 2},
                        {"observed_at": "2032-04-04T00:01:06"}, {"state": "ok"},
                        {"execution_id": ""}, {"execution_id": " ej"},
                        {"quality": None}, {"metrics": None}, {"metrics": [
                            {"name": "err", "unit": "eventos", "value": False}]},
                        {"finished_at": "2032-04-03T00:00:00+02:00"}):
            with self.subTest(changes=changes), self.assertRaises(ContractError):
                normalize(self.raw | changes)
        with self.assertRaises(ContractError):
            normalize({k: v for k, v in self.raw.items() if k != "observed_at"})

    def test_bad_expected_policy_and_duplicate_metric(self):
        with self.assertRaises(ContractError):
            reconcile([self.obs], [self.row, replace(self.row, job_id="otro")], EXACT)
        with self.assertRaises(ContractError):
            Policy(-timedelta(seconds=1), ZERO)
        with self.assertRaises(ContractError):
            replace(self.row, window_end=self.row.window_start)
        with self.assertRaises(ContractError):
            replace(self.obs, metrics=self.obs.metrics * 2)

    def test_canonical_metric_and_record_fields_order(self):
        metrics = (Metric("zeta", "ms", 2), Metric("alfa", "ms", 4))
        fields = (("zeta", "2"), ("alfa", "4"))
        a = reconcile([replace(self.obs, metrics=metrics)], [replace(self.row, fields=fields)], EXACT)
        b = reconcile([replace(self.obs, metrics=metrics[::-1])],
                      [replace(self.row, fields=fields[::-1])], EXACT)
        self.assertEqual(a, b)
        self.assertNotEqual(a[0].proposal_id, self.positive.proposal_id)

    def test_unicode_surrogates_rejected_before_proposal_identity(self):
        for value in ("\ud83d\ude00", "\ud800", "\udfff", "a\ud800b"):
            with self.subTest(value=ascii(value)), self.assertRaises(ContractError):
                replace(self.row, fields=(("texto", value),))

    def test_unicode_scalar_values_preserved_without_trimming(self):
        identities = set()
        for value in ("\U0001f600", "\U0001f601", "", "  ", " \U0001f600\t", "á", "a\u0301"):
            with self.subTest(value=value):
                row = replace(self.row, fields=(("texto", value),))
                p, = reconcile([self.obs], [row], EXACT)
                self.assertEqual(p.outcome, Outcome.UNIQUE)
                self.assertEqual(p.candidates[0].fields, (("texto", value),))
                self.assertEqual(reconcile([self.obs, self.obs], [row, row], EXACT), (p,))
                self.assertNotIn(p.proposal_id, identities)
                identities.add(p.proposal_id)

    def test_demo_identity_unchanged(self):
        p, = demo()
        self.assertEqual(p.proposal_id,
                         "9031841d8a6ef7110b2e17a0981ac7f164516df8cf493a300f338207fb84a300")

    def test_empty_batch_is_empty_and_models_are_frozen(self):
        self.assertEqual(reconcile([], [self.row], EXACT), ())
        with self.assertRaises(FrozenInstanceError):
            self.obs.source = "otro"
        with self.assertRaises(FrozenInstanceError):
            self.positive.outcome = Outcome.AMBIGUOUS


if __name__ == "__main__":
    unittest.main()
