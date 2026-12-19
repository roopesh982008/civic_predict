import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # civic-predict/
BACKEND_DIR = Path(__file__).resolve().parent.parent     # civic-predict/backend/

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"sqlite:///{(BACKEND_DIR / 'civicpredict.db').as_posix()}",
)

JWT_SECRET = os.getenv("JWT_SECRET", "civicpredict-dev-secret-change-in-production-2026")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_HOURS = int(os.getenv("JWT_EXPIRE_HOURS", "24"))

UPLOAD_DIR = BACKEND_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Spatial duplicate & asset-linking radius in meters (matches PDF ~20-30 m)
DUPLICATE_RADIUS_METERS = float(os.getenv("DUPLICATE_RADIUS_METERS", "28.0"))
NEARBY_DENSITY_RADIUS_METERS = float(os.getenv("NEARBY_DENSITY_RADIUS_METERS", "150.0"))

# Risk alert threshold (0-100) for notifying municipal officers
RISK_ALERT_THRESHOLD = float(os.getenv("RISK_ALERT_THRESHOLD", "75.0"))

# CORS origins
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000",
    ).split(",")
    if origin.strip()
]

DEMO_OTP = os.getenv("DEMO_OTP", "123456")
