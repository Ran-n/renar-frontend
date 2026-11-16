#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/16 08:00:00.000000
Revised: 2026/11/16 08:00:00.000000

main.py must import in a packaged build, where every source path on the call
stack is the build machine's and doesn't exist on the device. 0.24.0 crashed
there: a bare load_dotenv() walked the stack looking for an existing source
file and failed python-dotenv's assertion.
"""

import subprocess
import sys
import textwrap
from pathlib import Path

_MAIN = Path(__file__).resolve().parents[1] / "src" / "renar_frontend" / "main.py"

# The script deletes itself, then runs main.py compiled under a path that
# doesn't exist, so no frame on the stack points at a real file.
_SCRIPT = textwrap.dedent(
    """
    import os, sys
    os.remove(__file__)
    main_path = sys.argv[1]
    sys.path.insert(0, os.path.dirname(main_path))
    source = open(main_path, encoding="utf-8").read()
    code = compile(source, "X:/build-machine/gone/main.py", "exec")
    exec(code, {"__name__": "main_packaged", "__file__": "X:/build-machine/gone/main.py"})
    print("imported")
    """
)


def test_main_imports_when_no_source_file_on_the_stack_exists(tmp_path):
    script = tmp_path / "sp_script.py"
    script.write_text(_SCRIPT, encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(script), str(_MAIN)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert result.returncode == 0, result.stderr
    assert "imported" in result.stdout
