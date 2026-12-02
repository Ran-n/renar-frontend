#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 17:07:31.943643
Revised: 2026/12/02 00:35:20.942689

Post-boot sanity check: does a freshly started backend + web server pair
actually come up and talk to each other. Not feature coverage (see
test_ui_e2e.py, test_api_live.py, test_cross_module.py for that) — just the
smallest set of checks that would catch "the deploy is dead."
"""

import pytest

pytestmark = pytest.mark.smoke


@pytest.mark.integration
def test_backend_health_is_reachable(live_backend):
    import httpx

    r = httpx.get(f"{live_backend}/health", timeout=5)
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


@pytest.mark.integration
def test_api_client_can_reach_the_live_backend(api_client):
    assert isinstance(api_client.registration_status(), dict)


@pytest.mark.ui
def test_web_server_boots_and_serves_the_canvas(page, live_web):
    page.goto(live_web)
    page.wait_for_selector("flt-glass-pane", state="attached", timeout=20000)
    page.wait_for_function("document.title === 'Renar'", timeout=20000)


@pytest.mark.regression
def test_the_backend_lets_the_web_app_load_its_images(live_web, live_backend):
    """Regression (item 53): the browser loads posters, photos and service logos
    straight from the backend, a different origin. The test backend's CORS
    allowed only port 8550, so it refused every image and the web app showed
    the fallback icons instead of the logos."""
    import httpx

    r = httpx.get(f"{live_backend}/health", headers={"Origin": live_web}, timeout=5)
    assert r.headers.get("access-control-allow-origin") == live_web
