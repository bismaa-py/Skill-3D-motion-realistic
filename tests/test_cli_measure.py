import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from helpers import box, disk, ellipse, run_cli, save_png, sphere, write_glb, write_obj, write_stl_binary
from test_camera import synthetic


class CliCase(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name)

    def tearDown(self):
        self._t.cleanup()

    def cli(self, script, *args, code=0):
        p = run_cli(script, *args)
        self.assertEqual(p.returncode, code, p.stdout + p.stderr)
        self.assertNotIn("Traceback", p.stderr)
        return p.stdout + p.stderr

    def js(self, name):
        return json.loads((self.d / name).read_text(encoding="utf-8"))

    def write(self, name, obj):
        (self.d / name).write_text(json.dumps(obj), encoding="utf-8")
        return self.d / name


class Geometry(CliCase):
    CLI = "geometry-validation.py"

    def targets(self, *items, unit="mm"):
        return self.write("target.json", {"unit": unit, "targets": list(items)})

    def test_blender_axes_are_used_for_gltf(self):
        # glTF memakai Y ke atas; target memakai Z ke atas seperti Blender.
        v, f = box(0.060, 0.102, 0.030)
        t = self.targets({"name": "tinggi", "measure": "size", "axis": "z", "value": 102, "status": "verified", "source": "x"},
                         {"name": "tebal", "measure": "size", "axis": "y", "value": 30, "status": "verified", "source": "x"},
                         {"name": "volume", "measure": "volume", "value": 183.6, "unit": "ml", "status": "verified", "source": "x"})
        self.cli(self.CLI, write_glb(self.d / "a.glb", v, f), "--targets", t, "--evidence", self.d / "geo.json")
        m = self.js("geo.json")["metrics"]
        self.assertLess(max(x["relative_error"] for x in m["dimensions"]), 1e-4)
        self.assertLess(m["volume_relative_error"], 1e-4)

    def test_wrong_dimension_fails(self):
        v, f = box(0.060, 0.110, 0.030)
        t = self.targets({"name": "tinggi", "measure": "size", "axis": "z", "value": 102, "status": "verified", "source": "x"})
        self.assertIn("tinggi", self.cli(self.CLI, write_glb(self.d / "a.glb", v, f), "--targets", t, code=1))

    def test_unit_mistake_is_named(self):
        v, f = box(60, 102, 30)
        t = self.targets({"name": "tinggi", "measure": "size", "axis": "z", "value": 102, "status": "verified", "source": "x"})
        self.assertIn("satuan", self.cli(self.CLI, write_glb(self.d / "a.glb", v, f), "--targets", t, code=1))

    def test_section_and_ratio_targets(self):
        t = self.targets({"name": "diameter tengah", "measure": "section", "axis": "z", "at": 0.5, "extent": "x", "value": 73,
                          "status": "verified", "source": "x"},
                         {"name": "rasio", "measure": "ratio", "axes": ["z", "x"], "value": 1.0, "status": "verified", "source": "x"})
        self.cli(self.CLI, write_stl_binary(self.d / "b.stl", *sphere(0.0365, 64, 128)), "--targets", t)

    def test_section_position_can_be_a_real_distance(self):
        ball = write_stl_binary(self.d / "b.stl", *sphere(0.050, 96, 192))
        cut = {"name": "irisan", "measure": "section", "axis": "z", "extent": "x", "value": 80, "status": "verified", "source": "x"}
        self.cli(self.CLI, ball, "--targets", self.targets({**cut, "offset": 20}))  # 20 mm dari bawah bola berjari-jari 50 mm
        out = self.cli(self.CLI, ball, "--targets", self.targets({**cut, "at": 20}), code=2)
        self.assertIn("offset", out)
        self.assertIn("offset", self.cli(self.CLI, ball, "--targets", self.targets(cut), code=2))

    def test_open_mesh_fails_unless_allowed(self):
        v, f = box()
        p = write_obj(self.d / "o.obj", v, f[2:])
        self.assertIn("terbuka", self.cli(self.CLI, p, code=1))
        self.cli(self.CLI, p, "--allow-open")

    def test_touching_parts_are_checked_one_by_one(self):
        # Cairan menempel di dinding kaca: dua benda utuh, bukan satu permukaan yang rusak.
        v, f = box(0.06, 0.06, 0.06)
        lines = []
        for k, name in enumerate(("kaca", "cairan")):
            lines += [f"o {name}"] + [f"v {x + 0.06 * k} {y} {z}" for x, y, z in v] + ["f " + " ".join(str(i + 1 + 8 * k) for i in t) for t in f]
        p = self.d / "dua.obj"
        p.write_text("\n".join(lines))
        self.cli(self.CLI, p, "--evidence", self.d / "dua.json")
        self.assertTrue(self.js("dua.json")["metrics"]["watertight"])
        q = self.d / "bolong.obj"
        q.write_text("\n".join(lines[:-2]))
        self.assertIn("cairan", self.cli(self.CLI, q, code=1))

    def test_reference_scan_distance(self):
        a = write_stl_binary(self.d / "a.stl", *sphere(0.050, 32, 64))
        b = write_stl_binary(self.d / "b.stl", *sphere(0.0505, 32, 64))
        self.cli(self.CLI, a, "--reference", b, "--samples", 2000, "--evidence", self.d / "g.json")
        self.assertAlmostEqual(self.js("g.json")["metrics"]["surface_mean"], 0.0005, delta=0.00005)

    def test_bad_input_is_a_clean_error(self):
        (self.d / "x.glb").write_bytes(b"glTF")
        self.assertIn("x.glb", self.cli(self.CLI, self.d / "x.glb", code=2))
        v, f = box()
        p = write_obj(self.d / "o.obj", v, f)
        bad = self.targets({"name": "tinggi", "measure": "size", "axis": "q", "value": 1, "status": "verified"})
        self.assertIn("tinggi", self.cli(self.CLI, p, "--targets", bad, code=2))


