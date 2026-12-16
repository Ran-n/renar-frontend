#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 02:15:00.000000
Revised: 2026/12/14 04:43:10.867752

Home's progress style page keeps its saves (`NewestSave`: style and both colours) for the life of the view: a style
answer re-runs `fill()`, and a fresh save there used to drop the in-flight guard of a request still on its way. Also
`NewestSave.confirmed`, the value a failed pick goes back to.
"""

from types import SimpleNamespace

from test_home_progress_style_view import PALETTE, PREMIUM_USER, _content, fake_page, make_api
from test_newest_save import _saves

import views.home.home_progress_style_view as style_view
from api_client import ApiError


def _built(monkeypatch):
    made: list[tuple] = []
    real = style_view.NewestSave

    def counting(*args, **kwargs):
        made.append(args)
        return real(*args, **kwargs)

    monkeypatch.setattr(style_view, "NewestSave", counting)
    api = make_api(user=PREMIUM_USER, palette=PALETTE)
    view = style_view.home_progress_style_view(fake_page(), api)
    return view, api, made


def _season_swatch(content):
    season_picker = content.controls[3].content.controls[1]
    return season_picker.controls[1].controls[1]  # the first palette swatch of the season picker


def test_the_view_makes_one_style_save_and_one_per_colour(monkeypatch):
    _view, _api, made = _built(monkeypatch)
    assert len(made) == 3


def test_a_style_answer_rebuilds_the_page_without_making_new_colour_saves(monkeypatch):
    view, api, made = _built(monkeypatch)
    rings_radio = _content(view).controls[1].controls[0].content.controls[1].content
    rings_radio.on_click(SimpleNamespace())  # the style answer re-runs fill() from the answer
    api.update_profile.assert_called_once()
    assert len(made) == 3  # not 5: the colour saves of the view are the ones it started with


def test_a_colour_picked_after_a_style_answer_is_still_sent(monkeypatch):
    view, api, _made = _built(monkeypatch)
    rings_radio = _content(view).controls[1].controls[0].content.controls[1].content
    rings_radio.on_click(SimpleNamespace())
    _season_swatch(_content(view)).on_click(SimpleNamespace())
    api.update_premium_style.assert_called_once()


def test_confirmed_is_the_value_the_server_last_answered():
    saves = _saves(lambda value: value)
    assert saves.confirmed == "a"
    saves.choose("b", lambda answer, error, newest: None)
    assert saves.confirmed == "b"


def test_a_failed_newest_choice_leaves_confirmed_at_the_last_answer():
    def send(value):
        if value == "bad":
            raise RuntimeError("refused")
        return value

    saves = _saves(send)
    saves.choose("good", lambda answer, error, newest: None)
    saves.choose("bad", lambda answer, error, newest: None)
    assert saves.confirmed == "good"


def _saves_as_built(monkeypatch) -> list:
    """Every NewestSave the view makes, in order (style first), as they are made."""
    instances: list = []
    real = style_view.NewestSave

    def capturing(*args, **kwargs):
        save = real(*args, **kwargs)
        instances.append(save)
        return save

    monkeypatch.setattr(style_view, "NewestSave", capturing)
    return instances


def _loaded_view_with_queued_load(monkeypatch):
    """The view, its load() held back (not run by the page), and the api. Call the load yourself to fill the page."""
    queued: list = []
    api = make_api(user=PREMIUM_USER, palette=PALETTE)
    page = fake_page()
    page.run_thread = lambda fn, *a, **k: queued.append(fn)
    style_view.home_progress_style_view(page, api)
    return page, api, queued[0]


def test_a_reload_after_a_server_side_change_makes_the_reloaded_style_the_confirmed_one(monkeypatch):
    instances = _saves_as_built(monkeypatch)
    page, api, load = _loaded_view_with_queued_load(monkeypatch)
    load()  # first fill: the account is on "capsule"
    assert instances[0].confirmed == "capsule"
    api.me.return_value = {**PREMIUM_USER, "home_progress_style": "rings"}  # changed on another device
    load()  # the reload
    assert instances[0].confirmed == "rings"


def test_a_failed_save_after_a_reload_reverts_to_the_reloaded_style(monkeypatch):
    instances = _saves_as_built(monkeypatch)
    page, api, load = _loaded_view_with_queued_load(monkeypatch)
    load()
    api.me.return_value = {**PREMIUM_USER, "home_progress_style": "rings"}
    load()
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)  # the save's own worker runs at once
    api.update_profile.side_effect = ApiError(500, "The server is busy, please try again")
    instances[0].choose("chips", lambda answer, error, newest: None)
    api.update_profile.assert_called_once()
    assert instances[0].confirmed == "rings"
