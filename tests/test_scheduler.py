"""Offline unit/integration tests with isolated SQLite database."""
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from app import scheduler as s, memory
from app.db import Database
from app.schemas import Book, Window, MemberChange, Report
from pydantic import ValidationError

class SchedulerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Database("sqlite:///"+str(Path(self.temp.name)/"test.db"))
        self.db.init()
        self.patch = patch.object(s, "db", self.db)
        self.patch.start()
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(self.patch.stop)
        self.start = datetime.now(timezone.utc)+timedelta(days=1)
        self.end = self.start+timedelta(minutes=30)

    def booking(self, title="Planning", members=None, start=None, end=None):
        return Book(title=title, members=members or ["Sahithi"], starts_at=start or self.start, ends_at=end or self.end)

    def test_crud(self):
        first=s.book(self.booking())
        self.assertEqual(first["members"], ["sahithi"])
        self.assertEqual(s.get(first["id"]), first)
        second=s.change_member(first["id"], MemberChange(member="Priya"), True)
        self.assertEqual(second["members"], ["priya","sahithi"])
        self.assertEqual(s.change_member(first["id"],MemberChange(member="Priya"),False)["members"], ["sahithi"])
        moved=s.reschedule(first["id"],Window(starts_at=self.start+timedelta(hours=1),ends_at=self.end+timedelta(hours=1)))
        self.assertNotEqual(first["starts_at"],moved["starts_at"])
        self.assertEqual(s.cancel(first["id"])["status"],"cancelled")
        self.assertEqual(s.cancel(first["id"])["status"],"cancelled")
        with self.assertRaises(s.SchedulingError):
            s.reschedule(first["id"], Window(starts_at=self.start, ends_at=self.end))

    def test_overlap_and_back_to_back(self):
        s.book(self.booking())
        with self.assertRaisesRegex(s.SchedulingError,"overlapping"):
            s.book(self.booking(members=["SAHITHI"]))
        s.book(self.booking(members=["Other"]))
        s.book(self.booking(start=self.end,end=self.end+timedelta(minutes=30)))
        self.assertEqual(len(s.list_appointments()),3)

    def test_member_conflict_and_rollback(self):
        first=s.book(self.booking())
        other=s.book(self.booking(members=["Priya"]))
        with self.assertRaises(s.SchedulingError):
            s.change_member(other["id"], MemberChange(member="sahithi"),True)
        self.assertEqual(s.get(other["id"])["members"],["priya"])
        with self.assertRaises(s.SchedulingError):
            s.change_member(first["id"], MemberChange(member="Sahithi"),False)

    def test_validation_and_missing(self):
        with self.assertRaises(ValidationError):
            self.booking(start=self.end,end=self.start)
        with self.assertRaises(ValidationError):
            self.booking(start=self.start.replace(tzinfo=None))
        with self.assertRaises(s.SchedulingError) as ctx:
            s.get(str(uuid4()))
        self.assertEqual(ctx.exception.status,404)

    def test_query_guardrails(self):
        title="x'); DROP TABLE appointments; --"
        s.book(self.booking(title=title))
        for raw in ["DELETE FROM appointments", s.REPORT_QUERY+"; DROP TABLE appointments", "SELECT * FROM appointments","SELECT pg_sleep(100)"]:
            with self.assertRaises(s.SchedulingError):
                s.safe_report(Report(query=raw))
        result=s.safe_report(Report(query=s.REPORT_QUERY))
        self.assertEqual(result[0]["title"],title)
        with self.assertRaises(Exception):
            with self.db.transaction(readonly=True) as conn:
                self.db.execute(conn,"DELETE FROM appointments")
        self.assertEqual(len(s.list_appointments()),1)

    def test_concurrent_booking(self):
        def try_book(_):
            try:
                s.book(self.booking())
                return "booked"
            except s.SchedulingError as exc:
                return exc.code
        with ThreadPoolExecutor(max_workers=6) as pool:
            results=list(pool.map(try_book,range(6)))
        self.assertEqual(results.count("booked"),1)
        self.assertEqual(results.count("conflict"),5)

    def test_memory_persists_and_isolates_sessions(self):
        with patch.object(memory,"db",self.db):
            sid, tid=str(uuid4()),str(uuid4())
            memory.save(sid,tid,"Book","OK","meeting1")
            memory.audit(sid,tid,1,"book_appointment","ok",{})
        with patch.object(memory,"db",Database(self.db.url)):
            self.assertEqual(memory.history(sid)[0]["last_id"],"meeting1")
            self.assertEqual(memory.events(sid)[0]["tool"],"book_appointment")
            self.assertEqual(memory.history(str(uuid4())),[])

if __name__ == "__main__":
    unittest.main()
