import math
import statistics
from collections import defaultdict
from typing import Dict, Iterable, List, Sequence

from investor_agent.config import AssetSpec
from investor_agent.models import PortfolioDecision, Selection, SymbolMetrics


def _mean(values: Sequence[float]) -> float:
    return sum(values) / float(len(values))


def compute_metrics(
    universe: Iterable[AssetSpec],
    bars_by_symbol: Dict[str, List[Dict[str, object]]],
) -> Dict[str, SymbolMetrics]:
    metrics: Dict[str, SymbolMetrics] = {}

    for asset in universe:
        bars = bars_by_symbol.get(asset.symbol, [])
        closes = [float(bar["c"]) for bar in bars if "c" in bar]
        if len(closes) < 65:
            continue

        latest_close = closes[-1]
        short_return = (latest_close / closes[-21]) - 1.0
        medium_return = (latest_close / closes[-61]) - 1.0
        sma20 = _mean(closes[-20:])
        sma60 = _mean(closes[-60:])
        daily_log_returns = [
            math.log(closes[i] / closes[i - 1])
            for i in range(len(closes) - 19, len(closes))
            if closes[i - 1] > 0
        ]
        annualized_volatility = statistics.pstdev(daily_log_returns) * math.sqrt(252)
        uptrend = latest_close > sma20 and sma20 >= sma60
        score = (
            (1.4 * short_return)
            + (1.1 * medium_return)
            + (0.02 if uptrend else -0.02)
            - (0.35 * annualized_volatility)
        )

        metrics[asset.symbol] = SymbolMetrics(
            symbol=asset.symbol,
            sleeve=asset.sleeve,
            label=asset.label,
            latest_close=latest_close,
            short_return=short_return,
            medium_return=medium_return,
            annualized_volatility=annualized_volatility,
            sma20=sma20,
            sma60=sma60,
            uptrend=uptrend,
            score=score,
        )

    return metrics


def _pick_top(
    candidates: List[SymbolMetrics],
    count: int,
    exclude: Iterable[str] = (),
) -> List[SymbolMetrics]:
    excluded = set(exclude)
    ranked = [item for item in sorted(candidates, key=lambda x: x.score, reverse=True) if item.symbol not in excluded]
    return ranked[:count]


def _fmt_pct(value: float) -> str:
    return "{:.1f}%".format(value * 100.0)


def _selection_reason(metric: SymbolMetrics) -> str:
    trend_text = "trend is positive" if metric.uptrend else "trend is weak"
    return (
        "{label} scored well with 20-day return {r20}, 60-day return {r60}, "
        "volatility {vol}, and {trend}."
    ).format(
        label=metric.label,
        r20=_fmt_pct(metric.short_return),
        r60=_fmt_pct(metric.medium_return),
        vol=_fmt_pct(metric.annualized_volatility),
        trend=trend_text,
    )


def decide_portfolio(metrics: Dict[str, SymbolMetrics]) -> PortfolioDecision:
    if not metrics:
        raise ValueError("No market metrics were produced. Check data access or lookback window.")

    core = [metrics[s] for s in ("SPY", "QQQ", "IWM") if s in metrics]
    sectors = [metrics[s] for s in ("XLV", "XLI", "XLF", "XLP", "VNQ") if s in metrics]
    defensive_sectors = [metrics[s] for s in ("XLV", "XLP", "VNQ") if s in metrics]
    hedges = [metrics[s] for s in ("GLD", "TLT", "BIL") if s in metrics]
    offense = [metrics[s] for s in ("SPY", "QQQ", "IWM", "XLV", "XLI", "XLF", "VNQ") if s in metrics]

    spy = metrics.get("SPY")
    qqq = metrics.get("QQQ")
    offense_positive = sum(1 for item in offense if item.short_return > 0 and item.uptrend)
    risk_on_signals = 0
    reasons = []

    if spy and spy.uptrend:
        risk_on_signals += 1
        reasons.append("SPY is above its 20/60-day trend.")
    else:
        reasons.append("SPY trend is not fully positive.")

    if qqq and qqq.uptrend:
        risk_on_signals += 1
        reasons.append("QQQ is above its 20/60-day trend.")
    else:
        reasons.append("QQQ trend is not fully positive.")

    if spy and spy.short_return > 0:
        risk_on_signals += 1
        reasons.append("SPY 20-day momentum is positive.")
    else:
        reasons.append("SPY 20-day momentum is negative.")

    if offense_positive >= 3:
        risk_on_signals += 1
        reasons.append("Breadth is healthy across offensive assets.")
    else:
        reasons.append("Breadth is narrow, so risk is dialed back.")

    risk_on = risk_on_signals >= 3

    target_weights = defaultdict(float)
    selections: List[Selection] = []

    if risk_on:
        regime = "risk_on"
        regime_reason = " ".join(reasons)

        picked_core = _pick_top(core, 2)
        picked_sector = _pick_top(sectors, 2)
        picked_hedge = _pick_top(hedges, 1)
        used = {item.symbol for item in picked_core + picked_sector + picked_hedge}
        picked_tactical = _pick_top(offense, 1, exclude=used)

        for metric, weight in zip(picked_core, (0.20, 0.20)):
            target_weights[metric.symbol] += weight
            selections.append(Selection(metric.symbol, metric.label, metric.sleeve, weight, _selection_reason(metric)))

        for metric, weight in zip(picked_sector, (0.125, 0.125)):
            target_weights[metric.symbol] += weight
            selections.append(Selection(metric.symbol, metric.label, metric.sleeve, weight, _selection_reason(metric)))

        for metric, weight in zip(picked_hedge, (0.15,)):
            target_weights[metric.symbol] += weight
            selections.append(Selection(metric.symbol, metric.label, metric.sleeve, weight, _selection_reason(metric)))

        if picked_tactical:
            metric = picked_tactical[0]
            target_weights[metric.symbol] += 0.10
            selections.append(Selection(metric.symbol, metric.label, metric.sleeve, 0.10, _selection_reason(metric)))
            cash_weight = 0.10
        else:
            cash_weight = 0.20

    else:
        regime = "risk_off"
        regime_reason = " ".join(reasons)

        picked_hedge = _pick_top(hedges, 2)
        picked_defensive = _pick_top(defensive_sectors, 2)
        used = {item.symbol for item in picked_hedge + picked_defensive}
        picked_core = _pick_top(core, 1, exclude=used)

        for metric, weight in zip(picked_hedge, (0.25, 0.20)):
            target_weights[metric.symbol] += weight
            selections.append(Selection(metric.symbol, metric.label, metric.sleeve, weight, _selection_reason(metric)))

        for metric, weight in zip(picked_defensive, (0.125, 0.125)):
            target_weights[metric.symbol] += weight
            selections.append(Selection(metric.symbol, metric.label, metric.sleeve, weight, _selection_reason(metric)))

        if picked_core:
            metric = picked_core[0]
            target_weights[metric.symbol] += 0.10
            selections.append(Selection(metric.symbol, metric.label, metric.sleeve, 0.10, _selection_reason(metric)))

        cash_weight = 1.0 - sum(target_weights.values())

    if cash_weight < 0:
        raise ValueError("Strategy over-allocated capital. Adjust sleeve weights.")

    return PortfolioDecision(
        regime=regime,
        regime_reason=regime_reason,
        target_weights=dict(target_weights),
        selections=selections,
        cash_weight=cash_weight,
    )
