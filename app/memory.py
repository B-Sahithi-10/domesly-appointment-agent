"""Persistent turn history and structured execution events (not hidden model reasoning)."""
import json
from datetime import datetime, timezone
from uuid import uuid4
from app.db import db

def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")

def history(session_id, limit=12):
    with db.transaction(readonly=True) as conn:
        rows = db.execute(conn, """SELECT request,response,last_id FROM turns WHERE session_id=?
            ORDER BY created_at DESC,id DESC LIMIT ?""", (session_id, limit)).fetchall()
        return [dict(row) for row in reversed(rows)]

def save(session_id, turn_id, request, response, last_id):
    with db.transaction(write=True) as conn:
        db.execute(conn, "INSERT INTO turns VALUES (?, ?, ?, ?, ?, ?)",
                   (turn_id, session_id, now(), request, response, last_id))

def audit(session_id, turn_id, step, tool, status, details):
    with db.transaction(write=True) as conn:
        db.execute(conn, "INSERT INTO audit VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                   (str(uuid4()), session_id, turn_id, now(), step, tool, status, json.dumps(details)))

def events(session_id):
    with db.transaction(readonly=True) as conn:
        rows = db.execute(conn, """SELECT turn_id,created_at,step,tool,status,details FROM audit
            WHERE session_id=? ORDER BY created_at DESC, step DESC LIMIT 100""", (session_id,)).fetchall()
        return [{**dict(row), "details": json.loads(row["details"])} for row in reversed(rows)]
