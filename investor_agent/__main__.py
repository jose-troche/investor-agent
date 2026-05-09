import argparse
import json
import sys

from investor_agent.config import load_settings
from investor_agent.service import run_once, serve


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Daily Alpaca paper-trading agent with diversification and decision logs."
    )
    subparsers = parser.add_subparsers(dest="command")

    run_parser = subparsers.add_parser("run", help="Run the strategy once.")
    run_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Plan trades without sending orders to Alpaca.",
    )

    serve_parser = subparsers.add_parser("serve", help="Run the strategy every weekday.")
    serve_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Plan trades each day without sending orders.",
    )

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    command = args.command or "run"
    settings = load_settings()

    if command == "serve":
        serve(settings, execute=not args.dry_run)
        return 0

    path, payload = run_once(settings, execute=not getattr(args, "dry_run", False))
    print(
        json.dumps(
            {
                "report_path": path,
                "regime": payload["decision"]["regime"],
                "execution": payload["execution"],
                "planned_trade_count": len(payload["planned_trades"]),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
