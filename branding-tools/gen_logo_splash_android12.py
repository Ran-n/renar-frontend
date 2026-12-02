#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/12 18:04:38.369096
Revised: 2026/12/02 15:12:43.087536

Generates the Android 12+ splash-icon variants: `splash_android.png` /
`splash_dark_android.png`.

Android's SplashScreen API (`windowSplashScreenAnimatedIcon`, API 31+)
constrains the icon to a small fixed size and expects generous padding
around the visible artwork — similar to the adaptive-icon safe-zone
convention, roughly two-thirds of the canvas at most. `splash.png`/
`splash_dark.png` (plain copies of `icon_light.png`/`icon.png`) don't
follow that: their content fills ~85% of the 1024x1024 canvas, sized for
being the sole full-bleed centerpiece of the classic (pre-12) splash and
regular app icon contexts, where that near-edge-to-edge framing is fine.
Reused as-is for the Android 12+ icon slot, the OS's own shrink-to-fit
makes this line-art mark (thin rings, thin spiral) read as barely-there —
see TODO.md's black-screen splash entry.

Flet's own build step (`flet_cli`'s `customize_splash_images()`) picks up
`assets/splash_android.*`/`splash_dark_android.*` by filename convention
for exactly this slot (falling back to the full `splash.*` otherwise), so
generating these two files is enough — no pyproject.toml/build-flag wiring
needed.
"""

import os
import sys

from gen_logo import DOT, DOT_LIGHT, MARK, MARK_LIGHT, RING, RING_LIGHT, STANDARD, TRANSPARENT, render

ASSETS = os.path.join(os.path.dirname(__file__), "..", "src", "renar_frontend", "assets")

SIZE = 1024
# Shrinks content from its native ~85%-of-canvas fill (see module docstring)
# to ~60%, landing inside the ~66%-of-canvas safe zone Android's adaptive/
# splash icon conventions expect, with a margin of error for the thin
# line-art surviving the OS's own additional shrink-to-fit.
PAD_SCALE = 0.7


def main():
    geom_kwargs = {k: v * PAD_SCALE for k, v in STANDARD.items()}

    # dark mark, for the light-mode `color` background — matches splash.png
    img = render(SIZE, geom_kwargs, MARK_LIGHT, RING_LIGHT, DOT_LIGHT, TRANSPARENT)
    img.save(os.path.join(ASSETS, "splash_android.png"))

    # pale mark, for the dark-mode `dark_color` background — matches splash_dark.png
    img_dark = render(SIZE, geom_kwargs, MARK, RING, DOT, TRANSPARENT)
    img_dark.save(os.path.join(ASSETS, "splash_dark_android.png"))

    sys.stdout.write("wrote splash_android.png, splash_dark_android.png\n")


if __name__ == "__main__":
    main()
