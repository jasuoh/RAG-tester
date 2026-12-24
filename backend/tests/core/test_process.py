import os
import sys
import threading
import time
from pathlib import Path

import pytest

from rag_tester.core.process import OUTPUT_LIMIT, CommandResult, run_command, student_env


def run(code: str, cwd: Path, timeout_s: float = 20, **kwargs: object) -> CommandResult:
    return run_command([sys.executable, "-c", code], cwd, timeout_s, dict(os.environ), **kwargs)  # type: ignore[arg-type]


def test_output_and_exit_code(tmp_path: Path) -> None:
    result = run("import sys; print('out'); print('err', file=sys.stderr); sys.exit(3)", tmp_path)
    assert result.returncode == 3
    assert "out" in result.output and "err" in result.output
    assert result.clean


def test_timeout_kills_children(tmp_path: Path) -> None:
    code = (
        "import subprocess, time; p = subprocess.Popen(['sleep', '60']);"
        "open('pid', 'w').write(str(p.pid)); time.sleep(60)"
    )
    result = run(code, tmp_path, timeout_s=1)
    assert result.timed_out and not result.clean
    pid = int((tmp_path / "pid").read_text())
    time.sleep(0.2)
    state = Path(f"/proc/{pid}/stat")
    assert not state.exists() or state.read_text().split()[2] == "Z"


def test_background_child_does_not_block(tmp_path: Path) -> None:
    started = time.monotonic()
    run("import subprocess; subprocess.Popen(['sleep', '15'])", tmp_path)
    assert time.monotonic() - started < 5


def test_huge_output_keeps_both_ends(tmp_path: Path) -> None:
    code = "print('START'); [print('x' * 999) for _ in range(50_000)]; print('END')"
    result = run(code, tmp_path)
    assert len(result.output) <= OUTPUT_LIMIT
    assert result.output.startswith("START") and result.output.rstrip().endswith("END")


def test_traceback_in_the_cut_part_is_still_noticed(tmp_path: Path) -> None:
    code = (
        "f = lambda: [print('x' * 999) for _ in range(1000)];"
        "f(); print('Traceback (most recent call last):'); f(); raise SystemExit(1)"
    )
    assert run(code, tmp_path).traceback


def test_invalid_utf8_is_replaced(tmp_path: Path) -> None:
    result = run("import sys; sys.stdout.buffer.write(b'a\\xffb')", tmp_path)
    assert result.output == "a\ufffdb"


@pytest.mark.parametrize(
    ("code", "traceback", "crashed"),
    [
        ("raise ValueError('x')", True, False),
        ("print('Error: JSONDecodeError: line 1')", False, False),
        ("import os; os.kill(os.getpid(), 11)", False, True),
        ("import sys; sys.exit(139)", False, True),
        ("import sys; sys.exit(1)", False, False),
    ],
)
def test_crash_detection(tmp_path: Path, code: str, traceback: bool, crashed: bool) -> None:
    result = run(code, tmp_path)
    assert (result.traceback, result.crashed) == (traceback, crashed)


def test_cancel_stops_quickly(tmp_path: Path) -> None:
    cancel = threading.Event()
    threading.Timer(0.3, cancel.set).start()
    started = time.monotonic()
    result = run("import time; time.sleep(30)", tmp_path, cancel=cancel)
    assert result.cancelled and time.monotonic() - started < 2


def test_output_is_reported_live(tmp_path: Path) -> None:
    seen: list[str] = []
    run("print('one'); print('two')", tmp_path, on_output=seen.append)
    assert "".join(seen) == "one\ntwo\n"


def test_missing_program_is_a_result_not_an_exception(tmp_path: Path) -> None:
    result = run_command(["no-such-program"], tmp_path, 5, {})
    assert result.returncode == 127 and "no-such-program" in result.output


def test_own_virtualenv_is_hidden(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VIRTUAL_ENV", "/ours")
    monkeypatch.setenv("PYTHONPATH", "/ours")
    env = student_env(tmp_path)
    assert "VIRTUAL_ENV" not in env and "PYTHONPATH" not in env
    assert env["UV_CACHE_DIR"].startswith(str(tmp_path))
    assert env["HF_HOME"].startswith(str(tmp_path))


def test_progress_bars_and_colours_are_flattened(tmp_path: Path) -> None:
    result = run("print('1%\\r50%\\r100%\\n\\x1b[31mred\\x1b[0m\\r\\nend')", tmp_path)
    assert result.output == "100%\nred\nend\n"


PRINTED = r'Traceback (most recent call last):\n  File "/usr/lib/python3/x.py", line 1'


def test_traceback_quoted_from_the_corpus_is_no_crash(tmp_path: Path) -> None:
    """vLLM's own docs show some, and a search may print them."""
    assert not run(f"print('{PRINTED}')", tmp_path).traceback
    assert run(f"print('{PRINTED}'); raise SystemExit(1)", tmp_path).traceback


def test_own_traceback_counts_even_if_the_program_goes_on(tmp_path: Path) -> None:
    (tmp_path / "own.py").write_text(
        "import traceback\ntry:\n    1 / 0\nexcept ZeroDivisionError:\n    traceback.print_exc()\n"
    )
    result = run("import runpy; runpy.run_path('" + str(tmp_path / "own.py") + "')", tmp_path)
    assert result.returncode == 0 and result.traceback
