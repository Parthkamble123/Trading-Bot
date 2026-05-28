from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Iterable, Literal, Optional


OrderSide = Literal["BUY", "SELL"]
OrderType = Literal["MARKET", "LIMIT", "STOP_MARKET", "STOP_LIMIT"]


class ValidationError(ValueError):
    pass


@dataclass(frozen=True)
class OrderInput:
    symbol: str
    side: OrderSide
    order_type: OrderType
    quantity: Decimal
    price: Optional[Decimal] = None
    stop_price: Optional[Decimal] = None


def _parse_decimal(value: str, field_name: str) -> Decimal:
    try:
        d = Decimal(value)
    except (InvalidOperation, TypeError) as e:
        raise ValidationError(f"{field_name} must be a number") from e
    if d <= 0:
        raise ValidationError(f"{field_name} must be > 0")
    return d


def validate_symbol(symbol: str) -> str:
    if not symbol or not symbol.strip():
        raise ValidationError("symbol is required")
    s = symbol.strip().upper()
    if not s.isalnum():
        raise ValidationError("symbol must be alphanumeric (e.g., BTCUSDT)")
    return s


def validate_side(side: str, allowed: Iterable[str] = ("BUY", "SELL")) -> OrderSide:
    if not side:
        raise ValidationError("side is required")
    s = side.strip().upper()
    if s not in set(allowed):
        raise ValidationError(f"side must be one of: {', '.join(allowed)}")
    return s  # type: ignore[return-value]


def validate_order_type(order_type: str) -> OrderType:
    if not order_type:
        raise ValidationError("order type is required")
    t = order_type.strip().upper()
    allowed = {"MARKET", "LIMIT", "STOP_MARKET", "STOP_LIMIT"}
    if t not in allowed:
        raise ValidationError("order type must be MARKET, LIMIT, STOP_MARKET, or STOP_LIMIT")
    return t  # type: ignore[return-value]


def validate_order_input(
    *,
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: Optional[str] = None,
    stop_price: Optional[str] = None,
) -> OrderInput:
    s = validate_symbol(symbol)
    sd = validate_side(side)
    ot = validate_order_type(order_type)
    qty = _parse_decimal(quantity, "quantity")

    pr: Optional[Decimal] = None
    sp: Optional[Decimal] = None

    if ot == "LIMIT":
        if price is None:
            raise ValidationError("price is required for LIMIT orders")
        pr = _parse_decimal(price, "price")

    if ot == "STOP_MARKET":
        if stop_price is None:
            raise ValidationError("stopPrice is required for STOP_MARKET orders")
        sp = _parse_decimal(stop_price, "stopPrice")

    if ot == "STOP_LIMIT":
        if stop_price is None:
            raise ValidationError("stopPrice is required for STOP_LIMIT orders")
        if price is None:
            raise ValidationError("price is required for STOP_LIMIT orders")
        sp = _parse_decimal(stop_price, "stopPrice")
        pr = _parse_decimal(price, "price")

    return OrderInput(symbol=s, side=sd, order_type=ot, quantity=qty, price=pr, stop_price=sp)

