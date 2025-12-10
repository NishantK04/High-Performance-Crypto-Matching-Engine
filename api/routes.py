from fastapi import APIRouter
from fastapi.responses import JSONResponse
from engine.order import Order
from api.websocket_routes import engine

router = APIRouter()

# Allowed symbols
VALID_SYMBOLS = ["BTC-USDT"]


@router.post("/submit_order")
async def submit_order(order: Order):
    if order.symbol not in VALID_SYMBOLS:
        return JSONResponse(
            status_code=422,
            content={
                "detail": [
                    {
                        "type": "value_error",
                        "loc": ["body", "symbol"],
                        "msg": "Unsupported symbol",
                        "input": order.symbol
                    }
                ]
            }
        )

    try:
        trades, bbo = await engine.process_order(order)


        if not trades and order.order_type.value == "fok":
            return JSONResponse(
                status_code=400,
                content={
                    "message": "Order rejected",
                    "reason": "Insufficient liquidity to fill FOK order",
                    "symbol": order.symbol,
                    "order_id": order.order_id,
                    "bbo": bbo,
                    "orderbook": engine.get_order_book_snapshot(order.symbol, depth=10)
                }
            )

        return JSONResponse(content={
            "message": "Order processed",
            "bbo": bbo,
            "trades": [t.dict_for_broadcast() for t in trades],
            "orderbook": engine.get_order_book_snapshot(order.symbol, depth=10)
        })

    except Exception as e:
        error_detail = f"Order processing failed: {type(e).__name__} - {e}"
        return JSONResponse(status_code=400, content={"error": error_detail})


@router.get("/bbo/{symbol}")
async def get_bbo(symbol: str):
    if symbol not in VALID_SYMBOLS:
        return JSONResponse(status_code=422, content={"error": "Unsupported symbol"})
    if symbol in engine.order_books:
        return engine.order_books[symbol].get_bbo()
    return {"error": "Symbol not found"}


@router.get("/orderbook/{symbol}")
async def get_orderbook(symbol: str, depth: int = 10):
    if symbol not in VALID_SYMBOLS:
        return JSONResponse(status_code=422, content={"error": "Unsupported symbol"})
    if symbol in engine.order_books:
        return engine.get_order_book_snapshot(symbol, depth)
    return {"error": "Symbol not found"}
