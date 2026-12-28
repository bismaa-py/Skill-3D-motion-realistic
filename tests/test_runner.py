import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np

from helpers import disk, run_cli, save_png
from r3dlib import runner, video

PLENTY = lambda: 8.0
# Pengganti Blender: membuat frame seperti render_frames(), melewati yang sudah ada, dan bisa mati di tengah jalan.
FAKE = '''
import pathlib, sys
from PIL import Image
a = sys.argv[sys.argv.index("--") + 1:]
if "rusak" in a: print("Traceback (most recent call last):"); print("NameError: lampu"); sys.exit(1)
start, end = int(a[a.index("--start") + 1]), int(a[a.index("--end") + 1])
folder = pathlib.Path("render/frames"); folder.mkdir(parents=True, exist_ok=True)
with open("panggilan.txt", "a") as log: log.write(f"{start}-{end} ")
for f in range(start, end + 1):
    p = folder / f"f_{f:04d}.png"
    if p.exists(): continue
    Image.effect_noise((64, 48), 40).save(p)
    if "mati" in a and f == 4 and not pathlib.Path("pernah").exists():
        pathlib.Path("pernah").touch(); p.write_bytes(p.read_bytes()[:900]); sys.exit(9)
'''


class Folder(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.d = Path(self._t.name)
        self.said = []

    def launch(self, code, **options):
        return runner.launch([sys.executable, "-c", code], cwd=self.d, say=self.said.append, **{"poll": 0.02, "free": PLENTY, **options})


class Guard(Folder):
    def test_waits_until_enough_memory_is_free(self):
        levels = iter([0.4, 0.4])
        self.assertEqual(self.launch("print('jalan')", need=1.6, free=lambda: next(levels, 3.0)), 0)
        self.assertIn("jalan", self.said)
        self.assertRegex(self.said[0], "[Mm]enunggu.*0.40 GB")

    def test_never_starts_when_memory_stays_short(self):
        with self.assertRaisesRegex(runner.NoMemory, "0.40 GB"):
            self.launch("open('mulai', 'w')", need=1.6, wait=0.1, free=lambda: 0.4)
        self.assertFalse((self.d / "mulai").exists())

    def test_stops_its_own_process_before_memory_runs_out(self):
        levels, t = iter([3.0, 3.0]), time.perf_counter()
        self.assertIsNone(self.launch("import time; time.sleep(30)", free=lambda: next(levels, 0.2)))
        self.assertLess(time.perf_counter() - t, 10)

    def test_shows_what_the_script_says_without_blender_chatter(self):
        log = "Blender 5.2.1 LTS (hash 9e2066aef7ef built 2026-08-25 02:38:20)\\nPerangkat: OPTIX\\n00:13.906  render           | Saved: 'a.png'\\nValueError: salah\\n\\nBlender quit\\n"
        self.assertEqual(self.launch(f"print('''{log}'''); raise SystemExit(1)"), 1)
        self.assertEqual(self.said, ["Perangkat: OPTIX", "ValueError: salah"])


class Command(Folder):
    def setUp(self):
        super().setUp()
        (self.d / "fake.py").write_text(FAKE)
        name, text = ("blender.cmd", f'@"{sys.executable}" "%~dp0fake.py" %*\n') if os.name == "nt" else ("blender", f'#!/bin/sh\nexec "{sys.executable}" "$(dirname "$0")/fake.py" "$@"\n')
        (self.d / name).write_text(text)
        (self.d / name).chmod(0o755)
        (self.d / "adegan.py").write_text("pass")
        os.environ["R3D_BLENDER"] = str(self.d / name)
        self.addCleanup(os.environ.pop, "R3D_BLENDER")

    def cli(self, *args, code=0):
        p = run_cli("run-blender.py", "adegan.py", "--need-gb", 0, *args, cwd=self.d)
        self.assertEqual(p.returncode, code, p.stdout + p.stderr)
        self.assertNotIn('File "', p.stderr)
        return p.stdout + p.stderr

    def test_frames_survive_a_crash_and_a_cut_off_file(self):
        out = self.cli("--frames", 1, 10, "--batch", 5, "--", "--shot", "frames", "mati")
        self.assertRegex(out, "f_0004.png.*(terpotong|dibuat ulang)")
        files = video.frame_files(self.d / "render/frames")
        self.assertEqual(len(files), 10)
        self.assertEqual(video.check_frames(files), [])
        self.assertIn("10 frame", out)

    def test_finished_frames_are_not_rendered_again(self):
        self.cli("--frames", 1, 6, "--batch", 6, "--", "--shot", "frames")
        self.cli("--frames", 1, 8, "--batch", 6, "--", "--shot", "frames")
        self.assertEqual((self.d / "panggilan.txt").read_text().split(), ["1-6", "7-8"])

    def test_script_error_is_shown_and_not_retried_forever(self):
        self.assertIn("NameError: lampu", self.cli("--", "rusak", code=1))
        self.assertIn("NameError: lampu", self.cli("--frames", 1, 4, "--", "rusak", code=1))

    def test_missing_scene_script_is_a_usage_error(self):
        p = run_cli("run-blender.py", "tidak-ada.py", cwd=self.d)
        self.assertEqual(p.returncode, 2)
        self.assertIn("tidak-ada.py", p.stderr)


class FrameCheck(Folder):
    def frames(self, count=8):
        for i in range(count):
            img = np.full((60, 80), 0.3)
            img[disk(60, 80, 10 + 6 * i, 30, 8)] = 0.8
            save_png(self.d / f"f_{i + 1:04d}.png", img)
        return self.d

    def problems(self):
        return dict(video.check_frames(video.frame_files(self.d)))

    def test_clean_sequence_has_no_problems(self):
        self.frames()
        self.assertEqual(self.problems(), {})

    def test_finds_cut_off_missing_odd_sized_and_flashing_frames(self):
        self.frames(12)
        p = self.d / "f_0002.png"
        p.write_bytes(p.read_bytes()[:len(p.read_bytes()) // 2])
        (self.d / "f_0005.png").unlink()
        save_png(self.d / "f_0008.png", np.full((60, 90), 0.3))
        save_png(self.d / "f_0010.png", np.zeros((60, 80)))
        found = self.problems()
        self.assertEqual(sorted(found), ["f_0002.png", "f_0005.png", "f_0008.png", "f_0010.png"])
        self.assertIn("terpotong", found["f_0002.png"])
        self.assertIn("tidak ada", found["f_0005.png"])
        self.assertIn("90x60", found["f_0008.png"])
        self.assertIn("terang", found["f_0010.png"])

    def test_a_real_cut_or_fade_is_not_a_flash(self):
        for i in range(10):
            save_png(self.d / f"f_{i + 1:04d}.png", np.full((60, 80), 0.1 + (0.5 if i >= 5 else 0.02 * i)))
        self.assertEqual(self.problems(), {})

    def test_inspect_reports_broken_frames(self):
        self.frames()
        (self.d / "f_0003.png").unlink()
        self.assertIn("f_0003.png", run_cli("render-comparison.py", "inspect", self.d, "--sequence").stdout)


if __name__ == "__main__":
    unittest.main()
