import shutil
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from rag_tester.api.main import Settings, create_app
from rag_tester.core.engine import SECTIONS
from rag_tester.core.models import Event, Mode, Section, Verdict
from rag_tester.store.repo import Repo


def test_project_is_described(client: TestClient, settings: Settings) -> None:
    (settings.project / "new.py").write_text("")
    body = client.get("/api/project").json()
    assert body["name"] == "my-rag" and body["problem"] is None
    assert len(body["commit"]) == 40 and body["committed_at"]
    assert body["uncommitted"] == ["new.py"]
    assert body["files"]["corpus"] and not body["files"]["moulinette"]
    assert body["free_bytes"] > 0 and body["needed_bytes"] == 1
    assert body["load"] >= 0


def test_unusable_project_is_explained(client: TestClient, settings: Settings) -> None:
    shutil.rmtree(settings.project / ".git")
    body = client.get("/api/project").json()
    assert "commit" in body["problem"]
    assert client.post("/api/runs", json={"mode": "quick"}).status_code == 422


def test_start_uses_the_given_seed(client: TestClient, repo: Repo) -> None:
    started = client.post("/api/runs", json={"mode": "full", "seed": 8841})
    assert started.status_code == 201
    run = repo.get_run(started.json()["id"])
    assert (run.config.seed, run.config.mode) == (8841, Mode.FULL)


def test_seed_is_made_up_when_missing(client: TestClient) -> None:
    run_id = client.post("/api/runs", json={"mode": "quick"}).json()["id"]
    assert 0 <= client.get(f"/api/runs/{run_id}").json()["seed"] <= 999_999


def test_only_sections_that_exist_are_planned(client: TestClient) -> None:
    run_id = client.post("/api/runs", json={"mode": "full"}).json()["id"]
    planned = client.get(f"/api/runs/{run_id}").json()["planned_sections"]
    assert planned == [section.value for section in Section if section in SECTIONS]


@pytest.mark.parametrize(
    "body", [{}, {"mode": "slow"}, {"mode": "full", "seed": -1}, {"mode": "full", "sections": []}]
)
def test_bad_requests(client: TestClient, body: dict[str, object]) -> None:
    assert client.post("/api/runs", json=body).status_code == 422


def test_second_run_is_refused(client: TestClient) -> None:
    client.post("/api/runs", json={"mode": "quick"})
    refused = client.post("/api/runs", json={"mode": "quick"})
    assert refused.status_code == 409 and refused.json()["detail"]


def test_low_disk_blocks_the_start(settings: Settings) -> None:
    low = settings.model_copy(update={"needed_bytes": 10**18})
    with TestClient(create_app(low), base_url="http://localhost:4242") as client:
        refused = client.post("/api/runs", json={"mode": "quick"})
    assert refused.status_code == 507 and "GB" in refused.json()["detail"]


def test_run_shows_sections_and_checks(client: TestClient, repo: Repo) -> None:
    run_id = client.post("/api/runs", json={"mode": "quick"}).json()["id"]
    repo.claim_next()
    repo.add_event(run_id, Event(kind="section", payload={"section": "setup", "state": "running"}))
    check = {"id": "setup.files", "section": "setup", "title": "Files", "status": "pass"}
    repo.add_event(run_id, Event(kind="check", payload={**check}))
    repo.finish(run_id, Verdict.READY)
    body = client.get(f"/api/runs/{run_id}").json()
    assert body["state"] == "finished" and body["verdict"] == "ready"
    assert body["sections"][0]["section"] == "setup"
    assert body["checks"][0]["title"] == "Files"
    assert "setup" in body["planned_sections"]
    assert [run["id"] for run in client.get("/api/runs").json()] == [run_id]


def test_cancel_and_continue_follow_the_state(client: TestClient, repo: Repo) -> None:
    run_id = client.post("/api/runs", json={"mode": "quick"}).json()["id"]
    assert client.post(f"/api/runs/{run_id}/continue").status_code == 409
    repo.claim_next()
    repo.mark_running_as_interrupted()
    assert client.post(f"/api/runs/{run_id}/continue").status_code == 202
    assert client.post(f"/api/runs/{run_id}/cancel").status_code == 202
    assert client.post(f"/api/runs/{run_id}/cancel").status_code == 409


