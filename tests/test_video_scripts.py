import os
import subprocess
import tempfile
import unittest
from unittest import mock

from PIL import Image

import create_video_base10k
import create_video_clamped
import video_common


def _create_solid_digit_png(folder: str, digit: int, color: tuple[int, int, int], size=(10, 12)) -> None:
    path = os.path.join(folder, f"num_{digit:04d}.png")
    with Image.new("RGB", size, color) as img:
        img.save(path)


class Base10kTests(unittest.TestCase):
    def test_fixed_digit_count_exact_powers(self):
        self.assertEqual(create_video_base10k.fixed_digit_count(0), 4)
        self.assertEqual(create_video_base10k.fixed_digit_count(1), 4)
        self.assertEqual(create_video_base10k.fixed_digit_count(9999), 4)
        self.assertEqual(create_video_base10k.fixed_digit_count(10000), 4)
        self.assertEqual(create_video_base10k.fixed_digit_count(10000**3), 4)
        self.assertEqual(create_video_base10k.fixed_digit_count(10000**4), 5)
        # Regression: float math.log(10000**6, 10000) == 5.999999999999999
        self.assertEqual(create_video_base10k.fixed_digit_count(10000**6), 7)

    def test_fixed_digit_count_negative_raises(self):
        with self.assertRaises(ValueError):
            create_video_base10k.fixed_digit_count(-1)

    def test_get_composite_digits(self):
        self.assertEqual(create_video_base10k.get_composite_digits(0, 4), [0, 0, 0, 0])
        self.assertEqual(create_video_base10k.get_composite_digits(1, 4), [0, 0, 0, 1])
        self.assertEqual(create_video_base10k.get_composite_digits(9999, 4), [0, 0, 0, 9999])
        self.assertEqual(create_video_base10k.get_composite_digits(10000, 4), [0, 0, 1, 0])
        self.assertEqual(create_video_base10k.get_composite_digits(30578, 4), [0, 0, 3, 578])
        self.assertEqual(create_video_base10k.get_composite_digits(68983, 4), [0, 0, 6, 8983])
        self.assertEqual(create_video_base10k.get_composite_digits(10000**4, 5), [1, 0, 0, 0, 0])

    def test_get_composite_digits_negative_raises(self):
        with self.assertRaises(ValueError):
            create_video_base10k.get_composite_digits(-5, 4)


class ClampedTests(unittest.TestCase):
    def test_saturated_digits_examples(self):
        self.assertEqual(create_video_clamped.saturated_digits(0), [0])
        self.assertEqual(create_video_clamped.saturated_digits(1), [1])
        self.assertEqual(create_video_clamped.saturated_digits(9999), [9999])
        self.assertEqual(create_video_clamped.saturated_digits(10000), [1, 9999])
        self.assertEqual(create_video_clamped.saturated_digits(15000), [5001, 9999])
        self.assertEqual(create_video_clamped.saturated_digits(19998), [9999, 9999])
        self.assertEqual(create_video_clamped.saturated_digits(19999), [1, 9999, 9999])
        self.assertEqual(create_video_clamped.saturated_digits(30578), [581, 9999, 9999, 9999])
        self.assertEqual(
            create_video_clamped.saturated_digits(68983),
            [8989, 9999, 9999, 9999, 9999, 9999, 9999],
        )

    def test_saturated_digits_large_no_recursion_error(self):
        result = create_video_clamped.saturated_digits(9999 * 2000 + 42)
        self.assertEqual(len(result), 2001)
        self.assertEqual(result[0], 42)
        self.assertTrue(all(d == 9999 for d in result[1:]))

    def test_saturated_digits_negative_raises(self):
        with self.assertRaises(ValueError):
            create_video_clamped.saturated_digits(-1)

    def test_fixed_digit_count_matches_saturated_length(self):
        for n in (0, 1, 9999, 10000, 19998, 19999, 39996, 39997, 68983):
            expected = max(4, len(create_video_clamped.saturated_digits(n)))
            self.assertEqual(create_video_clamped.fixed_digit_count(n), expected)

    def test_fixed_digit_count_negative_raises(self):
        with self.assertRaises(ValueError):
            create_video_clamped.fixed_digit_count(-1)

    def test_get_composite_digits(self):
        self.assertEqual(create_video_clamped.get_composite_digits(0, 4), [0, 0, 0, 0])
        self.assertEqual(create_video_clamped.get_composite_digits(1, 4), [0, 0, 0, 1])
        self.assertEqual(create_video_clamped.get_composite_digits(10000, 4), [0, 0, 1, 9999])
        self.assertEqual(create_video_clamped.get_composite_digits(30578, 4), [581, 9999, 9999, 9999])


class _RecordingPipe:
    def __init__(self) -> None:
        self.chunks: list[bytes] = []
        self.closed = False

    def write(self, data: bytes) -> int:
        if self.closed:
            raise ValueError("write to closed pipe")
        self.chunks.append(data)
        return len(data)

    def close(self) -> None:
        self.closed = True

    def getvalue(self) -> bytes:
        return b"".join(self.chunks)


