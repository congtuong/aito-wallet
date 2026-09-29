from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import engine
from app.models import *  # noqa: F401, F403 — ensure all models registered
from app.models.base import Base
from app.routers import (
    activity,
    auth,
    bank_configs,
    cash_outs,
    join,
    member_archive,
    members,
    notes,
    notifications,
    payments,
    recurring,
    reports,
    settlements,
    tenants,
    transfers,
    webhooks,
    ghost,
    agents,
    events,
    ghost_events,
    ical,
)


@asynccontextmanager
async def lifespan(application: FastAPI):
    # Create all tables on startup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


app = FastAPI(title="Badminton Fee Management", version="0.1.0", lifespan=lifespan)

origins = [o.strip() for o in settings.CORS_ORIGINS.split(",")]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(webhooks.router)
app.include_router(ghost.router)
app.include_router(join.router)
app.include_router(payments.router)
app.include_router(tenants.router)
app.include_router(members.router)
app.include_router(member_archive.router)
app.include_router(cash_outs.router)
app.include_router(bank_configs.router)
app.include_router(bank_configs.bank_list_router)
app.include_router(transfers.router)
app.include_router(settlements.router)
app.include_router(notifications.router)
app.include_router(activity.router)
app.include_router(notes.router)
app.include_router(recurring.router)
app.include_router(reports.router)
app.include_router(agents.router)
app.include_router(events.router)
app.include_router(ghost_events.router)
app.include_router(ical.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
