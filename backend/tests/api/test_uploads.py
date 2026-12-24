import io
import json
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from rag_tester.api import uploads
from rag_tester.api.main import Settings
from rag_tester.core.corpus import find_data

ANSWERED = "data/datasets/AnsweredQuestions/dataset_docs_public.json"


def zipped(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


@pytest.fixture
def given(settings: Settings) -> dict[str, Path]:
    """42's files, moved to where the tester does not look."""
    assert settings.data is not None
    away = settings.data.parent / "away"
    settings.data.rename(away)
    settings.data.mkdir()
    found = find_data([away]).model_dump()
    return {name: path for name, path in found.items() if path}


def found(client: TestClient) -> set[str]:
    files = client.get("/api/project").json()["files"]
    return {name for name, there in files.items() if there}


def test_upload_of_the_datasets_archive(client: TestClient, given: dict[str, Path]) -> None:
    assert found(client) == set()
    names = {name: path for name, path in given.items() if "answered" in name}
    content = {f"public/{p.parent.name}/{p.name}": p.read_bytes() for p in names.values()}
    reply = client.put("/api/data/datasets_public.zip", content=zipped(content))
    assert reply.status_code == 200, reply.text
    assert set(reply.json()["found"]) == set(names) == found(client)


def test_upload_of_the_corpus(client: TestClient) -> None:
    files = {"vllm-0.10.1/docs/a.md": b"# A", "vllm-0.10.1/vllm/b.py": b"x = 1"}
    reply = client.put("/api/data/vllm-0.10.1.zip", content=zipped(files))
    assert reply.json()["found"] == ["corpus"]


def test_single_files_are_put_where_they_belong(
    client: TestClient, given: dict[str, Path], settings: Settings
) -> None:
    for name in ("docs_answered", "code_unanswered"):
        reply = client.put(f"/api/data/{given[name].name}", content=given[name].read_bytes())
        assert reply.json()["found"] == [name], reply.text
    reply = client.put("/api/data/moulinette-ubuntu", content=b"\x7fELF")
    assert reply.json()["found"] == ["moulinette"]
    assert found(client) == {"docs_answered", "code_unanswered", "moulinette"}
    assert not list((settings.storage / "app").glob("upload-*"))


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (b"not json", "JSON"),
        (b'{"questions": []}', "rag_questions"),
        (json.dumps({"rag_questions": [{"question_id": "a"}]}).encode(), "question"),
    ],
)
def test_dataset_is_validated_on_upload(client: TestClient, content: bytes, reason: str) -> None:
    for name, body in (
        ("dataset_docs_public.json", content),
        ("x.zip", zipped({ANSWERED: content})),
    ):
        reply = client.put(f"/api/data/{name}", content=body)
        assert reply.status_code == 422
        assert reason in reply.json()["detail"]


def test_unknown_files_are_refused(client: TestClient, settings: Settings) -> None:
    for name, body in (("cat.png", b"x"), ("cats.zip", zipped({"cat.png": b"x"}))):
        reply = client.put(f"/api/data/{name}", content=body)
        assert reply.status_code == 422 and "42" in reply.json()["detail"]
    assert not list((settings.storage / "uploads").glob("*"))


def test_names_cannot_leave_the_folder(client: TestClient, settings: Settings) -> None:
    body = zipped({"vllm-0.10.1/docs/a.md": b"# A"})
    assert client.put("/api/data/..%5C..%5Cx.zip", content=body).status_code == 200
    assert client.put("/api/data/...x.zip", content=body).status_code == 200
    for folder in (settings.storage / "uploads").iterdir():
        assert folder.is_dir()
    assert not (settings.storage / "x").exists()


def test_size_limit(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(uploads, "MOST_BYTES", 10)
    assert client.put("/api/data/a.zip", content=b"x" * 11).status_code == 413


def test_other_websites_cannot_upload(client: TestClient) -> None:
    headers = {"Origin": "http://evil.example"}
    assert client.put("/api/data/a.zip", content=b"x", headers=headers).status_code == 403


def test_broken_links_are_reported(client: TestClient, settings: Settings) -> None:
    assert client.get("/api/project").json()["broken_links"] == []
    (settings.project / "data").mkdir(exist_ok=True)
    (settings.project / "data/raw").symlink_to("/goinfre/gone")
    assert client.get("/api/project").json()["broken_links"] == ["data/raw"]
