"""Writes a mini vLLM corpus and mini public datasets.

Everything here is invented for tests. Nothing comes from vLLM or from 42.
"""

import json
import random
import uuid
from pathlib import Path

ROOT = "vllm-0.10.1"
AREAS = ["serving", "features", "models", "deployment"]
SUBJECTS = [
    "prefix cache",
    "token sampler",
    "batch scheduler",
    "tensor loader",
    "adapter pool",
    "stream parser",
    "block allocator",
    "weight converter",
    "request router",
    "graph compiler",
    "speculative decoder",
    "image processor",
    "health monitor",
    "quantized kernel",
    "beam searcher",
    "session registry",
    "memory profiler",
    "chat template",
    "worker group",
    "guided grammar",
    "embedding pooler",
    "metric exporter",
    "attention backend",
    "swap manager",
    "logit filter",
    "model registry",
]
UNITS = ["milliseconds", "blocks", "tokens", "requests", "megabytes", "workers"]
VERBS = ["keeps", "drops", "copies", "reserves", "merges", "delays"]
REASONS = [
    "so that long prompts do not starve short ones",
    "because devices report their free space late",
    "which keeps latency stable under load",
    "unless the operator turned this off",
    "and logs the decision for later inspection",
    "before the next step is planned",
]


def sentence(subject: str, rng: random.Random) -> str:
    """Return filler that sounds like documentation."""
    return (
        f"The {subject} {rng.choice(VERBS)} up to {rng.randint(2, 900)} "
        f"{rng.choice(UNITS)} {rng.choice(REASONS)}."
    )


def paragraph(subject: str, rng: random.Random) -> str:
    return " ".join(sentence(subject, rng) for _ in range(rng.randint(3, 6)))


def markdown(subject: str, fact: str, rng: random.Random) -> tuple[str, int, int]:
    """Return a page and the range of the section holding the fact."""
    titles = ["Overview", "Configuration", "Limits", "Tuning", "Troubleshooting"]
    text = f"# {subject.title()}\n\n{paragraph(subject, rng)}\n\n"
    first = last = 0
    for title in titles:
        start = len(text)
        body = [paragraph(subject, rng) for _ in range(2)]
        if title == "Limits":
            body.insert(1, fact)
        text += f"## {title}\n\n" + "\n\n".join(body) + "\n\n"
        if title == "Limits":
            first, last = start, len(text)
    return text, first, last


def python(subject: str, fact: str, rng: random.Random) -> tuple[str, int, int]:
    """Return a module and the range of the function holding the fact."""
    name = subject.replace(" ", "_")
    text = f'"""Implementation of the {subject}."""\n\nimport time\n\n\n'
    first = last = 0
    for number, verb in enumerate(["create", "update", "limit", "release", "inspect"]):
        doc = fact if verb == "limit" else sentence(subject, rng)
        body = "\n".join(
            f"    # {sentence(subject, rng)}\n    step_{i} = value + {rng.randint(1, 99)}"
            for i in range(6)
        )
        start = len(text)
        text += (
            f"def {verb}_{name}(value: int = {number}) -> float:\n"
            f'    """{doc}"""\n{body}\n    return time.time() + step_5\n\n\n'
        )
        if verb == "limit":
            first, last = start, len(text)
    return text, first, last


def question(
    text: str, path: str, first: int, last: int, answer: str, rng: random.Random
) -> dict[str, object]:
    return {
        "question_id": str(uuid.UUID(int=rng.getrandbits(128), version=4)),
        "question": text,
        "sources": [
            {
                "file_path": f"data/raw/{path}",
                "first_character_index": first,
                "last_character_index": last,
            }
        ],
        "answer": answer,
    }


def make_data(target: Path) -> None:
    """Write 60 corpus files and two datasets of 10 questions each."""
    rng = random.Random("mini")
    files: dict[str, str] = {f"{ROOT}/README.md": "# Mini corpus\n\nInvented for tests.\n"}
    questions: dict[str, list[dict[str, object]]] = {"docs": [], "code": []}
    for number, subject in enumerate(SUBJECTS):
        name, area = subject.replace(" ", "_"), AREAS[number % len(AREAS)]
        page_limit, code_limit = rng.randint(1000, 9999), rng.randint(1000, 9999)
        page_fact = f"The {subject} refuses new work above a ceiling of {page_limit} entries."
        code_fact = f"Clamp the {subject} to a hard maximum of {code_limit} slots."
        page, code = f"{ROOT}/docs/{area}/{name}.md", f"{ROOT}/vllm/{area}/{name}.py"
        files[page], *page_range = markdown(subject, page_fact, rng)
        files[code], *code_range = python(subject, code_fact, rng)
        if number < 10:
            questions["docs"].append(
                question(
                    f"Above what ceiling of entries does the {subject} refuse new work?",
                    page,
                    page_range[0],
                    page_range[1],
                    page_fact,
                    rng,
                )
            )
            questions["code"].append(
                question(
                    f"What hard maximum of slots is the {subject} clamped to?",
                    code,
                    code_range[0],
                    code_range[1],
                    code_fact,
                    rng,
                )
            )
    for number in range(5):
        files[f"{ROOT}/tests/test_part_{number}.py"] = (
            f"def test_part_{number}() -> None:\n    assert {number} == {number}\n"
        )
    files[f"{ROOT}/.github/PULL_REQUEST_TEMPLATE.md"] = "# Describe your change\n"
    files[f"{ROOT}/.github/CONTRIBUTING.md"] = "# How to help\n"
    for path, text in files.items():
        file = target / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
    for kind, items in questions.items():
        unanswered = [{key: q[key] for key in ("question_id", "question")} for q in items]
        for folder, content in (("AnsweredQuestions", items), ("UnansweredQuestions", unanswered)):
            file = target / folder / f"dataset_{kind}_public.json"
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(json.dumps({"rag_questions": content}, indent=2), encoding="utf-8")
