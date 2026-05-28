from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Dict, Literal, Optional

from .client import BinanceFuturesClient

OrderSide = Literal["BUY", "SELL"]
OrderType = Literal["MARKET", "LIMIT", "STOP_MARKET", "STOP_LIMIT"]


@dataclass(frozen=True)
class OrderRequestSummary:
    symbol: str
    side: OrderSide
    order_type: OrderType
    quantity: Decimal
    price: Optional[Decimal] = None
    stop_price: Optional[Decimal] = None


@dataclass(frozen=True)
class OrderResponseSummary:
    order_id: Optional[int]
    status: Optional[str]
    executed_qty: Optional[str]
    avg_price: Optional[str]
    raw: Any


def _as_str(d: Optional[Decimal]) -> Optional[str]:
    return None if d is None else format(d, "f")


def place_order(
    client: BinanceFuturesClient,
    req: OrderRequestSummary,
) -> OrderResponseSummary:
    payload: Dict[str, Any] = {
        "symbol": req.symbol,
        "side": req.side,
        "type": req.order_type,
        "quantity": _as_str(req.quantity),
        "newOrderRespType": "RESULT",
    }

    if req.order_type == "LIMIT":
        payload["price"] = _as_str(req.price)
        payload["timeInForce"] = "GTC"

    if req.order_type == "STOP_MARKET":
        payload["stopPrice"] = _as_str(req.stop_price)
        # Futures STOP_MARKET typically doesn't use price; it triggers a market order.
        payload["workingType"] = "CONTRACT_PRICE"

    if req.order_type == "STOP_LIMIT":
        payload["stopPrice"] = _as_str(req.stop_price)
        payload["price"] = _as_str(req.price)
        payload["timeInForce"] = "GTC"
        payload["workingType"] = "CONTRACT_PRICE"

    data = client.send_signed("POST", "/fapi/v1/order", payload)

    # Common fields in response
    order_id = data.get("orderId") if isinstance(data, dict) else None
    status = data.get("status") if isinstance(data, dict) else None
    executed_qty = data.get("executedQty") if isinstance(data, dict) else None

    # `avgPrice` is present on some futures responses; fall back to `avgPrice` or `price`.
    avg_price = None
    if isinstance(data, dict):
        avg_price = data.get("avgPrice") or data.get("avgFillPrice") or data.get("price")

    return OrderResponseSummary(
        order_id=order_id,
        status=status,
        executed_qty=executed_qty,
        avg_price=avg_price,
        raw=data,
    )

