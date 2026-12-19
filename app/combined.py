import os
from contextlib import asynccontextmanager

port = os.getenv("PORT", "10000")
os.environ["MCP_URL"] = f"http://127.0.0.1:{port}/mcp"

hosts = [f"127.0.0.1:{port}", f"localhost:{port}"]
public_host = os.getenv("RENDER_EXTERNAL_HOSTNAME", "")

if public_host:
    hosts.append(public_host)
    os.environ["MCP_ALLOWED_ORIGINS"] = f"https://{public_host}"

os.environ["MCP_ALLOWED_HOSTS"] = ",".join(hosts)

from app.api import api
from app.mcp_server import inner

@asynccontextmanager
async def lifespan(app):
    async with inner.router.lifespan_context(inner):
        yield

api.router.lifespan_context = lifespan
api.mount("/", inner)
app = api
