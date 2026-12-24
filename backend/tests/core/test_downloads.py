import hashlib
from pathlib import Path

import pytest

from rag_tester.core.downloads import Download, DownloadError, fetch


def source(tmp_path: Path, content: bytes = b"hello", sha256: str | None = None) -> Download:
    file = tmp_path / "source.json"
    file.write_bytes(content)
    return Download(url=file.as_uri(), sha256=sha256 or hashlib.sha256(content).hexdigest())


def test_a_file_is_fetched_once(tmp_path: Path) -> None:
    download = source(tmp_path)
    file = fetch(download, tmp_path / "cache")
    (tmp_path / "source.json").unlink()
    assert fetch(download, tmp_path / "cache") == file
    assert file.read_bytes() == b"hello"


def test_wrong_hash_is_refused_and_removed(tmp_path: Path) -> None:
    with pytest.raises(DownloadError, match="not the expected"):
        fetch(source(tmp_path, sha256="0" * 64), tmp_path / "cache")
    assert not [p for p in (tmp_path / "cache").rglob("*") if p.is_file()]


def test_a_damaged_cached_file_is_fetched_again(tmp_path: Path) -> None:
    download = source(tmp_path)
    fetch(download, tmp_path / "cache").write_bytes(b"broken")
    assert fetch(download, tmp_path / "cache").read_bytes() == b"hello"


def test_unreachable(tmp_path: Path) -> None:
    missing = Download(url=(tmp_path / "missing").as_uri(), sha256="0" * 64)
    with pytest.raises(DownloadError, match="could not be downloaded"):
        fetch(missing, tmp_path / "cache")
