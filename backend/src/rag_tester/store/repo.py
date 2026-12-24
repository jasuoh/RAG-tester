"""Stores runs, results and events in one SQLite file shared by app and worker."""

import fcntl
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any
from uuid import uuid4

from alembic import command
from alembic.config import Config
from pydantic import BaseModel
from sqlalchemy import Engine, create_engine, delete, event, select, update
from sqlalchemy.orm import Session

from rag_tester.core.bonus import Form, Tried
from rag_tester.core.context import RunConfig
from rag_tester.core.models import CheckResult, Event, Section, Verdict
from rag_tester.store.tables import CheckRow, EventRow, RunRow, SectionRow, TrialRow

STOPPED = "The tester was stopped before the end, for example by a logout."


class RunState(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    FINISHED = "finished"
    CANCELLED = "cancelled"
    INTERRUPTED = "interrupted"


ACTIVE = (RunState.QUEUED, RunState.RUNNING)


class StorageGone(Exception):
    """The database file was deleted or replaced while it was in use."""

    def __init__(self) -> None:
        super().__init__(
            "The storage of the tester was deleted, for example because goinfre was cleaned. "
            "Run make run again. Finished rehearsals come back from reports/."
        )


class StateError(Exception):
    """The run's state does not allow this."""


class Run(BaseModel):
    id: int
    state: RunState
    config: RunConfig
    commit: str | None
    verdict: Verdict | None
    reason: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class SectionState(BaseModel):
    section: Section
    state: str
    started_at: datetime
    finished_at: datetime | None


class Trial(BaseModel):
    """One bonus command tried from the start page."""

    id: int
    state: str
    form: Form
    config: RunConfig
    result: Tried | None


class StoredEvent(Event):
    id: int


def _kind(config: RunConfig) -> tuple[object, ...]:
    """Runs of one kind take about the same time. In Docker all projects have one path."""
    return config.project, config.project_name, config.mode


def _now() -> datetime:
    return datetime.now(UTC)


def _identity(path: Path) -> str | None:
    """Read the name of this storage, or None if the database is gone.

    File numbers would be simpler, but Docker on a Mac may change them.
    """
    try:
        return path.with_suffix(".id").read_text() if path.exists() else None
    except OSError:
        return None


def _connect(path: Path) -> Engine:
    if _identity(path) is None:
        path.with_suffix(".id").write_text(uuid4().hex)
    path.touch()
    opened = _identity(path)
    engine = create_engine(f"sqlite:///{path}", connect_args={"timeout": 30})

    @event.listens_for(engine, "connect")
    def configure(connection: Any, _record: object) -> None:
        # Let the "begin" listener decide how transactions start.
        connection.isolation_level = None
        connection.execute("PRAGMA journal_mode=DELETE")
        connection.execute("PRAGMA foreign_keys=ON")

    @event.listens_for(engine, "begin")
    def begin(connection: Any) -> None:
        # SQLite would go on with the deleted file and nobody would notice.
        if _identity(path) != opened:
            raise StorageGone
        # Taking the write lock at once avoids deadlocks between app and worker.
        connection.exec_driver_sql("BEGIN IMMEDIATE")

    return engine


class Repo:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    @classmethod
    def open(cls, path: Path) -> "Repo":
        """Open the database, creating or upgrading it first."""
        path.parent.mkdir(parents=True, exist_ok=True)
        engine = _connect(path)
        config = Config()
        config.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
        with path.with_suffix(".lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with engine.begin() as connection:
                config.attributes["connection"] = connection
                command.upgrade(config, "head")
        return cls(engine)

    @contextmanager
    def _session(self) -> Iterator[Session]:
        with Session(self._engine) as session, session.begin():
            yield session

    @staticmethod
    def _row(session: Session, run_id: int) -> RunRow:
        row = session.get(RunRow, run_id)
        if row is None:
            raise KeyError(run_id)
        return row

    @staticmethod
    def _run(row: RunRow) -> Run:
        return Run.model_validate(row, from_attributes=True)

    @staticmethod
    def _require_idle(session: Session) -> None:
        if session.scalar(select(RunRow.id).where(RunRow.state.in_(ACTIVE)).limit(1)) is not None:
            raise StateError("Another rehearsal is still running.")

    def create_run(self, config: RunConfig) -> int:
        """Queue a run. Raises StateError while another one is queued or running."""
        with self._session() as session:
            self._require_idle(session)
            row = RunRow(
                state=RunState.QUEUED, config=config.model_dump(mode="json"), created_at=_now()
            )
            session.add(row)
            session.flush()
            return row.id

    def get_run(self, run_id: int) -> Run:
        with self._session() as session:
            return self._run(self._row(session, run_id))

    def list_runs(self) -> list[Run]:
        """Return all runs, newest first."""
        with self._session() as session:
            return [self._run(r) for r in session.scalars(select(RunRow).order_by(-RunRow.id))]

    def claim_next(self) -> Run | None:
        """Take the queued run, unless one is already running."""
        with self._session() as session:
            if session.scalar(select(RunRow.id).where(RunRow.state == RunState.RUNNING)):
                return None
            row = session.scalar(
                select(RunRow).where(RunRow.state == RunState.QUEUED).order_by(RunRow.id).limit(1)
            )
            if row is None:
                return None
            row.state = RunState.RUNNING
            row.started_at = row.started_at or _now()
            self._announce(session, row)
            session.flush()
            return self._run(row)

    @staticmethod
    def _announce(session: Session, row: RunRow) -> None:
        payload = {"state": str(row.state), "verdict": row.verdict, "reason": row.reason}
        session.add(EventRow(run_id=row.id, kind="state", payload=payload))

    def _close(
        self, session: Session, row: RunRow, state: RunState, reason: str | None = None
    ) -> None:
        row.state = state
        row.reason = reason
        row.cancel_requested = False
        row.finished_at = _now()
        self._announce(session, row)
        # Live output is only for watching; each result keeps its own output.
        session.execute(
            delete(EventRow).where(EventRow.run_id == row.id, EventRow.kind == "output")
        )

    def finish(self, run_id: int, verdict: Verdict) -> None:
        with self._session() as session:
            row = self._row(session, run_id)
            row.verdict = verdict
            self._close(session, row, RunState.FINISHED)

    def cancelled(self, run_id: int) -> None:
        with self._session() as session:
            self._close(session, self._row(session, run_id), RunState.CANCELLED)

    def interrupt(self, run_id: int, reason: str) -> None:
        with self._session() as session:
            self._close(session, self._row(session, run_id), RunState.INTERRUPTED, reason)

    def mark_running_as_interrupted(self) -> None:
        """Clean up after a worker that was killed. Call when a worker starts."""
        with self._session() as session:
            for row in session.scalars(select(RunRow).where(RunRow.state == RunState.RUNNING)):
                state = RunState.CANCELLED if row.cancel_requested else RunState.INTERRUPTED
                self._close(session, row, state, None if row.cancel_requested else STOPPED)
            stopped = Tried(ok=False, problem=STOPPED).model_dump()
            session.execute(
                update(TrialRow)
                .where(TrialRow.state == RunState.RUNNING)
                .values(state=RunState.FINISHED, result=stopped)
            )

    def request_cancel(self, run_id: int) -> None:
        with self._session() as session:
            row = self._row(session, run_id)
            if row.state == RunState.QUEUED:
                self._close(session, row, RunState.CANCELLED)
            elif row.state == RunState.RUNNING:
                row.cancel_requested = True
            else:
                raise StateError("This rehearsal is not running.")

    def cancel_requested(self, run_id: int) -> bool:
        with self._session() as session:
            return self._row(session, run_id).cancel_requested

    def requeue(self, run_id: int) -> None:
        """Queue an interrupted run again, keeping only its finished sections."""
        with self._session() as session:
            row = self._row(session, run_id)
            if row.state != RunState.INTERRUPTED:
                raise StateError("Only an interrupted rehearsal can be continued.")
            self._require_idle(session)
            unfinished = select(SectionRow.section).where(
                SectionRow.run_id == run_id, SectionRow.state != "finished"
            )
            session.execute(
                delete(CheckRow).where(CheckRow.run_id == run_id, CheckRow.section.in_(unfinished))
            )
            session.execute(
                delete(SectionRow).where(
                    SectionRow.run_id == run_id, SectionRow.state != "finished"
                )
            )
            row.state = RunState.QUEUED
            row.reason = None
            row.finished_at = None
            self._announce(session, row)

    def add_event(self, run_id: int, item: Event) -> int:
        """Store an event together with the result or section state it announces."""
        with self._session() as session:
            if item.kind == "check":
                result = CheckResult.model_validate(item.payload)
                session.add(CheckRow(run_id=run_id, section=result.section, payload=item.payload))
                if result.id == "setup.project":
                    commit = result.details.get("commit")
                    session.execute(update(RunRow).where(RunRow.id == run_id).values(commit=commit))
            elif item.kind == "section":
                state = str(item.payload["state"])
                key = (run_id, str(item.payload["section"]))
                row = session.get(SectionRow, key)
                if row is None:
                    row = SectionRow(run_id=run_id, section=key[1], started_at=_now())
                    session.add(row)
                row.state = state
                row.finished_at = _now() if state == "finished" else None
            stored = EventRow(run_id=run_id, kind=item.kind, payload=item.payload)
            session.add(stored)
            session.flush()
            return stored.id

    def events_after(self, run_id: int, event_id: int, limit: int = 500) -> list[StoredEvent]:
        with self._session() as session:
            rows = session.scalars(
                select(EventRow)
                .where(EventRow.run_id == run_id, EventRow.id > event_id)
                .order_by(EventRow.id)
                .limit(limit)
            )
            return [StoredEvent.model_validate(row, from_attributes=True) for row in rows]

    def checks(self, run_id: int) -> list[CheckResult]:
        with self._session() as session:
            rows = session.scalars(
                select(CheckRow).where(CheckRow.run_id == run_id).order_by(CheckRow.id)
            )
            return [CheckResult.model_validate(row.payload) for row in rows]

    def checks_of_all_runs(self, ids: Sequence[str]) -> dict[int, list[CheckResult]]:
        """Return only the checks with these ids, by run."""
        found: dict[int, list[CheckResult]] = {}
        with self._session() as session:
            wanted = CheckRow.payload["id"].as_string().in_(ids)
            for row in session.scalars(select(CheckRow).where(wanted).order_by(CheckRow.id)):
                found.setdefault(row.run_id, []).append(CheckResult.model_validate(row.payload))
        return found

    def sections(self, run_id: int) -> list[SectionState]:
        with self._session() as session:
            rows = session.scalars(select(SectionRow).where(SectionRow.run_id == run_id))
            found = [SectionState.model_validate(row, from_attributes=True) for row in rows]
        order = list(Section)
        return sorted(found, key=lambda item: order.index(item.section))

    def finished_sections(self, run_id: int) -> dict[Section, list[CheckResult]]:
        """Return the results of all sections that ran to their end."""
        done: dict[Section, list[CheckResult]] = {
            item.section: [] for item in self.sections(run_id) if item.state == "finished"
        }
        for result in self.checks(run_id):
            if result.section in done:
                done[result.section].append(result)
        return done

    def import_run(self, run: Run, sections: list[SectionState], checks: list[CheckResult]) -> bool:
        """Add a run from a report, keeping its number if that is free.

        Returns False if the run is already here.
        """
        with self._session() as session:
            same = select(RunRow.id).where(RunRow.created_at == run.created_at)
            if session.scalar(same.limit(1)) is not None:
                return False
            values = run.model_dump(exclude={"id", "config"})
            row = RunRow(**values, config=run.config.model_dump(mode="json"))
            if session.get(RunRow, run.id) is None:
                row.id = run.id
            session.add(row)
            session.flush()
            for item in sections:
                session.add(SectionRow(run_id=row.id, **item.model_dump()))
            for result in checks:
                payload = result.model_dump(mode="json")
                session.add(CheckRow(run_id=row.id, section=result.section, payload=payload))
            return True

    def last_durations(self, config: RunConfig) -> dict[Section, float]:
        """Return how long each section took in the project's last finished run of a mode."""
        for run in self.list_runs():
            if _kind(run.config) != _kind(config) or run.state != RunState.FINISHED:
                continue
            skipped = {r.section for r in self.checks(run.id) if r.id.endswith(".not_run")}
            return {
                item.section: (item.finished_at - item.started_at).total_seconds()
                for item in self.sections(run.id)
                if item.finished_at and item.section not in skipped
            }
        return {}

    def create_trial(self, config: RunConfig, form: Form) -> int:
        """Queue a bonus command. Raises StateError while a rehearsal is queued or running."""
        with self._session() as session:
            self._require_idle(session)
            values = config.model_dump(mode="json")
            row = TrialRow(state=RunState.QUEUED, form=form, config=values)
            session.add(row)
            session.flush()
            return row.id

    def get_trial(self, trial_id: int) -> Trial:
        with self._session() as session:
            row = session.get(TrialRow, trial_id)
            if row is None:
                raise KeyError(trial_id)
            return Trial.model_validate(row, from_attributes=True)

    def claim_trial(self) -> Trial | None:
        """Take the oldest queued trial."""
        with self._session() as session:
            row = session.scalar(
                select(TrialRow)
                .where(TrialRow.state == RunState.QUEUED)
                .order_by(TrialRow.id)
                .limit(1)
            )
            if row is None:
                return None
            row.state = RunState.RUNNING
            session.flush()
            return Trial.model_validate(row, from_attributes=True)

    def finish_trial(self, trial_id: int, result: Tried) -> None:
        with self._session() as session:
            session.execute(
                update(TrialRow)
                .where(TrialRow.id == trial_id)
                .values(state=RunState.FINISHED, result=result.model_dump())
            )
