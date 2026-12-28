import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from helpers import SKILL

from r3dlib import environment

BLENDER = environment.find("blender")


@unittest.skipUnless(BLENDER, "Blender tidak terpasang")
class BlenderMaterials(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._t = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._t.cleanup)
        out = Path(os.environ.get("R3D_TEST_OUT") or cls._t.name)
        p = subprocess.run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "3", "--python",
                            str(SKILL / "tests" / "blender_probe_materials.py"), "--", str(out)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=170)
        if not (out / "facts.json").is_file():
            raise AssertionError("probe material gagal:\n" + p.stdout[-3000:] + p.stderr[-3000:])
        cls.facts = json.loads((out / "facts.json").read_text())

    def test_highlight_spreads_across_the_scratches(self):
        f = self.facts
        self.assertGreater(f["streak_RADIAL"]["toward_lamp"], 5 * f["streak_RADIAL"]["across"])  # goresan melingkar: pita terang radial
        self.assertGreater(f["streak_Y"]["mean"], 5 * f["streak_X"]["mean"])  # lampu di arah X hanya terlihat bila goresannya sejajar Y

    def test_weave_has_the_requested_thread_size(self):
        w = self.facts["weave"]  # bidang 10 mm dengan benang 0,5 mm
        self.assertEqual((w["per_width_x"], w["per_width_y"]), (20, 20))
        self.assertGreater(w["contrast"], 0.02)

    def test_brushed_lines_run_along_the_requested_axis(self):
        x, y = self.facts["brushed_X"], self.facts["brushed_Y"]
        self.assertGreater(x["lines_along_x"], 5 * x["lines_along_y"])
        self.assertGreater(y["lines_along_y"], 5 * y["lines_along_x"])

    def test_light_bleeds_as_far_as_the_published_diffusion_length(self):
        for channel, ratio in zip("RGB", self.facts["scatter"]):
            self.assertAlmostEqual(ratio, 1.0, delta=0.08, msg=channel)

    def test_every_recipe_has_detail_and_plausible_brightness(self):
        self.assertGreaterEqual(len(self.facts["recipes"]), 11)
        for name, r in self.facts["recipes"].items():
            self.assertEqual(r["type"], "Material", name)
            self.assertGreater(r["mean"], 0.02, f"{name}: hitam")
            self.assertLess(r["mean"], 1.0, f"{name}: lebih terang daripada cahayanya")
            self.assertGreater(r["detail"], 0.0015, f"{name}: rata tanpa variasi")


if __name__ == "__main__":
    unittest.main()
