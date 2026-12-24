"""Guesses how long each section takes, for the time left on the page."""

from collections.abc import Iterable, Mapping

from rag_tester.core.models import Mode, Section

DEFAULT_S: dict[Mode, dict[Section, float]] = {
    Mode.QUICK: {
        Section.SETUP: 60,
        Section.INDEX: 240,
        Section.PUBLIC: 30,
        Section.PLANTED: 60,
        Section.EDGE: 120,
    },
    Mode.FULL: {
        Section.SETUP: 60,
        Section.INDEX: 300,
        Section.PUBLIC: 30,
        Section.PLANTED: 330,
        Section.EDGE: 240,
        Section.ANSWERS: 300,
        Section.FUZZ: 180,
        Section.OPEN_DATA: 30,
        Section.BONUS: 300,
    },
}


def expected_seconds(
    planned: Iterable[Section], mode: Mode, last: Mapping[Section, float]
) -> dict[Section, float]:
    """Use the project's last run in this mode where possible."""
    return {section: last.get(section, DEFAULT_S[mode].get(section, 60)) for section in planned}
