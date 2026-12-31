"""Independent schedule validator.

Deliberately self-contained: it re-parses dates/times and recomputes overlaps from raw data, and
must never import the `engine` package (enforced by tests/test_validator.py).
"""
from validator.core import CHECKS, validate_schedule

__all__ = ["validate_schedule", "CHECKS"]
