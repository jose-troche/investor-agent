import datetime as dt
from typing import Dict, Iterable, List, Optional

import requests


class AlpacaClient:
    def __init__(self, trading_base_url: str, data_base_url: str, api_key: str, api_secret: str, data_feed: str = "iex") -> None:
        self.trading_base_url = trading_base_url.rstrip("/")
        self.data_base_url = data_base_url.rstrip("/")
        self.data_feed = data_feed
        self.session = requests.Session()
        self.session.headers.update(
            {
                "APCA-API-KEY-ID": api_key,
                "APCA-API-SECRET-KEY": api_secret,
                "Accept": "application/json",
            }
        )

    def _request(
        self,
        method: str,
        base_url: str,
        path: str,
        params: Optional[Dict[str, str]] = None,
        json_payload: Optional[Dict[str, object]] = None,
    ) -> object:
        response = self.session.request(
            method=method,
            url=base_url + path,
            params=params,
            json=json_payload,
            timeout=30,
        )
        response.raise_for_status()
        if response.status_code == 204:
            return None
        return response.json()

    def get_account(self) -> Dict[str, object]:
        return self._request("GET", self.trading_base_url, "/v2/account")

    def get_clock(self) -> Dict[str, object]:
        return self._request("GET", self.trading_base_url, "/v2/clock")

    def get_positions(self) -> List[Dict[str, object]]:
        return self._request("GET", self.trading_base_url, "/v2/positions")

    def get_open_orders(self) -> List[Dict[str, object]]:
        return self._request(
            "GET",
            self.trading_base_url,
            "/v2/orders",
            params={"status": "open", "direction": "desc"},
        )

    def get_daily_bars(
        self,
        symbols: Iterable[str],
        start: dt.date,
        end: dt.date,
    ) -> Dict[str, List[Dict[str, object]]]:
        bars_by_symbol: Dict[str, List[Dict[str, object]]] = {}
        next_page_token = None
        params = {
            "symbols": ",".join(symbols),
            "timeframe": "1Day",
            "start": start.isoformat(),
            "end": end.isoformat(),
            "limit": "10000",
            "adjustment": "all",
            "sort": "asc",
            "feed": self.data_feed,
        }

        while True:
            request_params = dict(params)
            if next_page_token:
                request_params["page_token"] = next_page_token
            payload = self._request(
                "GET",
                self.data_base_url,
                "/v2/stocks/bars",
                params=request_params,
            )
            for symbol, bars in payload.get("bars", {}).items():
                bars_by_symbol.setdefault(symbol, []).extend(bars)
            next_page_token = payload.get("next_page_token")
            if not next_page_token:
                break

        return bars_by_symbol

    def submit_market_order(self, symbol: str, side: str, qty: int, client_order_id: str) -> Dict[str, object]:
        payload = {
            "symbol": symbol,
            "side": side,
            "type": "market",
            "time_in_force": "day",
            "qty": str(qty),
            "client_order_id": client_order_id,
        }
        return self._request(
            "POST",
            self.trading_base_url,
            "/v2/orders",
            json_payload=payload,
        )
