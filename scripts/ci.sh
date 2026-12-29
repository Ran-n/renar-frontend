#!/usr/bin/env bash
# ------------------------------------------------------------------------------
#+ Authors: 	Ran# <ran.hash@proton.me>
#+ Created: 	2026/12/24 11:35:11.877901
#+ Revised: 	2026/12/29 21:51:38.827550
# ------------------------------------------------------------------------------

# The checks before every push to master or of a version tag, run by the dev PC's pre-push hook on the pushed commit
# (docs/development.md, "Tests"). GitHub runs the same script for pull requests (.github/workflows/ci.yml); GitLab runs
# nothing.
#
#   scripts/ci.sh          the Flet app (format, lint, default tests) and, on Windows, the Rust app with its window tests
#   scripts/ci.sh full     before a release: the same, then every other test group of the Flet app. It needs a sibling
#                          renar-backend checkout, its test database, the network and, for the desktop group, Windows
#   scripts/ci.sh python   only the Python side: the Flet app and the packaging scripts' own tests (rust/packaging/tests,
#                          which the default test run finds)
#   scripts/ci.sh rust     only the Rust app, on Windows: format, clippy for the desktop, Android and the web, the tests,
#                          cargo audit, and the window tests: the real program pressed against a test server. Those build
#                          the server from a renar-backend checkout, found beside this repository (or beside the one a
#                          clone was made from) or named in RENAR_BACKEND_DIR, and need this PC's PostgreSQL. Without
#                          them the check fails; only GitHub's runners, which have neither, leave it out and say so
#
# Each pytest group is a run of its own: one run that mixes them breaks the unit tests (docs/development.md). Building
# and signing a release is not a check and stays out: rust/packaging/android/release.py, rust/packaging/windows/portable.py.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

mode="${1:-quick}"
case "$mode" in quick | full | python | rust) ;; *) echo "usage: scripts/ci.sh [full|python|rust]" >&2; exit 2 ;; esac

results=()
failed=0
check() { # check <name> <command...>
    local name="$1" started=$SECONDS outcome=ok
    shift
    echo "== $name: $*"
    "$@" || { outcome=FAILED; failed=1; }
    results+=("$name: $outcome ($((SECONDS - started)) s)")
}

is_windows() {
    case "$(uname -s)" in MINGW* | MSYS*) return 0 ;; *) return 1 ;; esac
}

python_checks() {
    # the desktop extra brings the packages a plain sync would take out of a developer's environment
    uv sync --locked --extra desktop || exit 1
    check format uv run --no-sync ruff format --check .
    check lint uv run --no-sync ruff check .
    check tests uv run --no-sync pytest -q
}

# the root of the newest Android NDK, whose clang compiles the C some crates carry for the Android lint
android_ndk_root() {
    local ndk="${ANDROID_NDK_LATEST_HOME:-${ANDROID_NDK_HOME:-}}"
    if [[ -z "$ndk" ]]; then
        ndk="$(ls -d "${ANDROID_HOME:-$HOME/Android/sdk}"/ndk/*/ 2>/dev/null | sort -V | tail -n 1)"
        ndk="${ndk%/}"
    fi
    if [[ -n "$ndk" ]] && command -v cygpath >/dev/null 2>&1; then
        ndk="$(cygpath -m "$ndk")"
    fi
    echo "$ndk"
}

android_clippy() {
    local ndk bin
    ndk="$(android_ndk_root)"
    [[ -n "$ndk" && -d "$ndk" ]] || { echo "no Android NDK: set ANDROID_NDK_HOME" >&2; return 1; }
    bin="$ndk/toolchains/llvm/prebuilt/windows-x86_64/bin"
    ANDROID_NDK_HOME="$ndk" \
        CC_x86_64_linux_android="$bin/x86_64-linux-android28-clang.cmd" \
        AR_x86_64_linux_android="$bin/llvm-ar.exe" \
        cargo clippy --locked --workspace --target x86_64-linux-android --features renar-rust/mobile -- -D warnings
}

# a release takes no server and no folder from a test, whatever the variables say
release_seams() {
    RENAR_API_URL=http://127.0.0.1:1 RENAR_TEST_FOLDER=C:/none \
        cargo test --locked --release -p renar-platform-vault a_release_listens_to_no_test
}

window_tests() {
    if [[ -n "${CI:-}" && "$mode" != full ]]; then
        results+=("rust-window: LEFT OUT, GitHub's runners have no renar-backend and no PostgreSQL")
        return
    fi
    uv sync --locked --extra desktop || exit 1
    check rust-window uv run --no-sync pytest -q -m window rust/window-tests
    check web-window env RENAR_WINDOW_TESTS=web uv run --no-sync pytest -q -m window rust/window-tests
}

rust_checks() {
    if ! is_windows; then
        echo "the Rust checks run on Windows (this PC and GitHub's windows-latest)" >&2
        failed=1
        return
    fi
    pushd rust >/dev/null || exit 1
    check rust-format cargo fmt --all --check
    check rust-lint cargo clippy --locked --workspace --all-targets --features renar-rust/desktop -- -D warnings
    check rust-lint-android android_clippy
    check rust-lint-web cargo clippy --locked -p renar-rust --target wasm32-unknown-unknown --features web -- -D warnings
    check rust-tests cargo test --locked --workspace --features renar-rust/desktop
    # a known vulnerability in any dependency fails (cargo install cargo-audit --locked)
    check rust-audit cargo audit
    check rust-release-seams release_seams
    popd >/dev/null || exit 1
    window_tests
}

case "$mode" in
    python) python_checks ;;
    rust) rust_checks ;;
    quick | full)
        python_checks
        if is_windows; then rust_checks; fi
        if [[ "$mode" == full ]]; then
            for group in integration ui visual contract security; do
                check "$group" uv run --no-sync pytest -q -m "$group"
            done
            check desktop uv run --no-sync pytest -q -m desktop tests/rendered
        fi
        ;;
esac

printf '%s\n' "== results" "${results[@]}"
exit "$failed"
