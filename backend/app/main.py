from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.routers import admin, analytics, auth, cases, helper, samples, voice
from app.services.case_pipeline import purge_expired_files
from app.services.rag_service import get_rag_engine
from app.services.seed_service import seed_database

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_production_settings()
    Base.metadata.create_all(bind=engine)
    get_rag_engine()
    db = SessionLocal()
    try:
        seed_database(db)
        purge_expired_files(db, actor_username="startup_retention_check")
    finally:
        db.close()
    yield


app = FastAPI(
    title="SAMJHAO API – Understand the Notice. Know What to Do.",
    description=(
        "AI-powered multilingual government notice understanding, FAISS/vector RAG official rule verification, "
        "explainable action planning, and human-in-the-loop assistance platform by CODE PIRATES (Chennai Institute of Technology)."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(cases.router)
app.include_router(helper.router)
app.include_router(voice.router)
app.include_router(analytics.router)
app.include_router(admin.router)
app.include_router(samples.router)


@app.get("/api/health", tags=["Health"])
def health_check():
    db_status = "ok"
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"
    return {
        "status": "ok" if db_status == "ok" else "degraded",
        "database": db_status,
        "app_env": settings.app_env,
        "storage_provider": settings.cloud_storage_provider,
        "ocr_engine": settings.ocr_engine,
        "service": "SAMJHAO Backend",
        "team": "CODE PIRATES",
        "institution": "Chennai Institute of Technology",
        "docs_url": "/docs",
    }
