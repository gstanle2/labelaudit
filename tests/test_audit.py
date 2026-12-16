import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from labelaudit.audit import (
    audit,
    collect_stats,
    find_conflicts,
    index_records,
    read_records,
)
from labelaudit.cli import main
from labelaudit.model import AuditError


class AuditorTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def dump(self, rows, name="train.jsonl"):
        path = self.root / name
        path.write_text(
            "\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8"
        )
        return path

    def test_read_records_skips_blank_lines(self):
        path = self.dump([{"text": "a", "label": "spam"}, {"text": "b", "label": "ham"}])
        with path.open("a", encoding="utf-8") as handle:
            handle.write("\n")
        records = list(read_records(path))
        self.assertEqual([record.line_no for record in records], [1, 2])
        self.assertEqual([record.label for record in records], ["spam", "ham"])

    def test_read_records_rejects_missing_label(self):
        path = self.dump([{"text": "a"}])
        with self.assertRaises(AuditError):
            list(read_records(path))

    def test_collect_stats_groups_by_label(self):
        path = self.dump(
            [
                {"text": "one", "label": "ham"},
                {"text": "two", "label": "Ham"},
                {"text": "three", "label": "spam"},
            ]
        )
        stats = collect_stats(list(read_records(path)))
        self.assertEqual(stats["ham"].count, 2)
        self.assertEqual(stats["spam"].lines, [3])

    def test_find_conflicts_flags_label_mismatch(self):
        path = self.dump(
            [
                {"text": "Free Money", "label": "spam"},
                {"text": "free   money", "label": "ham"},
                {"text": "unique", "label": "ham"},
            ]
        )
        conflicts = find_conflicts(list(read_records(path)))
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0].labels, ("ham", "spam"))
        self.assertEqual(conflicts[0].lines, (1, 2))

    def test_audit_reports_rare_labels(self):
        rows = [{"text": f"row {i}", "label": "common"} for i in range(5)]
        rows.append({"text": "solo", "label": "rare"})
        report = audit(self.dump(rows), min_count=3)
        self.assertEqual(report.total, 6)
        self.assertEqual([item.label for item in report.rare], ["rare"])
        self.assertEqual(report.to_dict()["rare"][0]["count"], 1)

    def test_cli_exit_codes(self):
        clean = self.dump(
            [{"text": f"t{i}", "label": "ok"} for i in range(3)], name="clean.jsonl"
        )
        noisy = self.dump(
            [{"text": "t", "label": "a"}, {"text": "t", "label": "b"}],
            name="noisy.jsonl",
        )
        buffer = StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(main([str(clean), "--min-count", "1"]), 0)
            self.assertEqual(main([str(noisy), "--min-count", "1"]), 1)
        self.assertIn("conflicts: 1", buffer.getvalue())

    def test_index_records_persists_rows(self):
        path = self.dump([{"text": "a", "label": "spam"}, {"text": "b", "label": "ham"}])
        with sqlite3.connect(self.root / "audit.db") as conn:
            stored = index_records(conn, list(read_records(path)))
            count = conn.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        self.assertEqual(stored, 2)
        self.assertEqual(count, 2)


if __name__ == "__main__":
    unittest.main()
