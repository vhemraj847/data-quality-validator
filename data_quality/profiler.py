"""
Data Profiler
==============
Generates statistical profiles of datasets to understand
data distributions, null rates, and value ranges before validation.
"""

from __future__ import annotations
from collections import Counter
from typing import Any


class DataProfiler:
    """
    Profile a dataset to understand its shape and statistics.

    Usage:
        profiler = DataProfiler(records)
        profile = profiler.profile()
        print(profiler.summary(profile))
    """

    def __init__(self, data: list[dict]):
        self.data = data
        self.total = len(data)

    def profile(self) -> dict[str, dict]:
        """Compute per-column statistics."""
        if not self.data:
            return {}

        columns = list(self.data[0].keys())
        result = {}

        for col in columns:
            values = [r.get(col) for r in self.data]
            result[col] = self._profile_column(col, values)

        return result

    def _profile_column(self, col: str, values: list[Any]) -> dict:
        null_count = sum(1 for v in values if v is None or v == "")
        non_null = [v for v in values if v is not None and v != ""]

        stats: dict = {
            "total": self.total,
            "null_count": null_count,
            "null_rate_pct": round(null_count / self.total * 100, 2) if self.total else 0,
            "distinct_count": len(set(str(v) for v in non_null)),
        }

        # Numeric stats
        numeric_vals = []
        for v in non_null:
            try:
                numeric_vals.append(float(v))
            except (TypeError, ValueError):
                pass

        if numeric_vals:
            stats["numeric"] = True
            stats["min"] = round(min(numeric_vals), 4)
            stats["max"] = round(max(numeric_vals), 4)
            stats["mean"] = round(sum(numeric_vals) / len(numeric_vals), 4)
            stats["negative_count"] = sum(1 for v in numeric_vals if v < 0)
            stats["zero_count"] = sum(1 for v in numeric_vals if v == 0)
        else:
            stats["numeric"] = False
            # Top 5 most common values for categoricals
            counter = Counter(str(v) for v in non_null)
            stats["top_values"] = dict(counter.most_common(5))
            if non_null:
                lengths = [len(str(v)) for v in non_null]
                stats["max_length"] = max(lengths)
                stats["min_length"] = min(lengths)

        return stats

    def summary(self, profile: dict | None = None) -> str:
        """Return a readable profile summary."""
        if profile is None:
            profile = self.profile()

        lines = [
            f"\n{'='*60}",
            f"  DATA PROFILE — {self.total} records, {len(profile)} columns",
            f"{'='*60}",
        ]
        for col, stats in profile.items():
            lines.append(f"\n  [{col}]")
            lines.append(f"    Nulls       : {stats['null_count']} ({stats['null_rate_pct']}%)")
            lines.append(f"    Distinct    : {stats['distinct_count']}")
            if stats.get("numeric"):
                lines.append(f"    Range       : {stats['min']} → {stats['max']}")
                lines.append(f"    Mean        : {stats['mean']}")
                if stats.get("negative_count"):
                    lines.append(f"    ⚠ Negatives : {stats['negative_count']}")
            else:
                top = stats.get("top_values", {})
                lines.append(f"    Top values  : {top}")
        lines.append(f"\n{'='*60}")
        return "\n".join(lines)
