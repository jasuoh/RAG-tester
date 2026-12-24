"""Keeps finished runs as small files, since goinfre may be wiped."""

import json
import logging
from pathlib import Path

from pydantic import BaseModel, ValidationError

from rag_tester.core.context import RunConfig
from rag_tester.core.models import CheckResult
from rag_tester.store.repo import Repo, Run, RunState, SectionState

VERSION = 1
# These differ between PCs and may name the student.
LOCAL = ("project", "data_roots", "work_dir", "cache_dir")

log = logging.getLogger("rag_tester.reports")


class _Report(BaseModel):
    run: Run
    sections: list[SectionState]
    checks: list[CheckResult]


def _hide_folders(text: str, config: RunConfig) -> str:
    """Remove the parts of paths that belong to this PC."""
    hidden = {
        f"{config.work_dir}/": "",
        f"{config.project}/": "",
        f"{config.cache_dir}/": "cache/",
        str(config.work_dir): "work",
        str(config.project): "project",
        str(Path.home()): "~",
    }
    for folder, shown in hidden.items():
        # Paths are inside JSON text, where some characters look different.
        text = text.replace(json.dumps(folder, ensure_ascii=False)[1:-1], shown)
    return text


def save_report(repo: Repo, run_id: int, folder: Path) -> Path:
    """Write one run to a file and return it."""
    run = repo.get_run(run_id)
    config = run.config
    shown = run.model_dump(mode="json", exclude={"config"})
    shown |= config.model_dump(mode="json", exclude=set(LOCAL))
    content = {
        "version": VERSION,
        "run": shown,
        "sections": [item.model_dump(mode="json") for item in repo.sections(run_id)],
        "checks": [item.model_dump(mode="json") for item in repo.checks(run_id)],
    }
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{run.created_at:%Y-%m-%d}-{config.seed}-{run_id}.json"
    partial = target.with_suffix(".partial")
    text = json.dumps(content, ensure_ascii=False, indent=1)
    partial.write_text(_hide_folders(text, config) + "\n", encoding="utf-8")
    partial.replace(target)
    return target


def load_reports(folder: Path, repo: Repo, local: RunConfig) -> int:
    """Add runs that the database does not know. Returns how many."""
    added = 0
    for file in sorted(folder.glob("*.json")):
        try:
            report = _read(file, local)
        except (OSError, ValueError, TypeError, KeyError) as error:
            log.warning("The report %s is ignored: %s", file.name, _short(error))
            continue
        if repo.import_run(report.run, report.sections, report.checks):
            added += 1
    return added


def _short(error: Exception) -> str:
    if isinstance(error, ValidationError):
        return error.errors()[0]["msg"]
    return str(error)


def _read(file: Path, local: RunConfig) -> _Report:
    content = json.loads(file.read_text(encoding="utf-8"))
    if content["version"] != VERSION:
        raise ValueError(f"unknown version {content['version']}")
    paths = local.model_dump(include=set(LOCAL))
    report = _Report.model_validate(
        {**content, "run": {**content["run"], "config": {**content["run"], **paths}}}
    )
    if report.run.state != RunState.FINISHED:
        raise ValueError("this run is not finished")
    return report
