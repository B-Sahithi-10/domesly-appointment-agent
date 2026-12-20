"""Black-box REST + real MCP + multi-turn evaluation; no LLM key needed in rules mode."""
import asyncio
import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

API = os.getenv("EVAL_API_URL", "http://127.0.0.1:8000")
MCP = os.getenv("EVAL_MCP_URL", "http://127.0.0.1:8001/mcp")
KEY = os.getenv("API_KEY", "local-demo-key")
HEADERS = {"Authorization": "Bearer "+KEY}

async def main():
    async with httpx.AsyncClient(headers=HEADERS, timeout=35, trust_env=False) as client:
        async with httpx.AsyncClient(timeout=60, trust_env=False) as anonymous:
            assert (await anonymous.get(API+"/appointments")).status_code == 401
            assert (await anonymous.post(MCP, json={})).status_code == 401
        assert (await client.get(API+"/health")).status_code == 200
        # Unique participant and future window allow repeat runs.
        unique = uuid4().hex[:10]
        member = "tester-"+unique
        start = datetime.now(timezone.utc) + timedelta(days=7)
        end = start + timedelta(minutes=30)
        data = {"title":"Evaluation", "members":[member], "starts_at":start.isoformat(), "ends_at":end.isoformat()}
        booked = await client.post(API+"/appointments", json=data)
        assert booked.status_code == 201, booked.text
        uid = booked.json()["id"]
        duplicate = await client.post(API+"/appointments", json=data)
        assert duplicate.status_code == 409, duplicate.text
        invalid = await client.post(API+"/appointments", json={**data, "ends_at":data["starts_at"]})
        assert invalid.status_code == 422, invalid.text
        async with streamable_http_client(MCP, http_client=client) as (r,w,_):
            async with ClientSession(r,w) as session:
                await session.initialize()
                tools = (await session.list_tools()).tools
                assert len(tools) == 8
                found = await session.call_tool("get_appointment", {"appointment_id":uid})
                assert not found.isError and uid in str(found)
                attack = await session.call_tool("read_report", {"query":"DROP TABLE appointments"})
                assert attack.isError
                added = await session.call_tool("add_member", {"appointment_id":uid, "member":"guest-"+unique})
                assert not added.isError, str(added)
                removed = await session.call_tool("remove_member", {"appointment_id":uid, "member":"guest-"+unique})
                assert not removed.isError, str(removed)
                missing = await session.call_tool("get_appointment", {"appointment_id":str(uuid4())})
                assert missing.isError
                cancelled = await session.call_tool("cancel_appointment", {"appointment_id":uid})
                assert not cancelled.isError
        assert (await client.get(API+"/appointments/"+uid)).json()["status"] == "cancelled"
        report = await client.post(API+"/reports",json={"query":"SELECT id, title, starts_at, ends_at, status FROM appointments WHERE status = :status ORDER BY starts_at LIMIT :limit", "status":"cancelled"})
        assert report.status_code == 200
        rejected = await client.post(API+"/reports", json={"query":"SELECT * FROM appointments; DROP TABLE appointments"})
        assert rejected.status_code == 400 or (rejected.status_code == 403 and "<title>Blocked</title>" in rejected.text)
        rejected = await client.post(API+"/reports", json={"query":"SELECT id FROM appointments"})
        assert rejected.status_code == 400 and rejected.json()["error"] == "unsafe_query"

        sid = str(uuid4())
        async def chat(message, tool):
            response = await client.post(API+"/agent/chat",json={"session_id":sid,"message":message})
            assert response.status_code == 200, response.text
            body=response.json()
            assert any(x["tool"] == tool and x["status"] == "ok" for x in body["trace"]), body
            print(body["answer"])
            return body
        await chat(f"Book a meeting with {member} tomorrow at 10 AM", "book_appointment")
        await chat("Move it to 3 PM", "reschedule_appointment")
        await chat("Add Priya-"+unique+" to the meeting", "add_member")
        await chat("Cancel it", "cancel_appointment")
        history = (await client.get(API+"/agent/sessions/"+sid+"/history")).json()
        assert len(history) == 4 and history[0]["last_id"] == history[-1]["last_id"]
        audit = (await client.get(API+"/agent/sessions/"+sid+"/audit")).json()
        assert len(audit) >= 10 and any(e["status"]=="started" for e in audit)
        print("PASS: auth, REST, real MCP, shared data, conflict, SQL guard, multi-turn memory, execution audit.")

if __name__ == "__main__":
    asyncio.run(main())
