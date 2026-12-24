"""Overall verdict of a rehearsal."""

from collections.abc import Iterable

from rag_tester.core.models import CheckResult, Status, Verdict


def verdict(results: Iterable[CheckResult]) -> Verdict:
    """Judge the mandatory results only; bonuses never change the verdict."""
    statuses = {result.status for result in results if result.mandatory}
    if Status.FAIL in statuses:
        return Verdict.NOT_READY
    if not statuses or Status.SKIPPED in statuses:
        return Verdict.INCOMPLETE
    return Verdict.READY
