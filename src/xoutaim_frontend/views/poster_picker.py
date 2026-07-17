#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/10 18:25:42.964457
Revised: 2026/07/17 10:14:41.260046

Premium custom-poster picker — re-export from views.image_pickers.

Logic lives in image_pickers.py alongside the other two pickers so the
common imports and _encode_image helper are shared. This module exists for
backward-compatible imports at existing call sites.
"""

from views.image_pickers import open_poster_picker

__all__ = ["open_poster_picker"]