class Comparison(CliCase):
    CLI = "render-comparison.py"

    def picture(self, name, mask, colour=(0.9, 0.5, 0.1), bg=0.95):
        img = np.full(mask.shape + (3,), bg)
        shade = np.linspace(1.0, 0.6, mask.shape[1])[None, :, None]
        img = np.where(mask[..., None], np.array(colour) * shade, img)
        return save_png(self.d / name, img)

    def test_identical_images_score_perfect(self):
        a = self.picture("a.png", disk(200, 240, 120, 100, 60))
        b = self.picture("b.png", disk(200, 240, 120, 100, 60))
        self.cli(self.CLI, "compare", "--reference", a, "--render", b, "--view", "depan", "--lighting-matched", "--out", self.d / "cmp")
        doc = self.js("cmp.json")
        self.assertEqual(doc["metrics"]["silhouette_iou"], 1.0)
        self.assertAlmostEqual(doc["metrics"]["delta_e_mean"], 0.0, places=6)
        self.assertTrue(doc["context"]["lighting_matched"])
        self.assertIsNone(doc["metrics"]["camera_rms_relative"])
        self.assertTrue((self.d / "cmp.png").is_file())

    def test_wrong_proportion_is_visible_after_fit(self):
        s = np.sqrt(1.2)
        a = self.picture("a.png", disk(300, 300, 150, 150, 80))
        b = self.picture("b.png", ellipse(300, 300, 130, 160, 60 * s, 60 / s))
        out = self.cli(self.CLI, "compare", "--reference", a, "--render", b, "--align", "fit", "--out", self.d / "cmp")
        self.assertAlmostEqual(self.js("cmp.json")["metrics"]["silhouette_iou"], 0.891, delta=0.02)
        self.assertIn("lebar", out)

    def test_cluttered_background_demands_a_mask(self):
        rng = np.random.default_rng(0)
        a = save_png(self.d / "a.png", rng.random((20, 20, 3)).repeat(10, 0).repeat(10, 1))
        b = self.picture("b.png", disk(200, 200, 100, 100, 60))
        self.assertIn("--reference-mask", self.cli(self.CLI, "compare", "--reference", a, "--render", b, "--out", self.d / "c", code=2))
        m = save_png(self.d / "m.png", disk(200, 200, 100, 100, 60).astype(float))
        self.cli(self.CLI, "compare", "--reference", a, "--reference-mask", m, "--render", b, "--out", self.d / "c")

    def test_solve_camera_from_point_file(self):
        pts = box(0.06, 0.03, 0.10)[0]
        uv = synthetic([0.18, -0.42, 0.16], [0, 0, 0], 85.0)(pts)
        p = self.write("titik.json", {"image_size": [1920, 1080], "points": [
            {"name": f"p{i}", "xyz": a.tolist(), "uv": b.tolist()} for i, (a, b) in enumerate(zip(pts, uv))]})
        self.cli(self.CLI, "solve-camera", p, "--out", self.d / "cam.json")
        self.assertAlmostEqual(self.js("cam.json")["lens_mm"], 85.0, delta=0.9)

    def test_solve_camera_of_cropped_photo(self):
        pts = box(0.06, 0.03, 0.10)[0]
        uv = synthetic([-0.15, -0.35, 0.40], [0.07, 0.03, -0.03], 85.0)(pts) - [90, 0]
        spec = {"image_size": [700, 900], "points": [{"name": f"p{i}", "xyz": a.tolist(), "uv": b.tolist()} for i, (a, b) in enumerate(zip(pts, uv))]}
        hint = self.cli(self.CLI, "solve-camera", self.write("t.json", spec), "--out", self.d / "a.json")
        self.assertIn('"cropped": true', hint)
        self.cli(self.CLI, "solve-camera", self.write("u.json", {**spec, "cropped": True}), "--out", self.d / "b.json")
        self.assertLess(self.js("b.json")["rms_px"], 0.05)
        self.assertGreater(abs(self.js("b.json")["shift_x"]), 0.1)

    def test_solve_camera_refines_with_outline(self):
        v, f = sphere(0.04, 48, 96)
        project = synthetic([0.1, -0.5, 0.2], [0, 0, 0], 85.0)
        marks = [[0.04, 0, 0], [0, -0.04, 0], [0, 0, 0.04], [0.023, -0.023, 0.023], [0.0283, -0.0283, 0], [0, -0.0283, 0.0283]]
        spec = {"image_size": [1920, 1080], "points": [{"xyz": p, "uv": (q + [4, -4]).tolist()} for p, q in zip(marks, project(marks))]}
        glb = write_glb(self.d / "bola.glb", v, f)
        rim = project(v)
        outline = [rim[np.argmax(rim @ [np.cos(a), np.sin(a)])].tolist() for a in np.linspace(0, 2 * np.pi, 72, endpoint=False)]
        self.cli(self.CLI, "solve-camera", self.write("a.json", {**spec, "outline": outline}), "--mesh", glb, "--out", self.d / "a-cam.json")
        ys, xs = np.mgrid[:1080, :1920]
        centre, r = rim.mean(0), np.linalg.norm(rim - rim.mean(0), axis=1).max()
        mask = save_png(self.d / "m.png", ((xs + 0.5 - centre[0]) ** 2 + (ys + 0.5 - centre[1]) ** 2 < r * r).astype(float))
        self.cli(self.CLI, "solve-camera", self.write("b.json", spec), "--mesh", glb, "--mask", mask, "--out", self.d / "b-cam.json")
        for name in ("a-cam.json", "b-cam.json"):
            self.assertTrue(self.js(name)["fitted_to_outline"])
            self.assertLess(self.js(name)["outline_rms_px"], 1.5)
        self.assertIn("garis luar", self.cli(self.CLI, "solve-camera", self.write("c.json", spec), "--mesh", glb, "--out", self.d / "c.json", code=2))

    def test_inspect_uses_a_second_seed_to_clear_real_glints(self):
        rng = np.random.default_rng(2)
        a = np.full((90, 120, 3), 0.3)
        a[rng.integers(6, 84, 40), rng.integers(6, 114, 40)] = 0.95
        p, q = save_png(self.d / "a.png", a), save_png(self.d / "b.png", a)
        self.assertIn("seed", self.cli(self.CLI, "inspect", p))
        out = self.cli(self.CLI, "inspect", p, "--repeat", q, "--evidence", self.d / "i.json")
        self.assertIn("Tidak ada masalah teknis", out)
        self.assertEqual(json.loads((self.d / "i.json").read_text())["metrics"]["fireflies"], 0)
        self.assertIn("jumlahnya harus sama", self.cli(self.CLI, "inspect", p, q, "--repeat", q, code=2))

    def test_inspect_flags_burned_highlights(self):
        img = np.full((160, 160, 3), 0.4)
        img[:60] = 1.0
        p = save_png(self.d / "r.png", img)
        self.assertIn("terbakar", self.cli(self.CLI, "inspect", p, "--evidence", self.d / "i.json"))
        self.assertGreater(self.js("i.json")["metrics"]["clipped_fraction"], 0.3)

    def test_sequence_compares_motion(self):
        for name, speed in (("a", 6), ("b", 6), ("c", 3)):
            (self.d / name).mkdir()
            for i in range(10):
                self.picture(f"{name}/{i:03d}.png", disk(120, 160, 30 + speed * i, 60, 15))
        self.cli(self.CLI, "sequence", "--reference", self.d / "a", "--render", self.d / "b", "--fps", 30, "--out", self.d / "ab")
        self.assertLess(self.js("ab.json")["metrics"]["trajectory_rms_relative"], 0.01)
        self.cli(self.CLI, "sequence", "--reference", self.d / "a", "--render", self.d / "c", "--fps", 30, "--out", self.d / "ac")
        self.assertGreater(self.js("ac.json")["metrics"]["flow_error_relative"], 0.3)


