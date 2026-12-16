#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 17:46:33.245716
Revised: 2026/12/09 23:24:21.511685

License data for Profile → About: what the app shows (`load_licenses`), what a build
writes into its stamp (`collect_licenses`), and the Profile label of the build.

The data model and the stamp format live in license_data.py; the Python and
Flutter collection in license_python.py and license_flutter.py.
"""

import logging
from collections.abc import Callable
from functools import cache
from pathlib import Path

from license_data import (
    APP_STAMP,
    STAMP,
    AppLicense,
    Licenses,
    MissingLicenseError,
    Notice,
    app_license,
    app_license_from_json,
    app_stamp_text,
    licenses_from_json,
    stamp_text,
)
from license_flutter import default_pub_cache, flutter_licenses, flutter_sdk_root, stale_packages
from license_python import python_licenses

__all__ = [
    "AppLicense",
    "Licenses",
    "MissingLicenseError",
    "Notice",
    "app_license",
    "app_stamp_text",
    "build_label",
    "collect_licenses",
    "flutter_licenses",
    "load_app_license",
    "load_licenses",
    "python_licenses",
    "stamp_text",
]

_log = logging.getLogger(__name__)

# The channel names `launcher.build()` stamps, with their Profile labels.
_CHANNEL_LABELS = {
    "apk": "Sideloaded APK",
    "aab": "Google Play",
    "web": "Web",
    "source": "Built from source",
}


def collect_licenses(build_dir: Path) -> Licenses:
    """Everything a build bundles. The Flutter list stays empty until a flet build has
    written build_dir/pubspec.lock."""
    lock = build_dir / "pubspec.lock"
    flutter: list[Notice] = []
    if lock.is_file():
        flutter = flutter_licenses(lock, default_pub_cache(), flutter_sdk_root(build_dir))
    return Licenses(app=app_license(), python=python_licenses(), flutter=flutter)


def stale_lock_packages(build_dir: Path) -> list[str]:
    """The packages build_dir/pubspec.lock names that the pub cache doesn't have (empty
    when there is no lock): such a lock is from an older build, not this one."""
    lock = build_dir / "pubspec.lock"
    if not lock.is_file():
        return []
    return stale_packages(lock, default_pub_cache())


def load_app_license(stamp: Path = APP_STAMP) -> AppLicense:
    """The app's license from its own stamp, or from LICENSE in a source checkout."""
    if stamp.is_file():
        return app_license_from_json(stamp.read_text(encoding="utf-8"))
    return app_license()


def load_licenses(stamp: Path = STAMP) -> Licenses:
    """The stamped license data. From a source checkout there's no stamp: the app and
    Python parts are read live and the Flutter list is empty."""
    if stamp.is_file():
        return licenses_from_json(stamp.read_text(encoding="utf-8"))
    _log.info("no license stamp: reading the app and Python licenses from this checkout, Flutter list empty")
    return Licenses(app=app_license(), python=python_licenses(), flutter=[])


@cache
def app_license_name() -> str:
    """ "PayBack License (PBL) v2.0": the app's license name, read from its LICENSE."""
    app = load_app_license()
    return f"{app.name} v{app.version}"


def build_label(channel: str, _: Callable[[str], str]) -> str:
    """The Profile label of a build channel (`api_client.build_channel()`)."""
    key = _CHANNEL_LABELS.get(channel)
    if key is not None:
        return _(key)
    name = channel.strip()
    if not name or name == "unknown":  # the stamp's value for a build that named no target
        return _("Unknown")
    return name.title()
