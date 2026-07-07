from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.exceptions import register_exception_handlers
from app.core.config import settings

app = FastAPI(
    title="DoctorOS API",
    description="Single-clinic practice management system API (Version 1)",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json"
)

# CORS middleware (safe default configuration)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register exception handlers
register_exception_handlers(app)

# Import module routers
from app.modules.auth.router import router as auth_router
from app.modules.users.router import router as users_router
from app.modules.clinic.router import router as clinic_router
from app.modules.website.router import router as website_router
from app.modules.patients.router import router as patients_router
from app.modules.files.router import router as files_router
from app.modules.appointments.router import router as appointments_router
from app.modules.consultations.router import router as consultations_router
from app.modules.prescriptions.router import router as prescriptions_router
from app.modules.billing.router import router as billing_router
from app.modules.reports.router import router as reports_router
from app.modules.portal.router import router as portal_router
from app.modules.users.audit_router import router as audit_router
from app.modules.clinic.system_router import router as system_router
from app.views import router as views_router

# Include routers under base path /api/v1
app.include_router(auth_router, prefix="/api/v1")
app.include_router(users_router, prefix="/api/v1")
app.include_router(clinic_router, prefix="/api/v1")
app.include_router(website_router, prefix="/api/v1")
app.include_router(patients_router, prefix="/api/v1")
app.include_router(files_router, prefix="/api/v1")
app.include_router(appointments_router, prefix="/api/v1")
app.include_router(consultations_router, prefix="/api/v1")
app.include_router(prescriptions_router, prefix="/api/v1")
app.include_router(billing_router, prefix="/api/v1")
app.include_router(reports_router, prefix="/api/v1")
app.include_router(portal_router, prefix="/api/v1")
app.include_router(audit_router, prefix="/api/v1")
app.include_router(system_router, prefix="/api/v1")

# Include HTML template view router under root path
app.include_router(views_router)

import os
from fastapi.staticfiles import StaticFiles

# Auto-create runtime assets directories
os.makedirs("app/static/css", exist_ok=True)
os.makedirs("app/static/js", exist_ok=True)
os.makedirs("app/static/images", exist_ok=True)
os.makedirs("app/uploads", exist_ok=True)

# Mount static files to serve stylesheets, scripts, and logos
app.mount("/static", StaticFiles(directory="app/static"), name="static")

@app.get("/health", tags=["System"])
async def health_check():
    return {
        "status": "healthy",
        "service": "DoctorOS API",
        "version": "1.0.0"
    }
