"""Results that every check produces."""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, JsonValue


class Status(StrEnum):
    PASS = "pass"
    FAIL = "fail"
    WARN = "warn"
    MANUAL = "manual"
    SKIPPED = "skipped"


class Section(StrEnum):
    """Parts of a rehearsal, in the order they run."""

    SETUP = "setup"
    INDEX = "index"
    PUBLIC = "public"
    PLANTED = "planted"
    EDGE = "edge"
    ANSWERS = "answers"
    FUZZ = "fuzz"
    OPEN_DATA = "open_data"
    BONUS = "bonus"


class Mode(StrEnum):
    QUICK = "quick"
    FULL = "full"


class Verdict(StrEnum):
    READY = "ready"
    NOT_READY = "not_ready"
    INCOMPLETE = "incomplete"


class CheckResult(BaseModel):
    """Outcome of one check. `id` is stable between runs, such as `setup.models`."""

    id: str
    section: Section
    title: str
    status: Status
    mandatory: bool = True
    subject_ref: str = ""
    expected: str = ""
    found: str = ""
    command: list[str] | None = None
    output: str = ""
    duration_s: float = 0.0
    details: dict[str, JsonValue] = Field(default_factory=dict)


class Event(BaseModel):
    """Something the live page shows."""

    kind: Literal["section", "check", "output", "timing", "progress", "state"]
    payload: dict[str, JsonValue] = Field(default_factory=dict)