class Quality(CliCase):
    CLI = "quality-check.py"

    def test_empty_folder_reports_unverified_and_blocks_claim(self):
        out = self.cli(self.CLI, self.d, "--report", self.d / "laporan.md")
        self.assertIn("unverified", out)
        self.assertIn("99", out)
        self.assertTrue((self.d / "laporan.md").is_file())
        self.cli(self.CLI, self.d, "--require-claim-99", code=1)

    def test_estimate_needs_reason_and_existing_image(self):
        self.cli(self.CLI, self.d, "--estimate", "materials_textures=80", code=2)
        img = save_png(self.d / "r.png", np.full((8, 8, 3), 0.5))
        self.cli(self.CLI, self.d, "--estimate", "materials_textures=80", "--reason", "pori terlihat, sedikit terlalu halus", "--image", img)
        self.assertIn("estimated", self.cli(self.CLI, self.d))

    def test_missing_folder_is_a_clean_error(self):
        self.assertIn("tidak ditemukan", self.cli(self.CLI, self.d / "tidak-ada", code=2))


class Environment(CliCase):
    def test_report_lists_tools_without_guessing(self):
        self.cli("check-environment.py", "--quick", "--json", self.d / "env.json", "--project", self.d)
        e = self.js("env.json")
        for key in ("blender", "ffmpeg", "node", "browser", "gpu", "memory", "disk", "python"):
            self.assertIn(key, e)
        for key in ("blender", "ffmpeg", "node", "browser"):
            if e[key]["found"]:
                self.assertTrue(Path(e[key]["path"]).exists(), key)
        self.assertGreater(e["disk"]["free_gb"], 0)
        self.assertGreater(e["memory"]["total_gb"], 1)


