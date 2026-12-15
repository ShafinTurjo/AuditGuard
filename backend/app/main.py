from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app import models  # noqa: F401  (registers every table on Base.metadata)
from app.api import audit, auth, dashboard, findings, ingest, invoices, org, scans, transactions, users, vendors
from app.config import settings
from app.database import Base, check_db_connection, engine, get_db
from app.db_setup import install_audit_triggers


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.ENVIRONMENT in ("development", "test"):
        Base.metadata.create_all(bind=engine)
        with engine.begin() as conn:
            install_audit_triggers(conn)
    yield  # production schema is managed by `alembic upgrade head`


prod = settings.ENVIRONMENT == "production"
app = FastAPI(
    title=settings.PROJECT_NAME, version=settings.VERSION, lifespan=lifespan,
    openapi_url=None if prod else f"{settings.API_V1_STR}/openapi.json",
    docs_url=None if prod else "/docs", redoc_url=None,
)
app.add_middleware(
    CORSMiddleware, allow_origins=settings.ALLOWED_ORIGINS, allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Cache-Control", "no-store")
    return response


for r in (auth, users, org, ingest, transactions, invoices, vendors, findings, scans, dashboard, audit):
    app.include_router(r.router, prefix=settings.API_V1_STR)


@app.get("/health", tags=["Health"])
def health_check(db: Session = Depends(get_db)):
    try:
        check_db_connection(db)
        return {"status": "ok", "environment": settings.ENVIRONMENT, "version": settings.VERSION}
    except Exception:
        return JSONResponse(status_code=503, content={"status": "unavailable"})
