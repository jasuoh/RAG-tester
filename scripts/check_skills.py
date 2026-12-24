"""Checks the agent skills: headers, links, and where copied ones come from."""

import re
import sys
from pathlib import Path

SKILLS = Path(__file__).parents[1] / ".agents/skills"
LINK = re.compile(r"\]\(([^)#\s]+)[^)]*\)")
COPIED = re.compile(r"^\| ([a-z][\w-]*) \| \S+ \| (\S+) \|$", re.MULTILINE)
COMMIT = re.compile(r"[0-9a-f]{40}")


def _header(text: str) -> dict[str, str]:
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    lines = match[1].splitlines() if match else []
    return {key.strip(): value.strip() for key, _, value in (line.partition(":") for line in lines)}


def _without_code(text: str) -> str:
    return re.sub(r"```.*?```|`[^`\n]*`", "", text, flags=re.DOTALL)


def problems(skills: Path) -> list[str]:
    """Return everything that is wrong, in words."""
    found = []
    folders = sorted(path.parent for path in skills.glob("*/SKILL.md"))
    if not folders:
        return [f"no skills in {skills}"]
    for folder in folders:
        header = _header((folder / "SKILL.md").read_text(encoding="utf-8"))
        if header.get("name") != folder.name:
            found.append(f"{folder.name}: name must be the name of the folder")
        if not header.get("description"):
            found.append(f"{folder.name}: description is missing")
        for file in sorted(folder.rglob("*.md")):
            for link in LINK.findall(_without_code(file.read_text(encoding="utf-8"))):
                if "://" not in link and not (file.parent / link).exists():
                    found.append(f"{folder.name}/{file.name}: {link} does not exist")

    sources = skills / "SOURCES.md"
    copied = COPIED.findall(sources.read_text(encoding="utf-8")) if sources.exists() else []
    for name, commit in copied:
        if not COMMIT.fullmatch(commit):
            found.append(f"{name}: SOURCES.md must name the full source commit")
        if not (skills / name / "LICENSE").is_file():
            found.append(f"{name}: LICENSE is missing")
    return found


if __name__ == "__main__":
    all_problems = problems(SKILLS)
    print("\n".join(all_problems) or "All skills are fine.")
    sys.exit(bool(all_problems))
