import os

from fastapi import APIRouter

from app.core.admin_config import config

router = APIRouter(tags=["meta"])

API_VERSION = os.getenv("API_VERSION", "0.1.0")


@router.get("/")
async def api_root():
    return {"name": "mesozoica-api", "version": API_VERSION}


@router.get("/config/app-version")
async def app_version():
    """The oldest app version that may run (learnfromdata shared/app_update/SPEC.md)."""
    return {"min_app_version": config.get("min_app_version")}
