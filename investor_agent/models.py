from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class SymbolMetrics:
    symbol: str
    sleeve: str
    label: str
    latest_close: float
    short_return: float
    medium_return: float
    annualized_volatility: float
    sma20: float
    sma60: float
    uptrend: bool
    score: float


@dataclass
class Selection:
    symbol: str
    label: str
    sleeve: str
    weight: float
    rationale: str


@dataclass
class PortfolioDecision:
    regime: str
    regime_reason: str
    target_weights: Dict[str, float]
    selections: List[Selection] = field(default_factory=list)
    cash_weight: float = 0.0


@dataclass
class TradeInstruction:
    symbol: str
    side: str
    qty: int
    last_price: float
    current_value: float
    target_value: float
    delta_value: float
    rationale: str
