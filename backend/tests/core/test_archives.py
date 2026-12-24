import io
import tarfile
import zipfile
from pathlib import Path

import pytest

from rag_tester.core import archives
from rag_tester.core.archives import ArchiveError, unpack


def make_zip(path: Path, files: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return path


def make_tar(path: Path, *members: tarfile.TarInfo) -> Path:
    with tarfile.open(path, "w:gz") as archive:
        for member in members:
            archive.addfile(member, io.BytesIO(b"x" * member.size))
    return path


def member(name: str, link: str | None = None, size: int = 0) -> tarfile.TarInfo:
    info = tarfile.TarInfo(name)
    info.size = size
    if link is not None:
        info.type, info.linkname = tarfile.SYMTYPE, link
    return info


def test_zip_and_tar(tmp_path: Path) -> None:
    unpack(make_zip(tmp_path / "a.zip", {"x/y.md": b"hello"}), tmp_path / "a")
    assert (tmp_path / "a/x/y.md").read_text() == "hello"
    unpack(make_tar(tmp_path / "b.tar.gz", member("x/z.md", size=2)), tmp_path / "b")
    assert (tmp_path / "b/x/z.md").read_text() == "xx"


@pytest.mark.parametrize("name", ["../out.txt", "/tmp/out.txt", "a/../../out.txt", "..\\out.txt"])
def test_archive_cannot_escape(tmp_path: Path, name: str) -> None:
    folder = tmp_path / "in/side"
    with pytest.raises(ArchiveError):
        unpack(make_zip(tmp_path / "a.zip", {name: b"x"}), folder)
    if "\\" not in name:
        with pytest.raises(ArchiveError):
            unpack(make_tar(tmp_path / "a.tar.gz", member(name, size=1)), folder / "tar")
    assert not list(tmp_path.rglob("out.txt"))


@pytest.mark.parametrize("link", ["/etc/passwd", "../../../secret"])
def test_links_cannot_point_outside(tmp_path: Path, link: str) -> None:
    with pytest.raises(ArchiveError):
        unpack(make_tar(tmp_path / "a.tar.gz", member("x", link)), tmp_path / "in")


def test_links_in_a_zip_become_plain_files(tmp_path: Path) -> None:
    info = zipfile.ZipInfo("x")
    info.create_system, info.external_attr = 3, 0o120777 << 16
    with zipfile.ZipFile(tmp_path / "a.zip", "w") as archive:
        archive.writestr(info, "/etc/passwd")
    unpack(tmp_path / "a.zip", tmp_path / "in")
    assert not (tmp_path / "in/x").is_symlink()


def test_a_small_file_cannot_fill_the_disk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(archives, "MOST_BYTES", 1000)
    with pytest.raises(ArchiveError, match="too large"):
        unpack(make_zip(tmp_path / "a.zip", {"x": b"0" * 5000}), tmp_path / "a")
    with pytest.raises(ArchiveError, match="too large"):
        unpack(make_tar(tmp_path / "a.tar.gz", member("x", size=5000)), tmp_path / "b")


def test_not_an_archive(tmp_path: Path) -> None:
    (tmp_path / "a.zip").write_bytes(b"hello")
    with pytest.raises(ArchiveError, match="cannot be opened"):
        unpack(tmp_path / "a.zip", tmp_path / "a")


def test_damaged_zip(tmp_path: Path) -> None:
    file = make_zip(tmp_path / "a.zip", {"x.md": bytes(range(256)) * 50})
    data = bytearray(file.read_bytes())
    data[60:90] = b"\xff" * 30
    file.write_bytes(data)
    with pytest.raises(ArchiveError):
        unpack(file, tmp_path / "a")
