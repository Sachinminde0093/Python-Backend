
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.scheduling import router as scheduling_router
from app.core.database import Base, engine, migrate_existing_database
from app.models import station  # Registers Station and ChargingPort tables
from app.api.routes.stations import router as stations_router
from app.models import ev
from app.api.routes.queue import router as queue_router
from app.models import session
from app.api.routes.sessions import router as sessions_router
from app.api.routes.dispatch import router as dispatch_router
from app.api.routes.dashboard import router as dashboard_router

app = FastAPI(
    title="EnergyShare API",
    description="EV Charging Queue Optimization System",
    version="1.1.0",
)

# Local development CORS so Flutter web (served from a localhost port) can
# call the API. Credentials are not used, so a wildcard origin is safe here.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

Base.metadata.create_all(bind=engine)
migrate_existing_database()

app.include_router(stations_router, prefix="/api/v1")
app.include_router(queue_router, prefix="/api/v1")
app.include_router(sessions_router, prefix="/api/v1")
app.include_router(dispatch_router, prefix="/api/v1")
app.include_router(dashboard_router, prefix="/api/v1")

@app.get("/")
def root():
    return {
        "message": "Welcome to EnergyShare API",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "EnergyShare"
    }


# Register scheduling API.
app.include_router(
    scheduling_router,
    prefix="/api/v1"
)
