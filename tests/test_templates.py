import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np
from helpers import SCRIPTS, SKILL, box, write_glb

from r3dlib import environment
from r3dlib import imaging as im

NODE = environment.find("node")
WEB = [SKILL / "templates" / "threejs", SKILL / "templates" / "react-three-fiber"]
SHARED = [*(f"src/r3d/{n}.js" for n in ("motion", "stage", "studio", "glass")), "src/product.js", "src/style.css", "public/model.glb", "public/poster.jpg"]


class Structure(unittest.TestCase):
    def test_shared_files_are_identical_in_both_web_templates(self):
        for name in SHARED:
            a, b = ((t / name).read_bytes() for t in WEB)
            self.assertEqual(a, b, name)

    def test_versions_are_pinned_and_equal(self):
        packages = [json.loads((t / "package.json").read_text())["dependencies"] for t in WEB]
        for name in ("three", "three-mesh-bvh"):
            versions = {p[name] for p in packages}
            self.assertEqual(len(versions), 1, name)
            self.assertRegex(versions.pop(), r"^\d+\.\d+\.\d+$")

    def test_reflections_and_scroll_sections_match_the_shots(self):
        shots = re.search(r"export const SHOTS = \{(.*?)\n\};", (WEB[0] / "src/product.js").read_text(encoding="utf-8"), re.S)[1]
        names = set(re.findall(r"^  (\w+): \{", shots, re.M))
        for page in (WEB[0] / "index.html", WEB[1] / "src/App.jsx"):
            self.assertEqual(set(re.findall(r'data-shot="(\w+)"', page.read_text(encoding="utf-8"))), names, page.name)


@unittest.skipUnless(NODE, "Node tidak terpasang")
class MotionLogic(unittest.TestCase):
    def test_camera_path_damping_and_quality(self):
        p = subprocess.run([NODE, "--test", str(SKILL / "tests" / "motion.test.mjs")], capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, re.sub(r"(?m)^\s+at .*\n", "", p.stdout + p.stderr)[-3500:])


MODULES = os.environ.get("R3D_WEB_MODULES")  # folder berisi vanilla/node_modules dan r3f/node_modules hasil npm install


def borrow_modules(page, name):
    """Menautkan node_modules yang sudah terpasang ke salinan template, tanpa menyalin ratusan MB."""
    source = Path(MODULES) / name / "node_modules"
    link = subprocess.run(["cmd", "/c", "mklink", "/J", str(page / "node_modules"), str(source)] if os.name == "nt"
                          else ["ln", "-s", str(source), str(page / "node_modules")], capture_output=True)
    assert link.returncode == 0, link.stderr


def return_modules(page):
    """Tautannya dilepas dulu, supaya node_modules aslinya tidak ikut terhapus bersama foldernya."""
    link = page / "node_modules"
    if link.exists():
        os.rmdir(link) if os.name == "nt" else link.unlink()


