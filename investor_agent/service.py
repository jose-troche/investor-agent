import datetime as dt
import json
import math
import os
import time
import uuid
from dataclasses import asdict
from typing import Dict, List, Tuple

import pytz

from investor_agent.alpaca import AlpacaClient
from investor_agent.config import Settings
from investor_agent.models import TradeInstruction
from investor_agent.strategy import compute_metrics, decide_portfolio


def _ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def _now_in_tz(timezone_name: str) -> dt.datetime:
    timezone = pytz.timezone(timezone_name)
    return dt.datetime.now(timezone)


def _positions_by_symbol(positions: List[Dict[str, object]]) -> Dict[str, Dict[str, object]]:
    return {position["symbol"]: position for position in positions}


def _build_trade_plan(
    equity: float,
    latest_prices: Dict[str, float],
    current_positions: Dict[str, Dict[str, object]],
    target_weights: Dict[str, float],
    band_weight: float,
    min_trade_value: float,
    max_turnover_weight: float,
) -> List[TradeInstruction]:
    trades: List[TradeInstruction] = []
    trade_candidates: List[TradeInstruction] = []
    band_value = equity * band_weight

    symbols = set(target_weights) | set(current_positions)
    for symbol in sorted(symbols):
        position = current_positions.get(symbol)
        current_value = float(position["market_value"]) if position else 0.0
        target_value = equity * target_weights.get(symbol, 0.0)
        delta_value = target_value - current_value

        if abs(delta_value) < band_value and not (position and target_value == 0.0):
            continue

        last_price = latest_prices.get(symbol)
        if not last_price or last_price <= 0:
            continue

        if delta_value > 0:
            qty = int(math.floor(delta_value / last_price))
            side = "buy"
        else:
            current_qty = int(float(position["qty"])) if position else 0
            if target_value <= 0.0:
                qty = current_qty
            else:
                qty = int(math.floor(abs(delta_value) / last_price))
            side = "sell"

        if qty <= 0:
            continue

        estimated_value = qty * last_price
        if estimated_value < min_trade_value:
            continue

        rationale = (
            "Rebalance {symbol}: current ${current:.2f}, target ${target:.2f}, "
            "delta ${delta:.2f}."
        ).format(
            symbol=symbol,
            current=current_value,
            target=target_value,
            delta=delta_value,
        )
        trade_candidates.append(
            TradeInstruction(
                symbol=symbol,
                side=side,
                qty=qty,
                last_price=last_price,
                current_value=current_value,
                target_value=target_value,
                delta_value=delta_value,
                rationale=rationale,
            )
        )

    turnover = sum(abs(item.qty * item.last_price) for item in trade_candidates) / equity if equity else 0.0
    scale = 1.0
    if turnover > max_turnover_weight:
        scale = max_turnover_weight / turnover

    for trade in trade_candidates:
        scaled_qty = int(math.floor(trade.qty * scale))
        if scaled_qty <= 0:
            continue
        if scaled_qty * trade.last_price < min_trade_value:
            continue
        trades.append(
            TradeInstruction(
                symbol=trade.symbol,
                side=trade.side,
                qty=scaled_qty,
                last_price=trade.last_price,
                current_value=trade.current_value,
                target_value=trade.target_value,
                delta_value=trade.delta_value,
                rationale=trade.rationale,
            )
        )

    trades.sort(key=lambda item: 0 if item.side == "sell" else 1)
    return trades


def _report_path(run_dir: str, started_at: dt.datetime) -> str:
    stamp = started_at.strftime("%Y%m%d-%H%M%S")
    return os.path.join(run_dir, "{stamp}.json".format(stamp=stamp))


def _write_report(path: str, payload: Dict[str, object]) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)


