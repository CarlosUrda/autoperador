from dataclasses import FrozenInstanceError, replace
import unittest
from unittest.mock import patch

from domain import ContractError
from registration_plan import Binding, DecisionKind

import memory_bank
from demo import demo
from memory_bank import ApplyResult, Fixture, MemoryState, Outcome, apply_fixture, plan_fixture


class DP004CTest(unittest.TestCase):
    def setUp(self):
        self.initial = MemoryState(7, ())
        self.plan = plan_fixture(Fixture.TWO, self.initial)

    def verify_unchanged(self, result, state, expected, prepared=0):
        self.assertEqual(result, ApplyResult(expected, state, prepared))
        self.assertIs(result.state, state)

    def test_two_insertions_prepare_fully_and_advance_one_generation(self):
        result = apply_fixture(Fixture.TWO, self.initial, self.plan)
        self.assertEqual(result.outcome, Outcome.APPLIED)
        self.assertEqual((result.prepared_count, result.state.generation), (2, 8))
        self.assertEqual(result.state.bindings, tuple(
            Binding(d.execution, d.proposal_id, d.record_id) for d in self.plan.decisions))
        self.assertNotEqual(result.state.revision, self.initial.revision)
        self.assertEqual((self.initial.generation, self.initial.bindings), (7, ()))
        self.assertEqual(apply_fixture(Fixture.TWO, self.initial, self.plan), result)
        with self.assertRaises(FrozenInstanceError):
            result.state.generation = 9

    def test_stale_rejected_before_planning_or_preparing(self):
        current = MemoryState(8, ())
        with patch("memory_bank.plan_fixture") as replan, patch("memory_bank.Binding") as prepare:
            result = apply_fixture(Fixture.TWO, current, self.plan, fail_after_first=True)
            replan.assert_not_called()
            prepare.assert_not_called()
        self.verify_unchanged(result, current, Outcome.STALE)

    def test_revision_binds_content_even_at_same_generation(self):
        b = Binding(("otro", "ej-0"), "a" * 64, "otro-registro")
        current = MemoryState(self.initial.generation, (b,))
        self.assertNotEqual(current.revision, self.initial.revision)
        self.verify_unchanged(apply_fixture(Fixture.TWO, current, self.plan),
                              current, Outcome.STALE)

    def test_exact_old_plan_rejected_and_fresh_repetition_is_noop(self):
        committed = apply_fixture(Fixture.TWO, self.initial, self.plan).state
        self.verify_unchanged(apply_fixture(Fixture.TWO, committed, self.plan),
                              committed, Outcome.STALE)
        fresh = plan_fixture(Fixture.TWO, committed)
        self.assertTrue(all(d.outcome is DecisionKind.ALREADY_RECORDED for d in fresh.decisions))
        self.verify_unchanged(apply_fixture(Fixture.TWO, committed, fresh),
                              committed, Outcome.NO_CHANGE)
        self.verify_unchanged(apply_fixture(Fixture.TWO, committed, fresh),
                              committed, Outcome.NO_CHANGE)

    def test_empty_batch_never_increments_revision_even_with_failure_flag(self):
        plan = plan_fixture(Fixture.EMPTY, self.initial)
        self.assertEqual(plan.decisions, ())
        self.verify_unchanged(apply_fixture(Fixture.EMPTY, self.initial, plan,
                                           fail_after_first=True), self.initial, Outcome.NO_CHANGE)

    def test_new_and_existing_bindings_in_same_lot(self):
        first = apply_fixture(Fixture.ONE, self.initial, plan_fixture(Fixture.ONE, self.initial))
        plan = plan_fixture(Fixture.TWO, first.state)
        self.assertEqual([d.outcome for d in plan.decisions],
                         [DecisionKind.ALREADY_RECORDED, DecisionKind.INSERT_INTENT])
        result = apply_fixture(Fixture.TWO, first.state, plan)
        self.assertEqual((result.outcome, result.prepared_count), (Outcome.APPLIED, 1))
        self.assertEqual(result.state.bindings[0], first.state.bindings[0])
        self.assertEqual(len(result.state.bindings), 2)
        self.assertEqual(result.state.generation, first.state.generation + 1)

    def test_plan_manipulation_does_not_prepare(self):
        a, b = self.plan.decisions
        variants = ((b, a), (a,), (a, a), (replace(a, record_id="otro"), b),
                    (replace(a, proposal_id="a"*64), b), (replace(a, reason="otro"), b),
                    (replace(a, outcome=DecisionKind.HELD), b))
        with patch("memory_bank.Binding") as prepare:
            for decisions in variants:
                changed = replace(self.plan, decisions=decisions)
                self.verify_unchanged(apply_fixture(Fixture.TWO, self.initial, changed),
                                      self.initial, Outcome.PLAN_MISMATCH)
            prepare.assert_not_called()

    def test_wrong_fixture_does_not_accept_plan(self):
        self.verify_unchanged(apply_fixture(Fixture.ONE, self.initial, self.plan),
                              self.initial, Outcome.PLAN_MISMATCH)

    def test_held_or_conflicting_decision_blocks_unrelated_insert(self):
        for fixture, blocker in ((Fixture.HELD_AND_INSERT, DecisionKind.HELD),
                                 (Fixture.CONFLICT_AND_INSERT, DecisionKind.CONFLICT)):
            with self.subTest(fixture=fixture):
                plan = plan_fixture(fixture, self.initial)
                classes = {d.outcome for d in plan.decisions}
                self.assertIn(DecisionKind.INSERT_INTENT, classes)
                self.assertIn(blocker, classes)
                with patch("memory_bank.Binding") as prepare:
                    self.verify_unchanged(apply_fixture(fixture, self.initial, plan),
                                          self.initial, Outcome.BLOCKED)
                    prepare.assert_not_called()

    def test_failure_after_first_preparation_never_returns_partial_state(self):
        b = Binding(("otro", "ej-0"), "a" * 64, "otro-registro")
        current = MemoryState(9, (b,))
        plan = plan_fixture(Fixture.TWO, current)
        revision = current.revision
        with patch("memory_bank.Binding", wraps=Binding) as prepare:
            result = apply_fixture(Fixture.TWO, current, plan, fail_after_first=True)
            prepare.assert_called_once()
        self.verify_unchanged(result, current, Outcome.SIMULATED_FAILURE, prepared=1)
        self.assertEqual((current.revision, current.bindings, current.generation),
                         (revision, (b,), 9))

    def test_revision_stable_for_same_snapshot_canonical_order(self):
        a = Binding(("uno", "ej-1"), "a" * 64, "reg-a")
        b = Binding(("dos", "ej-2"), "b" * 64, "reg-b")
        first = MemoryState(1, (a, b))
        second = MemoryState(1, (b, a, a))
        self.assertEqual(first, second)
        self.assertEqual(first.revision, second.revision)
        self.assertNotEqual(first.revision, MemoryState(2, (a, b)).revision)

    def test_contract_rejects_untyped_fixture_and_forged_decision_kind(self):
        a, b = self.plan.decisions
        invalid = replace(self.plan, decisions=(replace(a, outcome=a.outcome.value), b))
        self.assertEqual(invalid, self.plan)  # StrEnum iguala a str; el contrato no.
        for fixture, state, plan, inject in (
            ("two", self.initial, self.plan, False), (Fixture.TWO, None, self.plan, False),
            (Fixture.TWO, self.initial, invalid, False),
            (Fixture.TWO, self.initial, None, False),
            (Fixture.TWO, self.initial, self.plan, 1),
        ):
            with self.assertRaises(ContractError):
                apply_fixture(fixture, state, plan, fail_after_first=inject)

    def test_generation_exhaustion_cannot_publish_new_state(self):
        terminal = MemoryState(2**64 - 1, ())
        plan = plan_fixture(Fixture.ONE, terminal)
        with patch("memory_bank.Binding") as prepare:
            with self.assertRaises(ContractError):
                apply_fixture(Fixture.ONE, terminal, plan)
            prepare.assert_not_called()
        no_op = plan_fixture(Fixture.EMPTY, terminal)
        self.verify_unchanged(apply_fixture(Fixture.EMPTY, terminal, no_op),
                              terminal, Outcome.NO_CHANGE)

    def test_demo_captures_success_rollback_stale_and_replanned_noop(self):
        result = demo()
        self.assertEqual(result["applied"]["bindings"], 2)
        self.assertEqual((result["injected_failure"]["bindings"],
                          result["injected_failure"]["prepared"]), (0, 1))
        self.assertEqual(result["stale"]["outcome"], Outcome.STALE)
        self.assertEqual(result["replanned_no_change"]["outcome"], Outcome.NO_CHANGE)
        self.assertEqual(result["applied"]["revision"], result["replanned_no_change"]["revision"])
