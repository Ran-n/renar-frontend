#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 11:23:52.891077
Revised: 2026/12/13 22:26:02.396629

Running a program and reading its exit code (`update/elevation.py`). The real UAC prompt needs a person, so the
Windows test runs cmd.exe through the "open" verb (no prompt) and proves the start, wait and exit-code path; the
"runas" prompt itself is a manual check on a real Windows account.
"""

import os
import sys
from pathlib import Path

import pytest

from update import elevation


@pytest.mark.skipif(sys.platform != "win32", reason="ShellExecute is Windows only")
def test_a_started_program_is_waited_for_and_its_exit_code_returned(tmp_path):
    cmd = os.environ.get("COMSPEC") or "C:/Windows/System32/cmd.exe"
    assert elevation.run_elevated_and_wait(cmd, "/c exit 3", tmp_path, verb="open") == 3


@pytest.mark.skipif(sys.platform == "win32", reason="the refusal is for the other systems")
def test_an_elevated_run_is_refused_off_windows(tmp_path):
    with pytest.raises(OSError):
        elevation.run_elevated_and_wait("/bin/true", "", tmp_path)
    with pytest.raises(OSError):
        elevation.start_elevated(Path("/bin/true"), [], tmp_path)
