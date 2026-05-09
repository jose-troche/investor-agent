import os
from dataclasses import dataclass, field
from typing import List


@dataclass(frozen=True)
class AssetSpec:
    symbol: str
    sleeve: str
    label: str


DEFAULT_UNIVERSE = (
    AssetSpec("SPY", "core", "S&P 500"),
    AssetSpec("QQQ", "core", "Nasdaq 100"),
    AssetSpec("IWM", "core", "Russell 2000"),
    AssetSpec("XLV", "sector", "Health Care"),
    AssetSpec("XLI", "sector", "Industrials"),
    AssetSpec("XLF", "sector", "Financials"),
    AssetSpec("XLP", "sector", "Consumer Staples"),
    AssetSpec("VNQ", "sector", "Real Estate"),
    AssetSpec("GLD", "hedge", "Gold"),
    AssetSpec("TLT", "hedge", "Long Treasuries"),
    AssetSpec("BIL", "hedge", "1-3 Month T-Bills"),
)


@dataclass
class Settings:
    alpaca_key: str
    alpaca_secret: str
    trading_base_url: str = "https://paper-api.alpaca.markets"
    data_base_url: str = "https://data.alpaca.markets"
    data_feed: str = "iex"
    timezone_name: str = "America/New_York"
    run_hour: int = 10
    run_minute: int = 5
    lookback_days: int = 120
    min_cash_weight: float = 0.10
    rebalance_band_weight: float = 0.03
    max_turnover_weight: float = 0.60
    min_trade_value: float = 250.0
    universe: List[AssetSpec] = field(default_factory=lambda: list(DEFAULT_UNIVERSE))
    run_dir: str = "runs"


def load_settings() -> Settings:
    _load_dotenv()
    alpaca_key = os.getenv("APCA_API_KEY_ID", "").strip()
    alpaca_secret = os.getenv("APCA_API_SECRET_KEY", "").strip()
    if not alpaca_key or not alpaca_secret:
        raise ValueError(
            "Missing Alpaca credentials. Set APCA_API_KEY_ID and "
            "APCA_API_SECRET_KEY for your paper account."
        )

    return Settings(
        alpaca_key=alpaca_key,
        alpaca_secret=alpaca_secret,
        trading_base_url=os.getenv(
            "APCA_API_BASE_URL", "https://paper-api.alpaca.markets"
        ).rstrip("/"),
        data_base_url=os.getenv(
            "APCA_DATA_BASE_URL", "https://data.alpaca.markets"
        ).rstrip("/"),
        timezone_name=os.getenv("INVESTOR_AGENT_TIMEZONE", "America/New_York"),
        run_hour=int(os.getenv("INVESTOR_AGENT_RUN_HOUR", "10")),
        run_minute=int(os.getenv("INVESTOR_AGENT_RUN_MINUTE", "5")),
        run_dir=os.getenv("INVESTOR_AGENT_RUN_DIR", "runs"),
    )


def _load_dotenv(path: str = ".env") -> None:
    if not os.path.exists(path):
        return

    with open(path, "r", encoding="utf-8") as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)
