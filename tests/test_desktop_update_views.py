#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:45:13.133145
Revised: 2026/12/14 02:50:39.192745

The desktop updater's words and controls (`views/update_desktop_text.py`, `views/update_desktop.py`) without a window:
each check status has its line, each failure its message, the buttons follow the phase, a phone or web page gets no
section, and a build from source gets its line and no controls.
"""

from types import SimpleNamespace

import flet as ft
import pytest
from tests_support_desktop_update import FakeForge, FakeHttp, release, served, signed_assets

from update.check import CheckResult, Offer, Status
from update.controller import InstallProblem, Phase, Snapshot
from update.download import Reason
from update.last_install import record_not_installed
from update.removal import RemovalProblem, RemoveResult
from update.store import Choices, ChoiceStore
from views import update_desktop as ud
from views import update_desktop_banner as udb
from views.update_desktop_text import failure_text, install_problem_text, removal_text, status_text

pytestmark = pytest.mark.usefixtures("trust_test_key")

ENGLISH = str  # `_` for these tests is the identity: the key is the English text


def _snap(status=None, phase=Phase.IDLE, **options) -> Snapshot:
    result = CheckResult(status, offer=options.get("offer"), version="0.28.0") if status is not None else None
    choices = Choices(True, options.get("skipped"))
    checked = 1_700_000_000.0 if result else None
    return Snapshot(
        phase, "0.27.5", result, checked, options.get("percent", 0), None, choices, options.get("offer"), "0.28.0"
    )


def _offer():
    from update.release import Asset, Release

    rel = Release("0.28.0", False, {}, "GitHub")
    return Offer(rel, Asset("z", "https://x/z"), "0" * 64, "sig")


@pytest.mark.parametrize(
    ("snap", "text"),
    [
        (_snap(), "Not checked yet"),
        (_snap(Status.UP_TO_DATE), "Up to date. Checked at "),
        (_snap(Status.FAILED), "Couldn't check for updates. Try again later."),
        (_snap(Status.NO_BUILD), "Renar 0.28.0 has no build for this system yet."),
        (_snap(Status.UNSIGNED), "Renar 0.28.0 isn't signed with Renar's release key, so it isn't offered."),
        (_snap(Status.SOURCE_BUILD), "This copy was built from source. Update it with git pull and a new build."),
        (_snap(Status.AVAILABLE, offer=_offer()), "Renar 0.28.0 is available"),
        (_snap(Status.AVAILABLE, offer=_offer(), skipped="0.28.0"), "Renar 0.28.0 is skipped."),
        (_snap(Status.AVAILABLE, Phase.DOWNLOADING, offer=_offer(), percent=42), "Downloading… 42%"),
        (_snap(Status.AVAILABLE, Phase.INSTALLING, offer=_offer()), "Renar 0.28.0 is installed. It starts when you"),
    ],
)
def test_each_status_has_its_line(snap, text):
    assert status_text(snap, ENGLISH).startswith(text)


@pytest.mark.parametrize("reason", list(Reason))
def test_each_failure_has_a_message(reason):
    assert failure_text(reason, ENGLISH)


@pytest.mark.parametrize("problem", list(InstallProblem))
def test_each_install_problem_has_a_message(problem):
    assert install_problem_text(problem, ENGLISH)


def test_a_phone_or_web_page_gets_no_update_section():
    page = SimpleNamespace(web=True, platform=ft.PagePlatform.WINDOWS)
    assert ud.desktop_update_controls(page, None, ENGLISH) == []
    phone = SimpleNamespace(web=False, platform=ft.PagePlatform.ANDROID)
    assert ud.desktop_update_controls(phone, None, ENGLISH) == []


def _text(button) -> str:
    content = button.content
    return content if isinstance(content, str) else content.value


def _handlers() -> ud.Handlers:
    nothing = lambda *a, **k: None  # noqa: E731 a stand-in handler that does nothing
    return ud.Handlers(
        nothing, nothing, nothing, nothing, skip=lambda v: None, stop_skipping=nothing, remove_old=nothing
    )


def test_buttons_follow_the_phase():
    available = [
        _text(b) for b in ud._buttons(_snap(Status.AVAILABLE, Phase.AVAILABLE, offer=_offer()), _handlers(), ENGLISH)
    ]
    assert available == ["Check now", "Skip this version", "Update"]
    downloading = [
        _text(b) for b in ud._buttons(_snap(Status.AVAILABLE, Phase.DOWNLOADING, offer=_offer()), _handlers(), ENGLISH)
    ]
    assert downloading == ["Check now", "Cancel"]
    ready = [_text(b) for b in ud._buttons(_snap(Status.AVAILABLE, Phase.READY, offer=_offer()), _handlers(), ENGLISH)]
    assert ready == ["Check now", "Update and restart"]


def test_a_skipped_version_offers_stop_skipping_instead():
    shown = [
        _text(b)
        for b in ud._buttons(
            _snap(Status.AVAILABLE, Phase.AVAILABLE, offer=_offer(), skipped="0.28.0"), _handlers(), ENGLISH
        )
    ]
    assert shown == ["Check now", "Stop skipping", "Update"]


def test_a_ready_update_says_so_and_a_failed_check_does_not_override_it():
    snap = _snap(Status.FAILED, Phase.READY, offer=_offer())
    assert status_text(snap, ENGLISH) == "Ready to install"


class _FakePage:
    """The few page members the banner touches, with no Flet session behind them."""

    taken: set[int] = (
        set()
    )  # ids of the overlay controls a page update has taken in (a fixture gives each test its own)

    def __init__(self):
        self.web = False
        self.platform = ft.PagePlatform.WINDOWS
        self.overlay: list = []

    def update(self):
        _FakePage.taken.update(id(control) for control in self.overlay)


def _control_update(control) -> None:
    """Flet's Control.update: the control must already be on the page, as a page update leaves it."""
    if id(control) not in _FakePage.taken:
        raise RuntimeError("Control must be added to the page first")


