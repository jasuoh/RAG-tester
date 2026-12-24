"""Recognises a full disk, which is never the project's fault."""

import errno

FULL = frozenset({errno.ENOSPC, errno.EDQUOT})
SIGNS = ("No space left on device", "Disk quota exceeded", "database or disk is full")


class DiskFull(Exception):
    """There is no space left to go on."""


def says_disk_full(text: str) -> bool:
    return any(sign in text for sign in SIGNS)


def is_disk_full(error: BaseException) -> bool:
    """Copying a folder and SQLite wrap the original error, so its text counts too."""
    if isinstance(error, DiskFull):
        return True
    return getattr(error, "errno", None) in FULL or says_disk_full(str(error))
