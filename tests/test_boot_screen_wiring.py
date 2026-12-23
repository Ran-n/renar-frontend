#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 23:59:00.000000
Revised: 2026/12/23 22:29:54.992610

Renar's boot screen is wired from the Python side to the Dart extension: the
pyproject names the `renar` screen, the extension answers that name, and the
screen reads the keys and tables the launcher stamps. The Dart is not compiled
by these tests (no Flutter SDK here); they check the wiring as text.
"""

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "flutter_packages" / "flet_apk_installer" / "src" / "flutter" / "flet_apk_installer"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _screen_and_look() -> str:
    """The boot screen's Dart: the widget (boot_screen.dart) and the look it reads (boot_saved_look.dart)."""
    return _text(EXTENSION / "lib" / "src" / "boot_screen.dart") + _text(
        EXTENSION / "lib" / "src" / "boot_saved_look.dart"
    )


def test_pyproject_names_the_renar_boot_screen():
    flet = tomllib.loads(_text(ROOT / "pyproject.toml"))["tool"]["flet"]
    assert flet["boot_screen"]["name"] == "renar"


def test_the_extension_answers_the_renar_screen_name():
    text = _text(EXTENSION / "lib" / "src" / "extension.dart")
    assert (
        "Widget? createBootScreen(String name, Map<String, dynamic> options, ValueListenable<BootStatus> status)"
        in text
    )
    assert 'if (name == "renar") return RenarBootScreen(status: status);' in text


def test_the_boot_screen_reads_the_keys_and_tables_the_launcher_stamps():
    text = _screen_and_look()
    names = ("kThemeKey", "kCustomThemeKey", "kDefaultThemeName", "kBootThemes", "kLogoDarkBg", "kLogoLightBg")
    for name in (*names, "kBootFollowsOsKey", "kSignedOutLight", "kSignedOutDark"):
        assert name in text, name
    assert "import 'boot_themes.dart';" in _text(EXTENSION / "lib" / "src" / "boot_saved_look.dart")
    assert "import 'boot_saved_look.dart';" in _text(EXTENSION / "lib" / "src" / "boot_screen.dart")


def test_the_extension_declares_shared_preferences_for_the_boot_screen():
    assert "shared_preferences: any" in _text(EXTENSION / "pubspec.yaml")


def test_with_no_saved_theme_the_boot_screen_follows_the_first_screens_look():
    # A first launch has no record and is signed out, so a missing key counts as "follows the OS".
    text = _text(EXTENSION / "lib" / "src" / "boot_saved_look.dart")
    assert "prefs.getBool(kBootFollowsOsKey) ?? true" in text
    assert "platformDispatcher.platformBrightness" in text


def test_the_boot_screen_status_bar_is_the_page_with_its_icons_by_brightness():
    # TODO 60 (b): the bar is transparent over the page's own colour, its icons dark on a light theme, and Android's
    # contrast check is off so the bar keeps the page's colour.
    text = _text(EXTENSION / "lib" / "src" / "boot_screen.dart")
    assert "AnnotatedRegion<SystemUiOverlayStyle>(" in text
    assert "statusBarColor: Colors.transparent," in text
    assert "statusBarIconBrightness: look.isLight ? Brightness.dark : Brightness.light," in text
    assert "systemStatusBarContrastEnforced: false," in text


def test_the_boot_screen_navigation_bar_is_the_page_with_its_buttons_by_brightness():
    # A navigation bar nobody names is drawn black, a strip under the light and the dark boot screen alike.
    text = _text(EXTENSION / "lib" / "src" / "boot_screen.dart")
    assert "systemNavigationBarColor: look.bg," in text
    assert "systemNavigationBarIconBrightness: look.isLight ? Brightness.dark : Brightness.light," in text
    assert "systemNavigationBarContrastEnforced: false," in text


def test_the_boot_screen_names_its_look_s_splash_style_to_the_native_side():
    # TODO 60 (b): the screen names the style of the look it shows to the native side while it is on show.
    text = _text(EXTENSION / "lib" / "src" / "boot_screen.dart")
    assert "const MethodChannel _splashChannel = MethodChannel('com.breren.flet_splash_theme');" in text
    assert "_splashChannel.invokeMethod<String>('setSplashStyle', {'name': look.style});" in text
    assert "_paintWindow(look);" in text
    assert "style: isLight ? kCustomSplashStyleLight : kCustomSplashStyleDark," in _text(
        EXTENSION / "lib" / "src" / "boot_saved_look.dart"
    )


def test_a_screen_built_again_starts_from_the_look_already_read():
    # TODO 60 (a): Flet's boot overlay can build a second screen state before the first screen is up. That state used to
    # start from the OS's signed-out guess and paint it until its own preferences read ended (the cold-start flash).
    screen = _text(EXTENSION / "lib" / "src" / "boot_screen.dart")
    look = _text(EXTENSION / "lib" / "src" / "boot_saved_look.dart")
    assert "BootLook? _look = lastReadBootLook;" in screen
    assert "BootLook? lastReadBootLook;" in look
    assert "lastReadBootLook = look;" in screen


def test_the_guess_never_reaches_the_window():
    # Only a look that was read paints the activity window and the status bar; a signed-out guess would turn them to the
    # Gruvbox look for the duration of the read.
    screen = _text(EXTENSION / "lib" / "src" / "boot_screen.dart")
    assert "if (read != null) _paintWindow(read);" in screen
    assert "_paintWindow(_look)" not in screen


def test_a_screen_with_no_read_look_paints_nothing_of_its_own():
    # TODO 60 (a): while no look has been read, the screen is transparent, so the window behind it (already the theme's
    # colour) shows. No OS guess is painted and the window is not repainted until a read ends.
    screen = _text(EXTENSION / "lib" / "src" / "boot_screen.dart")
    assert "return look == null ? _pending() : _brand(look);" in screen
    assert (
        "Widget _pending() => const Scaffold(backgroundColor: Colors.transparent, body: SizedBox.expand());" in screen
    )
    assert "signedOutBootLook()" not in screen
    assert screen.count("_paintWindow(") == 3  # the definition, the read look in initState, the read look after a read


def test_the_window_is_painted_only_with_a_read_look():
    screen = _text(EXTENSION / "lib" / "src" / "boot_screen.dart")
    assert "if (read != null) _paintWindow(read);" in screen
    assert "      _paintWindow(look);" in screen


def test_the_stamped_signed_out_light_look_is_the_gruvbox_light_the_sign_in_screen_paints():
    from renar_frontend.branding.themes import SIGNED_OUT_LIGHT_THEME, THEMES
    from renar_frontend.launcher import _boot_themes_dart

    background = "0xFF" + THEMES[SIGNED_OUT_LIGHT_THEME]["bgcolor"][1:].upper()
    line = next(x for x in _boot_themes_dart().splitlines() if x.startswith("const BootThemeSplash kSignedOutLight"))
    assert f"bg: {background}" in line, line
