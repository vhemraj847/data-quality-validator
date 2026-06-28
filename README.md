# data-quality-validator

A lightweight, **dependency-free** Python library for automated data validation and profiling — built for Azure data pipelines.

[![CI](https://github.com/vhemraj847/data-quality-validator/actions/workflows/ci.yml/badge.svg)](https://github.com/vhemraj847/data-quality-validator/actions)
![Python](https://img.shields.io/badge/Python-3.11-blue)
![No Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)

---

## Quick Start

```bash
git clone https://github.com/vhemraj847/data-quality-validator.git
cd data-quality-validator
pytest tests/ -v
```

No pip install needed — pure Python stdlib only.

---

## Usage

```python
from data_quality.validator import DataValidator, Rule
from data_quality.profiler import DataProfiler

records = [
    {"order_id": "1001", "customer_id": "C001", "amount": "500.00", "region": "UK"},
    {"order_id": None,   "customer_id": "C002", "amount": "-50.00", "region": "UAE"},
]

# 1. Profile first — understand your data
profiler = DataProfiler(records)
print(profiler.summary())

# 2. Validate
validator = DataValidator([
    Rule.not_null("order_id"),
    Rule.not_null("customer_id"),
    Rule.is_positive("amount"),
    Rule.max_length("region", 50),
])

report = validator.validate(records)
print(report.summary())

# 3. Use in pipelines — raises if quality drops below 95%
validator.validate_and_raise(records)
```

**Example output:**
```
=====================================================
  DATA QUALITY REPORT — 2024-01-15 10:30:00 UTC
=====================================================
  Total records : 2
  Pass rate     : 50.0%
  Errors        : 2
  Warnings      : 0
  Overall       : ❌ FAILED
=====================================================
Violations (first 10):
  [ERROR] Row 1 | order_id=None | order_id must not be null or empty
  [ERROR] Row 1 | amount='-50.00' | amount must be a positive number
```

---

## Available Rules

| Rule | Description |
|------|-------------|
| `Rule.not_null(col)` | Fail if None or empty string |
| `Rule.is_positive(col)` | Fail if not a positive number |
| `Rule.is_in(col, values)` | Fail if not in allowed set |
| `Rule.max_length(col, n)` | Warn if string exceeds n chars |
| `Rule.matches_regex(col, pattern)` | Fail if regex doesn't match |
| `Rule.is_numeric(col)` | Fail if can't be cast to float |

---

## Integration with Azure Pipelines

```python
# In your ADF/Synapse notebook or Python activity:
from data_quality.validator import DataValidator, Rule

validator = DataValidator([
    Rule.not_null("order_id"),
    Rule.is_positive("amount"),
], fail_threshold=99.0)

try:
    report = validator.validate_and_raise(records)
    # Log report.to_dict() to Application Insights
except ValueError as e:
    # Fail the ADF pipeline activity
    raise
```

---

*Part of Hemraj Verma's Azure Data Engineering portfolio.*
