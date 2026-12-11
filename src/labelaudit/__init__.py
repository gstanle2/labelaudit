"""Label Balance Auditor: JSONL label audits for classification datasets."""
from .audit import Report, audit, collect_stats, find_conflicts, index_records, rare_labels
from .model import AuditError, Conflict, LabelStats, Record, read_records

__all__ = [
    "AuditError",
    "Conflict",
    "LabelStats",
    "Record",
    "Report",
    "audit",
    "collect_stats",
    "find_conflicts",
    "index_records",
    "rare_labels",
    "read_records",
]

__version__ = "0.1.0"
