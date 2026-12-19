# Interview preparation

## 60-second walkthrough
The assignment asks for one appointment scheduler with two transport interfaces. FastAPI exposes traditional REST endpoints. FastMCP exposes the same domain operations as MCP tools, using the real MCP SDK and Streamable HTTP. The agent runtime discovers tool schemas, selects the correct tool using either the model or the no-key deterministic runtime, executes over MCP, and synthesizes an answer. PostgreSQL holds appointments, persistent conversation history and structured execution audit. The shared scheduling layer enforces typed inputs, timezone-aware date windows, membership rules and conflict checks in transactions. Docker Compose launches three services.

## Questions to practice
**What is MCP?** A standard protocol for exposing callable tools and structured capabilities to compatible clients. It is not itself an LLM. MCP tools here are Python functions with typed arguments and a protocol server that publishes their schemas. An agent is a separate client.

**Why REST as well?** REST is convenient for conventional applications and Swagger/Postman. MCP lets AI clients discover and call tools. Both call the same shared business logic, so behavior does not diverge.

**What is the agent loop?** Initialize MCP connection, discover tool definitions, choose the appropriate one, call via MCP, receive result, return/synthesize, persist. The optional LLM mode passes schemas to the provider, receives tool calls, and sends results back. The no-key mode uses an explicit, narrow English grammar. Maximum six calls/rounds prevents unbounded loops.

**What does persistent memory mean?** A stable conversation UUID groups turns. Database stores the request, response and last appointment ID. Subsequent requests read the last 12 turns; the same UUID works across process restarts. The separate audit table stores action start and outcome, timestamps and appointment IDs. No hidden chain of thought is stored.

**How do you prevent double booking?** Normalize members, convert dates to UTC, detect overlapping half-open windows, compare shared members. PostgreSQL advisory transaction lock protects check-and-write inside one transaction across the API and MCP processes. SQLite test mode uses an immediate write transaction. Adjacent appointments are allowed, cancelled appointments do not block.

**Why a global lock?** Deliberate correctness-first solution for an intern assessment, simple to reason about and safe across processes. It reduces throughput; scale using per-member ordered locks or database-enforced range constraints and retries.

**How do you prevent SQL injection?** Never concatenate user data into SQL. Use bound parameters. Raw report text must match one restricted SELECT grammar and is mapped to predefined SQL, not executed directly. Reads use read-only transactions. Example attack strings are treated as literal title data or rejected if used as query text.

**Why PostgreSQL rather than MongoDB?** Structured relational storage, transactions, read-only modes and advisory locks support consistency. SQLite is only the lightweight fallback for local tests.

**How do you handle failures?** REST returns 401 unauthorized, 404 unknown appointment, 409 conflict/cancelled appointment and 422 invalid typed input. MCP returns tool errors. Agent logs error outcomes and does not retry writes automatically. Verify state after uncertain transport failure. Database closes on every transaction.

**How do you test it?** Nine unit/integration tests in an isolated SQLite file cover CRUD, window validation, rollback, conflict, concurrency, query guardrails, session persistence and mock provider tool calling. The end-to-end script uses real separate web processes and an MCP client. Run the same script against PostgreSQL/Compose and test the live model before presenting.

**What would you improve for production?** Per-user auth/authorization, deployment secrets management, migration tooling, connection pooling, rate limits, idempotency keys for writes, distributed session concurrency control, observability, retention, load testing and scoped calendar integrations. This demonstration uses a shared token with fictional data.

## Interview demo order
1. Show architecture and Docker Compose service list.
2. Open Swagger, authorize, book a future appointment.
3. Show the same data using an MCP client or agent chat.
4. Book via natural language, move the same appointment without repeating its ID, add a member, cancel.
5. Open audit and history for that session.
6. Show rejected overlapping booking and rejected unsafe report.
7. Run scripts/evaluate.py in rules mode; explain what it verifies.
8. Explain tradeoffs honestly, including which environment/model tests you personally ran.

Practice changing a feature yourself: e.g. adjust the default duration in parse_window, write a test, rerun. Know what each line in the scheduling, MCP and agent modules does. Check company AI-use rules and be honest about the assistance received.
