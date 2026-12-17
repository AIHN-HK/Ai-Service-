"""
FastAPI Main Application

AI-Service: companion agent over WebSocket (contract with Backend) and the journey REST API.
Includes request/response logging for debugging.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.chat import rest_router, ws_router
from app.api.v1.journey import journey_router
from app.core.config import settings
from app.middleware import RequestLoggingMiddleware, setup_logging
from app.database.async_mongodb_service import get_async_mongodb_service


setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    logger.info(f"Starting {settings.APP_NAME}")

    # 1. Initialize Async MongoDB (creates indexes, establishes pool)
    try:
        async_mongo = get_async_mongodb_service()
        await async_mongo.ensure_connected()
        if async_mongo.is_connected:
            logger.info("Async MongoDB connected ✓")
        else:
            logger.warning("Async MongoDB not connected — user memory/history unavailable")
    except Exception as e:
        logger.error(f"Async MongoDB startup failed: {e}")

    # 2. Companion storage: indexes on journeys / chat_messages (in-memory fallback without Mongo)
    try:
        from app.api.deps import ensure_indexes
        await ensure_indexes()
        logger.info("Companion storage ready ✓")
    except Exception as e:
        logger.warning(f"Companion storage index setup failed (non-fatal): {e}")

    # 3. Start Redis Pub/Sub cancel listener (distributed cancel across workers)
    cancel_listener_task = None
    try:
        import asyncio
        from app.api.v1.chat.routes import start_cancel_listener
        cancel_listener_task = asyncio.create_task(start_cancel_listener())
        logger.info("Redis cancel listener started ✓")
    except Exception as e:
        logger.warning(f"Cancel listener startup failed (cancel may not work cross-worker): {e}")

    yield
    
    # Graceful shutdown - close connections
    logger.info(f"Shutting down {settings.APP_NAME}")

    # Stop cancel listener
    if cancel_listener_task and not cancel_listener_task.done():
        cancel_listener_task.cancel()
        try:
            await cancel_listener_task
        except Exception:
            pass
    
    # Close Redis connections
    try:
        from app.database.redis_client import RedisClient
        await RedisClient.close_all()
        logger.info("Redis connections closed")
    except Exception as e:
        logger.error(f"Error closing Redis connections: {e}")


app = FastAPI(
    title=settings.APP_NAME,
    description="""
## AI hướng nghiệp: agent đồng hành

### Endpoints

- **WebSocket**: `ws://host/ws/chat/{sessionId}` - một lượt chat mỗi kết nối (start, token, end, error)
- **Hành trình**: `GET/PATCH/PUT /api/v1/journey/{student_key}...` - trang Hành trình hướng nghiệp (X-Internal-Key)
- **Lịch sử**: `GET /api/v1/journey/{student_key}/messages`

### Debug Headers
Mỗi response có:
- `X-Request-ID`: ID để trace request
- `X-Response-Time`: Thời gian xử lý
""",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(RequestLoggingMiddleware)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(rest_router, prefix="/api/v1", tags=["Chat API"])
app.include_router(journey_router, prefix="/api/v1", tags=["Journey API"])
app.include_router(ws_router, prefix="/ws", tags=["WebSocket Streaming"])


@app.get("/health", tags=["System"])
async def health_check():
    """Health check endpoint for load balancers."""
    mongo = get_async_mongodb_service()
    
    # Check Redis availability
    redis_status = "unknown"
    try:
        from app.database.redis_client import get_cache_client
        redis = await get_cache_client()
        await redis.ping()
        redis_status = "connected"
    except Exception as e:
        redis_status = f"error: {str(e)[:50]}"
    
    llm_status = "configured" if settings.OPENAI_API_KEY else "not configured"

    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "version": "1.0.0",
        "mongodb": "connected" if mongo.is_connected else "not configured",
        "redis": redis_status,
        "llm": llm_status
    }


@app.get("/", tags=["System"])
async def root():
    """API information and available endpoints."""
    return {
        "service": settings.APP_NAME,
        "version": "1.0.0",
        "endpoints": {
            "chat": "WS /ws/chat/{sessionId}",
            "chat_stream": "WS /ws/chat/{sessionId}",
            "journey": "GET /api/v1/journey/{student_key}",
            "history": "GET /api/v1/journey/{student_key}/messages",
            "health": "GET /health",
            "docs": "GET /docs"
        },
        "debug_headers": ["X-Request-ID", "X-Response-Time"]
    }
