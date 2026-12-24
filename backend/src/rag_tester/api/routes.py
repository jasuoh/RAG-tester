"""Starts, shows and stops rehearsals."""

import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

from fastapi import APIRouter, Header, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from rag_tester.api.events import stream_events
from rag_tester.core.bonus import BonusConfig, BonusError, Form, Tried, load_bonus
from rag_tester.core.context import RunConfig
from rag_tester.core.corpus import DataFiles, find_data
from rag_tester.core.engine import CHANGED, plan_sections
from rag_tester.core.estimate import expected_seconds
from rag_tester.core.models import CheckResult, Mode, Section, Verdict
from rag_tester.core.seeds import new_seed
from rag_tester.core.workspace import ProjectError, describe_project
from rag_tester.store.repo import Repo, Run, RunState, SectionState, StateError

if TYPE_CHECKING:
    from rag_tester.api.main import Settings

GONE = "This rehearsal is not stored here. 42 PCs are cleaned now and then. Start a new one."


class ProjectView(BaseModel):
    name: str
    problem: str | None = None
    commit: str | None = None
    committed_at: datetime | None = None
    uncommitted: list[str] = Field(default_factory=list)
    files: dict[str, bool]
    free_bytes: int
    needed_bytes: int
    load: float = Field(description="Average load per processor; above 1 the PC is busy.")
    bonus: BonusConfig | None = Field(default=None, description="From rag-tester.toml.")
    bonus_problem: str | None = None


class StartTry(BaseModel):
    bonus: BonusConfig
    form: Form


class TryView(BaseModel):
    state: RunState
    result: Tried | None


class StartRun(BaseModel):
    mode: Mode
    seed: int | None = Field(default=None, ge=0, le=999_999)
    sections: list[Section] | None = Field(default=None, min_length=1)
    bonus: BonusConfig = Field(default_factory=BonusConfig)


class Started(BaseModel):
    id: int


class RunSummary(BaseModel):
    id: int
    state: RunState
    verdict: Verdict | None
    reason: str | None
    mode: Mode
    seed: int
    commit: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class RunView(RunSummary):
    planned_sections: list[Section]
    sections: list[SectionState]
    checks: list[CheckResult]
    expected_s: dict[Section, float] = Field(description="How long each section should take.")


def _summary(run: Run) -> RunSummary:
    config = run.config
    fields = run.model_dump(exclude={"config"})
    return RunSummary(**fields, mode=config.mode, seed=config.seed)


def make_router(settings: "Settings", repo: Repo) -> APIRouter:
    router = APIRouter()
    scratch = settings.storage / "app"

    def free_bytes() -> int:
        settings.storage.mkdir(parents=True, exist_ok=True)
        return shutil.disk_usage(settings.storage).free

    def data_roots() -> list[Path]:
        roots = [settings.project, settings.data, settings.storage / "uploads"]
        return [root for root in roots if root is not None]

    def require_space() -> None:
        free, needed = free_bytes(), settings.needed_bytes
        if free < needed:
            raise HTTPException(
                status.HTTP_507_INSUFFICIENT_STORAGE,
                f"Only {free / 1e9:.1f} GB are free, but {needed / 1e9:.1f} GB are needed.",
            )

    def existing(run_id: int) -> Run:
        try:
            return repo.get_run(run_id)
        except KeyError:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND,
                GONE,
            ) from None

    def config_for(
        folder: str,
        bonus: BonusConfig,
        mode: Mode = Mode.FULL,
        seed: int | None = None,
        sections: list[Section] | None = None,
    ) -> RunConfig:
        return RunConfig(
            project=settings.project,
            data_roots=data_roots(),
            work_dir=settings.storage / folder,
            cache_dir=settings.storage / "cache",
            seed=new_seed() if seed is None else seed,
            mode=mode,
            sections=plan_sections(mode, sections),
            bonus=bonus,
        )

    @router.get("/project")
    def project() -> ProjectView:
        found = find_data(data_roots())
        view = ProjectView(
            name=settings.project_name,
            files={name: getattr(found, name) is not None for name in DataFiles.model_fields},
            free_bytes=free_bytes(),
            needed_bytes=settings.needed_bytes,
            load=os.getloadavg()[0] / (os.cpu_count() or 1),
        )
        try:
            view.bonus = load_bonus(settings.project)
        except BonusError as error:
            view.bonus_problem = str(error)
        try:
            info = describe_project(settings.project, scratch)
        except ProjectError as error:
            return view.model_copy(update={"problem": str(error)})
        return view.model_copy(update=info.model_dump())

    @router.post("/runs", status_code=status.HTTP_201_CREATED)
    def start(body: StartRun) -> Started:
        try:
            describe_project(settings.project, scratch)
        except ProjectError as error:
            raise HTTPException(422, str(error)) from None
        require_space()
        config = config_for("work", body.bonus, body.mode, body.seed, body.sections)
        if not config.sections:
            raise HTTPException(422, "A quick rehearsal has none of these sections.")
        try:
            return Started(id=repo.create_run(config))
        except StateError as error:
            raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None

    @router.get("/runs")
    def runs() -> list[RunSummary]:
        return [_summary(run) for run in repo.list_runs()]

    @router.get("/runs/{run_id}")
    def run(run_id: int) -> RunView:
        found = existing(run_id)
        config = found.config
        last = repo.last_durations(config.project, config.mode)
        return RunView(
            **_summary(found).model_dump(),
            planned_sections=config.sections,
            expected_s=expected_seconds(config.sections, config.mode, last),
            sections=repo.sections(run_id),
            checks=repo.checks(run_id),
        )

    @router.post("/runs/{run_id}/cancel", status_code=status.HTTP_202_ACCEPTED)
    def cancel(run_id: int) -> None:
        existing(run_id)
        try:
            repo.request_cancel(run_id)
        except StateError as error:
            raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None

    @router.post("/runs/{run_id}/continue", status_code=status.HTTP_202_ACCEPTED)
    def continue_run(run_id: int) -> None:
        found = existing(run_id)
        try:
            now = describe_project(settings.project, scratch).commit
        except ProjectError as error:
            raise HTTPException(422, str(error)) from None
        if found.commit is not None and found.commit != now:
            raise HTTPException(status.HTTP_409_CONFLICT, CHANGED)
        require_space()
        try:
            repo.requeue(run_id)
        except StateError as error:
            raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None

    @router.post("/try", status_code=status.HTTP_202_ACCEPTED)
    def try_bonus(body: StartTry) -> Started:
        try:
            return Started(id=repo.create_trial(config_for("try", body.bonus), body.form))
        except StateError as error:
            raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None

    @router.get("/try/{trial_id}")
    def tried(trial_id: int) -> TryView:
        try:
            return TryView.model_validate(repo.get_trial(trial_id), from_attributes=True)
        except KeyError:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "This command does not exist.") from None

    @router.get("/runs/{run_id}/events", response_class=StreamingResponse)
    def events(
        run_id: int,
        after: Annotated[int, Query(ge=0)] = 0,
        last_event_id: Annotated[int, Header(ge=0)] = 0,
    ) -> StreamingResponse:
        existing(run_id)
        return StreamingResponse(
            stream_events(repo, run_id, max(after, last_event_id)),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    return router
