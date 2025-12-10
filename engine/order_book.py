from collections import deque
from decimal import Decimal
from sortedcontainers import SortedDict
from engine.order import Order
from engine.trade import Trade
from engine.order_types import OrderSide, OrderType
import uuid
from datetime import datetime


class OrderBook:
    def __init__(self, symbol: str):
        self.symbol = symbol
        self.bids = SortedDict(lambda x: -x)
        self.asks = SortedDict() 	 	 	
        self.trades = []

    def add_order(self, order: Order):
        price = order.price 

        if order.side == OrderSide.BUY:
            if price not in self.bids:
                self.bids[price] = deque()
            self.bids[price].append(order)
        else:
            if price not in self.asks:
                self.asks[price] = deque()
            self.asks[price].append(order)

    def get_bbo(self):
        best_bid = self.bids.peekitem(0)[0] if self.bids else None
        best_ask = self.asks.peekitem(0)[0] if self.asks else None
        return {
            "symbol": self.symbol,
            "best_bid": str(best_bid) if best_bid is not None else None,
            "best_ask": str(best_ask) if best_ask is not None else None
        }

    def get_top_bids(self, n=10):
        return [
            [str(price), str(sum(o.quantity for o in orders))]
            for price, orders in list(self.bids.items())[:n]
        ]

    def get_top_asks(self, n=10):
        return [
            [str(price), str(sum(o.quantity for o in orders))]
            for price, orders in list(self.asks.items())[:n]
        ]

    def can_fully_fill(self, order: Order) -> bool:
        remaining_qty = order.quantity
        book_side = self.asks if order.side == OrderSide.BUY else self.bids
        sorted_prices = sorted(book_side.keys()) if order.side == OrderSide.BUY else sorted(book_side.keys(), reverse=True)

        order_price = order.price

        for price in sorted_prices:
            if order.side == OrderSide.BUY and order_price is not None and price > order_price:
                break
            if order.side == OrderSide.SELL and order_price is not None and price < order_price:
                break
            available_qty = sum(o.quantity for o in book_side[price])
            remaining_qty -= available_qty
            if remaining_qty <= 0:
                return True
        return False

    def match_order(self, order: Order, market_order=False):
        trades = []
        order_price = order.price

        if order.side == OrderSide.BUY:
            while order.quantity > 0 and self.asks:
                best_ask_price = self.asks.peekitem(0)[0]

                if not market_order:
                    if order.order_type == OrderType.LIMIT and order_price < best_ask_price:
                        break
                    if order.order_type == OrderType.IOC and order_price is not None and order_price < best_ask_price:
                        break
                    if order.order_type == OrderType.FOK and not self.can_fully_fill(order):
                        break

                trades.extend(self._match(order, best_ask_price, OrderSide.SELL))

        else:
            while order.quantity > 0 and self.bids:
                best_bid_price = self.bids.peekitem(0)[0]

                if not market_order:
                    if order.order_type == OrderType.LIMIT and order_price > best_bid_price:
                        break
                    if order.order_type == OrderType.IOC and order_price is not None and order_price > best_bid_price:
                        break
                    if order.order_type == OrderType.FOK and not self.can_fully_fill(order):
                        break

                trades.extend(self._match(order, best_bid_price, OrderSide.BUY))

        self.trades.extend(trades)
        return trades

    def _match(self, incoming_order: Order, price: Decimal, opposite_side: OrderSide):
        trades = []
        queue = self.asks if opposite_side == OrderSide.SELL else self.bids
        while incoming_order.quantity > 0 and price in queue and queue[price]:
            resting_order = queue[price][0]
            executed_quantity = min(incoming_order.quantity, resting_order.quantity)

            trade = Trade.create(
                symbol=incoming_order.symbol,
                price=price,
                quantity=executed_quantity,
                aggressor_side=incoming_order.side.value,
                maker_order_id=resting_order.order_id, 
                taker_order_id=incoming_order.order_id
            )

            trades.append(trade)

            incoming_order.quantity -= executed_quantity
            resting_order.quantity -= executed_quantity

            if resting_order.quantity == 0:
                queue[price].popleft()
                
                if not queue[price]:
                    del queue[price]

        return trades

    def get_market_update(self):
        return {
            "type": "market_update",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "symbol": self.symbol,
            "bbo": self.get_bbo(),
            "order_book": {
            "bids": [[str(price), str(quantity)] for price, quantity in self.get_top_bids()],
            "asks": [[str(price), str(quantity)] for price, quantity in self.get_top_asks()]
            },
            "trades": [trade.dict_for_broadcast() for trade in self.trades]
        }