def test_unknown_run(client: TestClient) -> None:
    assert client.get("/api/runs/99").status_code == 404
    assert client.get("/api/runs/99/events").status_code == 404


def test_other_websites_cannot_start_runs(client: TestClient) -> None:
    refused = client.post(
        "/api/runs", json={"mode": "quick"}, headers={"Origin": "http://evil.test"}
    )
    assert refused.status_code == 403
    allowed = client.post(
        "/api/runs", json={"mode": "quick"}, headers={"Origin": "http://localhost:4242"}
    )
    assert allowed.status_code == 201


def test_unknown_host_is_refused(client: TestClient) -> None:
    assert client.get("/api/project", headers={"Host": "evil.test"}).status_code == 400


def test_page_is_served_for_its_own_addresses(client: TestClient) -> None:
    for path in ("/", "/runs/3", "/runs/3/report"):
        assert "Rehearsal" in client.get(path).text
    assert client.get("/api/nothing").status_code == 404
    assert "Rehearsal" in client.get("/../../etc/passwd").text


def test_times_say_that_they_are_utc(client: TestClient) -> None:
    """Without it the browser reads them as local time."""
    run_id = client.post("/api/runs", json={"mode": "quick"}).json()["id"]
    created = datetime.fromisoformat(client.get(f"/api/runs/{run_id}").json()["created_at"])
    assert created.utcoffset() == timedelta(0)


def test_only_the_sections_of_the_mode_are_planned(client: TestClient) -> None:
    body = {"mode": "quick", "sections": ["edge"]}
    run = client.get(f"/api/runs/{client.post('/api/runs', json=body).json()['id']}").json()
    assert run["planned_sections"] == ["setup", "edge"]
    assert run["expected_s"]["edge"] > 0


def test_nothing_to_run_is_refused(client: TestClient) -> None:
    body = {"mode": "quick", "sections": ["bonus"]}
    assert client.post("/api/runs", json=body).status_code == 422


def test_compare_two_runs(client: TestClient, repo: Repo) -> None:
    ids = []
    for _ in range(2):
        ids.append(client.post("/api/runs", json={"mode": "quick"}).json()["id"])
        repo.claim_next()
        repo.finish(ids[-1], Verdict.READY)
    body = client.get(f"/api/compare?a={ids[0]}&b={ids[1]}").json()
    assert (body["a"]["id"], body["b"]["id"]) == (ids[0], ids[1])
    assert body["changes"]["unchanged"] == 0
    assert client.get("/api/compare?a=1&b=99").status_code == 404


def test_list_and_comparison_carry_the_main_numbers(client: TestClient, repo: Repo) -> None:
    run_id = client.post("/api/runs", json={"mode": "quick"}).json()["id"]
    repo.claim_next()
    recall = {"id": "public.recall_docs", "section": "public", "title": "Docs", "status": "pass"}
    facts = {"id": "planted.exact", "section": "planted", "title": "Facts", "status": "pass"}
    other = {"id": "setup.files", "section": "setup", "title": "Files", "status": "pass"}
    details = {"recall": {"5": 0.83}, "bar": 0.8, "misses": ["long"]}
    repo.add_event(run_id, Event(kind="check", payload={**recall, "details": details}))
    found = {"facts": [{"state": "found", "text": "long"}]}
    repo.add_event(run_id, Event(kind="check", payload={**facts, "output": "x", "details": found}))
    repo.add_event(run_id, Event(kind="check", payload={**other}))
    repo.finish(run_id, Verdict.READY)
    listed = client.get("/api/runs").json()[0]["numbers"]
    assert [number["id"] for number in listed] == ["public.recall_docs", "planted.exact"]
    assert listed[0]["details"] == {"recall": {"5": 0.83}, "bar": 0.8}
    assert listed[1]["details"] == {"facts": [{"state": "found"}]} and listed[1]["output"] == ""
    body = client.get(f"/api/compare?a={run_id}&b={run_id}").json()
    assert body["a"]["numbers"] == listed == body["b"]["numbers"]
    assert [number["id"] for number in body["changes"]["numbers"]] == [
        "public.recall_docs",
        "planted.exact",
    ]
