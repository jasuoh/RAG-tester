"""Repeatable randomness."""

import random
import secrets


def rng_for(seed: int, purpose: str) -> random.Random:
    """Return a generator of its own per purpose, so sections cannot shift each other."""
    return random.Random(f"{seed}:{purpose}")


def new_seed() -> int:
    """Return an unpredictable seed that is short enough to type."""
    return secrets.randbelow(1_000_000)
