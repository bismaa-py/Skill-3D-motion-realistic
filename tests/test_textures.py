"""Pemeriksa peta tekstur diuji dengan peta buatan yang cacatnya diketahui."""
import io
import json
import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from helpers import run_cli, save_png

from r3dlib import imaging, textures

N = 256


def periodic(seed, n=N, low=0.0, high=1.0, waves=24, top=20):
    """Pola acak yang kedua tepinya menyambung sempurna."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:n, 0:n] / n * 2 * np.pi
    p = sum(np.sin(rng.integers(4, top) * x * rng.choice([-1, 1]) + rng.integers(4, top) * y + rng.uniform(0, 7)) for _ in range(waves))
    p = (p - p.min()) / (p.max() - p.min())
    return low + (high - low) * p


def srgb(linear):
    a = np.clip(linear, 0, 1)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)


def colour(gray, tone=(1.0, 0.7, 0.4)):
    return gray[..., None] * np.array(tone)


def normal_map(height, strength=6.0):
    gy, gx = np.gradient(height)
    v = np.dstack([-gx * strength, gy * strength, np.ones_like(height)])
    return v / np.linalg.norm(v, axis=2, keepdims=True) * 0.5 + 0.5


def glb_with(path, images):
    """GLB berisi satu material; images = {"base_color": array, "metal_rough": array, "normal": array}."""
    blob, views, pictures = b"", [], []
    for a in images.values():
        b = io.BytesIO()
        Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(b, "PNG")
        data = b.getvalue() + b"\0" * (-len(b.getvalue()) % 4)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(b.getvalue())})
        pictures.append({"bufferView": len(views) - 1, "mimeType": "image/png"})
        blob += data
    where = {k: {"index": i} for i, k in enumerate(images)}
    pbr = {k: where[n] for k, n in (("baseColorTexture", "base_color"), ("metallicRoughnessTexture", "metal_rough")) if n in where}
    mat = {"name": "kulit jeruk", "pbrMetallicRoughness": pbr, **({"normalTexture": where["normal"]} if "normal" in where else {})}
    js = json.dumps({"asset": {"version": "2.0"}, "materials": [mat], "textures": [{"source": i} for i in range(len(pictures))],
                     "images": pictures, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}).encode()
    js += b" " * (-len(js) % 4)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(js) + len(blob)) + struct.pack("<I4s", len(js), b"JSON") + js + struct.pack("<I4s", len(blob), b"BIN\0") + blob)
    return path


class Textures(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def codes(self, role, image, **kw):
        return {n.code for n in textures.check(role, np.asarray(image, dtype=np.float64), **kw)[1]}

    def test_a_healthy_set_has_no_remark(self):
        p = periodic(1)
        self.assertEqual(self.codes("base_color", srgb(colour(p * 0.3 + 0.25)), tile=True), set())
        self.assertEqual(self.codes("roughness", p * 0.3 + 0.3, tile=True), set())
        self.assertEqual(self.codes("metallic", (p > 0.5).astype(float)), set())
        self.assertEqual(self.codes("normal", normal_map(p), tile=True), set())

    def test_one_flat_roughness_value_is_reported(self):
        self.assertIn("rata", self.codes("roughness", np.full((N, N), 0.5)))

    def test_half_metal_is_reported(self):
        self.assertIn("setengah_logam", self.codes("metallic", np.full((N, N), 0.5)))

    def test_impossible_albedo_is_reported(self):
        self.assertIn("terlalu_gelap", self.codes("base_color", srgb(colour(periodic(2) * 0.004))))
        self.assertIn("terlalu_terang", self.codes("base_color", srgb(colour(periodic(2) * 0.02 + 0.97, (1, 1, 1)))))

    def test_dark_metal_colour_is_not_judged_as_paint(self):
        self.assertNotIn("terlalu_terang", self.codes("base_color", srgb(colour(periodic(2) * 0.02 + 0.97, (1, 1, 1))), metal=True))

    def test_an_image_that_is_not_a_normal_map_fails(self):
        levels = {n.code: n.level for n in textures.check("normal", np.random.default_rng(3).random((N, N, 3)))[1]}
        self.assertEqual(levels.get("bukan_normal"), "gagal")

    def test_an_empty_normal_map_is_reported(self):
        self.assertIn("rata", self.codes("normal", np.tile([0.5, 0.5, 1.0], (N, N, 1))))

    def test_visible_seam_is_found_only_when_the_edges_do_not_meet(self):
        whole = srgb(colour(periodic(4) * 0.3 + 0.25))
        cut = whole[:, : int(N * 0.83)]
        self.assertNotIn("sambungan", self.codes("base_color", whole, tile=True))
        self.assertIn("sambungan", self.codes("base_color", cut, tile=True))
        self.assertNotIn("sambungan", self.codes("base_color", cut, tile=False))

    def test_baked_light_is_found_and_flatten_removes_it(self):
        true = colour(periodic(5) * 0.3 + 0.2)
        ramp = np.linspace(0.45, 1.55, N)[None, :, None] * np.linspace(0.8, 1.2, N)[:, None, None]
        lit = np.clip(true * ramp, 0, 1)
        self.assertIn("cahaya_terekam", self.codes("base_color", srgb(lit)))
        flat = textures.flatten(srgb(lit))
        self.assertNotIn("cahaya_terekam", self.codes("base_color", flat))
        got = imaging.srgb_to_linear(flat)
        self.assertGreater(np.corrcoef(got[..., 0].ravel(), true[..., 0].ravel())[0, 1], 0.97)
        self.assertAlmostEqual(got.mean(), lit.mean(), delta=0.02 * lit.mean())
        hue = got[..., 2].mean() / got[..., 0].mean()
        self.assertAlmostEqual(hue, 0.4, delta=0.01)

    def test_unused_atlas_area_is_named_but_not_judged_as_shadow(self):
        hole = np.ones((N, N))
        hole[: N // 3] = 0
        good = srgb(colour(periodic(8) * 0.3 + 0.25)) * hole[..., None]
        self.assertEqual(self.codes("base_color", good), {"kosong"})
        self.assertEqual(self.codes("roughness", hole * 0.5), {"kosong", "rata"})  # lubangnya tidak boleh menyamarkan nilai yang rata
        self.assertEqual(self.codes("metallic", hole), set())  # nol berarti bukan logam, bukan kosong
        lit = np.clip(good * np.linspace(0.3, 1.2, N)[None, :, None], 0, 1)
        self.assertIn("cahaya_terekam", self.codes("base_color", lit))

    def test_memory_counts_mipmaps(self):
        facts, _ = textures.check("roughness", periodic(6))
        self.assertAlmostEqual(facts["gpu_mb"], N * N * 4 * 4 / 3 / 1e6, places=3)

    # ---------------------------------------------------------------- baris perintah

    def test_roles_come_from_file_names(self):
        save_png(self.dir / "meja_roughness.png", np.full((64, 64), 0.4))
        r = run_cli("texture-check.py", "check", self.dir / "meja_roughness.png")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("satu nilai", r.stdout)

    def test_glb_textures_are_checked_by_slot(self):
        p = periodic(7)
        mr = np.dstack([np.ones_like(p), np.full_like(p, 0.5), np.full_like(p, 0.5)])
        f = glb_with(self.dir / "a.glb", {"base_color": srgb(colour(p * 0.3 + 0.25)), "metal_rough": mr, "normal": np.random.default_rng(1).random((N, N, 3))})
        r = run_cli("texture-check.py", "check", f, "--json", self.dir / "a.json")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        rows = json.loads((self.dir / "a.json").read_text(encoding="utf-8"))["textures"]
        found = {(x["role"], n["code"]) for x in rows for n in x["notes"]}
        self.assertEqual(found, {("roughness", "rata"), ("metallic", "setengah_logam"), ("normal", "bukan_normal")})
        self.assertIn("kulit jeruk", r.stdout)

    def test_flatten_writes_a_new_file_and_keeps_the_original(self):
        lit = srgb(np.clip(colour(periodic(8) * 0.3 + 0.2) * np.linspace(0.45, 1.55, N)[None, :, None], 0, 1))
        a = save_png(self.dir / "foto.png", lit)
        before = a.read_bytes()
        r = run_cli("texture-check.py", "flatten", a, self.dir / "albedo.png")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(a.read_bytes(), before)
        self.assertEqual(Image.open(self.dir / "albedo.png").size, (N, N))
        self.assertEqual(run_cli("texture-check.py", "flatten", a, a).returncode, 2)

    def test_clear_messages_for_bad_input(self):
        save_png(self.dir / "entah.png", np.full((32, 32), 0.4))
        for args, word in ((("check", self.dir / "tidak_ada.png"), "tidak"), (("check", self.dir / "entah.png"), "--role")):
            r = run_cli("texture-check.py", *args)
            self.assertEqual(r.returncode, 2)
            self.assertIn(word, r.stderr)
            self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
