from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import analysis, auth, datasets, guest, health, reports, statistics, dashboard
from app.config import get_settings
from app.api.limits import RequestLimitsMiddleware

settings = get_settings()
app = FastAPI(title=settings.app_name)
app.add_middleware(RequestLimitsMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(health.router, prefix=settings.api_prefix)
app.include_router(auth.router, prefix=settings.api_prefix)
app.include_router(datasets.router, prefix=settings.api_prefix)
app.include_router(statistics.router, prefix=settings.api_prefix)
app.include_router(analysis.router, prefix=settings.api_prefix)
app.include_router(reports.router, prefix=settings.api_prefix)
app.include_router(guest.router, prefix=settings.api_prefix)
app.include_router(dashboard.router, prefix=settings.api_prefix)

