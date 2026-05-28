from __future__ import annotations

import json
import os
from dataclasses import asdict
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from bot.client import BinanceAPIError, BinanceError, BinanceFuturesClient
from bot.logging_config import LoggingConfig, setup_logging
from bot.orders import OrderRequestSummary, place_order
from bot.validators import ValidationError, validate_order_input


def _env(name: str, default: str | None = None) -> str | None:
    v = os.getenv(name)
    return v if v not in (None, "") else default


def main() -> None:
    load_dotenv()

    st.set_page_config(page_title="Binance Futures Testnet Trading Bot", layout="centered")
    st.title("Binance Futures Testnet Trading Bot")
    st.caption("USDT-M Futures • Testnet • MARKET / LIMIT / STOP_MARKET / STOP_LIMIT")

    with st.sidebar:
        st.subheader("Connection")
        base_url = st.text_input(
            "Base URL",
            value=_env("BINANCE_BASE_URL", "https://testnet.binancefuture.com") or "",
        )
        log_level = st.selectbox("Log level", ["DEBUG", "INFO", "WARNING", "ERROR"], index=1)
        log_file = st.text_input(
            "Log file",
            value=_env("LOG_FILE", str(Path(__file__).parent / "logs" / "trading_bot.log")) or "",
        )
        dry_run = st.toggle("Dry run (no API call)", value=False)

        st.divider()
        st.subheader("Credentials")
        st.write("Read from `.env` or environment variables.")
        api_key_present = bool(_env("BINANCE_API_KEY"))
        api_secret_present = bool(_env("BINANCE_API_SECRET"))
        st.write(f"- API key set: `{api_key_present}`")
        st.write(f"- API secret set: `{api_secret_present}`")

    st.subheader("Order")
    c1, c2 = st.columns(2)
    with c1:
        symbol = st.text_input("Symbol", value="BTCUSDT")
        side = st.selectbox("Side", ["BUY", "SELL"])
    with c2:
        order_type = st.selectbox("Type", ["MARKET", "LIMIT", "STOP_MARKET", "STOP_LIMIT"])
        quantity = st.text_input("Quantity", value="0.001")

    price = st.text_input("Price (required for LIMIT / STOP_LIMIT)", value="")
    stop_price = st.text_input("Stop price (required for STOP_* types)", value="")

    submit = st.button("Place order", type="primary")

    if not submit:
        return

    logger = setup_logging(LoggingConfig(log_file=log_file, level=log_level))

    try:
        order_in = validate_order_input(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=(price or None),
            stop_price=(stop_price or None),
        )
    except ValidationError as e:
        st.error(f"Input validation failed: {e}")
        return

    req = OrderRequestSummary(
        symbol=order_in.symbol,
        side=order_in.side,
        order_type=order_in.order_type,
        quantity=order_in.quantity,
        price=order_in.price,
        stop_price=order_in.stop_price,
    )

    st.markdown("### Order request summary")
    st.code(json.dumps(asdict(req), indent=2, default=str), language="json")

    if dry_run:
        st.success("Dry run: request validated; no API call made.")
        return

    try:
        with BinanceFuturesClient(
            api_key=_env("BINANCE_API_KEY") or "",
            api_secret=_env("BINANCE_API_SECRET") or "",
            base_url=base_url,
            logger=logger,
        ) as client:
            resp = place_order(client, req)
    except BinanceAPIError as e:
        st.error(f"Order failed: {e}")
        if isinstance(e.body, dict):
            st.markdown("### API error body")
            st.code(json.dumps(e.body, indent=2), language="json")
        return
    except BinanceError as e:
        st.error(f"Order failed: {e}")
        return
    except Exception as e:
        logger.exception("unexpected_error %s", str(e))
        st.error(f"Unexpected error: {e}")
        return

    st.markdown("### Order response details")
    st.code(
        json.dumps(
            {
                "orderId": resp.order_id,
                "status": resp.status,
                "executedQty": resp.executed_qty,
                "avgPrice": resp.avg_price,
            },
            indent=2,
        ),
        language="json",
    )
    st.success("Success: order placed.")


if __name__ == "__main__":
    main()