class NewProject(CliCase):
    """Proyek baru masih kosong: tiap perintah harus membuat sendiri folder hasilnya."""

    def test_first_command_of_the_workflow(self):
        p = run_cli("check-environment.py", "--quick", "--json", "qa/env.json", cwd=self.d)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("blender", self.js("qa/env.json"))

    def test_every_result_can_go_into_a_new_folder(self):
        pts = box(0.06, 0.03, 0.10)[0]
        uv = synthetic([0.18, -0.42, 0.16], [0, 0, 0], 85.0)(pts)
        points = self.write("titik.json", {"image_size": [1920, 1080], "points": [{"xyz": a.tolist(), "uv": b.tolist()} for a, b in zip(pts, uv)]})
        picture = save_png(self.d / "a.png", np.where(disk(160, 160, 80, 80, 40)[..., None], 0.8, 0.2) * np.ones(3))
        ball = write_glb(self.d / "bola.glb", *sphere(0.05, 24, 16))
        for made, script, *args in (
                ("a/kamera.json", "render-comparison.py", "solve-camera", points, "--out", "a/kamera.json"),
                ("b/hasil.png", "render-comparison.py", "compare", "--reference", picture, "--render", picture, "--out", "b/hasil"),
                ("c/lembar.png", "render-comparison.py", "sheet", picture, picture, "--out", "c/lembar.png"),
                ("d/periksa.json", "render-comparison.py", "inspect", picture, "--evidence", "d/periksa.json"),
                ("e/bentuk.json", "geometry-validation.py", ball, "--evidence", "e/bentuk.json"),
                ("f/tekstur.json", "texture-check.py", "check", picture, "--role", "base_color", "--json", "f/tekstur.json"),
                ("g/laporan.md", "quality-check.py", "d", "--report", "g/laporan.md")):
            with self.subTest(made):
                p = run_cli(script, *args, cwd=self.d)
                self.assertTrue((self.d / made).is_file(), p.stdout + p.stderr)


if __name__ == "__main__":
    unittest.main()
