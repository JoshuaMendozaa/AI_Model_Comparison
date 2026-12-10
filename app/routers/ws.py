from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.services.websocket_manager import manager

router = APIRouter(tags=["WebSocket"])


@router.websocket("/ws/leaderboard")
async def leaderboard_websocket(websocket: WebSocket):
    """Push-only channel: the server announces new results, the page re-fetches what it needs."""
    await manager.connect(websocket)
    try:
        while True:
            if await websocket.receive_text() == "ping":
                await websocket.send_text('{"type": "pong"}')
    except WebSocketDisconnect:
        manager.disconnect(websocket)