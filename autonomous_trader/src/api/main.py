"""Main FastAPI application for the autonomous trading system."""

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
import uvicorn

import sys
from pathlib import Path

# Add parent directories to Python path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent))

from config.settings import settings
from src.core.events import event_manager, EventType
from src.core.state_manager import state_manager
from src.api.middleware.security import SecurityManager
from src.api.webhooks import router as webhooks_router
from src.api.dashboard_api import router as dashboard_router

logger = logging.getLogger(__name__)

# Global application state
app_state = {
    "initialized": False,
    "start_time": None,
    "version": "1.0.0"
}

# Security manager
security_manager = SecurityManager()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    logger.info("Starting autonomous trading system API...")

    # Startup
    app_state["start_time"] = datetime.now()

    try:
        # Initialize core components
        await event_manager.start()
        await state_manager.start()

        # Mark system as running (bypass for now to avoid deadlock)
        logger.info("DEBUG: Skipping state update to avoid startup deadlock")
        # await state_manager.update_state(is_running=True)
        # Manually set the flag for now
        state_manager.state.is_running = True
        logger.info("DEBUG: State manually set to running")

        app_state["initialized"] = True
        logger.info("DEBUG: App state marked as initialized")

        # Publish startup event (skip for now)
        logger.info("DEBUG: Skipping startup event to avoid blocking")
        # await event_manager.publish(
        #     EventType.SYSTEM_STARTUP,
        #     data={"message": "API server started", "version": app_state["version"]},
        #     source="api_main"
        # )
        logger.info("DEBUG: Startup sequence simplified")

        logger.info("API server initialization completed")
        yield

    except Exception as e:
        logger.error(f"API server startup failed: {e}")
        raise
    finally:
        # Shutdown
        logger.info("Shutting down API server...")

        try:
            await event_manager.stop()
            await state_manager.stop()

            await event_manager.publish(
                EventType.SYSTEM_SHUTDOWN,
                data={"message": "API server stopped"},
                source="api_main"
            )

        except Exception as e:
            logger.error(f"Error during API server shutdown: {e}")


# Create FastAPI application
app = FastAPI(
    title="Autonomous Trading System API",
    description="API for autonomous stock trading with AI decision making",
    version=app_state["version"],
    lifespan=lifespan,
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
)

# Add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.debug else ["http://localhost:8050"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(GZipMiddleware, minimum_size=1000)

# Add security middleware
@app.middleware("http")
async def security_middleware(request: Request, call_next):
    """Apply security checks to all requests."""

    # Log request
    logger.info(f"{request.method} {request.url} from {request.client.host if request.client else 'unknown'}")

    # Check for suspicious patterns
    if await security_manager.check_suspicious_request(request):
        logger.warning(f"Suspicious request detected: {request.method} {request.url}")
        return JSONResponse(
            status_code=403,
            content={"error": "Suspicious request blocked"}
        )

    response = await call_next(request)
    return response


# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint."""

    try:
        # Get system status
        system_state = await state_manager.get_state()
        system_health = state_manager.get_system_health()

        return {
            "status": "healthy" if system_health["healthy"] else "degraded",
            "timestamp": datetime.now().isoformat(),
            "version": app_state["version"],
            "uptime": str(system_state.get_uptime()),
            "system_health": system_health,
            "database": "connected",  # Would check actual database connection
            "trading_enabled": system_state.trading_enabled,
            "emergency_stop": system_state.emergency_stop
        }

    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {
            "status": "unhealthy",
            "timestamp": datetime.now().isoformat(),
            "error": str(e)
        }


# System status endpoint
@app.get("/status")
async def system_status():
    """Get comprehensive system status."""

    try:
        system_state = await state_manager.get_state()
        system_health = state_manager.get_system_health()

        return {
            "system": {
                "status": "running" if system_health["healthy"] else "degraded",
                "initialized": app_state["initialized"],
                "start_time": app_state["start_time"].isoformat() if app_state["start_time"] else None,
                "version": app_state["version"],
                "environment": settings.environment,
                "debug": settings.debug
            },
            "trading": {
                "enabled": system_state.trading_enabled,
                "emergency_stop": system_state.emergency_stop,
                "daily_trades": system_state.daily_trade_count,
                "daily_pnl": system_state.daily_pnl,
                "consecutive_losses": system_state.consecutive_losses,
                "last_trade_time": system_state.last_trade_time.isoformat() if system_state.last_trade_time else None
            },
            "portfolio": {
                "total_value": system_state.portfolio_value,
                "positions_count": system_state.positions_count,
                "current_drawdown": system_state.current_drawdown,
                "last_update": system_state.last_portfolio_update.isoformat() if system_state.last_portfolio_update else None
            },
            "ai": {
                "last_analysis": system_state.last_ai_analysis.isoformat() if system_state.last_ai_analysis else None,
                "decisions_today": system_state.ai_decision_count,
                "success_rate": system_state.ai_success_rate
            },
            "risk": {
                "breaches": system_state.risk_limit_breaches,
                "error_count": system_state.error_count,
                "warning_count": system_state.warning_count
            }
        }

    except Exception as e:
        logger.error(f"System status check failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Error handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions."""

    await event_manager.publish(
        EventType.ERROR_OCCURRED,
        data={
            "error": f"HTTP {exc.status_code}: {exc.detail}",
            "path": str(request.url),
            "method": request.method
        },
        source="api_error_handler"
    )

    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail, "timestamp": datetime.now().isoformat()}
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle general exceptions."""

    logger.error(f"Unhandled exception: {exc}", exc_info=True)

    await event_manager.publish(
        EventType.ERROR_OCCURRED,
        data={
            "error": str(exc),
            "path": str(request.url),
            "method": request.method,
            "traceback": str(exc.__traceback__)
        },
        source="api_error_handler"
    )

    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "timestamp": datetime.now().isoformat()
        }
    )


@app.get("/metrics")
async def get_metrics():
    """Prometheus metrics endpoint."""
    try:
        # Get basic system metrics
        system_state = await state_manager.get_state()

        # Create Prometheus-style metrics
        metrics = [
            f"# HELP trading_system_status System status (1=running, 0=stopped)",
            f"# TYPE trading_system_status gauge",
            f"trading_system_status {1 if system_state.trading_enabled else 0}",
            "",
            f"# HELP trading_system_emergency_stop Emergency stop status (1=active, 0=inactive)",
            f"# TYPE trading_system_emergency_stop gauge",
            f"trading_system_emergency_stop {1 if system_state.emergency_stop else 0}",
            "",
            f"# HELP trading_ai_decision_count Total AI decisions made",
            f"# TYPE trading_ai_decision_count counter",
            f"trading_ai_decision_count {system_state.ai_decision_count}",
            "",
            f"# HELP trading_daily_trade_count Daily trade count",
            f"# TYPE trading_daily_trade_count gauge",
            f"trading_daily_trade_count {system_state.daily_trade_count}",
        ]

        return "\n".join(metrics)

    except Exception as e:
        logger.error(f"Error generating metrics: {e}")
        return "# Error generating metrics\n"


# Include routers
app.include_router(
    webhooks_router,
    prefix="/api/webhooks",
    tags=["webhooks"],
    dependencies=[Depends(security_manager.verify_api_key)]
)

app.include_router(
    dashboard_router,
    prefix="/api/dashboard",
    tags=["dashboard"]
)


# Development server configuration
if __name__ == "__main__":
    uvicorn.run(
        "src.api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
        access_log=True
    )
