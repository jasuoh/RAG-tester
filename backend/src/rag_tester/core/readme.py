"""Reads a README and compares it with chapter VIII of the subject.

Each function returns what is wrong in words, or nothing. Whether a text is good
is for the evaluator to judge.
"""

import re
from collections.abc import Iterator

from pydantic import BaseModel

TOPICS = {
    "Description": "description",
    "Instructions": "instruction",
    "Resources": "resource",
    "System architecture": "architecture",
    "Chunking strategy": "chunk",
    "Retrieval method": "retriev",
    "Performance analysis": "performance",
    "Design decisions": "decision",
    "Challenges faced": "challenge",
    "Example usage": "usage|example",
}
HEADING = re.compile(r" {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
UNDERLINE = re.compile(r" {0,3}(=+|-{2,})\s*$")
FENCE = re.compile(r" {0,3}(```|~~~)")
WORD = re.compile(r"\w")
AI = re.compile(
    r"\bAI\b|\bA\.I\.|artificial intelligence|chatgpt|copilot|\bclaude\b|\bgemini\b", re.IGNORECASE
)
REFERENCE = re.compile(r"https?://|^\s*(?:[-*+]|\d+[.)])\s+\w", re.MULTILINE | re.IGNORECASE)
SCORE = re.compile(r"(?<![\w.@])(?:[01]?\.\d+|1\.0|\d{1,3}(?:\.\d+)?\s*%)")

LANGUAGES = {
    "English": "the and of is are to with for it this that from by which an into",
    "French": "le les des et est sont dans pour avec une du que qui sur par ce",
    "German": "der die das und ist sind mit für ein eine einen von den im wird",
    "Spanish": "el los las y es son con para una del que por se como un",
    "Portuguese": "o os as e é são com para uma do da que por em um",
    "Italian": "il gli le e è sono con per una del della che di nel un",
}
FEWEST_WORDS = 10


class ReadmeSection(BaseModel):
    """A heading and everything below it, including smaller headings."""

    title: str
    level: int
    text: str


def _headings(lines: list[str]) -> Iterator[tuple[int, int, int, str]]:
    """Yield first line, first line of the text, level and title of each heading."""
    fence = None
    for number, line in enumerate(lines):
        mark = FENCE.match(line)
        if mark and fence in (None, mark[1]):
            fence = None if fence else mark[1]
        if fence or mark:
            continue
        if heading := HEADING.match(line):
            yield number, number + 1, len(heading[1]), heading[2]
        elif (under := UNDERLINE.match(line)) and number and _can_be_title(lines[number - 1]):
            yield number - 1, number + 1, 1 if "=" in under[1] else 2, lines[number - 1].strip()


def _can_be_title(line: str) -> bool:
    return bool(line.strip()) and not re.match(r"\s*([-*+>|#]|\d+\.)", line)


def sections(readme: str) -> list[ReadmeSection]:
    lines = readme.splitlines()
    found = list(_headings(lines))
    result = []
    for index, (_, begin, level, title) in enumerate(found):
        later = (start for start, _, other, _ in found[index + 1 :] if other <= level)
        end = next(later, len(lines))
        # Smaller headings alone are no text.
        inner = {n for first, text, _, _ in found[index + 1 :] for n in range(first, text)}
        body = [lines[number] for number in range(begin, end) if number not in inner]
        result.append(ReadmeSection(title=title, level=level, text="\n".join(body)))
    return result


def _about(readme: str, pattern: str) -> list[ReadmeSection]:
    return [s for s in sections(readme) if re.search(pattern, s.title, re.IGNORECASE)]


def topic_problems(readme: str) -> list[str]:
    """Name every required section that is missing or empty."""
    problems = []
    for topic, pattern in TOPICS.items():
        found = _about(readme, pattern)
        if not found:
            problems.append(f"{topic}: no heading")
        elif not any(WORD.search(section.text) for section in found):
            problems.append(f"{topic}: the section is empty")
    return problems


def ai_problem(readme: str) -> str | None:
    """The use of AI belongs to the resources or has its own section."""
    own = [s for s in sections(readme) if AI.search(s.title) and WORD.search(s.text)]
    if own or any(AI.search(s.text) for s in _about(readme, TOPICS["Resources"])):
        return None
    return "Resources does not say for which tasks and parts AI was used"


def references_problem(readme: str) -> str | None:
    if any(REFERENCE.search(s.text) for s in _about(readme, TOPICS["Resources"])):
        return None
    return "Resources has no list or link to documentation, articles or tutorials"


def recall_problem(readme: str) -> str | None:
    found = "\n".join(s.text for s in _about(readme, TOPICS["Performance analysis"]))
    if re.search("recall", found, re.IGNORECASE) and SCORE.search(found):
        return None
    return "Performance analysis does not give your recall@k scores"


def foreign_language(readme: str) -> str | None:
    """Return the language if it is not English, judged by the most common small words."""
    prose = re.sub(r"```.*?```|~~~.*?~~~|`[^`]*`|https?://\S+", " ", readme, flags=re.DOTALL)
    words = re.findall(r"[^\W\d_]+", prose.lower())
    counts = {
        language: sum(word in common.split() for word in words)
        for language, common in LANGUAGES.items()
    }
    best = max(counts, key=lambda language: counts[language])
    if best == "English" or counts[best] < FEWEST_WORDS or counts[best] <= counts["English"]:
        return None
    return best
