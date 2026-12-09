from dataclasses import FrozenInstanceError, replace
from datetime import timedelta
from itertools import permutations
import json
import unittest

from domain import ContractError, Metric, Policy, Quality, State
from reconcile import Outcome as Match
from registration_plan import Binding, DecisionKind, Snapshot

from fixtures import example, expected_record, from_fictional_source, raw_observation
from render_report import readable, structured
from review import FindingKind as Kind, Query, SyntheticHistory, review


class FunctionalOracle(unittest.TestCase):
    def setUp(self):
        self.case = example()
        self.obs, = self.case.observations
        self.row, = self.case.expected

    def findings(self, **changes):
        return review(replace(self.case, **changes)).findings

    def no_success(self, findings):
        self.assertNotIn(Kind.PROPOSE_SUCCESS, {f.kind for f in findings})

    def test_terminal_success_is_only_a_proposal_with_evidence(self):
        report = review(self.case)
        item, = report.findings
        self.assertEqual((item.kind, item.record_id, item.plan_outcome),
                         (Kind.PROPOSE_SUCCESS, self.row.record_id, DecisionKind.INSERT_INTENT))
        self.assertEqual(item.execution, ("fuente-ficticia", "copia-01"))
        self.assertEqual(item.reconciliation.observations, (self.obs,))
        self.assertEqual(item.reconciliation.candidates, (self.row,))
        self.assertEqual(item.reason, "exito-terminal-inequivoco-identificador-libre")
        self.assertFalse(item.review_human)
        self.assertEqual((report.rule_version, report.planned_revision, report.actual_revision),
                         ("dp-005/synthetic-backup-review-v1", "rev-ficticia-00", "rev-ficticia-00"))
        self.assertEqual(self.case.destination.bindings, ())

    def test_generic_insert_for_failed_execution_is_not_success(self):
        obs = replace(self.obs, state=State.FAILED)
        item, = self.findings(observations=(obs,))
        self.assertEqual((item.kind, item.plan_outcome, item.review_human),
                         (Kind.REVIEW_FAILURE, DecisionKind.INSERT_INTENT, True))
        item, = self.findings(observations=(obs,), expected=())
        self.assertEqual((item.kind, item.reconciliation.outcome),
                         (Kind.REVIEW_FAILURE, Match.NOT_FOUND))

    def test_not_terminal_or_incomplete_is_not_success(self):
        samples = (
            (replace(self.obs, state=State.RUNNING, finished_at=None), "no-terminal"),
            (replace(self.obs, state=State.UNKNOWN), "incomplete"),
            (replace(self.obs, finished_at=None), "incomplete"),
            (replace(self.obs, quality=Quality.INCOMPLETE), "incomplete"),
            (replace(self.obs, quality=Quality.ERROR), "incomplete"),
            (from_fictional_source(raw_observation(state="warning")), "incomplete"),
            (from_fictional_source(raw_observation(state="nuevo-no-reconocido")), "incomplete"),
        )
        for obs, reason in samples:
            with self.subTest(state=obs.state, quality=obs.quality, reason=reason):
                item, = self.findings(observations=(obs,))
                self.assertEqual((item.kind, item.reason, item.review_human),
                                 (Kind.HELD, reason, True))

    def test_expected_no_observado_vs_observed_without_candidate(self):
        far = replace(self.row, window_start=self.row.window_start + timedelta(days=1),
                      window_end=self.row.window_end + timedelta(days=1))
        report = review(replace(self.case, expected=(far,)))
        coverage, = report.coverage
        self.assertEqual((coverage.status, coverage.in_window, coverage.unknown_time),
                         ("no-observado", (), ()))
        self.assertEqual(report.findings[0].kind, Kind.NO_CANDIDATE)

        late = replace(self.obs, started_at=None)
        report = review(replace(self.case, observations=(late,)))
        self.assertEqual(report.coverage[0].status, "no-observado")
        self.assertEqual(report.coverage[0].unknown_time, (self.obs.execution,))
        self.assertEqual(report.findings[0].kind, Kind.HELD)
        report = review(replace(self.case, observations=()))
        self.assertEqual(report.findings, ())
        self.assertEqual(report.coverage[0].status, "no-observado")

    def test_coverage_half_open_and_explicit_tolerance(self):
        row = replace(self.row, window_end=self.obs.started_at)
        def run(late):
            return review(replace(self.case, expected=(row,),
                                  policy=Policy(timedelta(0), late)))
        outside = run(timedelta(0))
        self.assertEqual((outside.coverage[0].status, outside.findings[0].kind),
                         ("no-observado", Kind.NO_CANDIDATE))
        inside = run(timedelta(microseconds=1))
        self.assertEqual((inside.coverage[0].status, inside.findings[0].kind),
                         ("observacion-en-ventana", Kind.PROPOSE_SUCCESS))

    def test_ambiguity_contradiction_and_failed_competitor_held(self):
        failed_same_id = replace(self.obs, state=State.FAILED)
        competitor = replace(failed_same_id, execution_id="copia-02")
        scenarios = (
            ((self.obs,), (self.row, expected_record("registro-ficticio-02")), Match.AMBIGUOUS, 1),
            ((self.obs, failed_same_id), (self.row,), Match.CONFLICT, 1),
            ((self.obs, competitor), (self.row,), Match.CONFLICT, 2),
        )
        for observations, expected, match, count in scenarios:
            with self.subTest(count=count, match=match):
                findings = self.findings(observations=observations, expected=expected)
                self.assertEqual(len(findings), count)
                self.assertTrue(all(x.kind is Kind.HELD for x in findings))
                self.assertTrue(all(x.reconciliation.outcome is match for x in findings))

    def test_incomplete_or_contradictory_competitor_cannot_free_id(self):
        rival = replace(self.obs, execution_id="copia-02")
        for evidence in ((replace(rival, quality=Quality.INCOMPLETE),),
                         (rival, replace(rival, state=State.FAILED))):
            report = review(replace(self.case, observations=(self.obs, *evidence)))
            first, second = report.findings
            self.assertEqual((first.plan_outcome, first.kind, first.reason),
                             (DecisionKind.INSERT_INTENT, Kind.HELD,
                              "otra-ejecucion-observada-en-ventana"))
            self.assertEqual(second.kind, Kind.HELD)
            self.assertEqual(report.coverage[0].in_window, (self.obs.execution, rival.execution))
        first, _ = self.findings(observations=(self.obs, replace(rival, started_at=None)))
        self.assertEqual((first.kind, first.reason),
                         (Kind.HELD, "otra-ejecucion-sin-hora-de-inicio"))

    def test_prev_exact_and_incompatible_and_id_already_used(self):
        p, = self.findings()
        exact = Binding(p.execution, p.reconciliation.proposal_id, p.record_id)
        base = Snapshot(self.case.planned_revision, (exact,))
        item, = self.findings(destination=base)
        self.assertEqual(item.kind, Kind.ALREADY_RECORDED)
        self.assertEqual(base.bindings, (exact,))
        conflict = replace(exact, proposal_id="a"*64)
        item, = self.findings(destination=replace(base, bindings=(conflict,)))
        self.assertEqual((item.kind, item.reason), (Kind.CONFLICT, "execution-already-recorded"))
        occupied = replace(conflict, execution=("fuente-ficticia", "otra-copia"))
        item, = self.findings(destination=replace(base, bindings=(occupied,)))
        self.assertEqual((item.kind, item.reason), (Kind.CONFLICT, "record-already-bound"))

    def test_stale_revision_and_unresolved_history_never_propose(self):
        stale, = self.findings(planned_revision="rev-anterior")
        self.assertEqual(stale.kind, Kind.STALE)
        for lookup in (Query.UNKNOWN, Query.BUSY, Query.EXPIRED, Query.WRONG_DESTINATION):
            history = SyntheticHistory(self.obs.execution, self.row.record_id, lookup)
            item, = self.findings(histories=(history,))
            self.assertEqual((item.kind, item.reason), (Kind.PENDING, lookup.value))
            p, = self.findings()
            binding = Binding(p.execution, p.reconciliation.proposal_id, p.record_id)
            still_pending, = self.findings(histories=(history,),
                                          destination=replace(self.case.destination, bindings=(binding,)))
            self.assertEqual(still_pending.kind, Kind.PENDING)
        done = SyntheticHistory(self.obs.execution, self.row.record_id, Query.NO_RECEIPT_CONFIRMED)
        one, = self.findings(histories=(done,))
        self.assertEqual(one.kind, Kind.PROPOSE_SUCCESS)

    def test_confirmed_synthetic_receipt_is_not_fabricated(self):
        p, = self.findings()
        binding = Binding(p.execution, p.reconciliation.proposal_id, p.record_id)
        history = SyntheticHistory(p.execution, p.record_id, Query.RECEIPT_CONFIRMED, binding)
        with self.assertRaises(ContractError):
            review(replace(self.case, histories=(history,)))
        report = review(replace(self.case, histories=(history,),
                                 destination=replace(self.case.destination, bindings=(binding,))))
        self.assertEqual(report.findings[0].kind, Kind.ALREADY_RECORDED)
        self.assertEqual(report.histories, (history,))

    def test_pending_history_without_observation_reserves_candidate_logically(self):
        previous = SyntheticHistory(("fuente-ficticia", "copia-anterior"),
                                    self.row.record_id, Query.BUSY)
        report = review(replace(self.case, histories=(previous,)))
        self.assertEqual((report.findings[0].kind, report.findings[0].reason),
                         (Kind.PENDING, "identificador-en-reconciliacion"))
        self.assertEqual(report.histories, (previous,))
        self.assertIn("pendiente de reconciliación", readable(report))
        empty = review(replace(self.case, observations=(), histories=(previous,)))
        self.assertEqual(empty.findings, ())
        self.assertEqual(empty.histories, (previous,))

    def test_invalid_inputs_rejected_instead_of_partial_report(self):
        for case in (replace(self.case, version=2), replace(self.case, version=True),
                     replace(self.case, observations=(self.obs, "falsa")),
                     replace(self.case, expected=(self.row, replace(self.row, fields=(("x", "y"),)))),
                     replace(self.case, expected=[self.row]), replace(self.case, histories=("falsa",))):
            with self.subTest(case=case), self.assertRaises(ContractError):
                review(case)
        with self.assertRaises(ContractError):
            from_fictional_source(raw_observation(version=18))
        with self.assertRaises(ContractError):
            from_fictional_source(raw_observation(state=1))

    def test_invariance_order_duplicates_and_absence_vs_zero(self):
        zero = replace(self.obs, metrics=(Metric("errores", "cuenta", 0),))
        another = replace(self.obs, execution_id="otra", job_id="trabajo-otro", state=State.FAILED)
        other_row = expected_record("otro-registro", job_id="trabajo-otro")
        expected_output = None
        for obs in permutations((self.obs, zero, zero, another)):
            for rows in permutations((self.row, other_row, other_row)):
                case = replace(self.case, observations=obs, expected=rows)
                report = review(case)
                value = structured(report), readable(report)
                expected_output = value if expected_output is None else expected_output
                self.assertEqual(value, expected_output)
                self.assertEqual(case.observations, obs)
                self.assertEqual(case.expected, rows)
                self.assertEqual(case.destination.bindings, ())
        document = json.loads(expected_output[0])
        self.assertEqual([x["kind"] for x in document["findings"]],
                         ["proponer-registro-de-exito", "revisar-fallo-observado"])
        metrics = [o["metrics"] for o in document["findings"][0]["reconciliation"]["observations"]]
        self.assertIn([], metrics)
        self.assertIn([{"name": "errores", "unit": "cuenta", "value": 0}], metrics)
        self.assertIn("observado 2038-02-21T00:00:05+00:00", expected_output[1])
        self.assertIn("las propuestas no son registros confirmados", expected_output[1])
        with self.assertRaises(FrozenInstanceError):
            report.planned_revision = "nueva"
