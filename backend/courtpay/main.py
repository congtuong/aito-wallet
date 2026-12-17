import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from courtpay.config import settings
from courtpay.database import engine

# Importing ``courtpay.models`` registers every model's table with the
# ORM metadata. The models package does not re-export the classes — a
# package that re-exports its own submodules' contents becomes the hub
# every model import goes through, and the submodule importing back into
# the package closes a cycle.
from courtpay.models import Base
from courtpay.routers import auth
from courtpay.services.agents import routes as agents
from courtpay.services.bank_configs import routes as bank_configs
from courtpay.services.cash_outs import notes
from courtpay.services.cash_outs import routes as cash_outs
from courtpay.services.debt_calculation import routes as settlements
from courtpay.services.events import ical_routes as ical
from courtpay.services.events import routes as events
from courtpay.services.members import member_archive, members
from courtpay.services.notifications import routes as notifications
from courtpay.services.notifications.actions import routes as action_routes
from courtpay.services.payments import routes as payments
from courtpay.services.payments import webhooks
from courtpay.services.recurring import routes as recurring
from courtpay.services.reporting import activity
from courtpay.services.reporting import routes as reports
from courtpay.services.tenants import routes as tenants
from courtpay.services.transfers import routes as transfers
from courtpay.shared.envelope import ApiEnvelopeMiddleware, install_error_handlers

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI):
    if not settings.PROXY_AUTH_TOKEN:
        logger.warning(
            "PROXY_AUTH_TOKEN is not set: forwarded client IPs are ignored and "
            "IP-based rate limits fall back to the socket peer. Set the same "
            "secret on nginx and the API."
        )
    # Create all tables on startup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


app = FastAPI(title="Badminton Fee Management", version="0.1.0", lifespan=lifespan)

origins = [o.strip() for o in settings.CORS_ORIGINS.split(",")]
# One envelope for every JSON response under /api: success bodies are
# wrapped as {ok, data}, failures as {ok:false, error:{code,message,fields}}.
# Installed after CORS so the CORS headers still reach the client.
app.add_middleware(ApiEnvelopeMiddleware)
install_error_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(webhooks.router)
app.include_router(payments.router)
app.include_router(tenants.router)
app.include_router(member_archive.router)
app.include_router(members.router)
app.include_router(cash_outs.router)
app.include_router(bank_configs.router)
app.include_router(bank_configs.bank_list_router)
app.include_router(transfers.router)
app.include_router(settlements.router)
app.include_router(notifications.router)
app.include_router(action_routes.router)
app.include_router(activity.router)
app.include_router(notes.router)
app.include_router(notes.lookup_router)
app.include_router(recurring.router)
app.include_router(reports.router)
app.include_router(agents.router)
app.include_router(events.router)
app.include_router(ical.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
