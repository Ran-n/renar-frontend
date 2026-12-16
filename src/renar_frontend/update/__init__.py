#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:08:23.862040
Revised: 2026/12/10 09:47:42.748142

The desktop in-app updater: checks the forges, verifies a portable zip, swaps the installed folder.

Android keeps its own updater (`app_update*.py`). Modules here import each other as `update.<module>`.
"""

LOGGER_NAME = "renar::update"  # the one logger every desktop-updater module writes to
