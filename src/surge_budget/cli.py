from __future__ import annotations

import argparse
import sys

from surge_budget import __version__
from surge_budget.loader import load_deployment, load_quota
from surge_budget.models import BudgetError
from surge_budget.planner import build_plan
from surge_budget.report import render_json, render_text

EXIT_FITS = 0
EXIT_ERROR = 1
EXIT_BLOCKED = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="surge-budget",
        description="Проверить запас CPU и памяти для Kubernetes RollingUpdate.",
    )
    parser.add_argument(
        "--current",
        required=True,
        metavar="DEPLOYMENT.yaml",
        help="Текущий Deployment из кластера или Git",
    )
    parser.add_argument(
        "--candidate",
        required=True,
        metavar="DEPLOYMENT.yaml",
        help="Deployment, который планируется применить",
    )
    parser.add_argument(
        "--quota",
        required=True,
        metavar="RESOURCEQUOTA.yaml",
        help="Снимок ResourceQuota с status.hard и status.used",
    )
    parser.add_argument(
        "--output",
        choices=("text", "json"),
        default="text",
        help="Формат отчёта (по умолчанию: text)",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=__version__,
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        current = load_deployment(args.current, candidate=False)
        candidate = load_deployment(args.candidate, candidate=True)
        quota = load_quota(args.quota)
        plan = build_plan(current, candidate, quota)
    except BudgetError as exc:
        print(f"ошибка: {exc}", file=sys.stderr)
        return EXIT_ERROR

    print(render_json(plan) if args.output == "json" else render_text(plan))
    return EXIT_FITS if plan.fits else EXIT_BLOCKED


def entrypoint() -> None:
    raise SystemExit(main())

