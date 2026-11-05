import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app import models  # noqa: F401  (register all models before any FK is resolved)
from app.config import get_settings
from app.routers import admin_access as admin_router
from app.routers import attachments as attachments_router
from app.routers import auth as auth_router
from app.routers import calendars as calendars_router
from app.routers import customers as customers_router
from app.routers import groups as groups_router
from app.routers import platform as platform_router
from app.routers import tickets as tickets_router
from app.services import break_glass as bg_service

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Optional in-process maintenance loop (automatic ticket closure, break-glass bookkeeping).
    Disabled by default; the same work runs via `python -m app.jobs.auto_close`."""
    task = None
    if settings.AUTO_CLOSE_INTERVAL_SECONDS > 0:
        from app.jobs.auto_close import loop

        task = asyncio.create_task(loop(settings.AUTO_CLOSE_INTERVAL_SECONDS))
    try:
        yield
    finally:
        if task is not None:
            task.cancel()


app = FastAPI(
    title="CVTS Service Desk API",
    version="0.3.0",
    description="Multi-tenant ITSM service desk - Phase 2 (identity, groups, permissions, SLA foundation, "
    "break-glass, calendars, automatic closure)",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type", "X-Tenant-ID", "X-Active-Role", "X-Break-Glass-Session"],
)


@app.middleware("http")
async def record_break_glass_outcome(request: Request, call_next):
    """Complete the audit record of a break-glass request with its HTTP status. The attempt itself
    was already committed (own transaction) when authorisation succeeded."""
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        action_id = getattr(request.state, "break_glass_action_id", None)
        if action_id is not None:
            try:
                await bg_service.record_action_outcome(action_id, status_code)
            except Exception:  # noqa: BLE001 - never turn an audit-bookkeeping error into a failed request
                pass


app.include_router(auth_router.router)
app.include_router(customers_router.router)
app.include_router(tickets_router.router)
app.include_router(groups_router.router)
app.include_router(attachments_router.router)
app.include_router(admin_router.router)
app.include_router(calendars_router.router)
app.include_router(platform_router.router)


@app.get("/health", tags=["meta"])
async def health() -> dict:
    return {"status": "ok", "env": settings.APP_ENV}
