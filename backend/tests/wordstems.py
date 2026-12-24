"""Compares texts by their word stems."""

import re

COMMON = set(
    re.findall(
        r"\w+",
        """
    a after all an and any are as at be before big by can class did do does each every exactly for
    from get gets had has have how if in into is it its itself last long many may more most much
    must no not of on once one only or out per so than that the them then there these this to until
    up use used was we what when where which while who will with without you your def int self none
    return init
    """,
    )
)


def stems(text: str, name: str = "") -> set[str]:
    """Return the first five letters of every meaningful word except the name."""
    text = text.replace(name, " ") if name else text
    words = re.findall(r"[a-z]+", re.sub(r"[_\d]", " ", text).lower())
    return {word[:5] for word in words if word not in COMMON}
