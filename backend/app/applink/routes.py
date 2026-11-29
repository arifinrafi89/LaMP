"""The Applink routers that main.py mounts (build plan I0.5).

api_router   mounted under /api/v1: the demo shop's drawn phone, /demo/* (A2.3, demo.py)
root_router  mounted at the root: Applink's callbacks,
             /applink/{app}/{secret}/... (A2.1, callbacks.py). They are not part of the
             app's contract, so they stay out of the OpenAPI schema.

Importing sms and family.join registers their jobs and the mirror's family listener.
"""
from fastapi import APIRouter

from app.applink import caas, callbacks, daily, demo, services, sms  # noqa: F401 (daily: its jobs)
from app.applink.family import join

REGISTERED_ON_IMPORT = (sms, join, services, caas)  # their jobs, and the mirror's family listener

api_router = APIRouter(tags=["applink"])
api_router.include_router(demo.router)
root_router = APIRouter(include_in_schema=False)
root_router.include_router(callbacks.router)
