"""Runs prepare.sh with a fake docker command and fake folders."""

import json
import os
import re
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "prepare.sh"
Prepare = Callable[..., subprocess.CompletedProcess[str]]


@pytest.fixture
def home(tmp_path: Path) -> Path:
    home = tmp_path / "home"
    (home / "rag").mkdir(parents=True)
    return home


@pytest.fixture
def goinfre(tmp_path: Path) -> Path:
    folder = tmp_path / "goinfre" / "jdoe"
    folder.mkdir(parents=True)
    return folder


@pytest.fixture
def prepare(tmp_path: Path, home: Path) -> Prepare:
    repo = tmp_path / "repo"
    (repo / "docker").mkdir(parents=True)
    script = repo / "docker" / "prepare.sh"
    script.write_text(SCRIPT.read_text())
    tools = tmp_path / "bin"
    tools.mkdir()
    docker = tools / "docker"
    docker.write_text('#!/bin/sh\n[ -z "$FAKE_ROOT" ] && exit 1\necho "$FAKE_ROOT|$FAKE_OPTIONS"\n')
    docker.chmod(0o755)

    def run(
        docker_root: str = "/var/lib/docker", rootless: bool = False, **variables: str
    ) -> subprocess.CompletedProcess[str]:
        options = "[name=seccomp name=rootless]" if rootless else "[name=seccomp]"
        env = {
            "PATH": f"{tools}:{os.environ['PATH']}",
            "HOME": str(home),
            "USER": "jdoe",
            "GOINFRE": str(tmp_path / "goinfre"),
            "FAKE_ROOT": docker_root,
            "FAKE_OPTIONS": options,
        }
        return subprocess.run(
            ["bash", str(script)], env=env | variables, capture_output=True, text=True, check=False
        )

    return run


def saved(tmp_path: Path) -> dict[str, str]:
    lines = (tmp_path / "repo" / ".env").read_text().splitlines()
    pairs = (line.split("=", 1) for line in lines if not line.startswith("#"))
    return {key: value.strip("'") for key, value in pairs}


def mounts(tmp_path: Path) -> dict[str, str]:
    text = (tmp_path / "repo" / ".links.yaml").read_text()
    worker = text.split("worker:")[-1]
    entries = re.findall(r'source: (".*")\n\s+target: (".*")\n\s+read_only: true', worker)
    return {json.loads(target): json.loads(source) for source, target in entries}


def test_storage_order(prepare: Prepare, tmp_path: Path, home: Path, goinfre: Path) -> None:
    project = str(home / "rag")
    own = tmp_path / "own disk"
    assert prepare(PROJECT=project, STORAGE_DIR=str(own)).returncode == 0
    assert saved(tmp_path)["STORAGE_DIR"] == str(own)
    assert own.is_dir()

    (tmp_path / "repo" / ".env").unlink()
    prepare(PROJECT=project)
    assert saved(tmp_path)["STORAGE_DIR"] == str(goinfre / "rag-tester")

    shutil.rmtree(goinfre)
    (home / "goinfre").mkdir()
    prepare(PROJECT=project)
    assert saved(tmp_path)["STORAGE_DIR"] == str(home / "goinfre" / "rag-tester")

    shutil.rmtree(home / "goinfre")
    result = prepare(PROJECT=project)
    assert saved(tmp_path)["STORAGE_DIR"] == str(home / ".cache" / "rag-tester")
    assert "goinfre was not found" in result.stdout


def test_chosen_storage_is_remembered(prepare: Prepare, tmp_path: Path, home: Path) -> None:
    prepare(PROJECT=str(home / "rag"), STORAGE_DIR=str(tmp_path / "own"))
    prepare()
    assert saved(tmp_path)["STORAGE_DIR"] == str(tmp_path / "own")


@pytest.mark.parametrize(("rootless", "uid"), [(True, "0"), (False, str(os.getuid()))])
def test_user_of_the_containers(
    prepare: Prepare, tmp_path: Path, home: Path, rootless: bool, uid: str
) -> None:
    prepare(PROJECT=str(home / "rag"), rootless=rootless)
    assert saved(tmp_path)["RUN_UID"] == uid


def test_docker_folder_in_home_stops(prepare: Prepare, home: Path, goinfre: Path) -> None:
    folder = str(home / ".local/share/docker")
    result = prepare(PROJECT=str(home / "rag"), docker_root=folder, rootless=True)
    assert result.returncode != 0
    assert "data-root" in result.stdout
    assert str(goinfre) in result.stdout


