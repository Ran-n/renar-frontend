#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/12 03:02:57.902260
Revised: 2026/07/12 03:03:34.817127

Shared test setup: the app uses flat imports (`from i18n import tr`) with
src/xoutaim_frontend on the path — mirror that here.
"""

import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src" / "xoutaim_frontend"
sys.path.insert(0, str(SRC))
