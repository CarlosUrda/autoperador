from contextlib import closing
from dataclasses import replace
from pathlib import Path
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from authorization_lab import Approval, Decision, Outcome, Request, make_intent
from durable_lab import Bank, Fault, Injected, Lookup, _wire


class DurableTest(unittest.TestCase):
    def setUp(self):
        self.temp = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(self.temp)/"bank.db"
        self.bank = Bank.create(self.path,"destino-ficticio")
        self.bank.set_fixture(now=10)
        self.initial, _ = self.bank.snapshot_fixture()
        self.req = self.prepare()

    def prepare(self, attempt="i1", approval="a1"):
        state,case = self.bank.snapshot_fixture()
        intent = make_intent(case,state,case.observations[0].execution)
        return Request(attempt,approval,"aprobador-ficticio",intent)

    def grant(self, request=None, decision=Decision.APPROVED):
        request = self.req if request is None else request
        self.bank.authorize_fixture(Approval(request,decision,10,20))

    def business(self, count):
        with closing(sqlite3.connect(self.path)) as c:
            self.assertEqual(c.execute("PRAGMA foreign_key_check").fetchall(),[])
            n, rev = c.execute("SELECT generation,revision FROM bank").fetchone()
            self.assertEqual(n,count)
            links = c.execute("SELECT attempt,source,execution,proposal,record FROM links ORDER BY attempt").fetchall()
            receipts = c.execute("SELECT attempt,approval,payload,committed_revision FROM receipts ORDER BY attempt").fetchall()
            self.assertEqual(len(links),count)
            self.assertEqual(len(receipts),count)
            self.assertEqual([x[0] for x in links],[x[0] for x in receipts])
            self.assertEqual(len({x[1] for x in receipts}),count)
            return rev,links,receipts

    def empty(self):
        self.assertEqual(self.business(0)[0],self.initial.revision)

    def test_decision_is_read_from_bank_and_valid_at_start(self):
        self.assertIs(self.bank.apply(self.req).outcome,Outcome.APPROVAL_MISSING)
        self.empty()
        self.grant()
        applied = self.bank.apply(self.req)
        self.assertIs(applied.outcome,Outcome.APPLIED)
        self.assertEqual(applied.historical.decided_at,10)
        self.assertEqual(applied.historical.receipt.applied_at,10)
        rev,links,receipts = self.business(1)
        self.assertEqual(links[0][1:],(*self.req.intent.binding.execution,
                                      self.req.intent.binding.proposal_id,self.req.intent.binding.record_id))
        self.assertEqual(receipts[0][1:],("a1",_wire(self.req),rev))
        self.assertEqual(applied.current_revision,rev)

    def test_denial_and_incompatible_parameters(self):
        self.grant(decision=Decision.DENIED)
        self.assertIs(self.bank.apply(self.req).outcome,Outcome.APPROVAL_DENIED)
        self.assertIs(self.bank.apply(replace(self.req,approver="otra-persona")).outcome,
                      Outcome.APPROVAL_MISMATCH)
        self.empty()

    def test_revocation_committed_after_preparation_before_apply(self):
        self.grant()
        Bank(self.path).revoke_fixture(self.req.approval_id)
        self.assertIs(self.bank.apply(self.req).outcome,Outcome.APPROVAL_REVOKED)
        self.empty()

    def test_revocation_writer_lock_prevents_stale_admission(self):
        self.grant()
        with closing(sqlite3.connect(self.path, isolation_level=None)) as revoker:
            revoker.execute("BEGIN IMMEDIATE")
            revoker.execute("UPDATE decisions SET decision='revoked' WHERE id='a1'")
            busy = self.bank.apply(self.req)
            self.assertIs(busy.outcome,Lookup.BUSY)
            self.assertIs(busy.attempt,self.req)
            revoker.commit()
        self.assertIs(self.bank.apply(self.req).outcome,Outcome.APPROVAL_REVOKED)
        self.empty()

    def test_ends_are_half_open(self):
        self.bank.authorize_fixture(Approval(self.req,Decision.APPROVED,11,20))
        self.assertIs(self.bank.apply(self.req).outcome,Outcome.APPROVAL_OUTSIDE_WINDOW)
        self.bank.set_fixture(now=20)
        self.assertIs(self.bank.apply(self.req).outcome,Outcome.APPROVAL_OUTSIDE_WINDOW)
        self.empty()

    def test_changed_evidence_revalidated_inside_transaction(self):
        self.grant()
        self.bank.set_fixture(now=11,fixture="changed")
        self.assertIs(self.bank.apply(self.req).outcome,Outcome.EVIDENCE_MISMATCH)
        self.empty()

    def test_revision_and_occupied_record_cannot_be_overwritten(self):
        self.grant()
        self.bank.set_fixture(now=11,fixture="alternate")
        other = self.prepare("i2","a2")
        self.grant(other)
        self.assertIs(self.bank.apply(other).outcome,Outcome.APPLIED)
        before = self.business(1)
        self.bank.set_fixture(now=12)
        self.assertIs(self.bank.apply(self.req).outcome,Outcome.STALE)
        forged = replace(self.req,approval_id="a3",intent=replace(self.req.intent,revision=before[0]))
        self.grant(forged)
        self.assertIs(self.bank.apply(forged).outcome,Outcome.NOT_ELIGIBLE)
        self.assertEqual(self.business(1),before)

    def test_missing_link_and_receipt_cannot_commit_independently(self):
        self.grant()
        with closing(sqlite3.connect(self.path)) as c:
            c.execute("PRAGMA foreign_keys=ON")
            b=self.req.intent.binding
            c.execute("INSERT INTO links VALUES(?,?,?,?,?)",("i1",*b.execution,b.proposal_id,b.record_id))
            with self.assertRaises(sqlite3.IntegrityError):
                c.commit()
            c.rollback()
            c.execute("INSERT INTO receipts VALUES(?,?,?,?,?,?,?,?,?)",
                      ("i1","a1",_wire(self.req),"rev-fixture",10,"approved",10,10,20))
            with self.assertRaises(sqlite3.IntegrityError):
                c.commit()
            c.rollback()
        self.empty()

    def test_injected_faults_before_commit_leave_no_link_or_consumption(self):
        self.grant()
        for f in (Fault.AFTER_LINK,Fault.AFTER_REVISION,Fault.AFTER_RECEIPT):
            with self.subTest(f=f), self.assertRaises(Injected):
                self.bank.apply(self.req,fault=f)
            self.empty()
            self.assertIs(Bank(self.path).lookup(self.req).outcome,Lookup.NO_RECEIPT)
        self.assertIs(self.bank.apply(self.req).outcome,Outcome.APPLIED)

    def test_postcommit_failure_history_survives_revocation_expiry_and_advance(self):
        self.grant()
        with self.assertRaises(Injected):
            self.bank.apply(self.req,fault=Fault.AFTER_COMMIT)
        first = self.business(1)
        bank = Bank(self.path)
        bank.revoke_fixture("a1")
        bank.set_fixture(now=19,fixture="other-record")
        second = self.prepare("i2","a2")
        self.grant(second)
        self.assertIs(bank.apply(second).outcome,Outcome.APPLIED)
        bank.set_fixture(now=22,fixture="other-record")
        after = self.business(2)
        r = bank.lookup(self.req)
        self.assertIs(r.outcome,Lookup.FOUND)
        self.assertEqual(r.historical.receipt.committed_revision,first[0])
        self.assertEqual(r.current_revision,after[0])
        self.assertEqual(r.historical.receipt.request,self.req)
        self.assertEqual(r.historical.expires,20)
        self.assertEqual(self.business(2),after)
        changed = replace(self.req,approver="otro")
        self.assertIs(bank.lookup(changed).outcome,Lookup.MISMATCH)
        self.assertIs(bank.apply(changed).outcome,Lookup.MISMATCH)
        self.assertEqual(self.business(2),after)

    def test_consumed_approval_cannot_be_reused(self):
        self.grant()
        self.bank.apply(self.req)
        before = self.business(1)
        self.assertIs(self.bank.apply(replace(self.req,attempt="otro")).outcome,Outcome.APPROVAL_MISMATCH)
        self.assertEqual(self.business(1),before)

    def test_uncertain_lookup_does_not_replace_original(self):
        self.grant()
        self.bank.apply(self.req)
        before = self.business(1)
        wrong = Bank.create(Path(self.temp)/"other.db","otro-destino")
        with closing(sqlite3.connect(self.path, isolation_level=None)) as lock:
            lock.execute("BEGIN EXCLUSIVE")
            busy = self.bank.lookup(self.req)
            self.assertIs(busy.outcome,Lookup.BUSY)
            self.assertIs(self.bank.apply(self.req).outcome,Lookup.BUSY)
        cases = ((busy,Lookup.BUSY),(wrong.lookup(self.req),Lookup.WRONG_DESTINATION),
                 (self.bank.lookup(self.req,expired=True),Lookup.EXPIRED),
                 (Bank(Path(self.temp)/"absent.db").lookup(self.req),Lookup.UNKNOWN))
        for r,want in cases:
            self.assertIs(r.outcome,want)
            self.assertIsNone(r.historical)
            self.assertIs(r.attempt,self.req)
        self.assertIs(self.bank.lookup(self.req).outcome,Lookup.FOUND)
        self.assertEqual(self.business(1),before)

    def crash(self, timing):
        request_path = Path(self.temp)/"request.bin"
        request_path.write_bytes(_wire(self.req))
        code = """
import os, sqlite3, sys
from pathlib import Path
from unittest.mock import patch
from durable_lab import Bank, _request
original = sqlite3.connect
class CrashConnection(sqlite3.Connection):
    def execute(self, sql, *args):
        r = super().execute(sql, *args)
        if sys.argv[3] == 'before' and sql.startswith('INSERT INTO links'):
            os._exit(71)
        return r
    def commit(self):
        super().commit()
        if sys.argv[3] == 'after':
            os._exit(72)
def connect(*args, **kwargs):
    return original(*args, factory=CrashConnection, **kwargs)
with patch('sqlite3.connect', connect):
    Bank(sys.argv[1]).apply(_request(Path(sys.argv[2]).read_bytes()))
raise SystemExit(90)
"""
        result = subprocess.run([sys.executable,"-B","-c",code,str(self.path),
                                 str(request_path),timing],capture_output=True,timeout=10)
        self.assertEqual(result.returncode,71 if timing=="before" else 72,result.stderr)

    def test_real_process_exit_before_commit(self):
        self.grant()
        self.crash("before")
        self.empty()
        bank=Bank(self.path)
        self.assertIs(bank.lookup(self.req).outcome,Lookup.NO_RECEIPT)
        self.assertIs(bank.apply(self.req).outcome,Outcome.APPLIED)

    def test_real_process_exit_after_commit_pre_response(self):
        self.grant()
        self.crash("after")
        before=self.business(1)
        reopened=Bank(self.path)
        r=reopened.lookup(self.req)
        self.assertIs(r.outcome,Lookup.FOUND)
        self.assertEqual(r.historical.receipt.committed_revision,before[0])
        self.assertEqual(self.business(1),before)
