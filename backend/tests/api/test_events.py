import json

from fastapi.testclient import TestClient

from rag_tester.core.models import Event, Verdict
from rag_tester.store.repo import Repo


def start(client: TestClient, repo: Repo) -> int:
    run_id: int = client.post("/api/runs", json={"mode": "quick"}).json()["id"]
    repo.claim_next()
    for section in ("setup", "index"):
        payload = {"section": section, "state": "running"}
        repo.add_event(run_id, Event(kind="section", payload={**payload}))
    return run_id


def read(text: str) -> list[dict[str, str]]:
    blocks = [block for block in text.split("\n\n") if block.strip()]
    return [dict(line.split(": ", 1) for line in block.split("\n")) for block in blocks]


def test_finished_run_is_replayed_and_the_stream_ends(client: TestClient, repo: Repo) -> None:
    run_id = start(client, repo)
    repo.finish(run_id, Verdict.READY)
    response = client.get(f"/api/runs/{run_id}/events")
    assert response.headers["content-type"].startswith("text/event-stream")
    events = read(response.text)
    assert [e["event"] for e in events] == ["state", "section", "section", "state", "end"]
    assert json.loads(events[1]["data"])["section"] == "setup"


def test_stream_resumes_after_the_last_seen_event(client: TestClient, repo: Repo) -> None:
    run_id = start(client, repo)
    repo.finish(run_id, Verdict.READY)
    events = read(client.get(f"/api/runs/{run_id}/events").text)
    resumed = client.get(f"/api/runs/{run_id}/events", headers={"Last-Event-ID": events[1]["id"]})
    assert read(resumed.text) == events[2:]


def test_stream_resumes_from_a_query_too(client: TestClient, repo: Repo) -> None:
    run_id = start(client, repo)
    repo.finish(run_id, Verdict.READY)
    events = read(client.get(f"/api/runs/{run_id}/events").text)
    resumed = client.get(f"/api/runs/{run_id}/events?after={events[1]['id']}")
    assert read(resumed.text) == events[2:]


def test_continued_run_streams_past_its_interruption(client: TestClient, repo: Repo) -> None:
    run_id = start(client, repo)
    repo.mark_running_as_interrupted()
    repo.requeue(run_id)
    repo.claim_next()
    repo.finish(run_id, Verdict.READY)
    states = [
        json.loads(e["data"])["state"]
        for e in read(client.get(f"/api/runs/{run_id}/events").text)
        if e["event"] == "state"
    ]
    assert states == ["running", "interrupted", "queued", "running", "finished"]
