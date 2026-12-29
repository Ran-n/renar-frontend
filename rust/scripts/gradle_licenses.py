#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 08:10:13.652736
Revised: 2026/12/29 01:20:03.535738

The licenses of what Gradle adds to the Android app, for app_licenses.py. Which libraries those are, and under which
license each is, comes from packaging/android/libraries.json; here is who holds them and what else their licenses ask
for.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packaging" / "android"))
from libraries import listed  # the packaging scripts find each other by their own folder

ANDROID = "The Android Open Source Project"
# what each group's libraries are called, and who holds them. The first that fits counts
GROUPS = {
    "androidx.camera": ("CameraX", ANDROID),
    "androidx.": ("AndroidX", ANDROID),
    "com.google.android.material": ("Material Components", ANDROID),
    "com.google.auto.value": ("AutoValue", "Google LLC"),
    "com.google.errorprone": ("Error Prone", "The Error Prone Authors"),
    "com.google.guava": ("Guava", "The Guava Authors"),
    "com.google.zxing": ("ZXing", "ZXing authors"),
    "org.jetbrains.kotlinx": ("kotlinx", "2016-2024 JetBrains s.r.o and contributors"),
    "org.jetbrains.kotlin": ("Kotlin", "2010-2024 JetBrains s.r.o and respective authors and developers"),
    "org.jetbrains": ("JetBrains", "2000-2016 JetBrains s.r.o."),
    "org.jspecify": ("JSpecify", "The JSpecify Authors"),
}
BARCODE4J = """NOTICES FOR BARCODE4J

Barcode4J
Copyright 2002-2010 Jeremias Märki
Copyright 2005-2006 Dietmar Bürkle

Portions of this software were contributed under section 5 of the Apache License. Contributors are listed under:
http://barcode4j.sourceforge.net/contributors.html"""
LIBYUV = """Copyright 2011 The LibYuv Project Authors. All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are
met:

  * Redistributions of source code must retain the above copyright
    notice, this list of conditions and the following disclaimer.

  * Redistributions in binary form must reproduce the above copyright
    notice, this list of conditions and the following disclaimer in
    the documentation and/or other materials provided with the
    distribution.

  * Neither the name of Google nor the names of its contributors may
    be used to endorse or promote products derived from this software
    without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS
"AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT
LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR
A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT
HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT
LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE,
DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY
THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
(INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE."""
# the texts a library has beside its Apache license: ZXing's own NOTICE, and the license of the libyuv in CameraX
MORE = {"com.google.zxing:core": BARCODE4J, "androidx.camera:camera-core": LIBYUV}
# the licenses whose texts are here; an expression with BSD needs its text in MORE
APACHE, APACHE_AND_BSD = "Apache-2.0", "Apache-2.0 AND BSD-3-Clause"


def from_gradle(library: str, license: str, apache: str) -> dict:
    """One library, `group:name:version`, with the texts its `license` asks for; `apache` is the Apache one's."""
    module, _, version = library.rpartition(":")
    group, _, name = module.partition(":")
    known = next((GROUPS[prefix] for prefix in GROUPS if group.startswith(prefix)), None)
    if known is None:
        raise SystemExit(f"{library} is new: say in GROUPS who holds it")
    if license != APACHE and not (license == APACHE_AND_BSD and module in MORE):
        raise SystemExit(f"{library} is under {license}: add that license's text")
    project, holders = known
    more = [MORE[module]] if module in MORE else []
    about = {"name": f"{project} ({name})", "version": version, "license": license}
    return about | {"texts": [f"Copyright {holders}", *more, apache], "holders": holders}


def gradle(system: str, apache: str) -> list[dict]:
    """The libraries Gradle puts in the app for `system`, beside cargo's."""
    if system != "android":
        return []
    return [from_gradle(library, license, apache) for library, license in listed().items()]
