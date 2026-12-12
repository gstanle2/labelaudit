"""Counting, rare-class and duplicate-conflict detection."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .model import Conflict, LabelStats, read_records


@dataclass
class Report:
    """Everything the auditor learned about one JSONL export."""

    source: str
    total: int
    min_count: int
    labels: list[LabelStats]
    rare: list[LabelStats]
    conflicts: list[Conflict]

    def to_dict(self) -> dict:
        return {
            "source": self.source,
            "total": self.total,
            "min_count": self.min_count,
            "labels": [
                {"label": item.label, "count": item.count} for item in self.labels
            ],
            "rare": [
                {"label": item.label, "count": item.count, "lines": item.lines}
                for item in self.rare
            ],
            "conflicts": [
                {
                    "fingerprint": item.fingerprint,
                    "labels": list(item.labels),
                    "lines": list(item.lines),
                }
                for item in self.conflicts
            ],
        }


def collect_stats(records: Iterable) -> dict[str, LabelStats]:
    """Group records by label and remember which lines carried each one."""
    stats: dict[str, LabelStats] = {}
    for record in records:
        bucket = stats.get(record.label)
        if bucket is None:
            bucket = stats[record.label] = LabelStats(label=record.label)
        bucket.add(record.line_no)
    return stats


def rare_labels(stats: dict[str, LabelStats], min_count: int) -> list[LabelStats]:
    """Return labels below the threshold, rarest first."""
    ordered = sorted(stats.values(), key=lambda item: (item.count, item.label))
    return [item for item in ordered if item.count < min_count]


def find_conflicts(records: Iterable) -> list[Conflict]:
    """Find duplicated texts whose rows disagree about the label."""
    grouped: dict[str, dict[str, list[int]]] = {}
    for record in records:
        by_label = grouped.setdefault(record.fingerprint, {})
        by_label.setdefault(record.label, []).append(record.line_no)
    conflicts: list[Conflict] = []
    for fingerprint in sorted(grouped):
        by_label = grouped[fingerprint]
        if len(by_label) < 2:
            continue
        labels = tuple(sorted(by_label))
        lines = tuple(sorted(number for group in by_label.values() for number in group))
        conflicts.append(Conflict(fingerprint=fingerprint, labels=labels, lines=lines))
    return conflicts


def audit(path: Path, min_count: int = 20) -> Report:
    """Read a JSONL file once and build the full report."""
    records = list(read_records(Path(path)))
    stats = collect_stats(records)
    ordered = sorted(stats.values(), key=lambda item: (-item.count, item.label))
    return Report(
        source=str(path),
        total=len(records),
        min_count=min_count,
        labels=ordered,
        rare=rare_labels(stats, min_count),
        conflicts=find_conflicts(records),
    )


def index_records(conn: sqlite3.Connection, records: Iterable) -> int:
    """Persist label rows into sqlite so later queries skip the JSONL parse."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS records ("
        "line_no INTEGER PRIMARY KEY, "
        "label TEXT NOT NULL, "
        "fingerprint TEXT NOT NULL)"
    )
    rows = [
        (record.line_no, record.label, record.fingerprint) for record in records
    ]
    conn.executemany(
        "INSERT OR REPLACE INTO records (line_no, label, fingerprint) VALUES (?, ?, ?)",
        rows,
    )
    conn.commit()
    return len(rows)
