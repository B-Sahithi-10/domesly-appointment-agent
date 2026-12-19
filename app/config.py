"""Runtime configuration; no credentials committed."""
import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./scheduler.db")
API_KEY = os.getenv("API_KEY", "local-demo-key")
MCP_URL = os.getenv("MCP_URL", "http://127.0.0.1:8001/mcp")
AGENT_MODE = os.getenv("AGENT_MODE", "rules")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "")
TIMEZONE = os.getenv("TIMEZONE", "Asia/Kolkata")
if os.getenv("APP_ENV") == "production" and (API_KEY == "local-demo-key" or len(API_KEY) < 24):
    raise RuntimeError("Set a strong API_KEY for production.")
if AGENT_MODE not in {"rules", "llm"}:
    raise RuntimeError("AGENT_MODE must be rules or llm.")
if os.getenv("APP_ENV") == "production" and not DATABASE_URL.startswith(("postgresql://", "postgres://")):
    raise RuntimeError("Production requires a PostgreSQL DATABASE_URL.")
