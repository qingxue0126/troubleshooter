"""Tests for validation models."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from tests.conftest import make_validation_issue, make_validation_result


def test_validation_passed_requires_no_issues() -> None:
    with pytest.raises(ValidationError):
        make_validation_result(
            passed=True,
            issues=[make_validation_issue()],
        )


def test_validation_failed_requires_issues() -> None:
    with pytest.raises(ValidationError):
        make_validation_result(passed=False, issues=[])


def test_validation_issue_error_code_format() -> None:
    with pytest.raises(ValidationError):
        make_validation_issue(error_code="missing-evidence")