@pytest.fixture(autouse=True)
def _pages_take_banners_in(monkeypatch):
    monkeypatch.setattr(_FakePage, "taken", set())
    monkeypatch.setattr(ft.Container, "update", _control_update)


def _banner_parts(tmp_path, monkeypatch, *, check: bool = True):
    from update import controller as ctl_mod  # the banner's updater, built like the app's

    monkeypatch.setattr(udb, "surface_colors", lambda _page: ("#ffffff", "#000000"))
    rel = release()
    files = signed_assets()
    setup = ctl_mod.Setup(
        target="windows-x64",
        current="0.27.5",
        cache_dir=tmp_path / "cache",
        install_dir=tmp_path / "Renar",
        http=FakeHttp(served(rel, files)),
        store=ChoiceStore(tmp_path / "cache" / "choices.json"),
        clock=lambda: 1_000.0,
        forges=(FakeForge("GitHub", rel),),
    )
    updater = ctl_mod.DesktopUpdater(setup)
    if check:
        updater.check_now()
    page = _FakePage()
    ui = ud.Ui(page, lambda *a, **k: None, lambda text: text)
    return page, ui, updater


def test_the_banner_shows_the_offer_and_stays_closed_after_the_x(tmp_path, monkeypatch):
    page, ui, updater = _banner_parts(tmp_path, monkeypatch)
    assert udb.show_desktop_banner(ui, updater) is not None
    assert len(page.overlay) == 1
    page.overlay[0].content.controls[-1].on_click(None)  # the ✕
    assert page.overlay == []
    assert udb.show_desktop_banner(ui, updater) is None  # the next snapshot does not bring it back
    updater.check_now()
    assert page.overlay == []


def test_skipping_the_version_takes_an_open_banner_away(tmp_path, monkeypatch):
    page, ui, updater = _banner_parts(tmp_path, monkeypatch)
    udb.show_desktop_banner(ui, updater)
    updater.skip("0.28.0")
    assert page.overlay == []


def test_the_banner_is_shown_once_per_run(tmp_path, monkeypatch):
    page, ui, updater = _banner_parts(tmp_path, monkeypatch)
    udb.show_desktop_banner(ui, updater)
    assert udb.show_desktop_banner(ui, updater) is None
    assert len(page.overlay) == 1


class _StaticUpdater:
    """Hands out one snapshot and records the listeners; enough for the banner, with no updater behind it."""

    def __init__(self, snap: Snapshot, busy: bool = False):
        self._snap, self._busy = snap, busy
        self.waiting = False

    def snapshot(self) -> Snapshot:
        return self._snap

    def subscribe(self, listener) -> None:
        return None

    def unsubscribe(self, listener) -> None:
        return None

    def is_busy(self) -> bool:
        return self._busy

    def skip(self, version: str) -> None:
        return None

    def stop_skipping(self) -> None:
        return None

    def check_now(self):
        return None

    def cancel_download(self) -> None:
        return None

    def start_download(self, on_done=None) -> bool:
        return False

    def request_install_on_close(self) -> None:
        self.waiting = True


def _failed_snap(version: str = "0.28.0") -> Snapshot:
    choices = Choices(True, None)
    return Snapshot(Phase.IDLE, "0.27.5", None, None, 0, None, choices, None, "0.27.5", not_installed=version)


