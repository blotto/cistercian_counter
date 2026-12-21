import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REQUIRE_FFMPEG = os.environ.get("REQUIRE_FFMPEG") == "1"
HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def _generate_fixture_frames(frames_dir: str, count: int, size: tuple[int, int] = (16, 16)) -> None:
    os.makedirs(frames_dir, exist_ok=True)
    for digit in range(count):
        color = ((digit * 23) % 256, (digit * 47) % 256, (digit * 83) % 256)
        path = os.path.join(frames_dir, f"num_{digit:04d}.png")
        with Image.new("RGB", size, color) as img:
            img.save(path)


def _probe_video(video_path: str) -> dict:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-select_streams", "v:0",
        "-count_frames",
        "-show_entries", "stream=codec_name,pix_fmt,width,height,nb_read_frames,r_frame_rate",
        "-of", "json",
        video_path,
    ]
    result = subprocess.run(cmd, check=True, capture_output=True, text=True)
    data = json.loads(result.stdout)
    return data["streams"][0]


@unittest.skipUnless(
    HAS_FFMPEG or REQUIRE_FFMPEG,
    "ffmpeg/ffprobe not installed; set REQUIRE_FFMPEG=1 to enforce.",
)
class EndToEndFFmpegTests(unittest.TestCase):
    def _run_and_verify(
        self,
        script_name: str,
        fps: int,
        duration: float,
        expected_frames: int,
        glyph_size: tuple[int, int] = (16, 16),
    ) -> None:
        script_path = os.path.join(REPO_ROOT, script_name)
        with tempfile.TemporaryDirectory() as workdir:
            frames_dir = os.path.join(workdir, "frames")
            _generate_fixture_frames(frames_dir, expected_frames + 1, size=glyph_size)
            output_mp4 = os.path.join(workdir, "output.mp4")

            proc = subprocess.run(
                [sys.executable, script_path, str(fps), str(duration), output_mp4],
                cwd=workdir,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                proc.returncode,
                0,
                msg=f"{script_name} failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
            )
            self.assertTrue(os.path.isfile(output_mp4))
            self.assertGreater(os.path.getsize(output_mp4), 0)
            # Streaming directly to ffmpeg should leave no temporary frame folder behind.
            self.assertFalse(os.path.exists(os.path.join(workdir, "composite_frames")))

            stream = _probe_video(output_mp4)
            self.assertEqual(stream["codec_name"], "h264")
            self.assertEqual(stream["pix_fmt"], "yuv420p")
            self.assertEqual(stream["width"], glyph_size[0] * 4)
            self.assertEqual(stream["height"], glyph_size[1])
            self.assertEqual(int(stream["nb_read_frames"]), expected_frames)
            self.assertEqual(stream["r_frame_rate"], f"{fps}/1")

    def test_base10k_cli_end_to_end(self):
        self._run_and_verify("create_video_base10k.py", fps=10, duration=1.0, expected_frames=10)

    def test_clamped_cli_end_to_end(self):
        self._run_and_verify("create_video_clamped.py", fps=10, duration=1.0, expected_frames=10)

    def test_fractional_duration_end_to_end(self):
        self._run_and_verify("create_video_base10k.py", fps=10, duration=0.5, expected_frames=5)


if __name__ == "__main__":
    unittest.main()
