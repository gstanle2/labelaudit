"""Dataclasses and JSONL loading for the label auditor."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator


class AuditError(ValueError):
    """Raised when a JSONL row cannot be read as a labelled record."""


@dataclass(frozen=True)
class Record:
    """One labelled row, kept with its source line number."""

    line_no: int
    text: str
    label: str
    raw: dict

    @property
    def fingerprint(self) -> str:
        """Case- and whitespace-insensitive key used for duplicate checks."""
        return " ".join(self.text.lower().split())


@dataclass
class LabelStats:
    """Running count for a single label."""

    label: str
    count: int = 0
    lines: list[int] = field(default_factory=list)

    def add(self, line_no: int) -> None:
        self.count += 1
        self.lines.append(line_no)


@dataclass(frozen=True)
class Conflict:
    """A duplicated text whose rows disagree about the label."""

    fingerprint: str
    labels: tuple[str, ...]
    lines: tuple[int, ...]

    def describe(self) -> str:
        joined = ", ".join(self.labels)
        rows = ", ".join(str(number) for number in self.lines)
        return f"{joined} at lines {rows}"


def read_records(path: Path) -> Iterator[Record]:
    """Yield records from a JSONL file, skipping blank lines."""
    with Path(path).open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                payload = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise AuditError(f"line {line_no}: invalid JSON ({exc.msg})") from exc
            if not isinstance(payload, dict):
                raise AuditError(f"line {line_no}: expected a JSON object")
            text = payload.get("text")
            label = payload.get("label")
            if not isinstance(text, str) or not text.strip():
                raise AuditError(f"line {line_no}: field 'text' must be a non-empty string")
            if not isinstance(label, str) or not label.strip():
                raise AuditError(f"line {line_no}: field 'label' must be a non-empty string")
            yield Record(
                line_no=line_no,
                text=text,
                label=label.strip().lower(),
                raw=payload,
            )
