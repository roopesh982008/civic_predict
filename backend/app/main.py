from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import CORS_ORIGINS, UPLOAD_DIR
from .database import Base, SessionLocal, engine
from .routers import admin, analytics, assets, auth, complaints, maintenance, notifications, risk
from .seed import seed_database


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        result = seed_database(db, run_scoring=True)
        if result.get("seeded"):
            print(
                f"[CivicPredict] Seeded demo DB: {result['wards']} wards, {result['assets']} assets, "
                f"{result['complaints']} complaints, {result['maintenance_records']} maintenance records."
            )
    yield


app = FastAPI(
    title="CivicPredict API",
    description="Predictive Public Infrastructure Maintenance — REST API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")

app.include_router(auth.router)
app.include_router(complaints.router)
app.include_router(assets.router)
app.include_router(maintenance.router)
app.include_router(risk.router)
app.include_router(analytics.router)
app.include_router(admin.router)
app.include_router(notifications.router)


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "service": "civicpredict-api",
        "version": "1.0.0",
    }
