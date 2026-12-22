#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 17:25:24.227311
Revised: 2026/12/22 12:48:15.312473

SAST (bandit) and dependency vulnerability (pip-audit) scans, run as real
pytest tests rather than a separate CI step — a developer sees the failure
the same way any other test failure shows up, and it's part of the same
`pytest -m security` a reviewer would run before a release.

Known false positives are suppressed project-wide via [tool.bandit] in
pyproject.toml, not inline — see that section's comment for the full
per-category rationale (translation strings tripping the hardcoded-password
heuristic, the intentional LAN-facing bind, launcher.py's fixed-argument
process-management subprocess calls). Both tests fail loudly on genuinely
new findings, in either category.

pip-audit needs network access (queries the OSV/PyPI vulnerability
database) — see the `security` marker's exclusion from addopts.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.security

_ROOT = Path(__file__).resolve().parents[1]

# Advisories with no fixed version yet that the app can't reach, each with why and the test that keeps it true. An
# entry stops counting the moment its package publishes a fix (pip-audit then lists a fix version), so it can't
# outlive the problem: the scan fails again and the dependency gets raised. Accepted by the owner on 2026-12-22.
_UNREACHABLE_UNFIXED = {
    # Pillow's ImageMath integer divide/modulo of INT32_MIN by -1 crashes (GHSA-rr9w-vmjp-9cg9). Renar never uses
    # ImageMath: test_imagemath_is_never_used below.
    "CVE-2026-137940": "pillow ImageMath, unused",
}


def test_bandit_finds_no_issues():
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "bandit",
            "-q",
            "-c",
            str(_ROOT / "pyproject.toml"),
            "-r",
            str(_ROOT / "src"),
            "-f",
            "json",
        ],
        capture_output=True,
        text=True,
    )
    if not result.stdout:
        pytest.fail(f"bandit produced no output (exit {result.returncode}):\n{result.stderr}")
    issues = json.loads(result.stdout)["results"]
    assert not issues, "bandit found issues:\n" + "\n".join(
        f"{i['test_id']} {i['issue_severity']} {i['filename']}:{i['line_number']} — {i['issue_text']}" for i in issues
    )


def test_pip_audit_finds_no_known_vulnerabilities():
    result = subprocess.run(
        [sys.executable, "-m", "pip_audit", "--skip-editable", "-f", "json"],
        cwd=_ROOT,
        capture_output=True,
        text=True,
    )
    if not result.stdout:
        pytest.fail(f"pip-audit produced no output (exit {result.returncode}):\n{result.stderr}")
    dependencies = json.loads(result.stdout)["dependencies"]
    vulnerable = [
        {**dep, "vulns": [v for v in dep["vulns"] if not _accepted(v)]} for dep in dependencies if dep.get("vulns")
    ]
    vulnerable = [dep for dep in vulnerable if dep["vulns"]]
    assert not vulnerable, "pip-audit found known vulnerabilities:\n" + "\n".join(
        f"{dep['name']} {dep['version']}: {[v['id'] for v in dep['vulns']]}" for dep in vulnerable
    )


def _accepted(vuln: dict) -> bool:
    """Listed as unreachable, and still without any fixed version to move to."""
    return vuln["id"] in _UNREACHABLE_UNFIXED and not vuln.get("fix_versions")


def test_imagemath_is_never_used():
    """Keeps CVE-2026-137940 unreachable: the crash needs an ImageMath divide or modulo."""
    users = [str(p.relative_to(_ROOT)) for p in (_ROOT / "src").rglob("*.py") if "ImageMath" in p.read_text("utf-8")]
    assert not users, f"ImageMath is used in {users}: CVE-2026-137940 is reachable, take it out of the accepted list"
