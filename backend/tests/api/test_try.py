import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from conftest import CACHE
from rag_tester.api.main import Settings
from rag_tester.store.repo import Repo
from rag_tester.worker.main import work_once

BONUS = {"semantic": {"search_args": "--method semantic"}, "hybrid": {"search_args": "--no x"}}


@pytest.fixture
def cached(settings: Settings) -> Iterator[None]:
    settings.storage.mkdir(exist_ok=True)
    (settings.storage / "cache").symlink_to(CACHE)
    yield


@pytest.mark.usefixtures("cached")
def test_a_command_is_tried(client: TestClient, repo: Repo, settings: Settings) -> None:
    started = client.post("/api/try", json={"bonus": BONUS, "form": "semantic"})
    assert started.status_code == 202
    url = f"/api/try/{started.json()['id']}"
    assert client.get(url).json() == {"state": "queued", "result": None}
    assert work_once(repo)
    tried = client.get(url).json()
    assert tried["state"] == "finished", tried
    assert tried["result"]["ok"] and "retrieved_sources" in tried["result"]["output"]
    assert not (settings.storage / "try").exists()


@pytest.mark.usefixtures("cached")
def test_a_broken_project_is_explained(client: TestClient, repo: Repo, settings: Settings) -> None:
    id = client.post("/api/try", json={"bonus": BONUS, "form": "http"}).json()["id"]
    (settings.project / ".git").rename(settings.project / "gone")
    assert work_once(repo)
    result = client.get(f"/api/try/{id}").json()["result"]
    assert not result["ok"] and result["problem"]


def test_try_is_refused_during_a_run(client: TestClient) -> None:
    assert client.post("/api/runs", json={"mode": "quick"}).status_code == 201
    refused = client.post("/api/try", json={"bonus": BONUS, "form": "semantic"})
    assert refused.status_code == 409


def test_a_stopped_worker_ends_a_trial(client: TestClient, repo: Repo) -> None:
    id = client.post("/api/try", json={"bonus": BONUS, "form": "semantic"}).json()["id"]
    assert repo.claim_trial() is not None
    repo.mark_running_as_interrupted()
    tried = client.get(f"/api/try/{id}").json()
    assert tried["state"] == "finished" and not tried["result"]["ok"]
    assert client.post("/api/runs", json={"mode": "quick"}).status_code == 201


def test_unknown_trial(client: TestClient) -> None:
    assert client.get("/api/try/9").status_code == 404


def test_bonus_file_prefills_the_form(client: TestClient, settings: Settings) -> None:
    assert client.get("/api/project").json()["bonus"] is None
    file: Path = settings.project / "ragvex.toml"
    file.write_text('[bonus.semantic]\nsearch_args = "--method semantic"\n')
    view = client.get("/api/project").json()
    assert view["bonus"]["semantic"]["search_args"] == "--method semantic"


def test_bad_toml_is_reported_on_the_page(client: TestClient, settings: Settings) -> None:
    (settings.project / "ragvex.toml").write_text("[bonus")
    view = client.get("/api/project").json()
    assert view["bonus"] is None and "ragvex.toml" in view["bonus_problem"]


def test_deleted_storage_is_explained(client: TestClient, settings: Settings) -> None:
    shutil.rmtree(settings.database.parent)
    answer = client.get("/api/runs")
    assert answer.status_code == 503
    assert "make run" in answer.json()["detail"]
