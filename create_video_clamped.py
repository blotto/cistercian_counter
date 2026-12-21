#!/usr/bin/env python3
"""Create a video of Cistercian numerals using saturated (clamped) conversion."""

from video_common import (
    FRAMES_FOLDER,
    MIN_DIGITS,
    create_composite_image,
    load_digit_image,
    run_cli,
    stream_video,
)

# Maximum value per runic digit before overflowing to the next digit on the left
BASE = 9999

__all__ = [
    "BASE",
    "FRAMES_FOLDER",
    "create_composite_image",
    "create_video",
    "fixed_digit_count",
    "get_composite_digits",
    "load_digit_image",
    "main",
    "saturated_digits",
]


def saturated_digits(x: int) -> list[int]:
    """Convert a non-negative integer into saturated runic digits (0..9999).

    If x <= 9999, returns [x]. For x > 9999, trailing digits are clamped at 9999
    and the remainder is carried into the leftmost digit.

    Examples:
      saturated_digits(1)     -> [1]
      saturated_digits(9999)  -> [9999]
      saturated_digits(10000) -> [1, 9999]
      saturated_digits(19998) -> [9999, 9999]
      saturated_digits(30578) -> [581, 9999, 9999, 9999]
    """
    if x < 0:
        raise ValueError("x must be non-negative.")
    if x <= BASE:
        return [x]

    full_digits, remainder = divmod(x, BASE)
    if remainder == 0:
        return [BASE] * full_digits
    return [remainder] + [BASE] * full_digits


def fixed_digit_count(total_frames: int) -> int:
    """Determine the fixed number of saturated runic digits needed (at least 4)."""
    if total_frames < 0:
        raise ValueError("total_frames must be non-negative.")
    if total_frames == 0:
        return MIN_DIGITS
    digits = (total_frames - 1) // BASE + 1
    return max(MIN_DIGITS, digits)


def get_composite_digits(num: int, fixed_digits: int) -> list[int]:
    """Convert num into a fixed-length list of saturated digits, left-padded with zeros."""
    rep = saturated_digits(num)
    padding = fixed_digits - len(rep)
    if padding > 0:
        return [0] * padding + rep
    return rep


def create_video(
    fps: int,
    duration: float,
    output_filename: str,
    frames_folder: str = FRAMES_FOLDER,
) -> None:
    """Generate a saturated (clamped) video from runic frame images using ffmpeg."""
    stream_video(
        fps=fps,
        duration=duration,
        output_filename=output_filename,
        fixed_digit_count_fn=fixed_digit_count,
        get_composite_digits_fn=get_composite_digits,
        frames_folder=frames_folder,
    )


def main() -> None:
    run_cli("Create a saturated (clamped) video from runic frame images.", create_video)


if __name__ == "__main__":
    main()
