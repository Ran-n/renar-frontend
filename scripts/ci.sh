#!/usr/bin/env bash
# ------------------------------------------------------------------------------
#+ Authors: 	Ran# <ran.hash@proton.me>
#+ Created: 	2026/12/24 11:35:11.877901
#+ Revised: 	2026/12/24 11:35:35.150149
# ------------------------------------------------------------------------------

# The checks before every push to master, run by the dev PC's pre-push hook (docs/development.md, "Tests"):
#
#   scripts/ci.sh        format, lint and the default test run
#   scripts/ci.sh full   before a release: the same, then every other group. It needs a sibling renar-backend checkout,
#                        its test database, the network and, for the desktop group, Windows
#
# Each group is a pytest run of its own: one run that mixes them breaks the unit tests (docs/development.md).
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

mode="${1:-quick}"
case "$mode" in quick | full) ;; *) echo "usage: scripts/ci.sh [full]" >&2; exit 2 ;; esac

results=()
failed=0
check() { # check <name> <command...>
    local name="$1" started=$SECONDS outcome=ok
    shift
    echo "== $name: $*"
    "$@" || { outcome=FAILED; failed=1; }
    results+=("$name: $outcome ($((SECONDS - started)) s)")
}

# the desktop extra brings the packages a plain sync would take out of a developer's environment
uv sync --locked --extra desktop || exit 1
check format uv run --no-sync ruff format --check .
check lint uv run --no-sync ruff check .
check tests uv run --no-sync pytest -q
if [[ "$mode" == full ]]; then
    for group in integration ui visual contract security; do
        check "$group" uv run --no-sync pytest -q -m "$group"
    done
    check desktop uv run --no-sync pytest -q -m desktop tests/rendered
fi

printf '%s\n' "== results" "${results[@]}"
exit "$failed"
