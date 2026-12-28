#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 01:51:27.920153
Revised: 2026/12/28 04:18:28.002196

A made-up picture for the open dialogs.
"""

import io

from PIL import Image


def picture(colour: str = "teal") -> bytes:
    """A small PNG, wider than high, so there is something to position."""
    written = io.BytesIO()
    Image.new("RGB", (320, 200), colour).save(written, "PNG")
    return written.getvalue()