@unittest.skipUnless(MODULES and NODE, "isi R3D_WEB_MODULES untuk menguji pelacak sinar kaca")
class GlassTracer(unittest.TestCase):
    def test_surfaces_of_a_filled_glass(self):
        with tempfile.TemporaryDirectory(dir=MODULES) as d:
            page = Path(d)
            shutil.copytree(WEB[0] / "src" / "r3d", page / "src" / "r3d")
            shutil.copy(SKILL / "tests" / "glass.test.mjs", page)
            borrow_modules(page, "vanilla")
            try:
                p = subprocess.run([NODE, "--test", "glass.test.mjs"], cwd=page, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
            finally:
                return_modules(page)
            self.assertEqual(p.returncode, 0, re.sub(r"(?m)^\s+at .*\n", "", p.stdout + p.stderr)[-3500:])


# Balok 40 x 80 x 40 mm di titik nol, tanpa kaca: letaknya di layar bisa dihitung dari shift.
PRODUCT = """
export const MODEL = `${import.meta.env.BASE_URL}model.glb`;
export const TONE = { exposure: 1 };
export const KEY_ASPECT = 0.78;
const shot = (azimuth, shift) => ({ target: [0, 0.04, 0], azimuth, elevation: 6, distance: 0.6, fov: 20, shift: [shift, 0] });
export const SHOTS = { depan: shot(0, 0.18), tutup: shot(45, -0.18), kaca: shot(90, 0.18), utuh: shot(0, -0.18) };
export const LIGHTS = [
  { position: [-0.5, 0.4, 0.5], size: [0.4, 0.6], power: 5, soft: 0.3, target: [0, 0.04, 0] },
  { position: [0.5, 0.3, 0.3], size: [0.2, 0.6], power: 4, soft: 0.3, target: [0, 0.04, 0] },
];
export const PAPER = { color: '#f1ece3', ambient: 0.4, distance: 1, width: 3, height: 3, soft: 0.4 };
export const SHADOW = { opacity: 0.4, blur: 1, color: '#000000' };
export const MATERIALS = { cat: { roughness: 0.6 } };
export const GLASS = null;
"""


@unittest.skipUnless(MODULES and NODE and environment.find("browser"), "isi R3D_WEB_MODULES untuk membangun dan menangkap halaman")
class BuiltPages(unittest.TestCase):
    """Membangun kedua template dengan balok 40 x 80 x 40 mm di titik nol, lalu memeriksa gambarnya."""

    @classmethod
    def setUpClass(cls):
        cls._t = tempfile.TemporaryDirectory(dir=MODULES)
        cls.d = Path(cls._t.name)
        jobs = []
        v, f = box(0.04, 0.08, 0.04)
        v[:, 1] += 0.04
        for name, template in zip(("vanilla", "r3f"), WEB):
            page = cls.d / name
            shutil.copytree(template, page, ignore=shutil.ignore_patterns("node_modules", "dist"))
            write_glb(page / "public" / "model.glb", v, f, color=(0.02, 0.03, 0.06, 1.0))
            (page / "src" / "product.js").write_text(PRODUCT, encoding="utf-8")
            borrow_modules(page, name)
            script = (f"const {{spawnSync}}=require('child_process');const r=(...a)=>{{const p=spawnSync(process.execPath,a,{{cwd:{json.dumps(str(page))},encoding:'utf8'}});"
                      f"process.stdout.write(p.stdout+p.stderr);if(p.status)process.exit(p.status)}};r('node_modules/vite/bin/vite.js','build');"
                      f"r({json.dumps(str(SCRIPTS / 'capture-web.mjs'))},'dist','--out','qa','--scroll','stops','--fps','0','--check-reduced-motion')")
            jobs.append((name, subprocess.Popen([NODE, "-e", script], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")))
        cls.logs = {name: (p.communicate(timeout=170)[0], p.returncode) for name, p in jobs}
        extra = [("vanilla", "dist", "tanpa-teks", ["--scroll", "stops", "--hide", "main"])]
        for name in ("vanilla", "r3f"):
            shutil.copytree(cls.d / name / "dist", cls.d / name / "rusak")
            (cls.d / name / "rusak" / "model.glb").write_bytes(b"bukan glb")
            extra.append((name, "rusak", "rusak", ["--scroll", "0", "--viewports", "desktop", "--timeout", "20", "--hide", "main"]))
        jobs = [((name, label), subprocess.Popen([NODE, str(SCRIPTS / "capture-web.mjs"), folder, "--out", f"qa-{label}", "--fps", "0", *args], cwd=cls.d / name,
                                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace"))
                for name, folder, label, args in extra]
        cls.logs |= {key: (p.communicate(timeout=90)[0], p.returncode) for key, p in jobs}

    @classmethod
    def tearDownClass(cls):
        for name in ("vanilla", "r3f"):
            return_modules(cls.d / name)
        cls._t.cleanup()

    def picture(self, name, shot, folder="qa"):
        return im.load(self.d / name / folder / f"{shot}.png")[..., :3]

    def centre(self, name, shot):
        """Letak mendatar balok gelap itu, sebagai pecahan lebar layar. Teks dibuang karena barisnya tidak pernah segelap ini."""
        dark = self.picture(name, shot).mean(2) < 0.30
        columns = np.nonzero(dark.sum(0) > dark.shape[0] * 0.25)[0]
        self.assertGreater(len(columns), dark.shape[1] * 0.04, f"{name} {shot}: baloknya tidak terlihat")
        return float((columns[0] + columns[-1] + 1) / 2 / dark.shape[1])

    def test_pages_build_and_run_without_errors(self):
        for name in ("vanilla", "r3f"):
            log, code = self.logs[name]
            self.assertEqual(code, 0, f"{name}: {log[-1500:]}")

    def test_broken_model_leaves_the_poster_and_ends_the_wait(self):
        for name in ("vanilla", "r3f"):
            log, code = self.logs[name, "rusak"]
            self.assertEqual(code, 1, log)
            self.assertIn("console:", log, name)
            self.assertNotIn("tidak siap", log, name)
            self.assertGreater(self.picture(name, "desktop-scroll-000", "qa-rusak").std(), 0.03, f"{name}: posternya tidak tampil")

    def test_product_stands_where_the_shot_puts_it(self):
        for name in ("vanilla", "r3f"):
            self.assertAlmostEqual(self.centre(name, "desktop-stop-1"), 0.68, delta=0.02, msg=name)
            self.assertAlmostEqual(self.centre(name, "desktop-stop-2"), 0.32, delta=0.02, msg=name)

    def test_text_is_on_screen_at_every_camera_stop(self):
        log, code = self.logs["vanilla", "tanpa-teks"]
        self.assertEqual(code, 0, log)
        for shot in (f"{device}-stop-{i}" for device in ("desktop", "mobile") for i in range(1, 5)):
            bare = self.picture("vanilla", shot, "qa-tanpa-teks")
            rows = np.nonzero((np.abs(self.picture("vanilla", shot) - bare).mean(2) > 0.15).any(1))[0] / len(bare)
            self.assertGreater(len(rows), 0, f"{shot}: teksnya di luar layar")
            self.assertTrue(rows[0] > 0.03 and rows[-1] < 0.97, f"{shot}: teks terpotong, {rows[0]:.0%} sampai {rows[-1]:.0%}")

    def test_both_templates_draw_the_same_picture(self):
        for shot in ("desktop-stop-1", "desktop-stop-2", "desktop-stop-4", "mobile-stop-2"):
            diff = np.abs(self.picture("vanilla", shot) - self.picture("r3f", shot)).mean()
            self.assertLess(float(diff), 0.004, shot)


if __name__ == "__main__":
    unittest.main()
