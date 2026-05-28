from __future__ import annotations

import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, MutableMapping, Optional, Tuple
from urllib.parse import urlencode

import httpx


class BinanceError(RuntimeError):
    pass


@dataclass(frozen=True)
class BinanceAPIError(BinanceError):
    status_code: int
    code: Optional[int]
    msg: str
    body: Any = None

    def __str__(self) -> str:  # pragma: no cover
        details = f"HTTP {self.status_code}"
        if self.code is not None:
            details += f" (code={self.code})"
        return f"{details}: {self.msg}"


def _utc_ms() -> int:
    return int(time.time() * 1000)


def _mask_secret(value: Optional[str]) -> str:
    if not value:
        return ""
    if len(value) <= 8:
        return "***"
    return value[:4] + "..." + value[-4:]


@dataclass
class BinanceFuturesClient:
    api_key: str
    api_secret: str
    base_url: str = "https://testnet.binancefuture.com"
    timeout_s: float = 15.0
    recv_window: int = 5000
    logger: Any = None
    time_offset_ms: int = 0

    def __post_init__(self) -> None:
        self.base_url = self.base_url.rstrip("/")
        self._http = httpx.Client(timeout=self.timeout_s)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "BinanceFuturesClient":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def _sign(self, query_string: str) -> str:
        sig = hmac.new(
            self.api_secret.encode("utf-8"),
            msg=query_string.encode("utf-8"),
            digestmod=hashlib.sha256,
        ).hexdigest()
        return sig

    def _to_query(self, params: Iterable[Tuple[str, Any]]) -> str:
        normalized: List[Tuple[str, str]] = []
        for k, v in params:
            if v is None:
                continue
            normalized.append((k, str(v)))
        return urlencode(normalized, doseq=True)

    def _log_request(self, method: str, url: str, params: Mapping[str, Any]) -> None:
        if not self.logger:
            return
        safe_params: Dict[str, Any] = dict(params)
        if "signature" in safe_params:
            safe_params["signature"] = "***"
        self.logger.info(
            "binance_request method=%s url=%s api_key=%s params=%s",
            method.upper(),
            url,
            _mask_secret(self.api_key),
            json.dumps(safe_params, separators=(",", ":"), sort_keys=True),
        )

    def _log_response(self, status_code: int, body: Any) -> None:
        if not self.logger:
            return
        try:
            compact = json.dumps(body, separators=(",", ":"), sort_keys=True)
        except Exception:
            compact = str(body)
        self.logger.info("binance_response status=%s body=%s", status_code, compact)

    def _raise_for_api_error(self, r: httpx.Response) -> None:
        try:
            body = r.json()
        except Exception:
            body = r.text
        code = None
        msg = "API error"
        if isinstance(body, dict):
            code = body.get("code")
            msg = body.get("msg") or msg
        raise BinanceAPIError(status_code=r.status_code, code=code, msg=msg, body=body)

    def get_server_time_ms(self) -> int:
        url = f"{self.base_url}/fapi/v1/time"
        try:
            r = self._http.get(url)
        except httpx.RequestError as e:
            if self.logger:
                self.logger.exception("network_error %s", str(e))
            raise BinanceError(f"Network error: {e}") from e

        try:
            body = r.json()
        except Exception:
            body = r.text
        self._log_response(r.status_code, body)

        if r.status_code >= 400:
            self._raise_for_api_error(r)
        if not isinstance(body, dict) or "serverTime" not in body:
            raise BinanceError("Unexpected /fapi/v1/time response")
        return int(body["serverTime"])

    def sync_time(self) -> None:
        server_ms = self.get_server_time_ms()
        self.time_offset_ms = server_ms - _utc_ms()
        if self.logger:
            self.logger.info("time_sync offset_ms=%s", self.time_offset_ms)

    def send_signed(
        self,
        method: str,
        path: str,
        params: Optional[MutableMapping[str, Any]] = None,
    ) -> Any:
        if not self.api_key or not self.api_secret:
            raise BinanceError("Missing API credentials. Set BINANCE_API_KEY and BINANCE_API_SECRET.")

        p: Dict[str, Any] = dict(params or {})
        p.setdefault("recvWindow", self.recv_window)
        p.setdefault("timestamp", _utc_ms() + int(self.time_offset_ms))

        # Binance signs the query-string representation of all params.
        items = list(p.items())
        query_string = self._to_query(items)
        signature = self._sign(query_string)
        p["signature"] = signature

        url = f"{self.base_url}{path}"
        self._log_request(method, url, p)

        headers = {"X-MBX-APIKEY": self.api_key}
        try:
            if method.upper() in ("GET", "DELETE"):
                r = self._http.request(method.upper(), url, params=p, headers=headers)
            else:
                # Use form-encoded body for POST/PUT.
                r = self._http.request(method.upper(), url, data=p, headers=headers)
        except httpx.RequestError as e:
            if self.logger:
                self.logger.exception("network_error %s", str(e))
            raise BinanceError(f"Network error: {e}") from e

        try:
            body = r.json()
        except Exception:
            body = r.text
        self._log_response(r.status_code, body)

        if r.status_code >= 400:
            # Common timestamp drift error: -1021
            try:
                if isinstance(body, dict) and body.get("code") == -1021:
                    if self.logger:
                        self.logger.warning("timestamp_drift_detected syncing_time=true")
                    self.sync_time()
                    return self.send_signed(method, path, params)
            except Exception:
                # If sync fails, fall through to original error.
                pass
            self._raise_for_api_error(r)
        return body

