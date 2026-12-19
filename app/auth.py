"""Shared bearer-token protection for the single demo workspace."""
import secrets
from starlette.responses import JSONResponse
from starlette.datastructures import Headers
from app import config

class BearerAuth:
    def __init__(self, app, public_paths=()):
        self.app, self.public_paths = app, frozenset(public_paths)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"] not in self.public_paths:
            header = Headers(scope=scope).get("authorization", "")
            if not secrets.compare_digest(header.encode(), ("Bearer " + config.API_KEY).encode()):
                await JSONResponse({"error": "unauthorized"}, status_code=401,
                                   headers={"WWW-Authenticate": "Bearer"})(scope, receive, send)
                return
        await self.app(scope, receive, send)
