import json
import subprocess
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

import numpy as np
from helpers import SCRIPTS

from r3dlib import environment
from r3dlib import imaging as im

NODE, BROWSER = environment.find("node"), environment.find("browser")

PAGE = """<!doctype html><meta charset="utf-8">VIEWPORT<title>uji</title><style>body{margin:0;height:4000px}canvas{position:fixed;inset:0;width:100%;height:100%}</style>
<canvas id="c"></canvas><script>
const c=document.getElementById('c'),gl=c.getContext('webgl2');let tick=0;
const still=matchMedia('(prefers-reduced-motion: reduce)').matches;
function draw(){const p=scrollY/(document.documentElement.scrollHeight-innerHeight);tick++;
 gl.clearColor(p,innerWidth<500?1:0,MOVE?(Math.floor(tick/4)%2)*0.5:0,1);gl.clear(gl.COLOR_BUFFER_BIT);requestAnimationFrame(draw)}
requestAnimationFrame(draw);window.__R3D__={ready:true,stats:()=>({calls:1,triangles:12}),setView:(a)=>{}};EXTRA
</script>"""


@unittest.skipUnless(NODE and BROWSER, "Node atau Chrome/Edge tidak terpasang")
class CaptureCase(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name)
        (self.d / "site").mkdir()

    def tearDown(self):
        self._t.cleanup()

    def capture(self, *args, move="false", extra="", code=0, viewport='<meta name="viewport" content="width=device-width">'):
        (self.d / "site" / "index.html").write_text(PAGE.replace("VIEWPORT", viewport).replace("MOVE", move).replace("EXTRA", extra), encoding="utf-8")
        p = subprocess.run([NODE, str(SCRIPTS / "capture-web.mjs"), str(self.d / "site"), "--out", str(self.d / "qa"), *map(str, args)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        self.assertEqual(p.returncode, code, p.stdout + p.stderr)
        return p.stdout + p.stderr


class Scrolling(CaptureCase):
    def test_each_viewport_and_scroll_position_is_captured(self):
        self.capture("--scroll", "0,0.5,1", "--fps", 0)
        for device, green in (("desktop", 0.0), ("mobile", 1.0)):
            for i, want in enumerate((0.0, 0.5, 1.0)):
                px = im.load(self.d / "qa" / f"{device}-scroll-{int(want * 100):03d}.png")
                np.testing.assert_allclose(px[20, 20, :2], [want, green], atol=0.02, err_msg=f"{device} {i}")
        doc = json.loads((self.d / "qa" / "web.json").read_text(encoding="utf-8"))
        self.assertEqual(doc["schema"], "r3d-evidence/1")
        self.assertEqual(doc["metrics"]["errors"], [])
        self.assertTrue(doc["metrics"]["gpu"])
        self.assertLess(abs((datetime.fromisoformat(doc["created"]) - datetime.now()).total_seconds()), 300)  # jam setempat, seperti script lain


class CameraStops(CaptureCase):
    def test_pictures_are_taken_where_the_camera_stops(self):
        self.capture("--scroll", "stops", "--fps", 0, extra="window.__R3D__.stops=()=>innerWidth<500?[0,0.5,1]:[0,0.25,1]")
        for device, middle in (("desktop", 0.25), ("mobile", 0.5)):
            for i, want in enumerate((0.0, middle, 1.0), 1):
                np.testing.assert_allclose(im.load(self.d / "qa" / f"{device}-stop-{i}.png")[20, 20, 0], want, atol=0.02, err_msg=f"{device} {i}")

    def test_page_without_stops_is_a_clean_error(self):
        out = self.capture("--scroll", "stops", "--fps", 0, "--viewports", "desktop", code=2)
        self.assertIn("__R3D__.stops", out)
        self.assertNotIn("    at ", out)


class Hidden(CaptureCase):
    def test_hidden_elements_do_not_cover_the_scene(self):
        label = "document.body.insertAdjacentHTML('beforeend','<main style=\"position:fixed;inset:0;background:#fff\">teks</main>')"
        for args, want in ((("--hide", "main"), 0.0), ((), 1.0)):
            self.capture("--scroll", "0", "--fps", 0, "--viewports", "desktop", *args, extra=label)
            np.testing.assert_allclose(im.load(self.d / "qa" / "desktop-scroll-000.png")[20, 20, :3], [want] * 3, atol=0.02)


class MobileLayout(CaptureCase):
    def test_missing_viewport_meta_is_reported(self):
        self.assertIn("viewport", self.capture("--scroll", "0", "--fps", 0, "--viewports", "mobile", viewport="", code=1))


class Health(CaptureCase):
    def test_console_error_fails_the_run(self):
        self.assertIn("model gagal dimuat", self.capture("--scroll", "0", "--fps", 0, "--viewports", "desktop",
                                                          extra="console.error('model gagal dimuat')", code=1))


class MissingAsset(CaptureCase):
    def test_missing_asset_fails_the_run(self):
        self.assertIn("hilang.glb", self.capture("--scroll", "0", "--fps", 0, "--viewports", "desktop", extra="fetch('hilang.glb')", code=1))


class FrameRate(CaptureCase):
    def test_frame_rate_is_measured_with_gpu_name(self):
        out = self.capture("--scroll", "0", "--fps", 1.5, "--viewports", "desktop")
        m = json.loads((self.d / "qa" / "web.json").read_text(encoding="utf-8"))["metrics"]
        self.assertGreater(m["desktop"]["fps"], 5)
        self.assertGreater(m["desktop"]["frame_ms_p95"], 0)
        self.assertIn("GPU", out)


class ReducedMotionIgnored(CaptureCase):
    def test_ignoring_reduced_motion_is_reported(self):
        out = self.capture("--scroll", "0", "--fps", 0, "--viewports", "desktop", "--check-reduced-motion", move="true", code=1)
        self.assertIn("prefers-reduced-motion", out)


class ReducedMotionPulse(CaptureCase):
    def test_a_short_pulse_between_pictures_is_not_missed(self):
        """Denyut 67 ms tiap 0,67 detik: empat potret berjeda tetap melewatkannya pada separuh percobaan."""
        for _ in range(2):
            out = self.capture("--scroll", "0", "--fps", 0, "--viewports", "desktop", "--check-reduced-motion", move="tick%20<4", code=1)
            self.assertIn("prefers-reduced-motion", out)


class ReducedMotionRespected(CaptureCase):
    def test_respecting_reduced_motion_passes(self):
        self.capture("--scroll", "0", "--fps", 0, "--viewports", "desktop", "--check-reduced-motion", move="!still")


class Usage(unittest.TestCase):
    @unittest.skipUnless(NODE, "Node tidak terpasang")
    def test_missing_folder_is_a_clean_error(self):
        p = subprocess.run([NODE, str(SCRIPTS / "capture-web.mjs"), "tidak-ada"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 2)
        self.assertIn("tidak ditemukan", p.stderr)
        self.assertNotIn("    at ", p.stderr)


if __name__ == "__main__":
    unittest.main()
