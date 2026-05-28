# Binance Futures Testnet Trading Bot (Python)

A small Python CLI app to place **MARKET** and **LIMIT** orders (plus optional **STOP_LIMIT/STOP_MARKET**) on **Binance Futures Testnet (USDT-M)** using signed REST requests.

Base URL used by default: `https://testnet.binancefuture.com`

## Project structure

```
trading_bot/
  bot/
    __init__.py
    client.py
    orders.py
    validators.py
    logging_config.py
  logs/
    market_order.log
    limit_order.log
  cli.py
  requirements.txt
  README.md
```

## Setup

1. Create and activate a virtualenv (recommended).
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Create a `.env` file in `trading_bot/` (recommended) or set environment variables:

```bash
# trading_bot/.env
BINANCE_API_KEY=your_testnet_key
BINANCE_API_SECRET=your_testnet_secret
BINANCE_BASE_URL=https://testnet.binancefuture.com
LOG_LEVEL=INFO
LOG_FILE=./logs/trading_bot.log
```

## How to run

Run from the `trading_bot/` folder:

### Help / usage

```bash
python cli.py --help
python cli.py order --help
```

### Lightweight UI (Streamlit)

```bash
pip install -r requirements.txt
streamlit run ui.py
```

### MARKET order (example)

```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

### LIMIT order (example)

```bash
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 120000
```

### Bonus: STOP_LIMIT (example)

```bash
python cli.py --symbol BTCUSDT --side SELL --type STOP_LIMIT --quantity 0.001 --price 59000 --stop-price 60000
```

## Output

The CLI prints:
- Order request summary (sanitized)
- Order response details: `orderId`, `status`, `executedQty`, `avgPrice` (when available)
- A success/failure message

## Logging

- Logs are written to `LOG_FILE` (default: `trading_bot/logs/trading_bot.log`)
- Each run logs:
  - request method/url/params (signature masked)
  - response status and body
  - exceptions (API/network/unexpected)

Two example log files are included:
- `logs/market_order.log`
- `logs/limit_order.log`

## Assumptions / notes

- Uses **Binance USDT-M Futures** endpoint `POST /fapi/v1/order`.
- `LIMIT` orders use `timeInForce=GTC`.
- Uses `newOrderRespType=RESULT` for clearer immediate responses.
- Automatically syncs time if Binance returns timestamp drift error (`code=-1021`).
- Requires your testnet account to have the right permissions and (if needed) margin/position settings for the symbol.

