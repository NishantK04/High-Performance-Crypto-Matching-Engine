from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from engine.matching_engine import MatchingEngine
import asyncio
from typing import Dict

router = APIRouter()

connected_clients: Dict[str, set] = {}

VALID_SYMBOLS = ["BTC-USDT"]


async def broadcast(symbol: str, message: dict):
    """
    Sends a message to all WebSocket clients connected to a given symbol.
    Logs the broadcast type and handles order rejections separately.
    """
    clients = connected_clients.get(symbol, set())

    msg_type = message.get("type", "unknown")
    if msg_type == "order_rejection":
        print(f"[REJECTION] Broadcasting to {len(clients)} clients for {symbol}: {message.get('reason')}")
    else:
        print(f"[UPDATE] Broadcasting {msg_type} to {len(clients)} clients for {symbol}")

    to_remove = []
    for ws in clients:
        try:
            await ws.send_json(message)
        except Exception as e:
            print(f"Error sending to client: {e}")
            to_remove.append(ws)

    for ws in to_remove:
        clients.remove(ws)


engine = MatchingEngine(broadcast_func=broadcast)


@router.websocket("/ws/{symbol}")
async def websocket_endpoint(websocket: WebSocket, symbol: str):
    """
    WebSocket endpoint for a given symbol.
    Clients connect here to receive live updates (BBO, order book, trades).
    """

    # Symbol validation
    if symbol not in VALID_SYMBOLS:
        await websocket.accept()
        await websocket.send_json({
            "error": "Unsupported symbol",
            "valid_symbols": VALID_SYMBOLS
        })
        await websocket.close()
        return

    await websocket.accept()

    if symbol not in connected_clients:
        connected_clients[symbol] = set()

    if websocket not in connected_clients[symbol]:
        connected_clients[symbol].add(websocket)
        print(f"[CONNECT] Client connected to {symbol}. Total: {len(connected_clients[symbol])}")

    try:
        while True:
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"[ERROR] WebSocket error: {e}")
    finally:
        if symbol in connected_clients and websocket in connected_clients[symbol]:
            connected_clients[symbol].remove(websocket)
            print(f"[DISCONNECT] Client disconnected from {symbol}. Remaining: {len(connected_clients[symbol])}")
