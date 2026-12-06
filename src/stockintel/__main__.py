"""Command entry point: python -m stockintel <command>"""
import argparse

from . import portfolio


def main() -> None:
    parser = argparse.ArgumentParser(prog="stockintel")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("reconcile", help="Reconcile baseline holdings against broker totals")
    args = parser.parse_args()
    if args.command == "reconcile":
        print(portfolio.report())


if __name__ == "__main__":
    main()
