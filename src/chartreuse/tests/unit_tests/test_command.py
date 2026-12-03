import subprocess
import time

import pytest

from chartreuse.utils.command import run_command


def test_run_command_kills_command_on_timeout() -> None:
    start = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        run_command(["sleep", "10"], return_result=True, timeout=0.5)
    # Without the kill, communicate() waits for the end of the command.
    assert time.monotonic() - start < 5
