from dataclasses import FrozenInstanceError, replace
import io
import json
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import monotonic
import unittest
from unittest.mock import patch

from memory_bank import Fixture, plan_fixture
from sqlite_bank import Request, ResultKind, configuration, initialize, observe
from supervisor import Disposition, _capture, _command, exchange, prepare, reconcile_unknown
from wire import (
    MAX_DIAGNOSTIC, MAX_REQUEST, MAX_RESPONSE, ProtocolError, decode_request, decode_response, read_frame,
)


class DP004ETest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix="autooperador-ficticio-intercambio-")
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.initial = initialize(self.directory)

    def prepare(self, attempt="intento-a", fixture=Fixture.TWO, snapshot=None):
        st = self.initial if snapshot is None else snapshot
        return prepare(Request(attempt, st.destination, fixture, st.revision,
                               plan_fixture(fixture, st.state)))

    def database(self, bindings, receipts):
        database = self.directory / "dp-004d-synthetic.sqlite3"
        with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True) as con:
            self.assertEqual(con.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
            self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(con.execute("SELECT COUNT(*) FROM bindings").fetchone()[0], bindings)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM receipts").fetchone()[0], receipts)
            self.assertEqual(con.execute(
                "SELECT r.attempt FROM receipts r LEFT JOIN bindings b ON r.attempt=b.attempt "
                "GROUP BY r.attempt HAVING r.added<>COUNT(b.attempt)").fetchall(), [])
        con.close()

    def reaped(self, pid):
        self.assertIsInstance(pid, int)
        with self.assertRaises(ChildProcessError):
            os.waitpid(pid, os.WNOHANG)

    def injected(self, prepared, fault, **options):
        command = (sys.executable, "-B", str(Path(__file__).with_name("fault_child.py")),
                   str(self.directory), fault)
        with patch("supervisor._command", return_value=command):
            result = exchange(self.directory, prepared, **options)
        self.reaped(result.child_pid)
        return result

    def assert_response(self, exchange_result, outcome, disposition=Disposition.CONFIRMED):
        self.reaped(exchange_result.child_pid)
        self.assertEqual(exchange_result.disposition, disposition)
        self.assertEqual(exchange_result.result.outcome, outcome)
        return exchange_result.result

    def assert_unknown(self, result, original, detail):
        self.assertEqual((result.disposition, result.result, result.detail),
                         (Disposition.UNKNOWN, None, detail))
        self.assertIs(result.prepared, original)

    def test_roundtrip_multialta_and_noop_real_subprocess(self):
        packet = self.prepare("sintético-🙂")  # UTF-8 no ASCII en un valor permitido.
        self.assertIn("🙂".encode(), packet.frame)
        self.assertEqual(decode_request(packet.frame), packet.request)
        result = self.assert_response(exchange(self.directory, packet), ResultKind.APPLIED)
        self.assertEqual(result.receipt.added, 2)
        st = observe(self.directory)
        self.assertEqual(result.current_revision, st.revision)
        noop = self.prepare("intento-b", snapshot=st)
        result = self.assert_response(exchange(self.directory, noop), ResultKind.NO_CHANGE)
        self.assertEqual((result.receipt.added, result.receipt.before_revision,
                          result.receipt.after_revision), (0, st.revision, st.revision))
        self.assertEqual(observe(self.directory), st)
        self.database(2, 2)

    def test_lost_reply_to_insert_then_advance_and_recover_exact_bytes(self):
        packet = self.prepare("primero", Fixture.ONE)
        lost = self.injected(packet, "after-commit")
        self.assert_unknown(lost, packet, "child-exit")
        first = observe(self.directory)
        self.database(1, 1)
        second = self.prepare("segundo", Fixture.TWO, first)
        self.assert_response(exchange(self.directory, second), ResultKind.APPLIED)
        current = observe(self.directory)
        with patch("supervisor._capture", wraps=_capture) as capture:
            reply = reconcile_unknown(self.directory, lost)
            capture.assert_called_once()
            self.assertIs(capture.call_args.args[1], packet.frame)
        result = self.assert_response(reply, ResultKind.REPLAY)
        self.assertEqual((result.receipt.after_revision, result.current_revision),
                         (first.revision, current.revision))
        self.assertEqual(result.receipt.added, 1)
        self.database(2, 2)
        with self.assertRaises(FrozenInstanceError):
            packet.frame = b"other"

    def test_lost_reply_to_noop_then_advance_and_recover(self):
        packet = self.prepare("vacio", Fixture.EMPTY)
        lost = self.injected(packet, "after-commit")
        self.assert_unknown(lost, packet, "child-exit")
        self.database(0, 1)
        self.assertEqual(observe(self.directory), self.initial)
        applied = self.assert_response(exchange(self.directory, self.prepare()), ResultKind.APPLIED)
        replay = self.assert_response(reconcile_unknown(self.directory, lost), ResultKind.REPLAY)
        self.assertEqual((replay.receipt.outcome, replay.receipt.after_revision,
                          replay.current_revision),
                         (ResultKind.NO_CHANGE, self.initial.revision, applied.current_revision))
        self.database(2, 2)

    def test_death_before_commit_and_reconcile_same_original(self):
        packet = self.prepare()
        lost = self.injected(packet, "before-commit")
        self.assert_unknown(lost, packet, "child-exit")
        self.assertEqual(observe(self.directory), self.initial)
        self.database(0, 0)
        self.assert_response(reconcile_unknown(self.directory, lost), ResultKind.APPLIED)
        self.database(2, 1)

    def test_mismatch_and_stale_are_confirmed_without_changes(self):
        p = self.prepare()
        decoded = p.request
        self.assert_response(exchange(self.directory, prepare(replace(decoded, destination="otro"))),
                             ResultKind.WRONG_DESTINATION)
        self.assert_response(exchange(self.directory, prepare(replace(decoded, expected_revision="a"*64))),
                             ResultKind.STALE)
        a, b = decoded.plan.decisions
        changed_plan = replace(decoded.plan, decisions=(a, replace(b, reason="otro")))
        self.assert_response(exchange(self.directory, prepare(replace(decoded, plan=changed_plan))),
                             ResultKind.PLAN_MISMATCH)
        self.database(0, 0)
        self.assert_response(exchange(self.directory, p), ResultKind.APPLIED)
        self.assert_response(exchange(self.directory, self.prepare(fixture=Fixture.EMPTY)),
                             ResultKind.ATTEMPT_MISMATCH)
        self.database(2, 1)

    def test_response_schema_rejects_receipt_mismatch_and_surplus_keys(self):
        p = self.prepare()
        capture = _capture(_command(self.directory), p.frame, 4)
        self.reaped(capture.pid)
        self.assertEqual(capture.returncode, 0)
        decoded = json.loads(capture.stdout)
        for value in (decoded | {"extra": "campo"},
                      decoded | {"receipt": decoded["receipt"] | {"added": 1}},
                      decoded | {"receipt": decoded["receipt"] | {"added": True}},
                      decoded | {"receipt": decoded["receipt"] | {"before_revision": "a"*64}}):
            with self.assertRaises(ProtocolError):
                decode_response(json.dumps(value).encode(), p.request)
        self.database(2, 1)

    def test_retention_or_conflict_blocks_whole_batch(self):
        for fixture in (Fixture.HELD_AND_INSERT, Fixture.CONFLICT_AND_INSERT):
            self.assert_response(exchange(self.directory, self.prepare(fixture=fixture)),
                                 ResultKind.BLOCKED)
        self.assertEqual(observe(self.directory), self.initial)
        self.database(0, 0)

    def test_malformed_frames_rejected_by_real_applier_before_effects(self):
        p = self.prepare()
        decoded = json.loads(p.frame)
        wrong_plan = decoded["plan"] | {"decisions": [decoded["plan"]["decisions"][0] |
                     {"extra": True}]}
        surrogate = json.dumps(decoded | {"attempt": "\ud800"}).encode()
        frames = (
            p.frame[:-1], p.frame + b" {}", b"\xff", b"", b"[" * 1500,
            p.frame.replace(b'"version":1', b'"version":1,"version":1'),
            p.frame.replace(b'"version":1', b'"version":true'),
            p.frame.replace(b'"version":1', b'"version":9'),
            p.frame.replace(b'"version":1', b'"version":NaN'),
            p.frame.replace(b'"version":1', b'"version":Infinity'),
            p.frame.replace(b'"version":1', b'"version":1.0'),
            json.dumps(decoded | {"directory": "/invalid"}).encode(),
            json.dumps(decoded | {"attempt": False}).encode(), surrogate,
            json.dumps(decoded | {"plan": wrong_plan}).encode(),
            p.frame + b" " * (MAX_REQUEST - len(p.frame) + 1),
        )
        for i, payload in enumerate(frames):
            with self.subTest(case=i):
                reply = _capture(_command(self.directory), payload, 4)
                self.reaped(reply.pid)
                self.assertEqual((reply.returncode, reply.stdout), (2, b""))
                self.assertLessEqual(len(reply.stderr), MAX_DIAGNOSTIC)
        self.assertEqual(observe(self.directory), self.initial)
        self.database(0, 0)

    def test_content_requires_eof_and_exact_size_boundary(self):
        p = self.prepare()
        class Capped(io.BytesIO):
            def read(self, size=-1):
                self.size = size
                return super().read(size)
        invalid = Capped(p.frame.ljust(MAX_REQUEST + 1) + b"ignored")
        with self.assertRaises(ProtocolError):
            read_frame(invalid, MAX_REQUEST)
        self.assertEqual((invalid.size, invalid.tell()), (MAX_REQUEST + 1, MAX_REQUEST + 1))
        reply = _capture(_command(self.directory), p.frame.ljust(MAX_REQUEST), 4)
        self.reaped(reply.pid)
        self.assertEqual(reply.returncode, 0)
        self.assertLessEqual(len(reply.stdout), MAX_RESPONSE)
        self.database(2, 1)

    def test_truncated_reply_and_wrong_correlation_are_unknown(self):
        for label, fixture in (("truncated", Fixture.TWO), ("bad-correlation", Fixture.EMPTY)):
            packet = self.prepare(label, fixture, observe(self.directory))
            result = self.injected(packet, label)
            self.assert_unknown(result, packet, "invalid-response")
            self.assert_response(reconcile_unknown(self.directory, result), ResultKind.REPLAY)
        self.database(2, 2)

    def test_output_limits_and_timeout_are_unknown_even_after_commit(self):
        cases = (("output-limit", "stdout-limit", 4), ("diagnostic-limit", "stderr-limit", 4),
                 ("timeout", "timeout", 1.5))
        for label, detail, timeout in cases:
            with self.subTest(case=label):
                packet = self.prepare(label, Fixture.EMPTY, observe(self.directory))
                before = monotonic()
                result = self.injected(packet, label, timeout=timeout)
                self.assert_unknown(result, packet, detail)
                self.assertLess(monotonic() - before, timeout + 2.5)
                self.assert_response(reconcile_unknown(self.directory, result), ResultKind.REPLAY)
        self.database(0, 3)

    def test_busy_and_internal_expiry_are_not_unknown(self):
        hold = sqlite3.connect(self.directory / "dp-004d-synthetic.sqlite3", autocommit=True)
        try:
            hold.execute("BEGIN IMMEDIATE")
            busy = exchange(self.directory, self.prepare())
            self.assert_response(busy, ResultKind.BUSY, Disposition.BUSY)
            self.assertFalse(busy.historical_pending)
        finally:
            hold.close()
        result = self.injected(self.prepare(), "expired")
        self.assert_response(result, ResultKind.EXPIRED, Disposition.EXPIRED)
        self.assertFalse(result.historical_pending)
        with self.assertRaises(ProtocolError):
            reconcile_unknown(self.directory, result)
        self.database(0, 0)

    def after_lost_commit_with_transient_obstacles(self, fixture, count):
        original = self.prepare("confirmado-sin-respuesta", fixture)
        lost = self.injected(original, "after-commit")
        self.assert_unknown(lost, original, "child-exit")
        first = observe(self.directory)
        self.database(count, 1)
        lock = sqlite3.connect(self.directory / "dp-004d-synthetic.sqlite3", autocommit=True)
        try:
            lock.execute("BEGIN IMMEDIATE")
            pending = reconcile_unknown(self.directory, lost)
        finally:
            lock.close()
        self.assert_response(pending, ResultKind.BUSY, Disposition.BUSY)
        # No se retiene el primer UNKNOWN por separado para continuar.
        command = (sys.executable, "-B", str(Path(__file__).with_name("fault_child.py")),
                   str(self.directory), "expired")
        with patch("supervisor._command", return_value=command):
            pending = reconcile_unknown(self.directory, pending)
        self.assert_response(pending, ResultKind.EXPIRED, Disposition.EXPIRED)
        self.assertIs(pending.prepared, original)
        self.assertTrue(pending.historical_pending)
        self.database(count, 1)
        advanced = self.prepare("avance-posterior", Fixture.TWO, first)
        later = self.assert_response(exchange(self.directory, advanced), ResultKind.APPLIED)
        replay = reconcile_unknown(self.directory, pending)
        got = self.assert_response(replay, ResultKind.REPLAY)
        self.assertFalse(replay.historical_pending)
        self.assertIs(replay.prepared.frame, original.frame)
        self.assertEqual((got.receipt.after_revision, got.current_revision, got.receipt.added),
                         (first.revision, later.current_revision, count))
        self.database(2, 2)

    def test_committed_insert_busy_and_expired_keep_history_pending(self):
        self.after_lost_commit_with_transient_obstacles(Fixture.ONE, 1)

    def test_committed_noop_busy_and_expired_keep_history_pending(self):
        self.after_lost_commit_with_transient_obstacles(Fixture.EMPTY, 0)

    def test_wrong_directory_and_wrong_database_cannot_resolve_history(self):
        original = self.prepare("histórico", Fixture.ONE)
        lost = self.injected(original, "after-commit")
        first = observe(self.directory)
        with TemporaryDirectory(prefix="autooperador-ficticio-ajeno-") as other_name:
            other = Path(other_name)
            other_before = initialize(other)
            with patch("supervisor._capture") as capture:
                pending = reconcile_unknown(other, lost)
                capture.assert_not_called()
            self.assertTrue(pending.historical_pending)
            self.assertEqual(pending.detail, "wrong-local-directory")
            self.assertIs(pending.prepared, original)
            self.assertEqual(observe(other), other_before)

            # Simula el directorio correcto apuntando ahora a otro banco.
            # Las conexiones están cerradas; sólo se intercambian ficheros de prueba.
            database = self.directory / "dp-004d-synthetic.sqlite3"
            other_db = other / database.name
            backup = self.directory / "solo-prueba.original"
            database.rename(backup)
            try:
                other_db.rename(database)
                try:
                    pending = reconcile_unknown(self.directory, pending)
                    self.reaped(pending.child_pid)
                    self.assertEqual(pending.result.outcome, ResultKind.WRONG_DESTINATION)
                    self.assertEqual(pending.disposition, Disposition.UNKNOWN)
                    self.assertTrue(pending.historical_pending)
                    self.assertIs(pending.prepared.frame, original.frame)
                finally:
                    database.rename(other_db)
            finally:
                backup.rename(database)
            self.assertEqual(observe(other), other_before)
        replay = reconcile_unknown(self.directory, pending)
        got = self.assert_response(replay, ResultKind.REPLAY)
        self.assertEqual(got.receipt.after_revision, first.revision)
        self.assertFalse(replay.historical_pending)
        self.database(1, 1)

    def test_no_receipt_in_correct_destination_can_end_as_confirmed_stale(self):
        original = self.prepare("no-confirmado", Fixture.ONE)
        lost = self.injected(original, "before-commit")
        self.database(0, 0)
        self.assert_response(exchange(self.directory, self.prepare("otro", Fixture.TWO)),
                             ResultKind.APPLIED)
        resolved = reconcile_unknown(self.directory, lost)
        got = self.assert_response(resolved, ResultKind.STALE)
        self.assertIsNone(got.receipt)
        self.assertFalse(resolved.historical_pending)
        self.database(2, 1)


    def test_private_resources_are_removed_after_child_is_reaped(self):
        with TemporaryDirectory(prefix="autooperador-ficticio-limpieza-") as directory:
            snapshot = initialize(directory)
            result = exchange(directory, self.prepare("limpieza", Fixture.ONE, snapshot))
            self.assert_response(result, ResultKind.APPLIED)
            self.assertEqual({p.name for p in Path(directory).iterdir()}, {"dp-004d-synthetic.sqlite3"})
            self.assertEqual(configuration(directory)["synchronous"], 2)
        self.assertFalse(Path(directory).exists())
