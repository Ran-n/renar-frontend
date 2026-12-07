#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/21 08:42:13.088028
Revised: 2026/12/07 16:22:36.351910

Shared ffmpeg frame-sequence -> video/GIF/APNG assembly, used by every
gen_logo_*_animated.py script so the encoding settings stay in one place.
"""

import os
import subprocess

FPS = 30


def ffmpeg(*args):
    cmd = ["ffmpeg", "-y", *args]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)


# Size reason: over the limits until BACKLOG B67 splits it.
def assemble(frames_dir, out_dir, name, transparent, fps=FPS):
    """Encode frames named f%04d.png in frames_dir into {name}.* in out_dir.

    Always produces WebP + WebM (both alpha-capable). Transparent sources
    additionally get an APNG (drops into an <img src=…png>, sniffed by file
    signature regardless of extension). Opaque sources additionally get a
    GIF and MP4 for maximum-compatibility embeds (README, chat, socials).
    """
    in_pattern = os.path.join(frames_dir, "f%04d.png")

    ffmpeg(
        "-framerate",
        str(fps),
        "-i",
        in_pattern,
        "-loop",
        "0",
        "-lossless",
        "0",
        "-quality",
        "90",
        "-vcodec",
        "libwebp",
        "-pix_fmt",
        "yuva420p",
        os.path.join(out_dir, f"{name}.webp"),
    )

    ffmpeg(
        "-framerate",
        str(fps),
        "-i",
        in_pattern,
        "-c:v",
        "libvpx-vp9",
        "-pix_fmt",
        "yuva420p",
        "-crf",
        "28",
        "-b:v",
        "0",
        os.path.join(out_dir, f"{name}.webm"),
    )

    if transparent:
        ffmpeg(
            "-framerate",
            str(fps),
            "-i",
            in_pattern,
            "-plays",
            "0",
            "-f",
            "apng",
            os.path.join(out_dir, f"{name}.apng.png"),
        )
    else:
        # This source is a handful of flat, solid fills (background, ribbon,
        # dot, ring), not a photo or gradient — error-diffusion dithering
        # (sierra2_4a) has nothing worth diffusing and instead stipples
        # visible speckle across those solid regions, worst along the
        # animated reveal edge. `dither=none` snaps every pixel to its
        # nearest palette entry instead, which for flat art gives a clean,
        # solid result.
        palette = os.path.join(frames_dir, "palette.png")
        ffmpeg("-i", in_pattern, "-vf", "palettegen=stats_mode=full", palette)
        ffmpeg(
            "-framerate",
            str(fps),
            "-i",
            in_pattern,
            "-i",
            palette,
            "-lavfi",
            "paletteuse=dither=none",
            os.path.join(out_dir, f"{name}.gif"),
        )
        ffmpeg(
            "-framerate",
            str(fps),
            "-i",
            in_pattern,
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "20",
            os.path.join(out_dir, f"{name}.mp4"),
        )
