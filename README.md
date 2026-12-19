# labelaudit

Audit classification labels in JSONL exports before training: counts every
label, flags classes below a threshold, and surfaces duplicate texts that
carry conflicting labels.

```
python -m labelaudit train.jsonl --min-count 20
```

Output lists record totals, the label histogram, rare classes, and the first
conflicts. Exit code is 1 when anything needs attention, 0 when clean.

Flags: `--json` for machine output, `--index audit.db` to persist rows in
sqlite, `--max-conflicts N` to change how many conflicts print.

Tests: `python -m unittest discover -s tests`
