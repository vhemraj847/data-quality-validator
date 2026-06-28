"""
Unit Tests — Data Quality Library
===================================
Run with: pytest tests/ -v
"""

import pytest
from data_quality.validator import DataValidator, Rule, ValidationReport
from data_quality.profiler import DataProfiler


SAMPLE_RECORDS = [
    {"order_id": "1001", "customer_id": "C001", "amount": "500.00",   "region": "UK",    "status": "active"},
    {"order_id": "1002", "customer_id": "C002", "amount": "1500.00",  "region": "UAE",   "status": "closed"},
    {"order_id": "1003", "customer_id": None,   "amount": "200.00",   "region": "India", "status": "pending"},
    {"order_id": None,   "customer_id": "C004", "amount": "-50.00",   "region": "UK",    "status": "unknown"},
    {"order_id": "1005", "customer_id": "C005", "amount": "not_a_num","region": "India", "status": "active"},
]


# ── Rule Tests ─────────────────────────────────────────────────
class TestRules:
    def test_not_null_passes_value(self):
        rule = Rule.not_null("col")
        assert rule.check("hello") is True
        assert rule.check(0) is True

    def test_not_null_fails_none(self):
        rule = Rule.not_null("col")
        assert rule.check(None) is False

    def test_not_null_fails_empty_string(self):
        rule = Rule.not_null("col")
        assert rule.check("") is False

    def test_is_positive_passes(self):
        rule = Rule.is_positive("amount")
        assert rule.check("100") is True
        assert rule.check(0.01) is True

    def test_is_positive_fails_negative(self):
        rule = Rule.is_positive("amount")
        assert rule.check("-5") is False

    def test_is_positive_fails_zero(self):
        rule = Rule.is_positive("amount")
        assert rule.check("0") is False

    def test_is_positive_fails_non_numeric(self):
        rule = Rule.is_positive("amount")
        assert rule.check("abc") is False

    def test_is_in_passes(self):
        rule = Rule.is_in("status", {"active", "closed"})
        assert rule.check("active") is True

    def test_is_in_fails(self):
        rule = Rule.is_in("status", {"active", "closed"})
        assert rule.check("unknown") is False

    def test_max_length_passes(self):
        rule = Rule.max_length("region", 10)
        assert rule.check("UK") is True

    def test_max_length_fails(self):
        rule = Rule.max_length("region", 3)
        assert rule.check("United Kingdom") is False

    def test_max_length_passes_none(self):
        rule = Rule.max_length("region", 10)
        assert rule.check(None) is True  # Nulls handled separately

    def test_matches_regex_passes(self):
        rule = Rule.matches_regex("order_id", r"^\d{4}$")
        assert rule.check("1001") is True

    def test_matches_regex_fails(self):
        rule = Rule.matches_regex("order_id", r"^\d{4}$")
        assert rule.check("ABC") is False

    def test_is_numeric_passes(self):
        rule = Rule.is_numeric("amount")
        assert rule.check("123.45") is True
        assert rule.check(99) is True

    def test_is_numeric_fails(self):
        rule = Rule.is_numeric("amount")
        assert rule.check("not_a_num") is False


# ── Validator Tests ────────────────────────────────────────────
class TestDataValidator:
    def setup_method(self):
        self.validator = DataValidator([
            Rule.not_null("order_id"),
            Rule.not_null("customer_id"),
            Rule.is_positive("amount"),
            Rule.is_in("status", {"active", "closed", "pending"}),
        ])

    def test_returns_validation_report(self):
        report = self.validator.validate(SAMPLE_RECORDS)
        assert isinstance(report, ValidationReport)

    def test_total_records_correct(self):
        report = self.validator.validate(SAMPLE_RECORDS)
        assert report.total_records == 5

    def test_detects_null_violations(self):
        report = self.validator.validate(SAMPLE_RECORDS)
        null_violations = [v for v in report.violations if "null" in v.rule_description]
        assert len(null_violations) > 0

    def test_detects_negative_amount(self):
        report = self.validator.validate(SAMPLE_RECORDS)
        amount_violations = [v for v in report.violations if v.column == "amount"]
        assert len(amount_violations) > 0

    def test_detects_invalid_status(self):
        report = self.validator.validate(SAMPLE_RECORDS)
        status_violations = [v for v in report.violations if v.column == "status"]
        assert len(status_violations) > 0

    def test_passed_is_false_with_errors(self):
        report = self.validator.validate(SAMPLE_RECORDS)
        assert report.passed is False

    def test_passes_clean_records(self):
        clean = [{"order_id": "1", "customer_id": "C1", "amount": "100", "status": "active"}]
        report = self.validator.validate(clean)
        assert report.passed is True
        assert report.error_count == 0

    def test_pass_rate_100_for_clean_data(self):
        clean = [{"order_id": "1", "customer_id": "C1", "amount": "100", "status": "active"}]
        report = self.validator.validate(clean)
        assert report.pass_rate == 100.0

    def test_validate_and_raise_raises_on_failure(self):
        with pytest.raises(ValueError, match="Data quality check failed"):
            self.validator.validate_and_raise(SAMPLE_RECORDS)

    def test_summary_contains_key_info(self):
        report = self.validator.validate(SAMPLE_RECORDS)
        summary = report.summary()
        assert "Total records" in summary
        assert "Pass rate" in summary
        assert "FAILED" in summary

    def test_to_dict_structure(self):
        report = self.validator.validate(SAMPLE_RECORDS)
        d = report.to_dict()
        assert "total_records" in d
        assert "pass_rate" in d
        assert "violations" in d
        assert isinstance(d["violations"], list)


# ── Profiler Tests ─────────────────────────────────────────────
class TestDataProfiler:
    def setup_method(self):
        self.profiler = DataProfiler(SAMPLE_RECORDS)

    def test_profile_returns_dict(self):
        profile = self.profiler.profile()
        assert isinstance(profile, dict)

    def test_profile_has_all_columns(self):
        profile = self.profiler.profile()
        assert "order_id" in profile
        assert "amount" in profile

    def test_null_count_correct(self):
        profile = self.profiler.profile()
        # order_id has 1 null, customer_id has 1 null
        assert profile["order_id"]["null_count"] == 1
        assert profile["customer_id"]["null_count"] == 1

    def test_summary_returns_string(self):
        summary = self.profiler.summary()
        assert isinstance(summary, str)
        assert "DATA PROFILE" in summary

    def test_empty_dataset(self):
        profiler = DataProfiler([])
        profile = profiler.profile()
        assert profile == {}
