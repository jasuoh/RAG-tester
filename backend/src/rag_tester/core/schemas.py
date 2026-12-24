"""Reads datasets and checks the files a project writes."""

from collections import Counter
from collections.abc import Iterator, Mapping
from functools import lru_cache
from pathlib import Path, PurePosixPath

from pydantic import BaseModel, ValidationError

from rag_tester.core.recall import Source

MAX_SOURCE = 2000
Results = dict[str, list[Source]]


class Question(BaseModel):
    question_id: str
    question: str
    answer: str = ""
    sources: list[Source] = []


class Dataset(BaseModel):
    rag_questions: list[Question]

    @property
    def questions(self) -> dict[str, str]:
        return {q.question_id: q.question for q in self.rag_questions}

    @property
    def truth(self) -> Results:
        return {q.question_id: q.sources for q in self.rag_questions if q.sources}


class SearchResult(BaseModel):
    question_id: str
    question: str
    retrieved_sources: list[Source]


class SearchFile(BaseModel):
    search_results: list[SearchResult]
    k: int


class AnswerResult(SearchResult):
    answer: str


class AnswerFile(BaseModel):
    search_results: list[AnswerResult]
    k: int


def load_dataset(path: Path) -> Dataset:
    return Dataset.model_validate_json(path.read_bytes())


def read_file[Model: BaseModel](path: Path, model: type[Model]) -> tuple[Model | None, list[str]]:
    """Read a file the project wrote. Returns its content or what is wrong with it."""
    try:
        return model.model_validate_json(path.read_bytes()), []
    except FileNotFoundError:
        return None, [f"{path.name} was not written to the --save_directory"]
    except OSError as error:
        return None, [f"{path.name} cannot be read: {error.strerror}"]
    except ValidationError as error:
        return None, [explain(item["loc"], item["msg"]) for item in error.errors()[:5]]


def explain(place: tuple[int | str, ...], message: str) -> str:
    """Name the place in a JSON file where something is wrong."""
    where = ".".join(str(part) for part in place)
    return f"{where}: {message}" if where else message


@lru_cache(maxsize=4096)
def _length(path: Path, changed: int) -> int:
    # Bytes and not read_text, which would count \r\n as one character.
    return len(path.read_bytes().decode("utf-8", "replace"))


def source_problems(source: Source, root: Path) -> Iterator[str]:
    """Check one source against the subject's rules and the real file."""
    first, last = source.first_character_index, source.last_character_index
    name = source.file_path
    if first < 0:
        yield f"{name} starts at {first}"
    elif last < first:
        yield f"{name} [{first}:{last}] ends before it starts"
    elif last == first:
        yield f"{name} [{first}:{last}] is empty"
    elif last - first > MAX_SOURCE:
        yield f"{name} [{first}:{last}] is {last - first} characters long, at most 2000 are allowed"
    if not name.startswith("data/raw/"):
        yield f"{name} does not start with data/raw/"
        return
    path = root / name
    if ".." in PurePosixPath(name).parts or "\0" in name or not path.is_file():
        yield f"{name} does not exist"
        return
    length = _length(path, path.stat().st_mtime_ns)
    if last > length:
        yield f"{name} [{first}:{last}] goes past the end, the file has {length} characters"


def result_problems(
    results: list[SearchResult] | list[AnswerResult],
    questions: Mapping[str, str],
    k: int,
    root: Path,
) -> Iterator[str]:
    """Check questions and sources of a search or answer file."""
    counts = Counter(result.question_id for result in results)
    missing = [id for id in questions if id not in counts]
    if missing:
        amount = "1 question is" if len(missing) == 1 else f"{len(missing)} questions are"
        yield f"{amount} missing, such as {missing[0]}"
    for id, count in counts.items():
        if count > 1:
            yield f"question {id} appears more than once"
    for result in results:
        id = result.question_id
        if id not in questions:
            yield f"question {id} was never asked"
        elif result.question != questions[id]:
            yield f"the text of question {id} was changed"
        if len(result.retrieved_sources) > k:
            yield f"question {id} has {len(result.retrieved_sources)} sources, but k is {k}"
        for source in result.retrieved_sources:
            yield from source_problems(source, root)


def check_search_file(
    path: Path, questions: Mapping[str, str], k: int, root: Path
) -> tuple[Results, list[str]]:
    """Return the sources for each question, as far as readable, and all problems."""
    content, problems = read_file(path, SearchFile)
    if content is None:
        return {}, problems
    if content.k != k:
        problems.append(f"k is {content.k} instead of {k}")
    problems += result_problems(content.search_results, questions, k, root)
    found = {result.question_id: result.retrieved_sources for result in content.search_results}
    return found, list(dict.fromkeys(problems))