def test_a_failed_install_shows_the_banner_with_the_releases_link_until_the_x(tmp_path):
    page = _FakePage()
    ui = ud.Ui(page, lambda *a, **k: None, lambda text: text)
    container = udb.show_desktop_banner(ui, _StaticUpdater(_failed_snap()))
    assert container is not None
    title = container.content.controls[0].controls[0].value
    assert title == "Renar 0.28.0 was not installed"
    releases = container.content.controls[1].content  # the action slot holds the Releases button
    assert releases.content == "Releases"
    container.content.controls[-1].on_click(None)  # the ✕ hides it for this run
    assert udb.show_desktop_banner(ui, _StaticUpdater(_failed_snap())) is None


def test_a_restart_asked_while_busy_waits_and_starts_no_thread(tmp_path):
    page = _FakePage()
    ui = ud.Ui(page, lambda *a, **k: None, lambda text: text)
    threads: list = []
    page.run_thread = lambda fn, *args: threads.append(fn)
    updater = _StaticUpdater(_failed_snap(), busy=True)
    ud.make_handlers(ui, updater).restart(None)
    assert updater.waiting is True
    assert threads == []  # the helper is not started while the app is busy


@pytest.mark.parametrize(("problem", "closes"), [(None, True), (InstallProblem.IN_PROGRESS, False)])
def test_only_the_tap_that_started_the_helper_closes_the_window(problem, closes):
    import asyncio

    page = _FakePage()
    closed: list = []

    async def close():
        closed.append(True)

    page.window = SimpleNamespace(close=close)
    page.run_thread = lambda fn, *args: fn(*args)
    page.run_task = lambda fn, *args: asyncio.run(fn(*args))
    told: list = []
    ui = ud.Ui(page, lambda *a, **k: told.append(a), lambda text: text)
    updater = _StaticUpdater(_failed_snap())
    updater.install_now = lambda: problem
    ud.make_handlers(ui, updater).restart(None)
    assert closed == ([True] if closes else [])
    assert told == []  # a second tap says nothing: the first one closes the window, or says why not


def test_the_waiting_restart_line_names_the_version_and_says_when_it_starts():
    snap = Snapshot(
        Phase.READY, "0.27.5", None, None, 100, None, Choices(True, None), None, "0.28.0", restart_waiting=True
    )
    assert status_text(snap, lambda text: text) == "Renar 0.28.0 is installed. It starts when you close Renar."


def _title(container) -> str:
    return container.content.controls[0].controls[0].value


def test_a_not_installed_notice_shows_at_start_without_any_check(tmp_path, monkeypatch):
    record_not_installed(tmp_path / "cache" / "updates", "0.28.0", 1)
    _page, ui, updater = _banner_parts(tmp_path, monkeypatch, check=False)
    banner = udb.show_desktop_banner(ui, updater)
    assert banner is not None
    assert _title(banner) == "Renar 0.28.0 was not installed"


def test_the_notice_stays_through_a_check_and_closing_it_shows_the_offer_behind_it(tmp_path, monkeypatch):
    record_not_installed(tmp_path / "cache" / "updates", "0.28.0", 1)
    monkeypatch.setattr(ft.Container, "update", lambda self: None)  # no Flet page behind these controls
    page, ui, updater = _banner_parts(tmp_path, monkeypatch, check=False)
    udb.show_desktop_banner(ui, updater)
    updater.check_now()  # offers 0.28.0 again: the notice still holds the banner
    assert _title(page.overlay[0]) == "Renar 0.28.0 was not installed"
    page.overlay[0].content.controls[-1].on_click(None)  # the ✕ closes the notice only
    assert len(page.overlay) == 1
    assert _title(page.overlay[0]) == "Renar 0.28.0 is available"
    page.overlay[0].content.controls[-1].on_click(None)  # now the offer's ✕
    assert page.overlay == []


def test_the_settings_block_is_inset_like_the_tiles_around_it(tmp_path, monkeypatch):
    """The Updates block sits in the About list; unpadded its text started at the card's edge, not at the tiles' text.

    One padded column, inset 16 px on each side (the tiles' inset), holds the heading first and the status after it.
    """
    _page, _ui, updater = _banner_parts(tmp_path, monkeypatch, check=False)
    monkeypatch.setattr(ud, "desktop", lambda: updater)
    page = SimpleNamespace(web=False, platform=ft.PagePlatform.WINDOWS, overlay=[], update=lambda: None)
    block = ud.desktop_update_controls(page, None, ENGLISH)
    assert len(block) == 1
    inset = block[0]
    assert isinstance(inset, ft.Container)
    assert (inset.padding.left, inset.padding.right) == (16, 16)
    heading, _section = inset.content.controls
    assert isinstance(heading, ft.Text) and heading.value == "Updates"


class TestRemovalText:
    def test_a_failed_uninstaller_says_so_without_its_exit_code(self):
        """The exit code goes to the log (update/removal.py logs it); the screen gets a plain sentence."""
        text = removal_text(RemoveResult(RemovalProblem.FAILED, 3), "C:/old", lambda s: s)
        assert text == "The old copy's uninstaller stopped, so it wasn't removed."
