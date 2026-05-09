import unittest

from investor_agent.config import DEFAULT_UNIVERSE
from investor_agent.strategy import compute_metrics, decide_portfolio


def _build_bars(base_price, daily_step, days=90):
    bars = []
    price = float(base_price)
    for index in range(days):
        bars.append({"c": round(price, 2), "t": "2024-01-{day:02d}T00:00:00Z".format(day=(index % 28) + 1)})
        price += daily_step
    return bars


class StrategyTests(unittest.TestCase):
    def test_risk_on_keeps_diversified_allocations(self):
        bars = {
            "SPY": _build_bars(400, 1.2),
            "QQQ": _build_bars(300, 1.5),
            "IWM": _build_bars(180, 0.8),
            "XLV": _build_bars(130, 0.6),
            "XLI": _build_bars(100, 0.7),
            "XLF": _build_bars(35, 0.2),
            "XLP": _build_bars(70, 0.05),
            "VNQ": _build_bars(80, 0.3),
            "GLD": _build_bars(180, 0.1),
            "TLT": _build_bars(90, -0.05),
            "BIL": _build_bars(91, 0.01),
        }
        metrics = compute_metrics(DEFAULT_UNIVERSE, bars)
        decision = decide_portfolio(metrics)

        self.assertEqual(decision.regime, "risk_on")
        self.assertAlmostEqual(sum(decision.target_weights.values()) + decision.cash_weight, 1.0, places=6)
        self.assertGreaterEqual(len(decision.selections), 5)
        self.assertLessEqual(max(decision.target_weights.values()), 0.20)

    def test_risk_off_allocates_to_defense(self):
        bars = {
            "SPY": _build_bars(400, -1.0),
            "QQQ": _build_bars(300, -1.1),
            "IWM": _build_bars(180, -0.7),
            "XLV": _build_bars(130, 0.1),
            "XLI": _build_bars(100, -0.6),
            "XLF": _build_bars(35, -0.2),
            "XLP": _build_bars(70, 0.08),
            "VNQ": _build_bars(80, 0.03),
            "GLD": _build_bars(180, 0.3),
            "TLT": _build_bars(90, 0.25),
            "BIL": _build_bars(91, 0.01),
        }
        metrics = compute_metrics(DEFAULT_UNIVERSE, bars)
        decision = decide_portfolio(metrics)

        self.assertEqual(decision.regime, "risk_off")
        self.assertIn("GLD", decision.target_weights)
        self.assertIn("TLT", decision.target_weights)
        self.assertGreaterEqual(decision.cash_weight, 0.10)


if __name__ == "__main__":
    unittest.main()
