"""
Data Quality Validator
=======================
A lightweight Python library for automated data validation and profiling.
Works on plain Python dicts/lists — no Spark or Azure required.

Usage:
    from data_quality.validator import DataValidator, Rule

    validator = DataValidator([
        Rule.not_null("order_id"),
        Rule.not_null("customer_id"),
        Rule.is_positive("amount"),
        Rule.max_length("region", 50),
        Rule.is_in("status", {"active", "closed", "pending"}),
    ])

    report = validator.validate(records)
    print(report.summary())
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Optional


# ── Rule ──────────────────────────────────────────────────────
@dataclass
class Rule:
    """
    A single validation rule applied to a column.

    Args:
        column:      Column name to validate
        check:       Callable(value) → bool  (True = passes)
        description: Human-readable rule description
        severity:    'error' (blocks load) or 'warning' (log only)
    """
    column: str
    check: Callable[[Any], bool]
    description: str
    severity: str = "error"  # 'error' | 'warning'

    # ── Factory Methods ────────────────────────────────────────
    @classmethod
    def not_null(cls, column: str, severity: str = "error") -> "Rule":
        """Fail if value is None or empty string."""
        return cls(
            column=column,
            check=lambda v: v is not None and v != "",
            description=f"{column} must not be null or empty",
            severity=severity,
        )

    @classmethod
    def is_positive(cls, column: str, severity: str = "error") -> "Rule":
        """Fail if value is not a positive number."""
        def check(v):
            try:
                return float(v) > 0
            except (TypeError, ValueError):
                return False
        return cls(column=column, check=check,
                   description=f"{column} must be a positive number", severity=severity)

    @classmethod
    def is_in(cls, column: str, valid_values: set, severity: str = "error") -> "Rule":
        """Fail if value is not in the allowed set."""
        return cls(
            column=column,
            check=lambda v: v in valid_values,
            description=f"{column} must be one of {sorted(valid_values)}",
            severity=severity,
        )

    @classmethod
    def max_length(cls, column: str, max_len: int, severity: str = "warning") -> "Rule":
        """Warn if string value exceeds max_len characters."""
        return cls(
            column=column,
            check=lambda v: v is None or len(str(v)) <= max_len,
            description=f"{column} must not exceed {max_len} characters",
            severity=severity,
        )

    @classmethod
    def matches_regex(cls, column: str, pattern: str, severity: str = "error") -> "Rule":
        """Fail if value does not match the regex pattern."""
        compiled = re.compile(pattern)
        return cls(
            column=column,
            check=lambda v: v is not None and bool(compiled.match(str(v))),
            description=f"{column} must match pattern: {pattern}",
            severity=severity,
        )

    @classmethod
    def is_numeric(cls, column: str, severity: str = "error") -> "Rule":
        """Fail if value cannot be cast to a number."""
        def check(v):
            try:
                float(v)
                return True
            except (TypeError, ValueError):
                return False
        return cls(column=column, check=check,
                   description=f"{column} must be numeric", severity=severity)


# ── Violation ─────────────────────────────────────────────────
@dataclass
class Violation:
    """A single rule failure on a specific record."""
    row_index: int
    column: str
    value: Any
    rule_description: str
    severity: str


# ── Validation Report ─────────────────────────────────────────
@dataclass
class ValidationReport:
    """Full validation output for a dataset."""
    total_records: int
    violations: list[Violation] = field(default_factory=list)
    validated_at: datetime = field(default_factory=datetime.utcnow)

    @property
    def error_count(self) -> int:
        return sum(1 for v in self.violations if v.severity == "error")

    @property
    def warning_count(self) -> int:
        return sum(1 for v in self.violations if v.severity == "warning")

    @property
    def passed(self) -> bool:
        """True if there are no error-severity violations."""
        return self.error_count == 0

    @property
    def pass_rate(self) -> float:
        """Percentage of records with zero errors."""
        if self.total_records == 0:
            return 100.0
        failed_rows = len({v.row_index for v in self.violations if v.severity == "error"})
        return round((1 - failed_rows / self.total_records) * 100, 2)

    def summary(self) -> str:
        lines = [
            f"{'='*55}",
            f"  DATA QUALITY REPORT — {self.validated_at.strftime('%Y-%m-%d %H:%M:%S')} UTC",
            f"{'='*55}",
            f"  Total records : {self.total_records}",
            f"  Pass rate     : {self.pass_rate}%",
            f"  Errors        : {self.error_count}",
            f"  Warnings      : {self.warning_count}",
            f"  Overall       : {'✅ PASSED' if self.passed else '❌ FAILED'}",
            f"{'='*55}",
        ]
        if self.violations:
            lines.append("\nViolations (first 10):")
            for v in self.violations[:10]:
                lines.append(
                    f"  [{v.severity.upper()}] Row {v.row_index} | "
                    f"{v.column}={repr(v.value)} | {v.rule_description}"
                )
            if len(self.violations) > 10:
                lines.append(f"  ... and {len(self.violations) - 10} more")
        return "\n".join(lines)

    def to_dict(self) -> dict:
        return {
            "total_records": self.total_records,
            "pass_rate": self.pass_rate,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "passed": self.passed,
            "validated_at": self.validated_at.isoformat(),
            "violations": [
                {
                    "row_index": v.row_index,
                    "column": v.column,
                    "value": str(v.value),
                    "rule": v.rule_description,
                    "severity": v.severity,
                }
                for v in self.violations
            ]
        }


# ── Validator ─────────────────────────────────────────────────
class DataValidator:
    """
    Applies a list of Rules to a dataset and returns a ValidationReport.

    Args:
        rules:          List of Rule objects to apply
        fail_threshold: Minimum pass_rate required (default 95.0%)

    Example:
        validator = DataValidator([
            Rule.not_null("order_id"),
            Rule.is_positive("amount"),
            Rule.is_in("region", {"UK", "UAE", "INDIA"}),
        ])
        report = validator.validate(records)
        if not report.passed:
            raise ValueError(report.summary())
    """

    def __init__(self, rules: list[Rule], fail_threshold: float = 95.0):
        self.rules = rules
        self.fail_threshold = fail_threshold

    def validate(self, data: list[dict]) -> ValidationReport:
        """Run all rules against the dataset."""
        report = ValidationReport(total_records=len(data))

        for idx, record in enumerate(data):
            for rule in self.rules:
                value = record.get(rule.column)
                try:
                    passes = rule.check(value)
                except Exception:
                    passes = False

                if not passes:
                    report.violations.append(Violation(
                        row_index=idx,
                        column=rule.column,
                        value=value,
                        rule_description=rule.description,
                        severity=rule.severity,
                    ))

        return report

    def validate_and_raise(self, data: list[dict]) -> ValidationReport:
        """Validate and raise ValueError if pass_rate is below threshold."""
        report = self.validate(data)
        if report.pass_rate < self.fail_threshold:
            raise ValueError(
                f"Data quality check failed: pass_rate={report.pass_rate}% "
                f"(threshold={self.fail_threshold}%)\n{report.summary()}"
            )
        return report
