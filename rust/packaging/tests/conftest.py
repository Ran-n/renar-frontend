#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/25 13:52:32.655386
Revised: 2026/12/25 13:52:32.655386

Puts the packaging scripts on the import path, as they find each other when run from their own folders.
"""

import sys
from pathlib import Path

PACKAGING = Path(__file__).resolve().parents[1]
for folder in (PACKAGING, PACKAGING / "android", PACKAGING / "windows"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
