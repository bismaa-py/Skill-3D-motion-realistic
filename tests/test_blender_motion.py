import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np
from helpers import SKILL

from r3dlib import environment, meshes

BLENDER = environment.find("blender")


@unittest.skipUnless(BLENDER, "Blender tidak terpasang")
class BlenderMotion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._t = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._t.cleanup)
        cls.out = Path(os.environ.get("R3D_TEST_OUT") or cls._t.name)
        (cls.out / "facts.json").unlink(missing_ok=True)  # fakta dari jalannya yang lama tidak boleh dinilai lagi
        p = subprocess.run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "3", "--python",
                            str(SKILL / "tests" / "blender_probe_motion.py"), "--", str(cls.out)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=170)
        if not (cls.out / "facts.json").is_file():
            raise AssertionError("probe gerak gagal:\n" + p.stdout[-3000:] + p.stderr[-3000:])
        cls.facts = json.loads((cls.out / "facts.json").read_text())

    def test_free_fall_matches_the_formula(self):
        z = np.array(self.facts["ball_z"]) - 0.05  # jarak sisi bawah bola ke lantai
        t = np.arange(26) / 60  # jatuh bebas 1 m memakan 27,1 frame
        self.assertAlmostEqual(-2 * np.polyfit(t, z[:26], 2)[0], 9.81, delta=0.1)
        self.assertIn(int(np.argmin(z[:40])), (26, 27, 28))
        self.assertGreater(z.min(), -0.0005)

    def test_rebounds_average_to_the_requested_value(self):
        for want in (0.5, 0.8):
            e = np.array(self.facts[f"rebound_{want}"])
            self.assertEqual(len(e), 40)
            self.assertAlmostEqual(float(e.mean()), want, delta=0.03)
            self.assertLess(abs(e - want).max(), 0.11)
            self.assertLess(e.max(), 1.0)  # benda tidak boleh memantul lebih tinggi daripada asalnya

    def test_box_lands_on_the_floor_without_sinking(self):
        low = np.array(self.facts["box_bottom_mm"])
        self.assertGreater(low.min(), -1.0)
        self.assertLess(abs(low[-5:]).max(), 0.5)

    def test_baked_motion_is_right_at_any_frame_order(self):
        self.assertLess(self.facts["jump_error"], 1e-5)
        self.assertGreater(len(self.facts["half_turn"]), 10)
        for ratio in self.facts["half_turn"]:  # tanda kuaternion yang berganti akan memutar benda ke arah sebaliknya di antara dua frame
            self.assertAlmostEqual(ratio, 0.5, delta=0.02)

    def test_baked_motion_reaches_the_glb(self):
        data, _ = meshes.container(self.out / "jatuh.glb")
        moves = [(c["target"]["node"], data["accessors"][a["samplers"][c["sampler"]]["output"]]) for a in data["animations"]
                 for c in a["channels"] if c["target"]["path"] == "translation"]
        self.assertEqual(len({node for node, _ in moves}), 2)
        for _, keys in moves:
            self.assertGreaterEqual(keys["count"], 290)

    def test_cloth_rests_on_things_without_stretching(self):
        c = self.facts["cloth"]
        self.assertGreater(c["to_ball_mm"], 0.5)
        self.assertLess(c["to_ball_mm"], 6)
        self.assertGreater(c["to_floor_mm"], 0.5)
        self.assertLess(c["stretch_max"], 0.06)
        self.assertGreater(c["drop_mm"], 100)
        self.assertLess(abs(c["top_mm"] - 180), 8)  # puncak bola 180 mm
        self.assertEqual(c["modifiers"], 0)
        self.assertLess(c["moves_after_freeze_mm"], 0.001)


if __name__ == "__main__":
    unittest.main()
