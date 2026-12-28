import json
import math
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np
from helpers import SKILL

from r3dlib import camera, environment, meshes
from r3dlib import imaging as im

BLENDER = environment.find("blender")


@unittest.skipUnless(BLENDER, "Blender tidak terpasang")
class BlenderLibrary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._t = tempfile.TemporaryDirectory()
        cls.out = Path(os.environ.get("R3D_TEST_OUT") or cls._t.name)  # isi R3D_TEST_OUT untuk menyimpan hasil render
        (cls.out / "facts.json").unlink(missing_ok=True)  # fakta dari jalannya yang lama tidak boleh dinilai lagi
        p = subprocess.run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "3", "--python",
                            str(SKILL / "tests" / "blender_probe.py"), "--", str(cls.out)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=170)
        cls.log = p.stdout[-3000:] + p.stderr[-3000:]
        if not (cls.out / "facts.json").is_file():
            raise AssertionError("probe Blender gagal:\n" + cls.log)
        cls.facts = json.loads((cls.out / "facts.json").read_text())

    @classmethod
    def tearDownClass(cls):
        cls._t.cleanup()

    def test_lathe_is_watertight_with_analytic_volume(self):
        m = meshes.load(self.out / "kaleng.glb")
        t = meshes.topology(m)
        self.assertTrue(t["watertight"], t)
        self.assertFalse(t["inverted"])
        # Silinder r=20, t=80 mm dengan dua rusuk dibulatkan 4 mm.
        r, f = 20.0, 4.0
        removed = 2 * math.pi * ((r - f) * f * f * (1 - math.pi / 4) + f ** 3 * (1 / 2 - 1 / 3)) * 2
        self.assertAlmostEqual(meshes.volume(m) * 1e9 / (math.pi * r * r * 80 - removed), 1.0, delta=0.002)

    def test_hollow_loft_has_wall_volume_only(self):
        m = meshes.load(self.out / "kaca.glb")
        self.assertTrue(meshes.topology(m)["watertight"])
        area = lambda w, d, r: w * d - (4 - math.pi) * r * r
        expected = area(60, 30, 4) * 100 - area(54, 24, 2.5) * 94
        self.assertAlmostEqual(meshes.volume(m) * 1e9 / expected, 1.0, delta=0.005)

    def test_projection_agrees_with_independent_camera_solver(self):
        f = self.facts
        c = camera.solve([p["xyz"] for p in f["points"]], [p["uv"] for p in f["points"]], tuple(f["camera"]["size"]))
        self.assertLess(c.rms_px, 0.05)
        self.assertAlmostEqual(c.lens_mm, f["camera"]["lens"], delta=0.7)
        np.testing.assert_allclose(c.location, f["camera"]["location"], atol=0.005)

    def test_apply_camera_reproduces_view(self):
        np.testing.assert_allclose(self.facts["reapplied"], [p["uv"] for p in self.facts["points"]], atol=0.05)

    def test_lens_shift_of_cropped_photo_matches_blender(self):
        s = self.facts["shifted"]
        np.testing.assert_allclose(s["ours"], s["blender"], atol=0.05)
        c = camera.solve([p["xyz"] for p in self.facts["points"]], s["blender"], (480, 270), cropped=True).to_blender()
        self.assertAlmostEqual(c["shift_x"], 0.12, delta=0.005)
        self.assertAlmostEqual(c["shift_y"], -0.07, delta=0.005)

    def test_mask_matches_projected_silhouette_and_restores_scene(self):
        mask = im.load(self.out / "mask.png")[..., 3] > 0.5
        uv = np.array([p["uv"] for p in self.facts["points"]])
        ys, xs = np.nonzero(mask)
        self.assertAlmostEqual(xs.max(), uv[:, 0].max(), delta=3)
        self.assertAlmostEqual(ys.min(), uv[:, 1].min(), delta=3)
        self.assertIn("kaleng", self.facts["visible_after_mask"])
        self.assertEqual(self.facts["glass_material_after_mask"], "kaca")

    def test_beauty_render_has_content(self):
        img = im.load(self.out / "beauty.png")
        g = im.luma(img)
        self.assertEqual(g.shape, (270, 480))
        self.assertGreater(float(g.std()), 0.03)
        self.assertGreater(float(g.mean()), 0.05)

    def test_linear_keys_interpolate_linearly(self):
        self.assertAlmostEqual(self.facts["angle_mid"], math.pi / 2, places=4)

    def test_views_and_baked_maps_exist(self):
        self.assertEqual(len(self.facts["views"]), 3)
        for p in self.facts["views"] + list(self.facts["bake"].values()):
            self.assertTrue(Path(p).is_file(), p)
        self.assertEqual(set(self.facts["bake"]), {"base_color", "roughness", "normal"})
        base = im.load(self.facts["bake"]["base_color"])[..., :3].reshape(-1, 3)
        orange, blue = (base[(np.abs(base - c).max(1) < 0.02)] for c in ([0.906, 0.584, 0.191], [0.151, 0.248, 0.798]))
        self.assertGreater(len(orange), 0.2 * len(base))  # topeng per vertex sampai ke peta warna, dalam sRGB yang benar
        self.assertGreater(len(blue), 0.2 * len(base))
        # Area di luar potongan UV merembes ke tepi saat teksturnya mengecil, jadi tidak boleh hitam atau berwarna asing.
        self.assertGreater(base[:, 1].min(), 0.22)  # hijau terendah dari kedua warnanya 0,248
        rough = im.load(self.facts["bake"]["roughness"])[..., :3]
        self.assertGreater(rough.min(), 0.05)
        self.assertLess(np.ptp(rough, axis=2).max(), 0.01)

    def test_every_view_shows_the_object_large_and_unblocked(self):
        # Kaleng berdiri di lantai studio, jadi dari bawah lantai menutupinya.
        for name in ("front", "bottom", "three-quarter"):
            img = im.luma(im.load(self.out / "views" / f"{name}.png"))
            mask = im.load(self.out / "views" / f"{name}-mask.png")[..., 3] > 0.5
            shown = max(abs(float(img[mask].mean() - img[~mask].mean())), float(img[mask].std()))
            self.assertGreater(shown, 0.03, f"{name}: objek tidak terlihat")
            self.assertFalse(mask[0].any() or mask[-1].any() or mask[:, 0].any() or mask[:, -1].any(), f"{name}: terpotong")
        ys, _ = np.nonzero(im.load(self.out / "views" / "front-mask.png")[..., 3] > 0.5)
        self.assertGreater((ys.max() - ys.min() + 1) / 120, 0.68)
        self.assertEqual(self.facts["floor_after_views"], [False, False])

    def test_ring_spends_points_where_the_outline_turns(self):
        self.assertGreaterEqual(self.facts["ring"]["corner_points"], 20)
        self.assertLess(self.facts["ring"]["circle_spread"], 1.02)

    def test_curve_passes_through_measured_points_without_corners(self):
        c = self.facts["curve"]
        self.assertEqual(c["count"], 41)
        self.assertLess(c["miss"], 1e-9)
        self.assertLess(c["sharpest"], 25)  # garis lurus antar titik akan berbelok 76 derajat sekaligus

    def test_animated_node_input_moves_the_mesh(self):
        n = self.facts["nodes_input"]
        self.assertAlmostEqual(n["height"], 0.1, delta=0.001)
        self.assertIn("Naikk", n["errors"][0])  # jalur mati harus ditolak, bukan membuat animasi yang diam
        self.assertIn("Naik", n["errors"][1])   # nama yang tersedia disebutkan

    def test_settings_that_glb_cannot_carry_are_named(self):
        lost = self.facts["lost_in_glb"]
        self.assertTrue(any("emas_bergaris" in x and "Roughness" in x for x in lost), lost)
        self.assertTrue(any("cairan_uji" in x for x in lost), lost)
        self.assertFalse(any("polos" in x for x in lost), lost)

    def test_redundant_rings_are_dropped_within_tolerance(self):
        t = self.facts["thin_rings"]
        self.assertEqual(t["straight"], 2)
        self.assertLess(t["barrel"], 25)
        self.assertGreater(t["barrel"], 5)
        self.assertEqual([round(x, 9) for x in t["ends"]], [0.0, 0.1])
        self.assertLessEqual(t["miss"], 5.1e-5)

    def test_vector_attribute_reaches_the_shader(self):
        v = self.facts["vector_attribute"]
        self.assertLess(v["miss"], 1e-6)
        self.assertEqual(v["kinds"], ["VECTOR", "VALUE"])

    def test_filled_vessel_has_exact_volumes(self):
        area = lambda w, d, r: w * d - (4 - math.pi) * r * r
        glass, liquid = meshes.load(self.out / "wadah.glb"), meshes.load(self.out / "cairan.glb")
        for m in (glass, liquid):
            t = meshes.topology(m)
            self.assertTrue(t["watertight"], t)
            self.assertFalse(t["inverted"])
        self.assertTrue(self.facts["vessel_without_level"])
        self.assertAlmostEqual(meshes.volume(glass) * 1e9 / (area(50, 30, 1) * 80 - area(40, 20, 4) * 70), 1.0, delta=0.002)
        climb = (120 - 8 * 4 + 2 * math.pi * 4) * 2 * 1.7  # keliling x tinggi x panjang kapiler
        self.assertAlmostEqual(meshes.volume(liquid) * 1e9 / (area(40, 20, 4) * 50 + climb), 1.0, delta=0.005)
        self.assertAlmostEqual(self.facts["drink_top"], 0.062, delta=1e-5)

    def test_clear_materials_reach_the_glb_with_colour_and_depth(self):
        """Pengekspor Blender membuang warna bahan bening bila tebalnya tidak ditulis, dan rumus warnanya berbeda dari Cycles."""
        for name, ior, tint, distance, depth in (("wadah", 1.52, (0.90, 0.97, 0.95), 0.02, 0.005), ("cairan", 1.365, (0.95, 0.80, 0.33), 0.022, 0.020)):
            e = meshes.container(self.out / f"{name}.glb")[0]["materials"][0]["extensions"]
            v = e["KHR_materials_volume"]
            np.testing.assert_allclose(np.power(v["attenuationColor"], distance / v["attenuationDistance"]), tint, rtol=0.01, err_msg=name)
            self.assertAlmostEqual(v["thicknessFactor"], depth, delta=0.05 * depth, msg=name)
            self.assertEqual(e["KHR_materials_transmission"]["transmissionFactor"], 1)
            self.assertAlmostEqual(e["KHR_materials_ior"]["ior"], ior, places=3)
        self.assertEqual(self.facts["liquid_untouched"], [True, "BSDF_GLASS"])  # material render tidak boleh ikut berubah

    def test_wetted_wall_is_one_optical_boundary(self):
        solid, same, perfume = (im.luma(im.load(self.out / f"batas-{n}.png")) for n in ("pejal", "sama", "parfum"))
        self.assertGreater(float(solid.std()), 0.05)
        vanished, visible = (float(np.abs(solid - x).mean()) for x in (same, perfume))
        self.assertLess(vanished, 0.003)  # indeks sama: batas lenyap, tinggal derau render
        self.assertGreater(visible, 4 * vanished)  # indeks berbeda: rongga terlihat lewat pembiasan

    def test_bake_reports_surface_that_no_ray_reached(self):
        near, far = self.facts["bake_misses"]
        self.assertEqual(near, [])
        self.assertEqual(len(far), 1, far)  # sekali, bukan sekali per peta
        self.assertIn("extrusion", far[0])
        self.assertTrue(40 <= int(re.search(r"(\d+)%", far[0])[1]) <= 60, far)

    def test_haze_dims_by_visibility_and_shows_the_beam(self):
        linear = lambda name: im.srgb_to_linear(im.load(self.out / f"{name}.png"))[..., :3].mean(axis=2)
        middle = lambda name: float(linear(name)[57:63, 57:63].mean())
        self.assertAlmostEqual(middle("lurus-bening"), 0.8, delta=0.01)
        self.assertAlmostEqual(middle("lurus-kabut") / middle("lurus-bening"), math.exp(-3.912 * 2 / 8), delta=0.02)
        clear, hazy = linear("samping-bening"), linear("samping-kabut")
        self.assertLess(float(clear.max()), 0.001)
        self.assertGreater(float(hazy[55:65, 57:63].mean()), 20 * float(hazy[55:65, 5:15].mean()))

    def test_saved_blend_carries_its_own_textures(self):
        self.assertEqual(self.facts["packed"], [True, True])

    def test_noise_is_smooth_centred_and_repeatable(self):
        n = self.facts["noise"]
        self.assertTrue(n["same"])
        self.assertLess(abs(n["mean"]), 0.03)
        self.assertLess(abs(n["other_seed"]), 0.05)
        self.assertTrue(0.15 < n["std"] < 0.6 and n["max"] < 1.6, n)
        self.assertLess(n["near"], 0.1)


if __name__ == "__main__":
    unittest.main()
