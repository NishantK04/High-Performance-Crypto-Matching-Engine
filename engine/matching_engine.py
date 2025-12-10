from engine.order_book import OrderBook
from engine.order import Order
from datetime import datetime, timezone
from database import persistence


class MatchingEngine:
    VALID_SYMBOLS = ["BTC-USDT"]

    def __init__(self, broadcast_func=None, persist=True):
        self.order_books = {} 
        self.broadcast = broadcast_func
        self._persist_enabled = persist

        if self._persist_enabled:
            self._load_orders()

    def _load_orders(self):
        saved_orders = persistence.load_orders()
        for symbol, orders_data in saved_orders.items():
            from engine.order import Order
            self.order_books[symbol] = OrderBook(symbol)
            for order_dict in orders_data:
                try:
                    order = Order(
                        order_id=order_dict["order_id"],
                        symbol=order_dict["symbol"],
                        order_type=order_dict["order_type"],
                        side=order_dict["side"],
                        price=order_dict["price"],
                        quantity=order_dict["quantity"],
                        timestamp=datetime.fromisoformat(order_dict["timestamp"])
                    )
                    self.order_books[symbol].add_order(order)
                except Exception as e:
                    print(f"Error loading order: {e}")

    async def process_order(self, order: Order):
        if order.symbol not in self.VALID_SYMBOLS:
            if self.broadcast:
                await self.broadcast(
                    symbol=order.symbol,
                    message={
                        "type": "order_rejection",
                        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                        "symbol": order.symbol,
                        "order_id": order.order_id,
                        "reason": "Unsupported symbol",
                        "bbo": None,
                        "order_book": {"bids": [], "asks": []},
                        "trades": []
                    }
                )
            return [], None

        if order.symbol not in self.order_books:
            self.order_books[order.symbol] = OrderBook(order.symbol)

        order_book = self.order_books[order.symbol]
        trades = []

        if order.order_type.value == "market":
            trades = order_book.match_order(order, market_order=True)
            order.quantity = 0

        elif order.order_type.value == "limit":
            trades = order_book.match_order(order)
            if order.quantity > 0:
                order_book.add_order(order)

        elif order.order_type.value == "ioc":
            trades = order_book.match_order(order)
            order.quantity = 0

        elif order.order_type.value == "fok":
            if order_book.can_fully_fill(order):
                trades = order_book.match_order(order)
                order.quantity = 0
            else:
                if self.broadcast:
                    await self.broadcast(
                        symbol=order.symbol,
                        message={
                            "type": "order_rejection",
                            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                            "symbol": order.symbol,
                            "order_id": order.order_id,
                            "reason": "Insufficient liquidity to fill FOK order",
                            "bbo": order_book.get_bbo(),
                            "order_book": {
                                "bids": order_book.get_top_bids(10),
                                "asks": order_book.get_top_asks(10)
                            },
                            "trades": []
                        }
                    )
                return [], order_book.get_bbo()

        else:
            raise ValueError(f"Unsupported order type: {order.order_type}")

        bbo = order_book.get_bbo()

        if self.broadcast:
            await self.broadcast(
                symbol=order.symbol,
                message={
                    "type": "market_update",
                    "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                    "symbol": order.symbol,
                    "bbo": bbo,
                    "order_book": {
                        "bids": order_book.get_top_bids(10),
                        "asks": order_book.get_top_asks(10)
                    },
                    "trades": [trade.dict_for_broadcast() for trade in trades]
                }
            )

        if self._persist_enabled:
            self._persist_orders()

        return trades, bbo

    def get_order_book_snapshot(self, symbol: str, depth: int = 10):
        if symbol not in self.order_books:
            return None

        order_book = self.order_books[symbol]
        return {
            "symbol": symbol,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "bbo": order_book.get_bbo(),
            "bids": self.order_books[symbol].get_top_bids(depth),
            "asks": self.order_books[symbol].get_top_asks(depth)
        }

    def _persist_orders(self):
        data = {}
        for symbol, order_book in self.order_books.items():
            orders_list = []
            for price_level in order_book.bids.values():
                orders_list.extend([order.to_dict() for order in price_level])
            for price_level in order_book.asks.values():
                orders_list.extend([order.to_dict() for order in price_level])
            data[symbol] = orders_list
        persistence.save_orders(data)
