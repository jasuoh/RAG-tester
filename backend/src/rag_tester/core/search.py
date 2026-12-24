"""Lets the project search questions the way the subject does."""

import json
import uuid
from collections.abc import Mapping, Sequence
from pathlib import Path

from pydantic import BaseModel

from rag_tester.core.context import RunContext
from rag_tester.core.process import CommandResult
from rag_tester.core.schemas import Results, check_search_file

UNANSWERED = "UnansweredQuestions"


class SearchRun(BaseModel):
    """A finished search_dataset command and what it wrote."""

    ran: CommandResult
    path: Path
    results: Results
    problems: list[str]

    @property
    def usable(self) -> bool:
        return self.ran.returncode == 0 and self.ran.clean and bool(self.results)


def write_dataset(ctx: RunContext, questions: Mapping[str, str]) -> Path:
    """Write a dataset under a name nobody can know before."""
    path = ctx.ws.data / "datasets" / UNANSWERED / f"dataset_{uuid.uuid4().hex[:12]}.json"
    items = [{"question_id": id, "question": text} for id, text in questions.items()]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"rag_questions": items}, ensure_ascii=False))
    return path


def search_dataset(
    ctx: RunContext,
    dataset: Path,
    questions: Mapping[str, str],
    k: int,
    extra: Sequence[str] = (),
    *,
    timeout_s: float = 300,
    timed: bool = False,
    scope: str = UNANSWERED,
) -> SearchRun:
    """Search an existing dataset file and check the result."""
    folder = ctx.ws.data / "output/search_results" / scope
    path = folder / dataset.name
    path.unlink(missing_ok=True)
    root = ctx.ws.root
    ran = ctx.cli(
        "search_dataset",
        "--dataset_path",
        str(dataset.relative_to(root)),
        "--k",
        str(k),
        "--save_directory",
        str(folder.relative_to(root)),
        *extra,
        timeout_s=timeout_s,
        timed=timed,
    )
    results, problems = check_search_file(path, questions, k, root)
    return SearchRun(ran=ran, path=path, results=results, problems=problems)


def search_questions(
    ctx: RunContext,
    questions: Mapping[str, str],
    k: int,
    extra: Sequence[str] = (),
    *,
    timeout_s: float = 300,
    scope: str = UNANSWERED,
) -> SearchRun:
    """Search our own questions. `scope` is the name of the output folder."""
    dataset = write_dataset(ctx, questions)
    return search_dataset(ctx, dataset, questions, k, extra, timeout_s=timeout_s, scope=scope)
