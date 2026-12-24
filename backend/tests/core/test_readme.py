import pytest

from fixtures import FIXTURES
from rag_tester.core.readme import (
    ai_problem,
    foreign_language,
    recall_problem,
    references_problem,
    sections,
    topic_problems,
)

GOOD = (FIXTURES / "student/README.md").read_text()


def test_good_readme_has_no_problem() -> None:
    assert topic_problems(GOOD) == []
    assert ai_problem(GOOD) is None
    assert references_problem(GOOD) is None
    assert recall_problem(GOOD) is None
    assert foreign_language(GOOD) is None


def test_comments_in_code_are_not_headings() -> None:
    text = "# A\n\n```sh\n# Chunking strategy\nls\n```\n\nB\n===\n\ntext\n"
    assert [section.title for section in sections(text)] == ["A", "B"]


def test_a_section_includes_its_subsections() -> None:
    text = "## Instructions\n\n### Install\n\nmake install\n\n## Resources\n"
    found = {section.title: section.text.strip() for section in sections(text)}
    assert "make install" in found["Instructions"]
    assert found["Resources"] == ""


def test_missing_and_empty_sections_are_named() -> None:
    text = GOOD.replace("## Design decisions", "## Other").replace("Staying small.\n", "")
    assert topic_problems(text) == [
        "Design decisions: no heading",
        "Challenges faced: the section is empty",
    ]


@pytest.mark.parametrize(
    ("text", "fine"),
    [
        ("## Resources\n\n- a paper\n\nAI was used for tests.\n", True),
        ("## Resources\n\n- a paper\n\n### AI usage\n\nChatGPT helped with the parser.\n", True),
        ("## Resources\n\n- a paper\n\n## Use of AI\n\nFor the tests.\n", True),
        ("## Description\n\nAn AI system.\n\n## Resources\n\n- a paper\n", False),
        ("## Resources\n\nWe trained the brain and used an email.\n", False),
        ("## Resources\n\n- a paper\n\n## AI usage\n", False),
    ],
)
def test_use_of_ai(text: str, fine: bool) -> None:
    assert (ai_problem(text) is None) is fine


@pytest.mark.parametrize(
    ("text", "fine"),
    [
        ("## Resources\n\n- Robertson, BM25\n", True),
        ("## Resources\n\nSee https://example.com for more\n", True),
        ("## Resources\n\nAI was used.\n", False),
    ],
)
def test_references(text: str, fine: bool) -> None:
    assert (references_problem(text) is None) is fine


@pytest.mark.parametrize(
    ("text", "fine"),
    [
        ("## Performance analysis\n\nrecall@5 is 0.83 for docs\n", True),
        ("## Performance\n\n| k | Recall |\n|---|---|\n| 5 | 83 % |\n", True),
        ("## Performance analysis\n\nIt is fast. Recall@5 is good.\n", False),
        ("## Performance analysis\n\nIt takes 3.5 seconds.\n", False),
    ],
)
def test_recall_scores(text: str, fine: bool) -> None:
    assert (recall_problem(text) is None) is fine


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("Le système découpe les fichiers et les range dans un index pour la recherche.", "French"),
        ("Das System teilt die Dateien und legt sie in einen Index für die Suche.", "German"),
        ("El sistema divide los archivos y los guarda en un índice para la búsqueda.", "Spanish"),
        ("The system splits the files and puts them into an index for the search.", None),
        ("BM25", None),
    ],
)
def test_language(text: str, language: str | None) -> None:
    assert foreign_language("\n".join([text] * 5)) == language
