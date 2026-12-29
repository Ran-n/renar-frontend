#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 01:51:19.728537
Revised: 2026/12/29 16:29:21.392216

The reader's own account: name, address, photo, language, switches and the size of a page. The name is saved three ways,
because its dialog outlives the screen it was opened from: that once closed the program.
"""

from window_backend import PASSWORD, Account, Backend
from window_pictures import picture
from window_reader import Reader
from window_stage import Stage

_SWITCHES = {
    "Open on Home": "home_on_launch",
    "Continue-watching hero": "home_hero_enabled",
    "Show original titles": "show_original_titles",
    "Leaked episodes": "shows_leaks",
}


def _edit(reader: Reader) -> None:
    reader.tab("Profile")
    reader.press("Edit profile")
    reader.sees_screen("EditProfile")


def _name(reader: Reader, me: Account) -> None:
    _edit(reader)
    reader.type("Username", "renamed_reader")
    reader.press("Save")
    reader.holds(lambda: me.me["username"] == "renamed_reader", "the new name")
    reader.type("Username", "renamed_again")
    with reader.slow_line():
        reader.press("Save")
        reader.back()
    reader.holds(lambda: me.me["username"] == "renamed_again", "the name saved while leaving")


def _name_while_closing(reader: Reader, me: Account) -> None:
    _edit(reader)
    reader.type("Username", "renamed_at_last")
    with reader.slow_line():
        reader.press("Save")
        reader.close()
    reader.holds_after(lambda: me.me["username"] == "renamed_at_last", "the name saved while closing")
    reader.open()


def _ask_for_address(reader: Reader, address: str) -> None:
    _edit(reader)
    reader.type("Email", address)
    reader.press("Save changes")
    reader.sees(f"We'll send a code to {address}.")


def _address(reader: Reader, backend: Backend, me: Account) -> None:
    """Another address takes the password, and the code that goes there."""
    _ask_for_address(reader, "elsewhere@example.org")
    reader.type("Current password", "not-the-password")
    reader.press("Send code")
    reader.sees("Current password is incorrect")
    assert not me.me["pending_email"]
    reader.type("Current password", PASSWORD)
    reader.press("Send code")
    reader.sees_screen("ConfirmEmail")
    reader.sees("elsewhere@example.org")
    _edit(reader)
    reader.press("Cancel the change")
    reader.holds(lambda: not me.me["pending_email"], "no address waiting")
    _taken_meanwhile(reader, backend, me)
    _ask_for_address(reader, "nowhere@example.org")
    reader.type("Current password", PASSWORD)
    code = backend.code_of(lambda: reader.press("Send code"))
    reader.sees_screen("ConfirmEmail")
    reader.type("6-digit code", code)
    reader.wrote("POST", "/auth/confirm-email-session", lambda: reader.press("Confirm"))
    reader.holds(lambda: me.me["email"] == "nowhere@example.org", "the new address")
    assert me.me["email_confirmed"]
    reader.sees_screen("EditProfile")
    assert reader.field("Email").input_value() == "nowhere@example.org"


def _taken_meanwhile(reader: Reader, backend: Backend, me: Account) -> None:
    """Somebody signs up with the new address before its code is entered: the change is off and no longer waits."""
    _ask_for_address(reader, "address_taker@example.org")
    reader.type("Current password", PASSWORD)
    code = backend.code_of(lambda: reader.press("Send code"))
    reader.sees_screen("ConfirmEmail")
    backend.register("address_taker")
    reader.type("6-digit code", code)
    reader.press("Confirm")
    reader.page.get_by_text("Email already taken").first.wait_for()
    reader.sees_screen("EditProfile")
    reader.sees_no_more("Cancel the change")
    assert not me.me["pending_email"]


def _with_the_keyboard(reader: Reader) -> None:
    """The arrow keys move the picture as a finger does, and stop at its edge."""

    def left() -> float:
        return reader.page.evaluate("JSON.parse(document.getElementById('profile-dragged').dataset.left)[0]")

    reader.here.locator(".profile-frame").focus()
    before = left()
    reader.key("ArrowLeft")
    if left() != before + 10:
        raise AssertionError(f"an arrow key moved the picture from {before} to {left()}")
    for _ in range(30):
        reader.key("ArrowRight")
    if left() != 0:
        raise AssertionError(f"the picture went {left()} past its edge")


def _photo(reader: Reader, me: Account) -> None:
    _edit(reader)
    reader.app.pick("me.png", picture())
    reader.press("Change photo")
    frame = reader.here.locator(".profile-frame")
    box = frame.bounding_box()
    middle = (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    reader.page.mouse.move(*middle)
    reader.page.mouse.down()
    reader.page.mouse.move(middle[0] + 40, middle[1], steps=4)
    reader.page.mouse.up()
    _with_the_keyboard(reader)
    with reader.on_a_phone():
        beyond = reader.here.evaluate("dialog => dialog.scrollWidth - dialog.clientWidth")
    if beyond > 0:
        raise AssertionError(f"on a phone the photo's dialog is {beyond} pixels too wide")
    reader.press("Save")
    reader.holds(lambda: me.me["avatar"], "the photo")
    reader.back()


def _settings(reader: Reader, me: Account) -> None:
    reader.tab("Profile")
    for name, setting in _SWITCHES.items():
        for _ in range(2):  # there and back
            before = me.me[setting]
            reader.press(f"{name}…")
            reader.holds(lambda setting=setting, before=before: me.me[setting] != before, name)
    reader.press("My rating on share cards…")
    reader.press_on(reader.button("Theme…"))
    reader.press("Light")
    before = me.me["theme"]
    reader.press_on(reader.here.locator(".profile-themes button").first)
    reader.holds(lambda: me.me["theme"] != before, "the theme")
    reader.here.get_by_label("Library page size").select_option(index=0)
    reader.press("Language…")
    reader.press("Galego")
    reader.holds(lambda: me.me["language"] == "gl", "the language")
    reader.sees("Perfil")


def play(stage: Stage) -> None:
    reader, me = stage.reader, stage.enter("account_reader", "set_premium")
    _name(reader, me)
    _name_while_closing(reader, me)
    _photo(reader, me)
    _address(reader, stage.backend, me)
    _settings(reader, me)
