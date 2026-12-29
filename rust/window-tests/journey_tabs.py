#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/29 21:37:54.017745
Revised: 2026/12/29 21:51:38.659401

What only a browser has: links that leave the page open beside it, and tabs that share one session and settings.
"""

from playwright.sync_api import Route
from window_backend import PASSWORD
from window_stage import Stage

_OPEN = ".layer:not(.under)"
_SETTING = "() => JSON.parse(localStorage.getItem('renar.settings'))['other.tab']"


def _links_open_beside(stage: Stage) -> None:
    """In a tab of its own: the reader's holds back every link, so none opens during a test."""
    context = stage.reader.page.context
    context.route("https://renar.app/**", _stand_in)
    tab = context.new_page()
    tab.goto(stage.reader.page.url)
    tab.get_by_role("button", name="No account? Register").click()
    with context.expect_page() as opened:
        tab.locator(f"{_OPEN} .consent a").first.click()
    opened.value.wait_for_load_state()
    assert opened.value.evaluate("window.opener") is None
    assert tab.locator(f"{_OPEN}[data-screen=SignUp]").is_visible()
    opened.value.close()
    tab.close()


def _stand_in(route: Route) -> None:
    route.fulfill(body="<title>the website</title>", content_type="text/html")


def _tabs_stay_together(stage: Stage) -> None:
    reader, backend = stage.reader, stage.backend
    backend.register("tabs_reader")
    account = backend.sign_in("tabs_reader")
    account.send("PATCH", "/auth/profile", {"has_seen_welcome": True, "language": "en"})
    # as another tab saves something after this one read the settings
    reader.page.evaluate(
        "() => { const all = JSON.parse(localStorage.getItem('renar.settings'));"
        " all['other.tab'] = 1; localStorage.setItem('renar.settings', JSON.stringify(all)); }"
    )
    reader.sign_in(account, PASSWORD)
    assert reader.page.evaluate(_SETTING) == 1
    other = reader.page.context.new_page()
    other.goto(reader.page.url)
    other.locator(f"{_OPEN}[data-screen=Home], {_OPEN}[data-screen=Library]").wait_for()
    reader.tab("Profile")
    reader.press("Sign out")
    other.locator(f"{_OPEN}[data-screen=SignIn]").wait_for()
    other.close()


def play(stage: Stage) -> None:
    _links_open_beside(stage)
    _tabs_stay_together(stage)
