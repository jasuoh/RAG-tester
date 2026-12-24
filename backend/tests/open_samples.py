"""A few handwritten items in the formats of SQuAD 2.0 and CoSQA."""

from typing import Any


def squad_articles() -> dict[str, Any]:
    def paragraph(a: int, p: int) -> dict[str, Any]:
        context = f"Town {a} has a river. Bridge {p} was built by Builder{a}x{p}, all alone."
        name = f"Builder{a}x{p}"
        answer = {"text": name, "answer_start": context.index(name)}
        return {
            "context": context,
            "qas": [
                {
                    "id": f"{a}-{p}",
                    "question": f"Who built bridge number {p} of town {a}?",
                    "answers": [answer, answer],
                    "is_impossible": False,
                },
                {
                    "id": f"{a}-{p}-no",
                    "question": "An impossible one?",
                    "answers": [],
                    "is_impossible": True,
                },
            ],
        }

    articles = [
        {"title": f"Town_{a}", "paragraphs": [paragraph(a, p) for p in range(12)]} for a in range(7)
    ]
    return {"version": "v2.0", "data": articles}


def cosqa_rows() -> list[dict[str, Any]]:
    codes = [
        f'def good_{n}(value):\n    """Return the value times {n}."""\n    return value * {n}'
        for n in range(12)
    ]
    rows = [{"doc": f"python multiply by {n}", "code": code} for n, code in enumerate(codes)]
    rows.append({"doc": "print old", "code": "def old():\n    print 'old'"})
    rows.append({"doc": "too long", "code": "def long():\n" + "    a = 1\n" * 300})
    rows.append({"doc": "again", "code": codes[1]})
    return rows
