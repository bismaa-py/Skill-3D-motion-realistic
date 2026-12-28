"""Contoh harus jalan dari salinan bersih, dan hasilnya harus lolos alat ukur skill ini sendiri."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import SKILL
from PIL import Image

from r3dlib import environment

BLENDER = environment.find("blender")


@unittest.skipUnless(BLENDER, "Blender tidak terpasang")
class Example(unittest.TestCase):
    def workspace(self, name):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = Path(t.name) / name
        shutil.copytree(SKILL / "examples" / name, self.dir, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(SKILL / "templates" / "blender" / "r3d_blender.py", self.dir)

    def python(self, *args, code=0):
        p = subprocess.run([sys.executable, *map(str, args)], cwd=self.dir, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=160)
        self.assertEqual(p.returncode, code, p.stdout[-3000:] + p.stderr[-3000:])
        return p.stdout

    def blender(self, scene, *args):
        return self.python(SKILL / "scripts" / "run-blender.py", scene, "--need-gb", "0.6", "--wait", "1", "--", *args)

    def looks_rendered(self, path, size):
        im = Image.open(self.dir / path).convert("L")
        self.assertEqual(im.size, size)
        low, high = im.getextrema()
        self.assertGreater(high - low, 60, path)  # gambar kosong atau hitam hampir tanpa kontras


class Perfume(Example):
    def test_bottle_matches_the_catalogue_and_renders(self):
        self.workspace("botol-parfum")
        self.blender("botol.py", "--shot", "ukur")
        self.python(SKILL / "scripts" / "geometry-validation.py", "render/botol-ukur.glb", "--targets", "targets.json")
        self.blender("botol.py", "--shot", "hero", "--scale", "0.12", "--samples", "4")
        self.looks_rendered("render/hero.png", (230, 129))


class Orange(Example):
    def test_fruit_matches_its_targets_and_renders(self):
        self.workspace("jeruk")
        self.blender("jeruk.py", "--shot", "glb", "--detail", "6")
        self.python(SKILL / "scripts" / "geometry-validation.py", "render/jeruk.glb", "--targets", "targets.json", "--allow-open")
        self.blender("jeruk.py", "--shot", "poster", "--detail", "6", "--scale", "0.12", "--samples", "4")
        self.looks_rendered("render/poster.png", (172, 216))

    def test_runs_in_place_with_the_library_from_the_templates(self):
        with tempfile.TemporaryDirectory() as t:
            self.dir = Path(t)
            self.blender(SKILL / "examples" / "jeruk" / "jeruk.py", "--shot", "glb", "--detail", "4", "--out", t)
            self.assertTrue((self.dir / "jeruk.glb").is_file())


class Basketball(Example):
    def test_ball_follows_the_rules_and_never_enters_the_floor(self):
        self.workspace("bola-basket")
        self.python("simulasi.py")
        peaks = [p["height_mm"] for p in json.loads((self.dir / "gerak.json").read_text())["peaks"]]
        self.assertTrue(1035 <= peaks[0] <= 1085, peaks)
        self.assertEqual(peaks, sorted(peaks, reverse=True))
        self.python("tekstur.py", "--ball", "1024", "--floor", "512")
        log = self.blender("bola.py", "--shot", "cek", "--detail", "6")
        self.assertGreater(float(re.search(r"penetrasi terdalam (-?[\d.]+)", log)[1]), -0.01)
        self.blender("bola.py", "--shot", "kontak", "--detail", "6", "--scale", "0.15", "--samples", "4")
        self.looks_rendered("render/kontak.png", (225, 150))
