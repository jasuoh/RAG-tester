"""The student's own bonus commands, since the subject names none."""

import tomllib
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

FILE = "rag-tester.toml"

Form = Literal["semantic", "hybrid", "http"]


class BonusError(Exception):
    """The settings file cannot be used. The message is for the student."""


class _Part(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SearchBonus(_Part):
    search_args: str = ""


class SwitchBonus(_Part):
    enabled: bool = False


class HttpBonus(_Part):
    command: str = ""
    search_path: str = "/search"
    answer_path: str = "/answer"
    query_field: str = "query"
    k_field: str = "k"


class BonusConfig(_Part):
    index_args: str = ""
    semantic: SearchBonus = Field(default_factory=SearchBonus)
    hybrid: SearchBonus = Field(default_factory=SearchBonus)
    incremental: SwitchBonus = Field(default_factory=SwitchBonus)
    caching: SwitchBonus = Field(default_factory=SwitchBonus)
    http: HttpBonus = Field(default_factory=HttpBonus)


class Tried(BaseModel):
    """What one command did when tried from the start page."""

    ok: bool
    command: list[str] = []
    output: str = ""
    problem: str = ""


def load_bonus(project: Path) -> BonusConfig | None:
    """Read `rag-tester.toml` from the student's folder, if there is one."""
    try:
        content: dict[str, Any] = tomllib.loads((project / FILE).read_text("utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as error:
        raise BonusError(f"{FILE} cannot be read: {error}") from error
    try:
        return BonusConfig.model_validate(content.get("bonus", {}))
    except ValidationError as error:
        first = error.errors()[0]
        place = ".".join(["bonus", *map(str, first["loc"])])
        raise BonusError(f"{FILE}, {place}: {first['msg']}") from error
