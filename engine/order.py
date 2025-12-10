from pydantic import BaseModel, Field, field_validator
from typing import Optional
from decimal import Decimal
from datetime import datetime, timezone
import uuid
from engine.order_types import OrderType, OrderSide


class Order(BaseModel):
    order_id: Optional[str] = Field(default_factory=lambda: str(uuid.uuid4()))
    symbol: str
    order_type: OrderType
    side: OrderSide
    quantity: Decimal
    price: Optional[Decimal] = None
    timestamp: Optional[datetime] = Field(default_factory=lambda: datetime.now(timezone.utc))

    @field_validator("price", mode="before")
    def parse_price(cls, v):
        if v is not None:
            return Decimal(v)
        return v

    @field_validator("quantity", mode="before")
    def parse_quantity(cls, v):
        if v is None:
            raise ValueError("Quantity must be provided")
        return Decimal(v)

    @field_validator("price")
    def validate_price_for_limit_orders(cls, v, info):
        if info.data.get("order_type") == OrderType.LIMIT and v is None:
            raise ValueError("Price must be provided for limit orders")
        return v

    @field_validator("quantity")
    def validate_quantity(cls, v):
        if v <= 0:
            raise ValueError("Quantity must be greater than zero")
        return v

    def dict_for_broadcast(self):
        return {
            "order_id": self.order_id,
            "symbol": self.symbol,
            "order_type": self.order_type.value if isinstance(self.order_type, OrderType) else self.order_type,
            "side": self.side.value if isinstance(self.side, OrderSide) else self.side,
            "quantity": str(self.quantity),
            "price": str(self.price) if self.price is not None else None,
            "timestamp": self.timestamp.isoformat() + "Z"
        }
    
    def to_dict(self):
        return {
            "order_id": self.order_id,
            "symbol": self.symbol,
            "order_type": self.order_type.value,
            "side": self.side.value,
            "price": float(self.price),
            "quantity": float(self.quantity),
            "timestamp": self.timestamp.isoformat()
        }
        
