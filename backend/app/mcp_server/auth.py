"""MCP authentication helpers."""
from mcp.server.fastmcp import Context
from mcp.server.fastmcp.exceptions import ToolError
from sqlalchemy.ext.asyncio import AsyncSession

from starlette.datastructures import Headers
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.database import AsyncSessionLocal
from app.models import User
from app.services.auth_service import get_user_from_token


class MCPBearerAuth:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)

        authorization = headers.get("authorization", "")

        scheme, _, token = authorization.partition(" ")

        if scheme.lower() != "bearer" or not token.strip():
            await self.unauthorized(scope, receive, send)
            return

        async with AsyncSessionLocal() as db:
            user = await get_user_from_token(
                db,
                token.strip(),
            )

            if user is not None:
                user_id = user.id
            else:
                user_id = None

        if user_id is None:
            await self.unauthorized(scope, receive, send)
            return

        scope.setdefault("state", {})["twiggy_user_id"] = user_id

        await self.app(scope, receive, send)

    @staticmethod
    async def unauthorized(
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:

        response = JSONResponse(
            status_code=401,
            content={
                "error": "invalid_token",
                "message": "Invalid or missing bearer token",
            },
            headers={
                "WWW-Authenticate": "Bearer",
            },
        )

        await response(scope, receive, send)


async def get_current_mcp_user(
    ctx: Context,
    db: AsyncSession,
) -> User:

    request = ctx.request_context.request

    if not isinstance(request, Request):
        raise ToolError("UNAUTHENTICATED: HTTP request unavailable")

    user_id = getattr(
        request.state,
        "twiggy_user_id",
        None,
    )

    if user_id is None:
        raise ToolError("UNAUTHENTICATED: Missing user identity")

    user = await db.get(User, user_id)

    if user is None:
        raise ToolError("UNAUTHENTICATED: User does not exist")

    return user