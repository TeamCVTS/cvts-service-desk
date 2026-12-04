from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import models  # noqa: F401  (register every model before FKs resolve)
from app.config import get_settings
from app.routers import (
    attachments, audit_log, auth, catalogue, changes, customers, dashboard,
    groups, knowledge, priority_matrix, services,
)
from app.routers import intake, service_requests, sla, tickets, users

settings = get_settings()

app = FastAPI(
    title="CVTS Service Desk API",
    version="0.2.0",
    description="Multi-tenant ITSM service desk: admin, agent and customer areas.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (
    auth.router,
    customers.router,
    users.router,
    groups.router,
    tickets.router,
    service_requests.router,
    catalogue.router,
    sla.router,
    dashboard.router,
    audit_log.router,
    knowledge.router,
    changes.router,
    priority_matrix.router,
    attachments.router,
    services.router,
    intake.router,
):
    app.include_router(r)


@app.get("/health", tags=["meta"])
async def health() -> dict:
    return {"status": "ok", "env": settings.APP_ENV}

@app.get("/")
def home():
    return {
        "message": "CVTS Service Desk API is running",
        "status": "online"
    }