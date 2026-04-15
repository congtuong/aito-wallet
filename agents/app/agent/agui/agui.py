"""Main class for the AG-UI app, used to expose an Agno Agent in an AG-UI compatible format."""

from typing import Callable

from fastapi.routing import APIRouter

from .router import attach_routes
from agno.os.interfaces.base import BaseInterface


class AGUI(BaseInterface):
    type = "agui"

    router: APIRouter

    # Callback to create agent with user context and JWT
    agent_factory: Callable

    def __init__(self, agent_factory: Callable):
        """Initialize AGUI with a factory function to create agents per request."""
        self.agent_factory = agent_factory

    def get_router(self, **kwargs) -> APIRouter:
        # Cannot be overridden
        self.router = APIRouter(tags=["AGUI"])

        self.router = attach_routes(
            router=self.router,
            agent_factory=self.agent_factory,
        )

        return self.router
