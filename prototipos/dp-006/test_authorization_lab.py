from dataclasses import replace
from datetime import timedelta
import unittest

from domain import ContractError
from fixtures import example, expected_record, from_fictional_source, raw_observation
from registration_plan import Binding
from review import Query, SyntheticHistory

from authorization_lab import (
    Approval, Decision, LabState, Outcome, Request, apply_one, make_intent,
)


class AuthorizationTest(unittest.TestCase):
    def setUp(self):
        self.initial = LabState("destino-ficticio")
        self.case = replace(example(), planned_revision=self.initial.revision)
        self.execution = self.case.observations[0].execution
        self.intent = make_intent(self.case, self.initial, self.execution)
        self.request = Request("intento-1", "permiso-1", "persona-ficticia", self.intent)
        self.approval = Approval(self.request, Decision.APPROVED, 10, 20)

    def verify_unchanged(self, result, want, state=None):
        self.assertIs(result.outcome, want)
        self.assertIs(result.state, self.initial if state is None else state)
        self.assertIsNone(result.receipt)

    def apply(self, case=None, state=None, request=None, approvals=None, now=12):
        return apply_one(self.case if case is None else case,
                         self.initial if state is None else state,
                         self.request if request is None else request,
                         (self.approval,) if approvals is None else approvals, now)

    def test_explicit_approval_applies_one_binding_and_receipt(self):
        result = self.apply(now=10)
        self.assertIs(result.outcome, Outcome.APPLIED)
        self.assertEqual(result.state.bindings, (self.intent.binding,))
        self.assertEqual(result.state.receipts, (result.receipt,))
        self.assertEqual(result.receipt.request, self.request)
        self.assertEqual(result.receipt.committed_revision, result.state.revision)
        self.assertEqual(result.receipt.applied_at, 10)
        self.assertEqual(result.state.generation, 1)
        self.assertNotEqual(result.state.revision, self.initial.revision)
        self.assertEqual(self.initial.bindings, ())
        self.assertEqual(self.initial.receipts, ())

    def test_no_implicit_or_negative_authorization(self):
        for approvals, wanted in (
            ((), Outcome.APPROVAL_MISSING),
            ((replace(self.approval, decision=Decision.DENIED),), Outcome.APPROVAL_DENIED),
            ((replace(self.approval, decision=Decision.REVOKED),), Outcome.APPROVAL_REVOKED),
        ):
            with self.subTest(wanted=wanted):
                self.verify_unchanged(self.apply(approvals=approvals), wanted)

    def test_approval_expires_at_exact_boundary_and_not_valid_early(self):
        for now in (9, 20, 200):
            self.verify_unchanged(self.apply(now=now), Outcome.APPROVAL_OUTSIDE_WINDOW)

    def test_approver_approval_attempt_and_payload_are_bound(self):
        changes = (
            replace(self.request, approver="otra-persona"),
            replace(self.request, attempt="otro-intento"),
            replace(self.request, intent=replace(self.intent, operation="otra-operacion")),
            replace(self.request, intent=replace(self.intent, rule="otra-regla")),
            replace(self.request, intent=replace(self.intent, evidence="evidencia-distinta")),
            replace(self.request, intent=replace(
                self.intent, binding=replace(self.intent.binding, record_id="otro-registro"))),
            replace(self.request, intent=replace(
                self.intent, binding=replace(self.intent.binding, proposal_id="a"*64))),
            replace(self.request, intent=replace(
                self.intent, binding=replace(self.intent.binding, execution=("otra", "ejecucion")))),
        )
        for request in changes:
            with self.subTest(request=request):
                self.verify_unchanged(self.apply(request=request), Outcome.APPROVAL_MISMATCH)

    def test_destination_is_checked_before_receipt_lookup(self):
        other = replace(self.initial, destination="otro-destino")
        self.verify_unchanged(self.apply(state=other), Outcome.WRONG_DESTINATION, other)

    def test_current_revision_and_occupied_record(self):
        row = Binding(("otro", "copia"), "b"*64, self.intent.binding.record_id)
        occupied = replace(self.initial, bindings=(row,))
        self.verify_unchanged(self.apply(state=occupied), Outcome.STALE, occupied)
        # Aunque un fixture otorgue aprobación sobre la revisión ocupada, no hay alta.
        q = replace(self.request, intent=replace(self.intent, revision=occupied.revision))
        r = self.apply(state=occupied, case=replace(self.case, planned_revision=occupied.revision),
                       request=q, approvals=(replace(self.approval, request=q),))
        self.verify_unchanged(r, Outcome.NOT_ELIGIBLE, occupied)

    def test_evidence_and_effective_policy_recalculated(self):
        obs = self.case.observations[0]
        variations = (
            replace(self.case, observations=(replace(obs, observed_at=obs.observed_at +
                                                     timedelta(seconds=3)),)),
            replace(self.case, policy=replace(self.case.policy, late=timedelta(seconds=5))),
            replace(self.case, expected=(replace(self.case.expected[0], fields=(("clave", "valor"),)),)),
        )
        for case in variations:
            with self.subTest(case=case):
                self.assertIsNotNone(make_intent(case, self.initial, self.execution))
                self.verify_unchanged(self.apply(case=case), Outcome.EVIDENCE_MISMATCH)

    def test_no_write_for_failed_held_or_uncertain_history(self):
        cases = (
            replace(self.case, observations=(from_fictional_source(raw_observation(state="failed")),)),
            replace(self.case, observations=(from_fictional_source(raw_observation(state="warning")),)),
            replace(self.case, expected=self.case.expected + (expected_record("rival"),)),
            *(replace(self.case, histories=(SyntheticHistory(
                self.execution, self.intent.binding.record_id, status),))
              for status in (Query.UNKNOWN, Query.BUSY, Query.EXPIRED, Query.WRONG_DESTINATION)),
        )
        for case in cases:
            with self.subTest(case=case):
                self.verify_unchanged(self.apply(case=case), Outcome.NOT_ELIGIBLE)

    def test_historical_replay_after_expiration_revocation_and_advance(self):
        first = self.apply()
        other = Binding(("otro", "ejecucion"), "c"*64, "otro-registro")
        later = replace(first.state, generation=2, bindings=first.state.bindings + (other,))
        for approvals in ((), (replace(self.approval, decision=Decision.REVOKED),)):
            replay = self.apply(state=later, approvals=approvals, now=50)
            self.assertIs(replay.outcome, Outcome.REPLAY)
            self.assertIs(replay.receipt, first.receipt)
            self.assertIs(replay.state, later)
            self.assertNotEqual(replay.state.revision, replay.receipt.committed_revision)
            self.assertEqual(len(replay.state.receipts), 1)
            self.assertEqual(len(replay.state.bindings), 2)

    def test_incompatible_replay_has_no_receipt_and_grant_cannot_be_reused(self):
        first = self.apply().state
        changed = replace(self.request, approver="otra-persona")
        self.verify_unchanged(self.apply(state=first, request=changed), Outcome.ATTEMPT_MISMATCH, first)
        other = replace(self.request, attempt="nuevo-intento")
        self.verify_unchanged(self.apply(state=first, request=other,
                                         approvals=(replace(self.approval, request=other),)),
                              Outcome.APPROVAL_MISMATCH, first)

    def test_does_not_apply_second_eligible_execution(self):
        row = expected_record("registro-otro", job_id="trabajo-otro")
        other = from_fictional_source(raw_observation(execution_id="copia-otro",
                                                       job_id="trabajo-otro"))
        multi = replace(self.case, expected=self.case.expected + (row,),
                        observations=self.case.observations + (other,))
        first_intent = make_intent(multi, self.initial, self.execution)
        other_intent = make_intent(multi, self.initial, other.execution)
        self.assertIsNotNone(other_intent)
        q = replace(self.request, intent=first_intent)
        result = self.apply(case=multi, request=q, approvals=(replace(self.approval, request=q),))
        self.assertIs(result.outcome, Outcome.APPLIED)
        self.assertEqual(result.state.bindings, (self.intent.binding,))
        self.assertNotIn(other_intent.binding, result.state.bindings)

    def test_generic_intent_for_failed_execution_is_not_authorization(self):
        from registration_plan import DecisionKind
        from review import review
        failed = replace(self.case, destination=self.initial.snapshot(), observations=(
            from_fictional_source(raw_observation(state="failed")),))
        finding = review(failed).findings[0]
        self.assertIs(finding.plan_outcome, DecisionKind.INSERT_INTENT)
        self.assertIsNone(make_intent(failed, self.initial, self.execution))
        self.verify_unchanged(self.apply(case=failed), Outcome.NOT_ELIGIBLE)

    def test_bad_types_and_duplicate_decisions_fail_closed(self):
        with self.assertRaises(ContractError):
            Request("intento", "permiso", "persona", (self.intent,))
        with self.assertRaises(ContractError):
            replace(self.approval, decision="approved")
        with self.assertRaises(ContractError):
            self.apply(approvals=(self.approval, self.approval))
        with self.assertRaises(ContractError):
            self.apply(now=True)
        self.assertEqual(self.initial.receipts, ())

    def test_duplicate_observation_preserves_one_eligible_receipt(self):
        doubled = replace(self.case, observations=self.case.observations * 2)
        result = self.apply(case=doubled)
        self.assertIs(result.outcome, Outcome.APPLIED)
        self.assertEqual(len(result.state.receipts), 1)
        self.assertEqual(result.state, self.apply().state)