class VideoCommonTests(unittest.TestCase):
    def setUp(self):
        video_common.clear_image_cache()

    def tearDown(self):
        video_common.clear_image_cache()

    def test_create_composite_image_and_buffer_reuse(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _create_solid_digit_png(tmpdir, 0, (10, 20, 30), size=(4, 6))
            _create_solid_digit_png(tmpdir, 1, (40, 50, 60), size=(4, 6))

            comp1 = video_common.create_composite_image([0, 1], frames_folder=tmpdir)
            self.assertEqual(comp1.mode, "RGB")
            self.assertEqual(comp1.size, (8, 6))
            self.assertEqual(comp1.getpixel((0, 0)), (10, 20, 30))
            self.assertEqual(comp1.getpixel((4, 0)), (40, 50, 60))

            comp2 = video_common.create_composite_image([1, 0], frames_folder=tmpdir, buffer=comp1)
            self.assertIs(comp2, comp1)
            self.assertEqual(comp2.getpixel((0, 0)), (40, 50, 60))
            self.assertEqual(comp2.getpixel((4, 0)), (10, 20, 30))
            comp1.close()

    def test_image_cache_is_bounded(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            total = video_common.IMAGE_CACHE_SIZE + 15
            for digit in range(total):
                _create_solid_digit_png(tmpdir, digit, (digit % 256, 0, 0), size=(2, 2))
                video_common.load_digit_image(digit, frames_folder=tmpdir)

            cache_info = video_common._load_digit_image_cached.cache_info()
            self.assertLessEqual(cache_info.currsize, video_common.IMAGE_CACHE_SIZE)

    def test_missing_digit_raises_file_not_found(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with self.assertRaises(FileNotFoundError):
                video_common.load_digit_image(42, frames_folder=tmpdir)

    def test_stream_video_validation(self):
        with self.assertRaises(ValueError):
            create_video_base10k.create_video(0, 1.0, "out.mp4")
        with self.assertRaises(ValueError):
            create_video_base10k.create_video(30, 0.0, "out.mp4")
        with self.assertRaises(ValueError):
            create_video_base10k.create_video(1, 0.1, "out.mp4")

        with mock.patch("video_common.shutil.which", return_value=None):
            with self.assertRaises(RuntimeError):
                create_video_base10k.create_video(30, 1.0, "out.mp4")

    def test_stream_video_pipes_exact_rgb_bytes(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            for d in range(4):
                _create_solid_digit_png(tmpdir, d, (d * 50, 10, 20), size=(4, 6))

            fake_stdin = _RecordingPipe()
            fake_proc = mock.MagicMock()
            fake_proc.stdin = fake_stdin
            fake_proc.wait.return_value = 0

            with (
                mock.patch("video_common.shutil.which", return_value="/usr/bin/ffmpeg"),
                mock.patch("video_common.subprocess.Popen", return_value=fake_proc) as mock_popen,
            ):
                create_video_base10k.create_video(3, 1.0, "out.mp4", frames_folder=tmpdir)

            cmd = mock_popen.call_args.args[0]
            self.assertIn("rawvideo", cmd)
            self.assertIn("rgb24", cmd)
            self.assertIn("16x6", cmd)
            self.assertIn("out.mp4", cmd)
            # 3 frames * 16 width * 6 height * 3 bytes/pixel (RGB)
            self.assertEqual(len(fake_stdin.getvalue()), 3 * 16 * 6 * 3)
            self.assertTrue(fake_stdin.closed)

    def test_stream_video_rounds_frame_count(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            for d in range(116):
                _create_solid_digit_png(tmpdir, d, (d, 0, 0), size=(2, 2))

            fake_stdin = _RecordingPipe()
            fake_proc = mock.MagicMock()
            fake_proc.stdin = fake_stdin
            fake_proc.wait.return_value = 0

            with (
                mock.patch("video_common.shutil.which", return_value="/usr/bin/ffmpeg"),
                mock.patch("video_common.subprocess.Popen", return_value=fake_proc),
            ):
                # 100 * 1.15 == 114.99999999999999 in IEEE 754; should stream 115 frames.
                create_video_clamped.create_video(100, 1.15, "out.mp4", frames_folder=tmpdir)

            self.assertEqual(len(fake_stdin.getvalue()), 115 * 8 * 2 * 3)

    def test_stream_video_ffmpeg_failure_raises(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _create_solid_digit_png(tmpdir, 0, (0, 0, 0), size=(4, 4))
            _create_solid_digit_png(tmpdir, 1, (255, 255, 255), size=(4, 4))

            fake_proc = mock.MagicMock()
            fake_proc.stdin = _RecordingPipe()
            fake_proc.wait.return_value = 1

            with (
                mock.patch("video_common.shutil.which", return_value="/usr/bin/ffmpeg"),
                mock.patch("video_common.subprocess.Popen", return_value=fake_proc),
            ):
                with self.assertRaises(subprocess.CalledProcessError):
                    create_video_base10k.create_video(1, 1.0, "out.mp4", frames_folder=tmpdir)

    def test_stream_video_mismatched_dimensions_raises(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _create_solid_digit_png(tmpdir, 0, (0, 0, 0), size=(4, 4))
            _create_solid_digit_png(tmpdir, 1, (10, 10, 10), size=(4, 4))
            _create_solid_digit_png(tmpdir, 2, (20, 20, 20), size=(6, 4))

            fake_stdin = _RecordingPipe()
            fake_proc = mock.MagicMock()
            fake_proc.stdin = fake_stdin
            fake_proc.wait.return_value = 0

            with (
                mock.patch("video_common.shutil.which", return_value="/usr/bin/ffmpeg"),
                mock.patch("video_common.subprocess.Popen", return_value=fake_proc),
            ):
                with self.assertRaises(ValueError):
                    create_video_base10k.create_video(2, 1.0, "out.mp4", frames_folder=tmpdir)

            self.assertTrue(fake_stdin.closed)


if __name__ == "__main__":
    unittest.main()