def test_docker_folder_in_home_is_fine_without_goinfre(prepare: Prepare, home: Path) -> None:
    result = prepare(PROJECT=str(home / "rag"), docker_root=str(home / "docker"), rootless=True)
    assert result.returncode == 0


def test_docker_folder_on_linked_goinfre_is_fine(
    prepare: Prepare, home: Path, goinfre: Path
) -> None:
    (home / "goinfre").symlink_to(goinfre)
    result = prepare(PROJECT=str(home / "rag"), docker_root=str(home / "goinfre/docker"))
    assert result.returncode == 0


def test_linked_data_is_mounted(prepare: Prepare, tmp_path: Path, home: Path) -> None:
    target = tmp_path / "far away" / "data"
    target.mkdir(parents=True)
    (home / "rag/data").symlink_to(target)
    (home / "beside").mkdir()
    (home / "rag/raw").symlink_to("../beside")
    (home / "rag/src").mkdir()
    (home / "rag/again").symlink_to("src")
    prepare(PROJECT=str(home / "rag"))
    assert mounts(tmp_path) == {
        str(target): str(target),
        # Inside the container the project is /student/project.
        "/student/beside": str(home / "beside"),
    }


def test_links_never_cover_the_containers_own_folders(
    prepare: Prepare, tmp_path: Path, home: Path
) -> None:
    (home / "rag/python").symlink_to("/usr/bin/env")
    (home / "rag/root").symlink_to("/")
    (home / "rag/etc").symlink_to("../../etc")
    result = prepare(PROJECT=str(home / "rag"))
    assert result.returncode == 0
    assert mounts(tmp_path) == {}


def test_old_links_are_forgotten(prepare: Prepare, tmp_path: Path, home: Path) -> None:
    (tmp_path / "data").mkdir()
    (home / "rag/data").symlink_to(tmp_path / "data")
    prepare(PROJECT=str(home / "rag"))
    (home / "rag/data").unlink()
    prepare()
    assert mounts(tmp_path) == {}


def test_broken_link_is_reported_not_fatal(prepare: Prepare, home: Path) -> None:
    (home / "rag/data").symlink_to("/goinfre/gone/data")
    result = prepare(PROJECT=str(home / "rag"))
    assert result.returncode == 0
    assert "data points to /goinfre/gone/data, which does not exist" in result.stdout


def test_project_path_with_spaces(prepare: Prepare, tmp_path: Path, home: Path) -> None:
    project = home / "mein Projekt é $HOME"
    project.mkdir()
    prepare(PROJECT=str(project))
    assert saved(tmp_path)["PROJECT"] == str(project)
    assert saved(tmp_path)["PROJECT_NAME"] == project.name
    assert prepare().returncode == 0
    assert saved(tmp_path)["PROJECT"] == str(project)


def test_quote_in_path_is_refused(prepare: Prepare, home: Path) -> None:
    (home / "it's").mkdir()
    result = prepare(PROJECT=str(home / "it's"))
    assert result.returncode != 0
    assert "quotation mark" in result.stdout


def test_tilde_works_in_every_shell(prepare: Prepare, tmp_path: Path, home: Path) -> None:
    prepare(PROJECT="~/rag")
    assert saved(tmp_path)["PROJECT"] == str(home / "rag")


def test_missing_project_explains_usage(prepare: Prepare, home: Path) -> None:
    for result in (prepare(), prepare(PROJECT=str(home / "nothing"))):
        assert result.returncode != 0
        assert "make run PROJECT=" in result.stdout


def test_project_and_data_are_remembered(prepare: Prepare, tmp_path: Path, home: Path) -> None:
    (home / "files").mkdir()
    prepare(PROJECT=str(home / "rag"), DATA=str(home / "files"))
    assert prepare().returncode == 0
    assert saved(tmp_path)["PROJECT"] == str(home / "rag")
    assert saved(tmp_path)["DATA"] == str(home / "files")


def test_without_data_an_empty_folder_is_used(prepare: Prepare, tmp_path: Path, home: Path) -> None:
    prepare(PROJECT=str(home / "rag"))
    assert list(Path(saved(tmp_path)["DATA"]).iterdir()) == []


def test_wiped_goinfre_is_no_problem(prepare: Prepare, home: Path, goinfre: Path) -> None:
    prepare(PROJECT=str(home / "rag"))
    shutil.rmtree(goinfre)
    assert prepare().returncode == 0


def test_docker_not_running(prepare: Prepare, home: Path) -> None:
    result = prepare(PROJECT=str(home / "rag"), docker_root="")
    assert result.returncode != 0
    assert "Docker is not running" in result.stdout
