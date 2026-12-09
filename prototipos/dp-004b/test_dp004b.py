from dataclasses import FrozenInstanceError, replace
from datetime import timedelta
from itertools import permutations
import unittest

from domain import ContractError, Policy, Quality
from reconcile import Outcome, reconcile
from registration_plan import Binding, Decision, DecisionKind as Kind, Plan, Snapshot
from registration_plan import plan_registration
from synthetic import demo
from demo import scenarios


ZERO = timedelta(0)
EXACT = Policy(ZERO, ZERO)


class DP004BTest(unittest.TestCase):
    def setUp(self):
        self.p, = demo()
        self.o, = self.p.observations
        self.row, = self.p.candidates
        self.empty = Snapshot("rev-a", ())
        self.binding = Binding(self.p.execution, self.p.proposal_id, self.row.record_id)
        self.previous = Snapshot("rev-b", (self.binding,))

    def proposal(self, observation=None, rows=None):
        observation = self.o if observation is None else observation
        rows = [self.row] if rows is None else rows
        p, = reconcile([observation], rows, EXACT)
        return p

    def test_insert_intent_and_revision(self):
        expect = Decision(self.p.execution, self.p.proposal_id, self.row.record_id,
                          Kind.INSERT_INTENT, "unique-uncontested-proposal")
        self.assertEqual(plan_registration([self.p], self.empty), Plan("rev-a", (expect,)))
        self.assertEqual(plan_registration([self.p], replace(self.empty, revision="rev-z")),
                         Plan("rev-z", (expect,)))
        self.assertEqual(plan_registration([], self.empty), Plan("rev-a", ()))

    def test_exact_duplicates_and_replay(self):
        self.assertEqual(plan_registration([self.p, self.p], self.empty),
                         plan_registration([self.p], self.empty))
        previous = Snapshot("rev-b", (self.binding, self.binding))
        self.assertEqual(previous, self.previous)
        expected = Decision(self.p.execution, self.p.proposal_id, self.row.record_id,
                            Kind.ALREADY_RECORDED, "same-binding")
        self.assertEqual(plan_registration([self.p] * 2, previous), Plan("rev-b", (expected,)))

    def test_distinct_proposal_for_registered_execution_never_updates(self):
        later = replace(self.o, observed_at=self.o.observed_at + timedelta(seconds=1))
        q = self.proposal(later)
        self.assertNotEqual(q.proposal_id, self.p.proposal_id)
        for proposals in ([q], [self.p, q], [q, self.p]):
            by_id = {d.proposal_id: d for d in plan_registration(proposals, self.previous).decisions}
            self.assertEqual(by_id[q.proposal_id], Decision(q.execution, q.proposal_id,
                             self.row.record_id, Kind.CONFLICT, "execution-already-recorded"))
            if self.p in proposals:
                self.assertIs(by_id[self.p.proposal_id].outcome, Kind.ALREADY_RECORDED)

    def test_same_execution_two_new_proposals_neither_wins(self):
        q = self.proposal(replace(self.o, observed_at=self.o.observed_at + timedelta(seconds=1)))
        self.assertEqual(
            {d.reason for d in plan_registration([self.p, q], self.empty).decisions},
            {"multiple-proposals-for-execution"})
        for d in plan_registration([self.p, q], self.empty).decisions:
            self.assertIs(d.outcome, Kind.CONFLICT)

    def test_existing_record_owned_by_another_execution(self):
        q = self.proposal(replace(self.o, execution_id="ej-002"))
        d, = plan_registration([q], self.previous).decisions
        self.assertEqual((d.outcome, d.reason), (Kind.CONFLICT, "record-already-bound"))

    def test_new_same_batch_two_executions_neither_wins(self):
        q = self.proposal(replace(self.o, execution_id="ej-002"))
        expected = tuple(Decision(p.execution, p.proposal_id, self.row.record_id,
                                  Kind.CONFLICT, "record-disputed-in-batch") for p in (self.p, q))
        for order in permutations((self.p, q, q)):
            self.assertEqual(plan_registration(order, self.empty), Plan("rev-a", expected))

    def test_ambiguous_candidate_blocks_separately_produced_unique(self):
        second = replace(self.row, record_id="otro")
        q = self.proposal(replace(self.o, execution_id="ej-002"), [self.row, second])
        d1, d2 = plan_registration([q, self.p], self.empty).decisions
        self.assertEqual((d1.outcome, d1.reason), (Kind.CONFLICT, "record-disputed-in-batch"))
        self.assertEqual((d2.outcome, d2.record_id, d2.reason), (Kind.HELD, None, "ambiguous"))

    def test_four_nonunique_outcomes_do_not_write(self):
        obs2 = replace(self.o, execution_id="ej-002")
        p, _ = reconcile([self.o, obs2], [self.row], EXACT)
        scenarios = (self.proposal(rows=[]),
                     self.proposal(rows=[self.row, replace(self.row, record_id="otro")]),
                     self.proposal(replace(self.o, quality=Quality.INCOMPLETE)),
                     p)
        self.assertEqual({q.outcome for q in scenarios}, set(Outcome) - {Outcome.UNIQUE})
        for q in scenarios:
            with self.subTest(outcome=q.outcome):
                d, = plan_registration([q], self.empty).decisions
                self.assertEqual((d.outcome, d.reason), (Kind.HELD, q.outcome.value))

    def test_invalid_prior_bindings(self):
        variants = (replace(self.binding, record_id="otra", proposal_id="a" * 64),
                    replace(self.binding, execution=("inventado-a", "otra"), proposal_id="a" * 64),
                    replace(self.binding, execution=("inventado-a", "otra"), record_id="otra"))
        for b in variants:
            for order in ((self.binding, b), (b, self.binding)):
                with self.subTest(binding=b), self.assertRaises(ContractError):
                    Snapshot("rev-inválida", order)
        for revision in ("", " rev", None):
            with self.assertRaises(ContractError):
                Snapshot(revision, ())

    def test_invalid_proposal_shape_and_reused_identity(self):
        bad = (None, replace(self.p, outcome="unique"),
               replace(self.p, candidates=()), replace(self.p, proposal_id="A" * 64),
               replace(self.p, execution=("otro", "ej-001")),
               replace(self.p, candidates=(replace(self.row, source="ajeno"),)),
               replace(self.p, competing_executions=(("inventado-a", "otra"),)))
        for p in bad:
            with self.subTest(proposal=type(p)), self.assertRaises(ContractError):
                plan_registration([p], self.empty)
        with self.assertRaises(ContractError):
            plan_registration([self.p, replace(self.p, reasons=("otro",))], self.empty)
        wrong_row = replace(self.p, candidates=(replace(self.row, record_id="otra"),))
        with self.assertRaises(ContractError):
            plan_registration([wrong_row], self.previous)
        with self.assertRaises(ContractError):
            plan_registration(None, self.empty)

    def test_no_mutation_and_total_order(self):
        # Combina dos altas independientes y un ocupante irrelevante.
        row2 = replace(self.row, source="inventado-b", record_id="distinto")
        q = self.proposal(replace(self.o, source=row2.source), [row2])
        prev = Snapshot("rev-a", (Binding(("otro", "ej-0"), "a" * 64, "ocupado"),))
        state_before = prev.bindings
        inputs = [q, self.p]
        original = inputs.copy()
        p1 = plan_registration(inputs, prev)
        p2 = plan_registration(reversed(inputs), prev)
        self.assertEqual(p1, p2)
        self.assertEqual(inputs, original)
        self.assertIs(prev.bindings, state_before)
        self.assertEqual([d.execution for d in p1.decisions], [self.p.execution, q.execution])
        self.assertTrue(all(d.outcome is Kind.INSERT_INTENT for d in p1.decisions))
        with self.assertRaises(FrozenInstanceError):
            p1.based_on_revision = "otra"

    def test_demo_declares_simulated_state_and_no_apply(self):
        results = scenarios()
        self.assertEqual(results["repeticion"].based_on_revision, "rev-simulada")
        self.assertIs(results["alta_propuesta"].decisions[0].outcome, Kind.INSERT_INTENT)
        self.assertIs(results["repeticion"].decisions[0].outcome, Kind.ALREADY_RECORDED)
        self.assertEqual([x.outcome for x in results["disputa"].decisions], [Kind.CONFLICT]*2)
