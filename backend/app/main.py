
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.routers.booking import router as booking_router
from backend.app.routers.auth import router as auth_router
from backend.app.routers.admin import router as admin_router
from backend.app.routers.resource_management import (
    router as resource_management_router
)


app = FastAPI(
    title="SportSync API",
    description=(
        "Smart Campus Sports Resource Allocation "
        "and Recommendation System"
    ),
    version="1.0.0"
)


# ==========================================
# CORS CONFIGURATION
# ==========================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


# ==========================================
# REGISTER API ROUTERS
# ==========================================

app.include_router(auth_router)
app.include_router(booking_router)
app.include_router(admin_router)
app.include_router(resource_management_router)


# ==========================================
# HOME ROUTE
# ==========================================

@app.get("/")
def home():
    return {
        "project": "SportSync",
        "message": "Smart Campus Sports Resource Allocation API",
        "status": "running"
    }


# ==========================================
# HEALTH CHECK
# ==========================================

@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }
