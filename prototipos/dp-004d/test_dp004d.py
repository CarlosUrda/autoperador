from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier, Event
from time import monotonic
import unittest
from unittest.mock import patch

from domain import ContractError
from memory_bank import Fixture, plan_fixture
from sqlite_bank import (
    InjectedFailure, Request, ResultKind, configuration, initialize, observe, submit,
)


class DP004DTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="autooperador-ficticio-")
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.start = initialize(self.directory)

    def request(self, attempt="intento-inventado", fixture=Fixture.TWO, observation=None):
        observation = self.start if observation is None else observation
        return Request(attempt, observation.destination, fixture, observation.revision,
                       plan_fixture(fixture, observation.state))

    def assert_db(self, bindings, receipts):
        database = self.directory / "dp-004d-synthetic.sqlite3"
        con = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)
        try:
            self.assertEqual(con.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
            self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(con.execute("SELECT COUNT(*) FROM bindings").fetchone()[0], bindings)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM receipts").fetchone()[0], receipts)
            self.assertEqual(con.execute(
                "SELECT r.attempt FROM receipts r LEFT JOIN bindings b ON r.attempt=b.attempt "
                "GROUP BY r.attempt HAVING r.added<>COUNT(b.attempt)").fetchall(), [])
        finally:
            con.close()

    def test_normal_reopen_and_effective_sqlite_configuration(self):
        settings = configuration(self.directory)
        self.assertEqual(settings["journal_mode"], "delete")
        self.assertGreaterEqual(settings["synchronous"], 2)
        self.assertEqual(settings["foreign_keys"], 1)
        self.assertEqual(settings["busy_timeout_ms"], 250)
        result = submit(self.directory, self.request())
        self.assertEqual(result.outcome, ResultKind.APPLIED)
        self.assertEqual(result.receipt.before_revision, self.start.revision)
        self.assertEqual(result.receipt.added, 2)
        state = observe(self.directory)
        self.assertEqual((state.state.generation, state.revision, state.destination),
                         (1, result.receipt.after_revision, self.start.destination))
        self.assert_db(2, 1)
        with self.assertRaises(FileExistsError):
            initialize(self.directory)
        self.assertEqual(observe(self.directory), state)

    def test_noop_receipt_survives_later_state_change(self):
        request = self.request(attempt="vacio", fixture=Fixture.EMPTY)
        first = submit(self.directory, request)
        self.assertEqual((first.outcome, first.receipt.added), (ResultKind.NO_CHANGE, 0))
        self.assertEqual(first.receipt.before_revision, first.receipt.after_revision)
        self.assertEqual(observe(self.directory), self.start)
        self.assert_db(0, 1)
        applied = submit(self.directory, self.request())
        seen = submit(self.directory, request)
        self.assertEqual((seen.outcome, seen.receipt, seen.current_revision),
                         (ResultKind.REPLAY, first.receipt, applied.current_revision))
        self.assertNotEqual(seen.current_revision, seen.receipt.after_revision)
        self.assert_db(2, 2)

    def test_receipt_recovery_after_subsequent_successful_write(self):
        first_request = self.request("primero", Fixture.ONE)
        first = submit(self.directory, first_request)
        current = observe(self.directory)
        second = submit(self.directory, self.request("segundo", Fixture.TWO, current))
        replay = submit(self.directory, first_request)
        self.assertEqual((replay.outcome, replay.receipt, replay.current_revision),
                         (ResultKind.REPLAY, first.receipt, second.current_revision))
        self.assertNotEqual(replay.current_revision, replay.receipt.after_revision)
        self.assert_db(2, 2)

    def test_incompatible_reuse_even_with_stale_revision(self):
        request = self.request()
        applied = submit(self.directory, request)
        empty = self.request(fixture=Fixture.EMPTY)
        variants = (empty, replace(request, expected_revision="a"*64),
                    replace(request, plan=replace(request.plan,
                                                 decisions=request.plan.decisions[::-1])))
        for different in variants:
            with self.subTest(different=different), patch("sqlite_bank.apply_fixture") as plan:
                r = submit(self.directory, different)
                self.assertEqual((r.outcome, r.current_revision),
                                 (ResultKind.ATTEMPT_MISMATCH, applied.current_revision))
                self.assertIsNone(r.receipt)
                plan.assert_not_called()
        self.assert_db(2, 1)

    def test_stale_wrong_destination_and_modified_plan_do_not_write(self):
        request = self.request()
        a, b = request.plan.decisions
        variants = ((replace(request, expected_revision="c"*64), ResultKind.STALE),
                    (replace(request, destination="otro-destino"), ResultKind.WRONG_DESTINATION),
                    (replace(request, plan=replace(request.plan, based_on_revision="d"*64)),
                     ResultKind.STALE),
                    (replace(request, plan=replace(request.plan, decisions=(a, replace(b, reason="otro")))),
                     ResultKind.PLAN_MISMATCH))
        for changed, expected in variants:
            with patch("sqlite_bank._checkpoint") as prepare:
                result = submit(self.directory, changed)
                prepare.assert_not_called()
                self.assertEqual(result.outcome, expected)
                self.assertIsNone(result.receipt)
        self.assert_db(0, 0)
        self.assertEqual(observe(self.directory), self.start)

    def test_retained_or_conflicted_batch_is_unchanged(self):
        for fixture in (Fixture.HELD_AND_INSERT, Fixture.CONFLICT_AND_INSERT):
            result = submit(self.directory, self.request(fixture=fixture))
            self.assertEqual(result.outcome, ResultKind.BLOCKED)
            self.assertIsNone(result.receipt)
        self.assert_db(0, 0)
        self.assertEqual(observe(self.directory), self.start)

    def test_failure_after_first_sql_insert_rolls_back_without_receipt(self):
        def fail(phase):
            self.assertEqual(phase, "after-first-insert")
            raise InjectedFailure()
        with patch("sqlite_bank._checkpoint", side_effect=fail) as checkpoint:
            result = submit(self.directory, self.request())
            checkpoint.assert_called_once_with("after-first-insert")
        self.assertEqual(result.outcome, ResultKind.INJECTED_FAILURE)
        self.assert_db(0, 0)
        self.assertEqual(observe(self.directory), self.start)
        # Al no haber recibo confirmado, no se afirma detectar una reutilización.
        other = submit(self.directory, self.request(fixture=Fixture.ONE))
        self.assertEqual(other.outcome, ResultKind.APPLIED)
        self.assert_db(1, 1)

    def crash(self, phase, code):
        worker = Path(__file__).with_name("crash_fixture.py")
        result = subprocess.run([sys.executable, "-B", str(worker), str(self.directory), phase],
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertEqual(result.stdout, "")

    def test_abrupt_exit_before_commit_and_reopening(self):
        self.crash("after-first-insert", 73)
        self.assertEqual(observe(self.directory), self.start)
        self.assert_db(0, 0)
        self.assertEqual(submit(self.directory, self.request("proceso-ficticio")).outcome,
                         ResultKind.APPLIED)
        self.assert_db(2, 1)

    def test_abrupt_exit_after_commit_before_reply_recovers_receipt(self):
        request = self.request("proceso-ficticio")
        self.crash("after-commit", 74)
        st = observe(self.directory)
        replay = submit(self.directory, request)
        self.assertEqual(replay.outcome, ResultKind.REPLAY)
        self.assertEqual((replay.receipt.outcome, replay.receipt.added,
                          replay.receipt.after_revision, st.state.generation),
                         (ResultKind.APPLIED, 2, st.revision, 1))
        self.assert_db(2, 1)

    def test_concurrent_requests_for_same_revision_atomic_winner(self):
        gate = Barrier(2, timeout=3)
        requests = (self.request("primero"), self.request("segundo"))

        def worker(request):
            gate.wait()
            return submit(self.directory, request, wait_ms=2500)
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(worker, request) for request in requests]
            results = [f.result(timeout=5) for f in futures]
        self.assertEqual({r.outcome for r in results}, {ResultKind.APPLIED, ResultKind.STALE})
        self.assert_db(2, 1)
        self.assertEqual(observe(self.directory).state.generation, 1)

    def test_held_writer_gives_bounded_busy_and_expiry(self):
        ready, release = Event(), Event()

        def hook(phase):
            if phase == "after-first-insert":
                ready.set()
                if not release.wait(3):
                    raise RuntimeError("no se liberó el escritor de prueba")
        with patch("sqlite_bank._checkpoint", side_effect=hook):
            with ThreadPoolExecutor(max_workers=1) as pool:
                worker = pool.submit(submit, self.directory, self.request("primero"))
                try:
                    self.assertTrue(ready.wait(3))
                    busy = submit(self.directory, self.request("segundo"), wait_ms=0)
                    expired = submit(self.directory, self.request("tercero"), deadline=monotonic()-1)
                    self.assertEqual((busy.outcome, expired.outcome),
                                     (ResultKind.BUSY, ResultKind.EXPIRED))
                finally:
                    release.set()
                self.assertEqual(worker.result(timeout=5).outcome, ResultKind.APPLIED)
        self.assert_db(2, 1)

    def test_expiry_after_first_insert_rolls_back_before_commit(self):
        # Expira en el punto de prueba, sin sleeps ni carga artificial.
        now = [100.0]
        def expire(phase):
            self.assertEqual(phase, "after-first-insert")
            now[0] = 100.1
        with patch("sqlite_bank.monotonic", side_effect=lambda: now[0]), patch(
            "sqlite_bank._checkpoint", side_effect=expire
        ):
            result = submit(self.directory, self.request(), deadline=100.05)
        self.assertEqual(result.outcome, ResultKind.EXPIRED)
        self.assert_db(0, 0)

    def test_database_enforces_three_uniqueness_keys_and_receipt_foreign_key(self):
        submit(self.directory, self.request())
        path = self.directory / "dp-004d-synthetic.sqlite3"
        con = sqlite3.connect(path)
        try:
            con.execute("PRAGMA foreign_keys=ON")
            source, execution, proposal, record, attempt = con.execute(
                "SELECT * FROM bindings ORDER BY execution_id").fetchone()
            for row in ((source, execution, "a"*64, "otro", attempt),
                        ("ajeno", "otro", proposal, "otro", attempt),
                        ("ajeno", "otro", "a"*64, record, attempt),
                        ("ajeno", "otro", "a"*64, "otro", "sin-recibo")):
                with self.subTest(row=row), self.assertRaises(sqlite3.IntegrityError):
                    with con:
                        con.execute("INSERT INTO bindings VALUES (?,?,?,?,?)", row)
        finally:
            con.close()
        self.assert_db(2, 1)

    def test_guardrails_for_path_and_inputs(self):
        for wait_ms, deadline in ((-1, None), (6000, None), (True, None), (0, float("nan"))):
            with self.assertRaises(ContractError):
                submit(self.directory, self.request(), wait_ms=wait_ms, deadline=deadline)
        with self.assertRaises(ContractError):
            replace(self.request(), fixture="two")
        database = self.directory / "dp-004d-synthetic.sqlite3"
        con = sqlite3.connect(database)
        try:
            con.execute("PRAGMA application_id=0")
        finally:
            con.close()
        with self.assertRaises(ContractError):
            observe(self.directory)
        database.chmod(0o644)
        with self.assertRaises(ContractError):
            observe(self.directory)
