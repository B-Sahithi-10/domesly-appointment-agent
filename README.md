# Dual Interface Agentic Appointment Scheduler

## Live deployment

- REST API: https://domesly-scheduler-api.onrender.com
- Swagger: https://domesly-scheduler-api.onrender.com/docs
- MCP endpoint: https://domesly-appointment-agent.onrender.com/mcp
- Database: PostgreSQL 16 on Render, Singapore
- LLM: GPT-OSS 20B through Groq

Protected endpoints require the demo Bearer token, provided separately to authorized reviewers.

The deployed agent uses genuine MCP over loopback HTTP through app/combined.py to avoid cloud service connectivity issues. A separate public MCP service also accesses the same PostgreSQL database.

API Docker Command:
`python -m uvicorn app.combined:app --host 0.0.0.0 --port 10000`

Verified cloud functionality includes appointment booking, rescheduling, member management, cancellation through MCP, authentication, conflict detection, SQL guardrails, and persistent conversation context across redeployments.

Live LLM booking, rescheduling and member addition have been verified. Appointment confirmations are generated from actual MCP results to prevent incorrect date summaries. Ambiguous natural-language dates may still require clarification.

Docker Compose and automated evaluation scripts are included. The final GitHub Actions result should be checked separately.


Domesly Engineering Intern screening — Track 2, Problem Statement 2.1.

A backend that exposes the same appointment operations through a conventional REST API and a real Model Context Protocol (MCP) server. The agent discovers MCP tools, executes them against the shared database, and returns a result. PostgreSQL is the deployment database; SQLite is an offline development and test option.

## Quick start (Windows PowerShell or macOS/Linux)

Install Python 3.12, Git and Docker Desktop. Open a terminal in this folder.

```bash
docker compose up --build -d
docker compose ps
```

Open http://localhost:8000/docs. Click **Authorize**, enter `local-demo-key` (Swagger automatically adds the Bearer prefix), then try the endpoints. MCP is available at http://localhost:8001/mcp. Both endpoints are authenticated. Health endpoints: http://localhost:8000/health and http://localhost:8001/health.

Run the black-box test *inside the API container*, against PostgreSQL and the actual MCP instance:

```bash
docker compose exec -e EVAL_API_URL=http://127.0.0.1:8000 -e EVAL_MCP_URL=http://mcp:8001/mcp api python scripts/evaluate.py
docker compose exec api python -m unittest discover -s tests -v
```

Run these in rules mode (the default). For live model evaluation, configure LLM mode as described below and test the same demo requests manually. Stop with `docker compose down` (keeps database volume). `docker compose down -v` deletes local data; use only if you intend to reset the database.

### Local development without Docker (SQLite)

This is a fallback for learning/demo, not the required PostgreSQL deployment. Install dependencies using a Python virtual environment.

Windows PowerShell:
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.mcp_server:app --port 8001
```
In a **second terminal**, same folder:
```powershell
.\.venv\Scripts\python.exe -m uvicorn app.api:app --port 8000
```
In a **third terminal**:
```powershell
.\.venv\Scripts\python.exe scripts/evaluate.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

macOS/Linux: replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`. Both processes must run from the same directory so they use the same SQLite file. By default this file is scheduler.db. If PostgreSQL is installed locally, set the same DATABASE_URL on both processes. Docker Compose is the easiest required PostgreSQL setup.

## Demo: agent workflow

POST /agent/chat from Swagger with this body. Use your own UUID for every new conversation. Reuse the same UUID for follow-ups.

```json
{
  "session_id": "40b405ce-39b0-444d-b673-67ace12cb870",
  "message": "Book a meeting with Rahul tomorrow at 10 AM"
}
```

Continue with the same session and these messages, one at a time:
1. Move it to 3 PM
2. Add Priya to the meeting
3. Show report
4. Cancel it

The no-key mode is deliberately constrained: it supports book/schedule/create, list/show/view, move/reschedule, add/remove and cancel; dates must be today, tomorrow or YYYY-MM-DD, times 12-hour AM/PM, with optional "for 45 minutes". Use an explicit UUID for a different meeting. Relative follow-ups use the last successful meeting ID; default duration is 30 minutes. The agent stores conversation state in the database. Tool discovery and execution are genuine MCP even in rules mode.

GET /agent/sessions/{session_id}/history shows persistent turns; GET /agent/sessions/{session_id}/audit shows step, tool, start/outcome, timestamp and appointment ID when available. These are structured action logs, not private model reasoning.

### Enable real LLM tool calling (recommended for final evaluation)

Copy .env.example to .env (PowerShell: `Copy-Item .env.example .env`). Set AGENT_MODE=llm, LLM_BASE_URL to an OpenAI-compatible provider's base URL (ending in /v1 when appropriate), LLM_API_KEY to your own provider key, and LLM_MODEL to an enabled **tool-capable model ID** from your provider. Never commit .env. No model/key is bundled, and usage may incur charges. Use a model and account you are authorized to use.

Run `docker compose up -d --build`. The provider is called using the standard chat-completions function calling format: the agent discovers the MCP schemas, sends tool definitions, receives model-selected tool calls, executes them through MCP and sends actual results back for synthesis. Max six tool calls/rounds per turn. The agent retains up to 12 recent turns as model context (database history survives a restart). Verify the same conversation with your chosen provider before submission. The bundled unit test mocks the provider; it does not establish live compatibility.

For local non-Docker mode .env is not automatically loaded; export the variables in the API terminal (PowerShell: `$env:AGENT_MODE="llm"` etc.). Default rule mode avoids requiring a paid model for the reviewer.

## Architecture

```mermaid
flowchart TD
    U[API clients] --> R[FastAPI REST]
    C[Agent chat user] --> A[FastAPI agent runtime]
    A --> L[Optional tool-calling LLM]
    L --> A
    A -->|MCP initialize, list_tools, call_tool| M[FastMCP streamable HTTP]
    X[External MCP client] --> M
    R --> S[Shared scheduling domain]
    M --> S
    S --> D[(PostgreSQL)]
    A --> H[Persistent memory and audit]
    H --> D
