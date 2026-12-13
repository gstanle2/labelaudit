"""Command line entry point for the label auditor."""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from .audit import Report, audit, index_records
from .model import AuditError, read_records


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="labelaudit",
        description="Audit classification labels in JSONL exports.",
    )
    parser.add_argument("source", type=Path, help="JSONL file with text/label pairs")
    parser.add_argument(
        "--min-count", type=int, default=20, help="flag labels below this count"
    )
    parser.add_argument("--json", action="store_true", help="emit the report as JSON")
    parser.add_argument(
        "--index", type=Path, help="persist records into a sqlite database"
    )
    parser.add_argument(
        "--max-conflicts", type=int, default=5, help="conflicts to print"
    )
    return parser


def render_text(report: Report, max_conflicts: int) -> str:
    lines = [f"records: {report.total}", f"labels: {len(report.labels)}"]
    for stats in report.labels[:10]:
        lines.append(f"  {stats.label:<20} {stats.count}")
    if report.rare:
        lines.append(f"rare (< {report.min_count}):")
        for stats in report.rare:
            lines.append(f"  {stats.label:<20} {stats.count}")
    else:
        lines.append(f"rare (< {report.min_count}): none")
    shown = report.conflicts[:max_conflicts]
    lines.append(f"conflicts: {len(report.conflicts)}")
    for conflict in shown:
        lines.append(f"  {conflict.describe()}")
    hidden = len(report.conflicts) - len(shown)
    if hidden > 0:
        lines.append(f"  ... {hidden} more")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.min_count < 1:
        parser.error("--min-count must be at least 1")
    if args.max_conflicts < 0:
        parser.error("--max-conflicts must not be negative")
    try:
        report = audit(args.source, min_count=args.min_count)
        if args.index is not None:
            with sqlite3.connect(args.index) as conn:
                index_records(conn, list(read_records(args.source)))
    except (OSError, AuditError, sqlite3.Error) as exc:
        print(f"labelaudit: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(render_text(report, args.max_conflicts))
    return 1 if report.rare or report.conflicts else 0


if __name__ == "__main__":
    raise SystemExit(main())
