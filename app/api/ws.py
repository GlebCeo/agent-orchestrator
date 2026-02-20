import json, asyncio
import redis.asyncio as aioredis
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from app.config import settings

router = APIRouter()

@router.websocket("/ws/trace/{run_id}")
async def websocket_trace(websocket: WebSocket, run_id: str):
    await websocket.accept()
    r = await aioredis.from_url(settings.REDIS_URL)
    pubsub = r.pubsub()
    await pubsub.subscribe(f"trace:{run_id}")
    reader_task = None
    try:
        async def reader():
            async for message in pubsub.listen():
                if message["type"] == "message":
                    await websocket.send_text(message["data"].decode())
        reader_task = asyncio.create_task(reader())
        while True:
            await asyncio.sleep(20)
            await websocket.send_text(json.dumps({"event": "ping"}))
    except (WebSocketDisconnect, Exception):
        pass
    finally:
        if reader_task: reader_task.cancel()
        await pubsub.unsubscribe(f"trace:{run_id}")
        await r.aclose()
