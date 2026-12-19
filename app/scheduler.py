"""Business rules shared by both transports, including atomic conflict checks."""
import json
import re
from datetime import timezone
from uuid import uuid4
from app.db import db
from app.schemas import Book, Window, Report, MemberChange

class SchedulingError(Exception):
    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code, self.status = code, status

def iso(value):
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")

def members_of(items):
    return sorted(set(x.strip().casefold() for x in items))

def record(row):
    result = dict(row)
    if "members" in result:
        result["members"] = json.loads(result["members"])
    return result

def find(conn, appointment_id, require_active=True):
    row = db.execute(conn, "SELECT * FROM appointments WHERE id = ?", (str(appointment_id),)).fetchone()
    if not row:
        raise SchedulingError("not_found", "Appointment not found.", 404)
    data = record(row)
    if require_active and data["status"] != "booked":
        raise SchedulingError("cancelled", "Appointment is cancelled.", 409)
    return data

def check_conflicts(conn, starts_at, ends_at, members, exclude_id=""):
    rows = db.execute(conn, """SELECT id, members FROM appointments
        WHERE status = 'booked' AND starts_at < ? AND ends_at > ? AND id <> ?""",
        (ends_at, starts_at, exclude_id)).fetchall()
    for row in rows:
        if set(members) & set(json.loads(row["members"])):
            raise SchedulingError("conflict", "At least one member has an overlapping appointment.", 409)

def book(data: Book):
    start, end, members = iso(data.starts_at), iso(data.ends_at), members_of(data.members)
    appointment_id = str(uuid4())
    with db.transaction(write=True, schedule_lock=True) as conn:
        check_conflicts(conn, start, end, members)
        db.execute(conn, "INSERT INTO appointments VALUES (?, ?, ?, ?, ?, ?)",
                   (appointment_id, data.title, start, end, json.dumps(members), "booked"))
        return find(conn, appointment_id)

def cancel(appointment_id):
    with db.transaction(write=True, schedule_lock=True) as conn:
        find(conn, appointment_id, require_active=False)
        db.execute(conn, "UPDATE appointments SET status = 'cancelled' WHERE id = ?", (str(appointment_id),))
        return find(conn, appointment_id, require_active=False)

def reschedule(appointment_id, data: Window):
    start, end = iso(data.starts_at), iso(data.ends_at)
    with db.transaction(write=True, schedule_lock=True) as conn:
        old = find(conn, appointment_id)
        check_conflicts(conn, start, end, old["members"], str(appointment_id))
        db.execute(conn, "UPDATE appointments SET starts_at = ?, ends_at = ? WHERE id = ?",
                   (start, end, str(appointment_id)))
        return find(conn, appointment_id)

def change_member(appointment_id, data: MemberChange, add: bool):
    member = members_of([data.member])[0]
    with db.transaction(write=True, schedule_lock=True) as conn:
        old = find(conn, appointment_id)
        members = set(old["members"])
        if add:
            members.add(member)
        else:
            members.discard(member)
        if not 1 <= len(members) <= 30:
            raise SchedulingError("member_count", "An appointment needs 1–30 members.")
        check_conflicts(conn, old["starts_at"], old["ends_at"], members, str(appointment_id))
        db.execute(conn, "UPDATE appointments SET members = ? WHERE id = ?",
                   (json.dumps(sorted(members)), str(appointment_id)))
        return find(conn, appointment_id)

def get(appointment_id):
    with db.transaction(readonly=True) as conn:
        return find(conn, appointment_id, require_active=False)

def list_appointments(status="booked", limit=50):
    if status not in ("booked", "cancelled") or not 1 <= limit <= 100:
        raise SchedulingError("validation", "Invalid status or limit.")
    with db.transaction(readonly=True) as conn:
        rows = db.execute(conn, "SELECT * FROM appointments WHERE status = ? ORDER BY starts_at, id LIMIT ?",
                          (status, limit)).fetchall()
        return [record(row) for row in rows]

# Intentionally tiny SQL grammar: parse one approved report, not arbitrary SQL.
REPORT_QUERY = "SELECT id, title, starts_at, ends_at, status FROM appointments WHERE status = :status ORDER BY starts_at LIMIT :limit"
REPORT_GRAMMAR = re.compile(r"SELECT\s+id\s*,\s*title\s*,\s*starts_at\s*,\s*ends_at\s*,\s*status\s+FROM\s+appointments\s+WHERE\s+status\s*=\s*:status\s+ORDER\s+BY\s+starts_at\s+LIMIT\s+:limit", re.I | re.ASCII)

def safe_report(data: Report):
    if not REPORT_GRAMMAR.fullmatch(data.query.strip()):
        raise SchedulingError("unsafe_query", "Only the documented parameterized SELECT report is permitted.", 400)
    # Never execute the parsed input itself; compile to fixed bound SQL.
    with db.transaction(readonly=True) as conn:
        return [dict(row) for row in db.execute(conn,
            "SELECT id, title, starts_at, ends_at, status FROM appointments WHERE status = ? ORDER BY starts_at LIMIT ?",
            (data.status, data.limit)).fetchall()]
