"""Actual Model Context Protocol server over Streamable HTTP."""
import asyncio
import os
from contextlib import asynccontextmanager
from datetime import datetime
from uuid import UUID
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import ValidationError
from starlette.responses import JSONResponse
from app import scheduler as s
from app.auth import BearerAuth
from app.db import db
from app.schemas import Book, Window, MemberChange, Report

mcp = FastMCP(
    "Domesly Appointment Scheduler", host="0.0.0.0", stateless_http=True, json_response=True,
    transport_security=TransportSecuritySettings(
        allowed_hosts=os.getenv("MCP_ALLOWED_HOSTS", "localhost:*,127.0.0.1:*,mcp:*,mcp").split(","),
        allowed_origins=os.getenv("MCP_ALLOWED_ORIGINS", "http://localhost:*,http://127.0.0.1:*").split(","),
    ),
)

def invoke(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except s.SchedulingError as exc:
        raise ToolError(f"{exc.code}: {exc}") from None
    except ValidationError:
        raise ToolError("validation: invalid tool arguments") from None

@mcp.tool()
async def book_appointment(title: str, starts_at: datetime, ends_at: datetime, members: list[str]) -> dict:
    """Book a meeting; use timezone-aware datetimes and at least one member."""
    return await asyncio.to_thread(invoke, lambda: s.book(Book(title=title, starts_at=starts_at, ends_at=ends_at, members=members)))

@mcp.tool()
async def cancel_appointment(appointment_id: UUID) -> dict:
    """Cancel an appointment by UUID (idempotent)."""
    return await asyncio.to_thread(invoke, s.cancel, appointment_id)

@mcp.tool()
async def reschedule_appointment(appointment_id: UUID, starts_at: datetime, ends_at: datetime) -> dict:
    """Move an active meeting; pass both timezone-aware start and end."""
    return await asyncio.to_thread(invoke, lambda: s.reschedule(appointment_id, Window(starts_at=starts_at, ends_at=ends_at)))

@mcp.tool()
async def add_member(appointment_id: UUID, member: str) -> dict:
    """Add one member to an active meeting."""
    return await asyncio.to_thread(invoke, lambda: s.change_member(appointment_id, MemberChange(member=member), True))

@mcp.tool()
async def remove_member(appointment_id: UUID, member: str) -> dict:
    """Remove one member from an active meeting; at least one must remain."""
    return await asyncio.to_thread(invoke, lambda: s.change_member(appointment_id, MemberChange(member=member), False))

@mcp.tool()
async def get_appointment(appointment_id: UUID) -> dict:
    """Fetch a single appointment by UUID, including cancelled appointments."""
    return await asyncio.to_thread(invoke, s.get, appointment_id)

@mcp.tool()
async def list_appointments(status: str = "booked", limit: int = 50) -> list[dict]:
    """List appointments by booked/cancelled status; limit 1–100."""
    return await asyncio.to_thread(invoke, s.list_appointments, status, limit)

@mcp.tool()
async def read_report(query: str, status: str = "booked", limit: int = 20) -> list[dict]:
    """Read-only report. ONLY this query is allowed: SELECT id, title, starts_at, ends_at, status FROM appointments WHERE status = :status ORDER BY starts_at LIMIT :limit. Parameters are separate."""
    return await asyncio.to_thread(invoke, lambda: s.safe_report(Report(query=query, status=status, limit=limit)))

@mcp.custom_route("/health", methods=["GET"])
async def health(request):
    return JSONResponse({"status": "ok", "service": "mcp"})

inner = mcp.streamable_http_app()

@asynccontextmanager
async def lifespan(app):
    await asyncio.to_thread(db.init)
    async with mcp.session_manager.run():
        yield

inner.router.lifespan_context = lifespan
app = BearerAuth(inner, public_paths=("/health",))
