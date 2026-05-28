from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

from bot.client import BinanceAPIError, BinanceError, BinanceFuturesClient
from bot.logging_config import LoggingConfig, setup_logging
from bot.orders import OrderRequestSummary, place_order
from bot.validators import ValidationError, validate_order_input


def _env(name: str, default: Optional[str] = None) -> Optional[str]:
    v = os.getenv(name)
    return v if v not in (None, "") else default


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="trading-bot",
        description="Place orders on Binance Futures Testnet (USDT-M).",
    )

    sub = p.add_subparsers(dest="command", required=False)
    order_cmd = sub.add_parser("order", help="Place an order (recommended).")

    p.add_argument(
        "--base-url",
        default=_env("BINANCE_BASE_URL", "https://testnet.binancefuture.com"),
        help="Binance Futures base URL (default: testnet).",
    )
    p.add_argument("--log-level", default=_env("LOG_LEVEL", "INFO"), help="Logging level.")
    p.add_argument(
        "--log-file",
        default=_env("LOG_FILE", str(Path(__file__).parent / "logs" / "trading_bot.log")),
        help="Log file path.",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and print the request, but do not send it to Binance.",
    )

    # Backwards-compatible flags on root parser.
    for target in (p, order_cmd):
        target.add_argument("--symbol", required=(target is p), help="Symbol, e.g. BTCUSDT")
        target.add_argument("--side", required=(target is p), choices=["BUY", "SELL"], help="BUY or SELL")
        target.add_argument(
            "--type",
            required=(target is p),
            choices=["MARKET", "LIMIT", "STOP_MARKET", "STOP_LIMIT"],
            help="Order type",
        )
        target.add_argument("--quantity", required=(target is p), help="Order quantity")
        target.add_argument("--price", help="Required for LIMIT / STOP_LIMIT")
        target.add_argument("--stop-price", dest="stop_price", help="Required for STOP_MARKET / STOP_LIMIT")
    return p


def main(argv: Optional[list[str]] = None) -> int:
    # Load .env if present (optional but convenient)
    load_dotenv()

    args = build_parser().parse_args(argv)
    logger = setup_logging(LoggingConfig(log_file=args.log_file, level=args.log_level))

    api_key = _env("BINANCE_API_KEY")
    api_secret = _env("BINANCE_API_SECRET")

    try:
        order_in = validate_order_input(
            symbol=args.symbol,
            side=args.side,
            order_type=args.type,
            quantity=args.quantity,
            price=args.price,
            stop_price=args.stop_price,
        )
    except ValidationError as e:
        print(f"Input validation failed: {e}", file=sys.stderr)
        return 2

    req = OrderRequestSummary(
        symbol=order_in.symbol,
        side=order_in.side,
        order_type=order_in.order_type,
        quantity=order_in.quantity,
        price=order_in.price,
        stop_price=order_in.stop_price,
    )

    print("Order request summary:")
    print(json.dumps(asdict(req), indent=2, default=str))

    if args.dry_run:
        print("\nDry-run: request validated; no API call made.")
        return 0

    try:
        with BinanceFuturesClient(
            api_key=api_key or "",
            api_secret=api_secret or "",
            base_url=args.base_url,
            logger=logger,
        ) as client:
            resp = place_order(client, req)
    except BinanceAPIError as e:
        print(f"Order failed: {e}", file=sys.stderr)
        if isinstance(e.body, dict):
            print("API error body:", file=sys.stderr)
            print(json.dumps(e.body, indent=2), file=sys.stderr)
        return 1
    except BinanceError as e:
        logger.error("order_failed error=%s", str(e))
        print(f"Order failed: {e}", file=sys.stderr)
        return 1
    except Exception as e:  # safety net
        logger.exception("unexpected_error %s", str(e))
        print(f"Unexpected error: {e}", file=sys.stderr)
        return 1

    # Print clear output fields
    print("\nOrder response details:")
    print(
        json.dumps(
            {
                "orderId": resp.order_id,
                "status": resp.status,
                "executedQty": resp.executed_qty,
                "avgPrice": resp.avg_price,
            },
            indent=2,
        )
    )
    print("\nSuccess: order placed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

