from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import APP_NAME, APP_VERSION, UPLOAD_DIR, CORS_ORIGINS
from app.core.database import Base, engine, SessionLocal
from app.services.seed import seed_database
from app.api import auth, employees, attendance, leaves, holidays, payroll, dashboard, reports, admin

# Create tables on startup
Base.metadata.create_all(bind=engine)

# Seed initial data once if database is empty (never overwrites existing data)
_db = SessionLocal()
try:
    seed_database(_db)
finally:
    _db.close()

app = FastAPI(
    title=f"{APP_NAME} — Employee Attendance & Payroll API",
    version=APP_VERSION,
    description="Production-ready REST API with JWT RBAC, GPS geofencing, WebAuthn biometrics, leave, break, payroll, and PDF/Excel/CSV reporting.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

app.include_router(auth.router)
app.include_router(employees.router)
app.include_router(attendance.router)
app.include_router(leaves.router)
app.include_router(holidays.router)
app.include_router(payroll.router)
app.include_router(dashboard.router)
app.include_router(reports.router)
app.include_router(admin.router)


@app.get("/")
def root():
    return {
        "status": "ok",
        "app": APP_NAME,
        "version": APP_VERSION,
        "health": "/api/health",
        "docs": "/docs",
    }


@app.get("/api/health")
def health_check():
    return {"status": "ok", "app": APP_NAME, "version": APP_VERSION}
