import pytest

from rag_tester.core.models import CheckResult, Section, Status, Verdict
from rag_tester.core.verdict import verdict

PASS, FAIL, WARN, MANUAL, SKIPPED = Status


def r(status: Status, mandatory: bool = True) -> CheckResult:
    return CheckResult(
        id="setup.x", section=Section.SETUP, title="x", status=status, mandatory=mandatory
    )


@pytest.mark.parametrize(
    ("results", "expected"),
    [
        pytest.param([r(PASS), r(WARN), r(MANUAL)], Verdict.READY, id="nothing failed"),
        pytest.param([r(FAIL), r(SKIPPED)], Verdict.NOT_READY, id="failure beats skipped"),
        pytest.param([r(PASS), r(SKIPPED)], Verdict.INCOMPLETE, id="mandatory skip"),
        pytest.param(
            [r(PASS), r(FAIL, False), r(SKIPPED, False)], Verdict.READY, id="bonus is ignored"
        ),
        pytest.param([r(PASS, False)], Verdict.INCOMPLETE, id="only bonus results"),
        pytest.param([], Verdict.INCOMPLETE, id="no results"),
    ],
)
def test_verdict(results: list[CheckResult], expected: Verdict) -> None:
    assert verdict(results) == expected
