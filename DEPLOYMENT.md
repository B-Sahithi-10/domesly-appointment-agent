# Deployment and submission — Render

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


The required deployment is two public web services plus one PostgreSQL database. You can use Render (pricing/availability depend on account). Do not pay for anything without deciding your own budget. No hosted resources or GitHub repository were created by this project.

## 1. Run locally first

Use README.md. Verify Docker Compose starts the database, MCP and API and the evaluation script passes. Configure real LLM mode and manually verify tool calling before final submission. Keep .env and real API keys out of Git.

## 2. GitHub
Create an empty public repository in your own GitHub account, for example domesly-appointment-agent. Open terminal at this folder and run:

```bash
git init
git add .
git status
git commit -m "Implement dual-interface appointment scheduling service"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/domesly-appointment-agent.git
git push -u origin main
```

Inspect staged files before committing. No .env or database files should appear. Git may require a login and author name/email; follow its instructions. Do not submit code you cannot explain and ensure the company's rules permit assistance.

## 3. Create PostgreSQL
In Render dashboard create a PostgreSQL database. Select an available plan, region and database name. Copy the **internal database URL**; both web services should be in the same region/account. Keep it private and restrict external DB access. For internal TLS, you can append ?sslmode=require (or &sslmode=require if other parameters exist), per Render's database connection documentation.

## 4. Create MCP web service
Connect your GitHub repository in Render as a new **Web Service**, choose Docker runtime, root repo Dockerfile. Name the service, for example domesly-scheduler-mcp (names are illustrative). Under Advanced Docker Command set:

```bash
sh -c 'exec uvicorn app.mcp_server:app --host 0.0.0.0 --port ${PORT:-10000}'
```

Set environment variables:
- APP_ENV=production
- DATABASE_URL=<private internal database URL>
- API_KEY=<strong randomly generated shared demo token>
- MCP_ALLOWED_HOSTS=<exact assigned service hostname, e.g. domesly-scheduler-mcp.onrender.com>. If necessary include exact hostname with port as comma-separated entry.
- MCP_ALLOWED_ORIGINS=https://<exact assigned hostname> (comma-separated allowlist; no trailing slash)

Generate a strong demo token locally with `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Set health check path /health. Use the exact hostname assigned by Render, not the illustrative name. If Render assigns it only after creation, update the allowed hosts/origins and redeploy. Verify https://YOUR-MCP-HOST/health. Public MCP endpoint: https://YOUR-MCP-HOST/mcp (bearer token required).

## 5. Create API / agent web service
Create another Docker Web Service from the same repository. Leave the Docker Command blank (default Dockerfile starts API on PORT). Same region and database.
Set:
- APP_ENV=production
- DATABASE_URL=<same private internal database URL>
- API_KEY=<same strong demo token>
- MCP_URL=https://YOUR-MCP-HOST/mcp
- TIMEZONE=Asia/Kolkata
- AGENT_MODE=llm (or rules for no-key evaluation)
- LLM_BASE_URL=<provider's OpenAI-compatible base URL, if using LLM>
- LLM_API_KEY=<your private provider credential>
- LLM_MODEL=<tool-capable model name enabled for your account>

Set health check /health. Deploy and confirm https://YOUR-API-HOST/health and https://YOUR-API-HOST/docs. Render sets PORT; the Dockerfile binds to 0.0.0.0 at that port.

## 6. Live verification
Use Swagger Authorize with the demo API token. Book a fictional meeting, reschedule, add/remove member, cancel, inspect audit. Verify invalid requests are rejected. Run the black-box evaluation against both *public* URLs in rules mode (temporarily configure the API for rules if using a live model for manual evaluation):

PowerShell:
```powershell
$env:EVAL_API_URL="https://YOUR-API-HOST"
$env:EVAL_MCP_URL="https://YOUR-MCP-HOST/mcp"
$env:API_KEY="YOUR_DEMO_TOKEN"
python scripts/evaluate.py
```
macOS/Linux: use export instead of PowerShell $env syntax. Re-enable and verify live LLM mode afterward if using it. Record actual test results in README; do not claim unrun tests. Free/sleeping instances can take longer or time out; wake both health URLs before the test. Use a dedicated evaluation database with only fictional data and keep provider credentials private.

Official docs: https://render.com/docs/docker ; https://render.com/docs/web-services ; https://render.com/docs/postgresql-creating-connecting .

## 7. Submission email (by the stated deadline)

To: info@domesly.com
Subject: Engineering Intern Screening Submission – Track 2.1 – Sahithi

Dear Hiring Team,

Please find my submission for Track 2, Problem Statement 2.1: Dual Interface Agentic Service.

GitHub repository: [actual link]
Public REST API / Swagger: [actual API URL]/docs
Public MCP endpoint: [actual MCP URL]/mcp
Demo authentication token: [dedicated demo token only, if the reviewer requires it; never the LLM key or database password]

The repository includes setup instructions, Docker Compose, test scripts and architecture notes.

Thank you for your consideration.

Best regards,
Sahithi

Replace placeholders; verify the URLs and README first. If deployment or LLM verification remains incomplete, disclose the exact limitation rather than implying it passed. Do not email until you have checked the submission.
