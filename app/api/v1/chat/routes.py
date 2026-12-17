"""
Chat REST routes: cancel a running turn (Redis Pub/Sub, works across workers) and recent logs.

Chat itself only runs over the WebSocket (/ws/chat/{sessionId}); Backend cancels by closing the socket,
`POST /chat/cancel` is the cross-worker fallback. `running_tasks` is keyed by Backend sessionId.
"""

import logging
import os
import asyncio
from datetime import datetime
from typing import Dict

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)
router = APIRouter()

# --- Task Management for Cancel Request ---
# NOTE: In-memory task dict for local cancellation (fast, single-worker).
# For multi-worker deployments, cancellation is handled via Redis Pub/Sub.
# The flow is:
#   1. Cancel request → Publish to Redis "chat:cancel" channel
#   2. All workers subscribe → Listener calls .cancel() on matching task
# This provides distributed cancellation across all workers.
running_tasks: Dict[str, asyncio.Task] = {}

# Redis Pub/Sub channel for cancel events
CANCEL_CHANNEL = "chat:cancel"


async def start_cancel_listener():
    """
    Background task to listen for cancel events from Redis Pub/Sub.
    This allows cancellation to work across multiple workers.
    """
    try:
        from app.database.redis_client import get_pubsub_client
        redis = await get_pubsub_client()
        pubsub = redis.pubsub()
        await pubsub.subscribe(CANCEL_CHANNEL)
        
        logger.info(f"Cancel listener subscribed to channel: {CANCEL_CHANNEL}")
        
        async for message in pubsub.listen():
            if message["type"] == "message":
                thread_id = message["data"]
                logger.info(f"Cancel event received for thread_id: {thread_id}")
                
                # Check if this worker has the task
                task = running_tasks.get(thread_id)
                if task and not task.done():
                    task.cancel()
                    logger.info(f"Task cancelled locally for thread_id: {thread_id}")
                    
    except asyncio.CancelledError:
        logger.info("Cancel listener shutting down")
    except Exception as e:
        logger.error(f"Cancel listener error: {e}")


@router.get("/logs", tags=["System"])
async def get_logs(lines: int = Query(default=50, le=200, description="Number of lines to return")):
    """
    Get recent application logs.
    Reads from local log file 'logs/app.log'.
    """
    log_file = "logs/app.log"
    try:
        if not os.path.exists(log_file):
            return {"error": "Log file not found", "logs": []}
            
        with open(log_file, "r", encoding="utf-8") as f:
            all_lines = f.readlines()
            recent_logs = all_lines[-lines:]
            
        return {
            "timestamp": datetime.now().isoformat(),
            "lines_requested": lines,
            "logs": [line.strip() for line in recent_logs]
        }
    except Exception as e:
        logger.error(f"Failed to read logs: {e}")
        return {"error": str(e), "logs": []}


class CancelRequest(BaseModel):
    """Schema for cancel request."""
    thread_id: str = Field(..., description="Backend sessionId of the running turn")


@router.post("/chat/cancel")
async def cancel_chat(request: CancelRequest):
    """
    Cancel an ongoing chat generation for a specific thread.
    Uses Redis Pub/Sub for distributed cancellation across workers.
    """
    thread_id = request.thread_id
    
    # Publish cancel event to Redis (all workers will receive it)
    try:
        from app.database.redis_client import get_pubsub_client
        redis = await get_pubsub_client()
        await redis.publish(CANCEL_CHANNEL, thread_id)
        logger.info(f"Cancel event published for thread_id: {thread_id}")
        return {"status": "success", "message": "Cancel request sent"}
    except Exception as e:
        logger.error(f"Failed to publish cancel event: {e}")
        
        # Fallback: Try local cancel
        task = running_tasks.get(thread_id)
        if task and not task.done():
            task.cancel()
            return {"status": "success", "message": "Request cancelled (local only)"}
        
        return {"status": "error", "message": str(e)}