```

Both transports call scheduler.py and schema validators, rather than duplicating business logic. The database is the source of truth. In PostgreSQL, a transaction-scoped advisory lock serializes schedule writes so parallel requests cannot double-book overlapping members. Read operations can run independently. For SQLite, BEGIN IMMEDIATE provides the corresponding test lock. Half-open time intervals allow back-to-back meetings. Members are normalized case-insensitively; timestamps must include an offset and are persisted as consistently formatted UTC ISO strings. Cancellation is idempotent.

### File guide

| File | Purpose |
|---|---|
| app/config.py | Environment configuration and production-key checks |
| app/schemas.py | Typed, strict input validation (Pydantic) |
| app/db.py | DB-API adapter, schema bootstrap, connection lifetime, transactions |
| app/scheduler.py | Booking, cancellation, moving, members, conflicts, query guard |
| app/auth.py | Bearer-token check shared by both interfaces |
| app/api.py | REST routes, Swagger, agent and audit endpoints |
| app/mcp_server.py | Eight MCP tools published via genuine MCP SDK FastMCP |
| app/agent.py | Tool discovery, bounded execution, rules/LLM selection, result synthesis |
| app/memory.py | Persistent turns and execution events |
| tests/ | Offline unit/integration and mock LLM tests |
| scripts/evaluate.py | Black-box REST, real MCP and agent end-to-end test |
| Dockerfile / docker-compose.yml | Reproducible containers and persistent PostgreSQL volume |
| DEPLOYMENT.md | Public deployment procedures |
| INTERVIEW.md | Technical explanation and limitations |

## REST endpoints

All endpoints except health and documentation require `Authorization: Bearer <API_KEY>`.

| Method | Endpoint | Description |
|---|---|---|
| POST | /appointments | Book |
| GET | /appointments | List (status, limit) |
| GET | /appointments/{id} | Fetch |
| POST | /appointments/{id}/cancel | Cancel |
| PATCH | /appointments/{id}/reschedule | Move |
| POST | /appointments/{id}/members | Add member |
| DELETE | /appointments/{id}/members | Remove member (JSON body) |
| POST | /reports | Allowed parameterized report |
| POST | /agent/chat | Natural-language message |
| GET | /agent/sessions/{id}/history | Recent turns |
| GET | /agent/sessions/{id}/audit | Execution log |
| GET | /health | Readiness |

Example booking JSON (change date for your demo):
```json
{
  "title": "Design review",
  "starts_at": "2026-12-21T10:00:00+05:30",
  "ends_at": "2026-12-21T10:30:00+05:30",
  "members": ["Rahul", "Priya"]
}
```

## MCP tools

book_appointment, cancel_appointment, reschedule_appointment, add_member, remove_member, get_appointment, list_appointments and read_report. They use MCP Streamable HTTP, not ad-hoc JSON endpoints.

## Database guardrails

- Every SQL statement is server-defined and uses DB-API parameter binding.
- The report accepts a restricted SELECT grammar only, with fixed columns, fixed table, bound status and limit. It rejects extra statements, comments, joins, union, arbitrary functions, DDL/DML. The user-supplied text is not executed; it is parsed/validated and mapped to a server-authored query.
- Reads use PostgreSQL READ ONLY transactions (SQLite query_only). Writes use only validated scheduling methods.
- Connections are closed in finally blocks; transactions commit or roll back; PostgreSQL has connection and statement timeouts.
- Bearer-token auth protects the API and MCP. MCP uses host/origin validation; configure the public hostname when deploying.
- Do not put personal, sensitive or real calendar data in the public demo. Use fictional meeting data.

Example safe report JSON:
```json
{
  "query": "SELECT id, title, starts_at, ends_at, status FROM appointments WHERE status = :status ORDER BY starts_at LIMIT :limit",
  "status": "booked",
  "limit": 20
}
```

## Test coverage and submission status
A GitHub Actions workflow is included to build Docker Compose and run the tests against PostgreSQL automatically on push/pull request. This workflow has not been executed here.

Local environment verification: nine unittest tests and the full black-box script passed using two Uvicorn processes and SQLite. The latter exercised authenticated REST requests and a genuine MCP HTTP client/server, overlapping appointments, invalid date input, SQL rejection, shared data, multi-turn actions and persistence of logs. Mock LLM round trip passed. PostgreSQL/Docker and live LLM were not available in the development environment; run the Compose test commands before claiming deployment readiness.

## Deliberate scope / remaining production work

This is a screening-sized single-workspace service, not a multi-tenant calendar replacement. A shared demo token authorizes all workspace data; individual accounts, OAuth, calendar invitations, recurring events, email notifications, reminders, rate limiting, scalable cross-worker agent session locking, connection pooling, migrations, retention policy and formal load/security testing are future enhancements. PostgreSQL scheduling writes serialize globally for correctness, which limits write throughput. Agent concurrency is bounded per API process; run one API worker. Model actions are not transactional across an entire multi-tool turn; a transport failure after a commit may leave the operation applied, so check state/audits before retrying. No automatic mutating tool retries. Evaluation uses fictional test data.

The assignment requests a public API URL and MCP URL; deploy both and test them before emailing the repository link and public URLs. See DEPLOYMENT.md.
