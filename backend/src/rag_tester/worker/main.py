"""Takes queued rehearsals from the database and runs them, one at a time."""

import logging
import os
import shutil
import signal
import sys
import threading
import time
from pathlib import Path

from rag_tester.core.bonus import Tried
from rag_tester.core.disk import is_disk_full
from rag_tester.core.engine import Cancelled, run_rehearsal, run_trial
from rag_tester.core.models import Event
from rag_tester.core.workspace import ProjectError
from rag_tester.store.repo import Repo
from rag_tester.store.reports import save_report

POLL_S = 0.5
OUTPUT_EVERY_S = 0.5
OUTPUT_CHARS = 4000

log = logging.getLogger("rag_tester.worker")


class _Recorder:
    """Stores events; joins live output so that the database stays small and quick."""

    def __init__(self, repo: Repo, run_id: int) -> None:
        self._repo = repo
        self._run_id = run_id
        self._text = ""
        self._sent_at = 0.0

    def __call__(self, event: Event) -> None:
        if event.kind == "output" and "text" in event.payload:
            self._text = (self._text + str(event.payload["text"]))[-OUTPUT_CHARS:]
            if time.monotonic() - self._sent_at >= OUTPUT_EVERY_S:
                self._flush()
            return
        self._flush()
        self._repo.add_event(self._run_id, event)

    def _flush(self) -> None:
        if self._text:
            self._repo.add_event(self._run_id, Event(kind="output", payload={"text": self._text}))
            self._text = ""
        self._sent_at = time.monotonic()


def _watch_for_cancel(
    repo: Repo, run_id: int, cancel: threading.Event, stop: threading.Event
) -> None:
    while not stop.wait(POLL_S):
        if repo.cancel_requested(run_id):
            cancel.set()
            return


def work_once(repo: Repo, reports: Path | None = None) -> bool:
    """Run the queued rehearsal or bonus command, if there is one."""
    run = repo.claim_next()
    if run is None:
        return _try_once(repo)
    cancel, stop = threading.Event(), threading.Event()
    watcher = threading.Thread(target=_watch_for_cancel, args=(repo, run.id, cancel, stop))
    watcher.start()
    try:
        done = repo.finished_sections(run.id)
        verdict = run_rehearsal(run.config, _Recorder(repo, run.id), cancel, done)
    except Cancelled:
        repo.cancelled(run.id)
    except ProjectError as error:
        repo.interrupt(run.id, str(error))
    except Exception as error:
        log.exception("Run %s stopped", run.id)
        if is_disk_full(error):
            repo.interrupt(run.id, _make_space(run.config.work_dir))
        else:
            repo.interrupt(run.id, f"The tester had a problem: {error}")
    else:
        repo.finish(run.id, verdict)
        if reports is not None:
            _save(repo, run.id, reports)
    finally:
        stop.set()
        watcher.join()
        # Continue makes a new copy, so this one only takes up space.
        shutil.rmtree(run.config.work_dir, ignore_errors=True)
    return True


def _save(repo: Repo, run_id: int, reports: Path) -> None:
    """The result is already in the database, so a problem here must not stop anything."""
    try:
        save_report(repo, run_id, reports)
    except OSError as error:
        log.warning("The report could not be saved: %s", error)


def _make_space(work_dir: Path) -> str:
    """Delete the project's copy, which Continue makes again, and say what happened."""
    free = shutil.disk_usage(work_dir).free if work_dir.exists() else 0
    shutil.rmtree(work_dir, ignore_errors=True)
    return f"The disk is full, only {free / 1e9:.1f} GB were free. Free some space, then continue."


def _try_once(repo: Repo) -> bool:
    trial = repo.claim_trial()
    if trial is None:
        return False
    try:
        result = run_trial(trial.config, trial.form)
    except Exception as error:
        log.exception("Trial %s stopped", trial.id)
        result = Tried(ok=False, problem=f"The tester had a problem: {error}")
    repo.finish_trial(trial.id, result)
    return True


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    for stop in (signal.SIGTERM, signal.SIGINT):
        signal.signal(stop, lambda *_: sys.exit(0))
    repo = Repo.open(Path(os.environ["TESTER_DATABASE"]))
    reports = Path(os.environ["TESTER_REPORTS"]) if "TESTER_REPORTS" in os.environ else None
    repo.mark_running_as_interrupted()
    log.info("Waiting for rehearsals")
    while True:
        if not work_once(repo, reports):
            time.sleep(POLL_S)


if __name__ == "__main__":
    main()
