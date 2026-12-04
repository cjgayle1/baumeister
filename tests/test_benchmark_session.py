"""`benchmarks/session.py`: the one way the runner and the judge run a `claude` process."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Final

from benchmarks.session import clean_env, run_process

ECHO: Final = "import sys\nsys.stdout.buffer.write(sys.stdin.buffer.read())\n"


def echo(tmp_path: Path) -> Path:
    script = tmp_path / "echo"
    script.write_text(f"#!{sys.executable}\n{ECHO}", encoding="utf-8")
    script.chmod(0o755)
    return script


def test_run_process_hands_the_stdin_file_to_the_child(tmp_path: Path) -> None:
    message = tmp_path / "message.jsonl"
    message.write_bytes(b'{"type": "user"}\n')
    ended = run_process(
        [str(echo(tmp_path))],
        cwd=tmp_path,
        env={},
        timeout_seconds=30,
        stdout_path=tmp_path / "out",
        stderr_path=tmp_path / "err",
        stdin_path=message,
    )
    assert (ended.exit_code, ended.timed_out, ended.interrupted) == (0, False, False)
    assert (tmp_path / "out").read_bytes() == b'{"type": "user"}\n'


def test_run_process_gives_an_empty_stdin_by_default(tmp_path: Path) -> None:
    ended = run_process(
        [str(echo(tmp_path))],
        cwd=tmp_path,
        env={},
        timeout_seconds=30,
        stdout_path=tmp_path / "out",
        stderr_path=tmp_path / "err",
    )
    assert ended.exit_code == 0
    assert (tmp_path / "out").read_bytes() == b""


def test_clean_env_drops_the_launchers_and_every_baumeister_variable() -> None:
    base = {
        "HOME": "/home/someone",
        "PATH": "/usr/bin",
        "VIRTUAL_ENV": "/checkout/.venv",
        "CLAUDECODE": "1",
        "CLAUDE_CODE_ENTRYPOINT": "cli",
        "OPENCODE_PID": "7",
        "BAUMEISTER_RUNS_DIR": "/tmp/runs",
    }
    assert clean_env(base) == {"HOME": "/home/someone", "PATH": "/usr/bin"}
