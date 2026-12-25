"""Application entry point."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import settings
from app.database import engine
from app.api import auth, profile, eval as eval_api
from app.api import restaurants
from app.api import cart

from app.mcp_server.server import (
    mcp,
    authenticated_mcp_app,
)

import asyncio
from contextlib import suppress

from app.api import orders
from app.services.simulator import run_order_simulator

from app.api import chat

from fastapi.middleware.cors import CORSMiddleware

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):

    try:

        async with mcp.session_manager.run():

            simulator_task = asyncio.create_task(
                run_order_simulator()
            )

            try:
                yield

            finally:
                simulator_task.cancel()

                with suppress(asyncio.CancelledError):
                    await simulator_task

    finally:
        await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    description="Commerce API and MCP-powered food ordering assistant",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(eval_api.router)
app.include_router(restaurants.router)
app.include_router(cart.router)
app.include_router(orders.router)
app.include_router(chat.router)

app.add_route(
    "/mcp",
    authenticated_mcp_app,
    methods=["GET", "POST", "DELETE"],
    include_in_schema=False,
)

@app.get("/")
async def root():
    return {
        "name": settings.app_name,
        "version": "0.1.0",
        "status": "running",
    }


@app.get("/health")
async def health_check():
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))

    except SQLAlchemyError:
        logger.exception("Database health check failed")

        raise HTTPException(
            status_code=503,
            detail="Database unavailable",
        )

    return {
        "status": "healthy",
        "database": "connected",
    }