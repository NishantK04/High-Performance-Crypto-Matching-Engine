from pydantic import BaseModel
from decimal import Decimal
from datetime import datetime, timezone
import uuid




class Trade(BaseModel):
    trade_id: str
    symbol: str
    price: Decimal
    quantity: Decimal
    aggressor_side: str
    maker_order_id: str
    taker_order_id: str
    timestamp: datetime

    @staticmethod
    def create(symbol: str, price: Decimal, quantity: Decimal,
               aggressor_side: str, maker_order_id: str, taker_order_id: str) -> "Trade":
        """
        Create a Trade instance with unique trade_id and timestamp.
        """
        return Trade(
            trade_id=str(uuid.uuid4()),  
            symbol=symbol,
            price=Decimal(price),     
            quantity=Decimal(quantity),  
            aggressor_side=str(aggressor_side),
            maker_order_id=str(maker_order_id),  
            taker_order_id=str(taker_order_id),
            timestamp=datetime.now(timezone.utc)
        )

    def dict_for_broadcast(self) -> dict:
        """
        Format trade data for WebSocket broadcasting.
        """
        return {
            "timestamp": self.timestamp.isoformat() + "Z",
            "symbol": self.symbol,
            "trade_id": self.trade_id,
            "price": str(self.price),
            "quantity": str(self.quantity),
            "aggressor_side": self.aggressor_side,
            "maker_order_id": self.maker_order_id,
            "taker_order_id": self.taker_order_id
        }
