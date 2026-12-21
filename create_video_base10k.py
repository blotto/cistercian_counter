#!/usr/bin/env python3
"""Create a video of Cistercian numerals using standard base-10,000 conversion."""

from video_common import (
    FRAMES_FOLDER,
    MIN_DIGITS,
    create_composite_image,
    load_digit_image,
    run_cli,
    stream_video,
)

# Base for each runic digit (each digit represents 0..9999)
BASE = 10000

__all__ = [
    "BASE",
    "FRAMES_FOLDER",
    "create_composite_image",
    "create_video",
    "fixed_digit_count",
    "get_composite_digits",
    "load_digit_image",
    "main",
]


def fixed_digit_count(total_frames: int) -> int:
    """Determine the fixed number of runic digits needed for the entire video.

    Uses at least 4 digits. For larger frame counts, returns the exact number of
    base-10,000 digits required using integer division (avoiding float log drift).
    """
    if total_frames < 0:
        raise ValueError("total_frames must be non-negative.")

    digits = 1
    n = total_frames
    while n >= BASE:
        n //= BASE
        digits += 1
    return max(MIN_DIGITS, digits)


def get_composite_digits(num: int, fixed_digits: int) -> list[int]:
    """Convert num into a fixed-length list of base-10,000 digits, left-padded with zeros.

    Example: fixed_digits=4, num=1 -> [0, 0, 0, 1].
    """
    if num < 0:
        raise ValueError("num must be non-negative.")

    digits: list[int] = []
    n = num
    while n > 0:
        digits.append(n % BASE)
        n //= BASE
    if not digits:
        digits = [0]

    if len(digits) < fixed_digits:
        digits.extend([0] * (fixed_digits - len(digits)))
    digits.reverse()
    return digits


def create_video(
    fps: int,
    duration: float,
    output_filename: str,
    frames_folder: str = FRAMES_FOLDER,
) -> None:
    """Generate a base-10,000 video from runic frame images using ffmpeg."""
    stream_video(
        fps=fps,
        duration=duration,
        output_filename=output_filename,
        fixed_digit_count_fn=fixed_digit_count,
        get_composite_digits_fn=get_composite_digits,
        frames_folder=frames_folder,
    )


def main() -> None:
    run_cli("Create a base-10,000 video from runic frame images.", create_video)


if __name__ == "__main__":
    main()
