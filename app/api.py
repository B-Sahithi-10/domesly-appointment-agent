"""REST surface and agent endpoint. Swagger at /docs."""
import asyncio
from contextlib import asynccontextmanager
from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Depends, FastAPI, Query, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer
from app import scheduler as s, memory
from app.agent import chat, AgentBusy
from app.auth import BearerAuth
from app.db import db
from app.schemas import Book, Window, MemberChange, ChatRequest, Report

@asynccontextmanager
async def lifespan(app):
    await asyncio.to_thread(db.init)
    yield

api = FastAPI(title="Appointment Scheduler", version="1.0.0", lifespan=lifespan,
              description="REST API and MCP-connected appointment agent. Use the supplied demo bearer token.")
api.add_middleware(BearerAuth, public_paths=("/health", "/docs", "/openapi.json", "/redoc", "/docs/oauth2-redirect"))
router = APIRouter(dependencies=[Depends(HTTPBearer())])

@api.exception_handler(s.SchedulingError)
async def scheduling_error(request: Request, exc: s.SchedulingError):
    return JSONResponse({"error": exc.code, "message": str(exc)}, status_code=exc.status)

@api.exception_handler(AgentBusy)
async def busy(request: Request, exc: AgentBusy):
    return JSONResponse({"error": "busy", "message": str(exc)}, status_code=429)

@api.get("/health")
def health():
    with db.transaction(readonly=True) as conn:
        db.execute(conn, "SELECT 1").fetchone()
    return {"status": "ok", "service": "api"}

@router.post("/appointments", status_code=201)
def book(data: Book):
    return s.book(data)

@router.get("/appointments")
def list_appointments(status: Literal["booked", "cancelled"] = "booked", limit: int = Query(50, ge=1, le=100)):
    return s.list_appointments(status, limit)

@router.get("/appointments/{appointment_id}")
def get(appointment_id: UUID):
    return s.get(appointment_id)

@router.post("/appointments/{appointment_id}/cancel")
def cancel(appointment_id: UUID):
    return s.cancel(appointment_id)

@router.patch("/appointments/{appointment_id}/reschedule")
def reschedule(appointment_id: UUID, data: Window):
    return s.reschedule(appointment_id, data)

@router.post("/appointments/{appointment_id}/members")
def add_member(appointment_id: UUID, data: MemberChange):
    return s.change_member(appointment_id, data, True)

@router.delete("/appointments/{appointment_id}/members")
def remove_member(appointment_id: UUID, data: MemberChange):
    return s.change_member(appointment_id, data, False)

@router.post("/reports")
def report(data: Report):
    return s.safe_report(data)

@router.post("/agent/chat")
async def agent_chat(data: ChatRequest):
    return await chat(data.session_id, data.message)

@router.get("/agent/sessions/{session_id}/history")
def history(session_id: UUID):
    return memory.history(str(session_id))

@router.get("/agent/sessions/{session_id}/audit")
def audit(session_id: UUID):
    return memory.events(str(session_id))

api.include_router(router)
app = api
