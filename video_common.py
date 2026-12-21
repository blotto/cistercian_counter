#!/usr/bin/env python3
"""Shared image compositing, ffmpeg streaming, and CLI helpers for video scripts."""

import argparse
from functools import lru_cache
import os
import shutil
import subprocess
from typing import Callable, Sequence

from PIL import Image

FRAMES_FOLDER = "frames"   # Folder with Processing images: num_XXXX.png
MIN_DIGITS = 4             # Minimum number of composite runic digits
IMAGE_CACHE_SIZE = 64      # Bounded LRU cache to keep memory usage O(1)


@lru_cache(maxsize=IMAGE_CACHE_SIZE)
def _load_digit_image_cached(filename: str) -> Image.Image:
    """Load and decode a single runic digit image as RGB, closing the file handle."""
    if not os.path.exists(filename):
        raise FileNotFoundError(f"Expected file {filename} not found.")
    with Image.open(filename) as img:
        return img.convert("RGB")


def clear_image_cache() -> None:
    """Clear the bounded digit image cache."""
    _load_digit_image_cached.cache_clear()


def load_digit_image(digit: int, frames_folder: str = FRAMES_FOLDER) -> Image.Image:
    """Load the image corresponding to a runic digit (0..9999).

    The file is expected to be named num_XXXX.png where XXXX is zero-padded to 4 digits.
    Returned images are shared from a bounded LRU cache and must not be mutated.
    """
    filename = os.path.join(frames_folder, f"num_{digit:04d}.png")
    return _load_digit_image_cached(filename)


def create_composite_image(
    digits: Sequence[int],
    frames_folder: str = FRAMES_FOLDER,
    buffer: Image.Image | None = None,
) -> Image.Image:
    """Concatenate runic digit images horizontally into a single RGB composite image.

    If ``buffer`` is provided and matches the output dimensions, it is reused in place
    to avoid per-frame allocations while streaming.
    """
    if not digits:
        raise ValueError("digits must contain at least one value.")

    images = [load_digit_image(d, frames_folder=frames_folder) for d in digits]
    total_width = sum(img.width for img in images)
    max_height = max(img.height for img in images)

    if buffer is not None and buffer.size == (total_width, max_height) and buffer.mode == "RGB":
        composite = buffer
        if any(img.height < max_height for img in images):
            composite.paste((255, 255, 255), (0, 0, total_width, max_height))
    else:
        composite = Image.new("RGB", (total_width, max_height), (255, 255, 255))

    x_offset = 0
    for img in images:
        composite.paste(img, (x_offset, 0))
        x_offset += img.width
    return composite


def stream_video(
    fps: int,
    duration: float,
    output_filename: str,
    fixed_digit_count_fn: Callable[[int], int],
    get_composite_digits_fn: Callable[[int, int], list[int]],
    frames_folder: str = FRAMES_FOLDER,
) -> None:
    """Stream composite RGB frames directly into ffmpeg without writing temporary PNGs."""
    if fps <= 0:
        raise ValueError("fps must be a positive integer.")
    if duration <= 0:
        raise ValueError("duration must be greater than 0.")

    total_frames = round(fps * duration)
    if total_frames < 1:
        raise ValueError("fps * duration must produce at least 1 frame.")

    if shutil.which("ffmpeg") is None:
        raise RuntimeError("ffmpeg not found on PATH. Please install ffmpeg.")

    fixed_digits = fixed_digit_count_fn(total_frames)
    print(f"Using fixed composite digit count: {fixed_digits}")

    # Build the first frame up front to validate input images and determine video dimensions.
    first_digits = get_composite_digits_fn(1, fixed_digits)
    frame_buffer = create_composite_image(first_digits, frames_folder=frames_folder)
    width, height = frame_buffer.size

    cmd = [
        "ffmpeg",
        "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{width}x{height}",
        "-r", str(fps),
        "-i", "-",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        output_filename,
    ]

    print("Running ffmpeg command:")
    print(" ".join(cmd))

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    broken_pipe = False
    try:
        try:
            proc.stdin.write(frame_buffer.tobytes())
            for i in range(2, total_frames + 1):
                digits = get_composite_digits_fn(i, fixed_digits)
                frame = create_composite_image(
                    digits, frames_folder=frames_folder, buffer=frame_buffer
                )
                if frame.size != (width, height):
                    if frame is not frame_buffer:
                        frame.close()
                    raise ValueError(
                        f"Frame {i} dimensions {frame.size} do not match expected {(width, height)}."
                    )
                proc.stdin.write(frame.tobytes())
                if i % 100 == 0:
                    print(f"Encoded frame {i}/{total_frames}")
        except BrokenPipeError:
            broken_pipe = True
        finally:
            try:
                proc.stdin.close()
            except BrokenPipeError:
                broken_pipe = True
            returncode = proc.wait()

        if broken_pipe or returncode != 0:
            raise subprocess.CalledProcessError(returncode, cmd)
    finally:
        frame_buffer.close()


def run_cli(description: str, create_video_fn: Callable[[int, float, str], None]) -> None:
    """Parse standard video CLI arguments and invoke create_video_fn."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("fps", type=int, help="Frame rate for the video (e.g., 30)")
    parser.add_argument("duration", type=float, help="Duration of the video in seconds (e.g., 1.0)")
    parser.add_argument("filename", type=str, help="Output video filename (e.g., output.mp4)")
    args = parser.parse_args()

    create_video_fn(args.fps, args.duration, args.filename)
