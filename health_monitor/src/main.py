"""Main FastAPI application for health monitor service."""
import os
import sys
from pathlib import Path

# Add the parent directory to Python path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

import uvicorn
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
from datetime import datetime

# Import route creators
from .features.health.health_routes import create_health_routes
from .features.fitness.fitness_routes import create_fitness_routes
from .features.fitness.cache_monitoring import start_cache_background_tasks, stop_cache_background_tasks
from .core.logger.logger_middleware import HealthLogger

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    HealthLogger.info("Health Monitor service starting up")
    
    # Start cache background tasks
    try:
        await start_cache_background_tasks()
        HealthLogger.info("Fitness cache background tasks started successfully")
    except Exception as e:
        HealthLogger.error(e, f"Failed to start cache background tasks: {str(e)}")
    
    yield
    
    # Shutdown
    HealthLogger.info("Health Monitor service shutting down")
    
    # Stop cache background tasks
    try:
        await stop_cache_background_tasks()
        HealthLogger.info("Fitness cache background tasks stopped successfully")
    except Exception as e:
        HealthLogger.error(e, f"Failed to stop cache background tasks: {str(e)}")

# Create FastAPI application
app = FastAPI(
    title="Health Monitor Service",
    description="Health monitoring service for iCliniq intelligent RAG system",
    version="0.1.0",
    lifespan=lifespan
)

# Add health check routes
try:
    health_router = create_health_routes()
    app.include_router(health_router, tags=["health"])
except Exception as e:
    print(f"Warning: Could not create health routes: {e}")

# Add fitness check routes
try:
    fitness_router = create_fitness_routes()
    app.include_router(fitness_router, tags=["fitness"])
except Exception as e:
    print(f"Warning: Could not create fitness routes: {e}")

@app.get("/ping", response_class=JSONResponse)
async def ping():
    """Simple ping endpoint."""
    return {
        "status": "pong", 
        "status": "running",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "0.1.0"
    }

if __name__ == "__main__":
    port = int(os.getenv("HEALTH_MONITOR_PORT", "8080"))
    
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=port,
        reload=True if os.getenv("ENVIRONMENT") == "development" else False
    )
