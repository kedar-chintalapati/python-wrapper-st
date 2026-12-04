"""Layer 1, raw: run any ``lost`` command line and get its text back.

Nothing is checked or parsed for you. Use this for options the other layers do not wrap, or to
reproduce a run exactly::

    from lost_api import raw

    out = raw.run(["pipeline", "--generate", "1", "--print-expected-attitude", "-"])
    print(out.stdout)

    # replay a pipeline result exactly, while its folder exists
    raw.run(result.args, cwd=result.output_dir, lost=runner.binary)
"""

from __future__ import annotations

import os
import shlex
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence, Union

from .binary import LostBinary
from .errors import LostError
from .results import Scalar, read_key_values

Args = Union[str, Sequence[Union[str, os.PathLike, int, float]]]


@dataclass(frozen=True)
class RawRun:
    """One finished ``lost`` process. A non-zero exit raises instead of returning."""

    command: tuple[str, ...]
    cwd: Path
    stdout: str
    stderr: str

    @property
    def args(self) -> tuple[str, ...]:
        return self.command[1:]

    @property
    def command_line(self) -> str:
        return " ".join(shlex.quote(part) for part in self.command)


_default: LostBinary | None = None
_default_lock = threading.Lock()


def binary() -> LostBinary:
    """The ``lost`` executable this layer runs (found the same way as everywhere else)."""
    global _default
    with _default_lock:
        if _default is None:
            _default = LostBinary()
        return _default


def run(args: Args, *, cwd: str | os.PathLike | None = None, timeout: float | None = None,
        lost: LostBinary | None = None) -> RawRun:
    """Run ``lost <args>`` and return its output.

    ``args`` is a list (``["pipeline", "--fov", 20]``) or one string split like a shell would.
    Relative output paths land in ``cwd`` (default: the current directory).
    """
    if isinstance(args, str):
        argv = shlex.split(args)
    else:
        argv = [os.fspath(a) if isinstance(a, os.PathLike) else str(a) for a in args]
    if argv and Path(argv[0]).name in ("lost", "lost.exe"):
        argv = argv[1:]
    if not argv:
        raise LostError("raw.run needs a LOST command, e.g. ['pipeline', '--help']")
    exe = lost or binary()
    directory = Path(cwd).expanduser().resolve() if cwd is not None else Path.cwd()
    completed = exe.run(argv, cwd=directory, timeout=timeout)
    return RawRun(command=(str(exe.path), *argv), cwd=directory, stdout=completed.stdout,
                  stderr=completed.stderr)


def help(command: str = "pipeline") -> str:  # noqa: A001 - mirrors `lost <command> --help`
    """LOST's own manual for ``command`` (``"pipeline"`` or ``"database"``)."""
    return binary().help_text(command)


def read_output(path: str | os.PathLike) -> dict[str, Scalar]:
    """Parse a ``key value`` file LOST wrote (``--print-*`` and ``--compare-*`` outputs)."""
    return read_key_values(Path(path))


__all__ = ["RawRun", "binary", "help", "read_output", "run"]
