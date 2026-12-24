"""Unpacks archives without trusting them."""

import tarfile
import zipfile
import zlib
from collections.abc import Iterable
from pathlib import Path, PurePosixPath

MOST_BYTES = 3_000_000_000
MOST_FILES = 200_000


class ArchiveError(Exception):
    """The archive is not used. The message is for the student."""


def is_archive(name: str) -> bool:
    return name.lower().endswith((".zip", ".tar.gz", ".tgz"))


def unpack(archive: Path, target: Path) -> None:
    """Unpack a .zip or .tar.gz file. Nothing is written outside of the target."""
    target.mkdir(parents=True)
    try:
        if archive.name.lower().endswith(".zip"):
            _unpack_zip(archive, target)
        else:
            _unpack_tar(archive, target)
    except (
        zipfile.BadZipFile,
        zlib.error,
        tarfile.TarError,
        EOFError,
        RuntimeError,
        ValueError,
    ) as error:
        raise ArchiveError(f"The archive cannot be opened: {error}") from error


def _check(members: Iterable[tuple[str, int]]) -> None:
    total = 0
    for count, (name, size) in enumerate(members):
        path = PurePosixPath(name.replace("\\", "/"))
        if path.is_absolute() or ".." in path.parts:
            raise ArchiveError(f"The archive wants to write to {name}, so it was not opened.")
        total += size
        if total > MOST_BYTES or count >= MOST_FILES:
            raise ArchiveError("The unpacked archive is too large.")


def _unpack_zip(archive: Path, target: Path) -> None:
    with zipfile.ZipFile(archive) as opened:
        # Python never reads more than the size written in the archive.
        # orig_filename, because reading changes some names.
        _check((info.orig_filename, info.file_size) for info in opened.infolist())
        opened.extractall(target)


def _unpack_tar(archive: Path, target: Path) -> None:
    with tarfile.open(archive, "r:gz") as opened:
        _check((info.name, info.size) for info in opened)
        # The filter also refuses links that point outside and special files.
        opened.extractall(target, filter="data")