def run_once(settings: Settings, execute: bool = True) -> Tuple[str, Dict[str, object]]:
    client = AlpacaClient(
        trading_base_url=settings.trading_base_url,
        data_base_url=settings.data_base_url,
        api_key=settings.alpaca_key,
        api_secret=settings.alpaca_secret,
        data_feed=settings.data_feed,
    )
    started_at = _now_in_tz(settings.timezone_name)
    _ensure_dir(settings.run_dir)

    account = client.get_account()
    clock = client.get_clock()
    open_orders = client.get_open_orders()
    positions = client.get_positions()
    symbols = [asset.symbol for asset in settings.universe]
    bars_by_symbol = client.get_daily_bars(
        symbols=symbols,
        start=(started_at.date() - dt.timedelta(days=settings.lookback_days)),
        end=started_at.date(),
    )

    metrics = compute_metrics(settings.universe, bars_by_symbol)
    decision = decide_portfolio(metrics)
    latest_prices = {symbol: item.latest_close for symbol, item in metrics.items()}

    equity = float(account["equity"])
    current_positions = _positions_by_symbol(positions)
    trades = _build_trade_plan(
        equity=equity,
        latest_prices=latest_prices,
        current_positions=current_positions,
        target_weights=decision.target_weights,
        band_weight=settings.rebalance_band_weight,
        min_trade_value=settings.min_trade_value,
        max_turnover_weight=settings.max_turnover_weight,
    )

    submitted_orders = []
    execution_status = "planned"
    execution_note = "Dry run only."

    if open_orders:
        execution_status = "skipped"
        execution_note = "Skipped execution because open orders already exist."
    elif not bool(clock.get("is_open")):
        execution_status = "skipped"
        execution_note = "Skipped execution because the market is closed."
    elif execute:
        execution_status = "submitted"
        execution_note = "Submitted planned market orders to Alpaca paper trading."
        for trade in trades:
            order = client.submit_market_order(
                symbol=trade.symbol,
                side=trade.side,
                qty=trade.qty,
                client_order_id="ia-{symbol}-{suffix}".format(
                    symbol=trade.symbol.lower(),
                    suffix=uuid.uuid4().hex[:18],
                ),
            )
            submitted_orders.append(order)

    payload = {
        "started_at": started_at.isoformat(),
        "account": {
            "equity": account.get("equity"),
            "cash": account.get("cash"),
            "buying_power": account.get("buying_power"),
            "portfolio_value": account.get("portfolio_value"),
        },
        "clock": clock,
        "execution": {
            "mode": "live-paper" if execute else "dry-run",
            "status": execution_status,
            "note": execution_note,
        },
        "decision": {
            "regime": decision.regime,
            "regime_reason": decision.regime_reason,
            "cash_weight": decision.cash_weight,
            "target_weights": decision.target_weights,
            "selections": [asdict(item) for item in decision.selections],
        },
        "current_positions": positions,
        "metrics": {
            symbol: asdict(metric)
            for symbol, metric in sorted(metrics.items())
        },
        "planned_trades": [asdict(item) for item in trades],
        "submitted_orders": submitted_orders,
    }
    path = _report_path(settings.run_dir, started_at)
    _write_report(path, payload)
    return path, payload


def _next_run(now: dt.datetime, hour: int, minute: int) -> dt.datetime:
    candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if now >= candidate:
        candidate += dt.timedelta(days=1)
    while candidate.weekday() >= 5:
        candidate += dt.timedelta(days=1)
    return candidate


def serve(settings: Settings, execute: bool = True) -> None:
    while True:
        now = _now_in_tz(settings.timezone_name)
        next_run = _next_run(now, settings.run_hour, settings.run_minute)
        sleep_seconds = max(1, int((next_run - now).total_seconds()))
        while sleep_seconds > 0:
            time.sleep(min(60, sleep_seconds))
            now = _now_in_tz(settings.timezone_name)
            sleep_seconds = max(0, int((next_run - now).total_seconds()))
        try:
            run_once(settings, execute=execute)
        except Exception as exc:
            error_path = _report_path(settings.run_dir, _now_in_tz(settings.timezone_name))
            _write_report(
                error_path,
                {
                    "started_at": _now_in_tz(settings.timezone_name).isoformat(),
                    "execution": {"status": "error", "note": str(exc)},
                },
            )
        time.sleep(65)
