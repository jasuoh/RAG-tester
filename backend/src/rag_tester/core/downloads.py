"""Fetches files from the internet once and checks what arrives."""

import hashlib
import tempfile
import urllib.request
from pathlib import Path

from pydantic import BaseModel

TIMEOUT_S = 30
PIECE = 1 << 20


class Download(BaseModel):
    """A file at an address that never changes, with its hash."""

    url: str
    sha256: str


class DownloadError(Exception):
    """A file is not available. The message is for the student."""


def fetch(download: Download, cache: Path) -> Path:
    """Return the file from the cache, or download it."""
    name = download.url.rsplit("/", 1)[-1]
    target = cache / f"{download.sha256[:12]}-{name}"
    if target.is_file() and _hash(target) == download.sha256:
        return target
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=cache, prefix=".partial-", delete=False) as file:
        partial = Path(file.name)
        try:
            with urllib.request.urlopen(download.url, timeout=TIMEOUT_S) as response:
                while piece := response.read(PIECE):
                    file.write(piece)
        except OSError as error:
            partial.unlink()
            raise DownloadError(f"{name} could not be downloaded.") from error
    if _hash(partial) != download.sha256:
        partial.unlink()
        raise DownloadError(f"{name} is not the expected file, so it was not used.")
    partial.replace(target)
    return target


def _hash(file: Path) -> str:
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()
