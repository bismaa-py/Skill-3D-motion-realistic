import csv
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import numpy as np
from helpers import disk, run_cli, save_png, write_pdf
from PIL import Image

from r3dlib import environment, research, video
from r3dlib import imaging as im

CLI = "reference-analysis.py"


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class ResearchCase(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name)
        self.r = self.d / "research"

    def tearDown(self):
        self._t.cleanup()

    def cli(self, *args, code=0):
        p = run_cli(CLI, *args, "--dir", self.r)
        self.assertEqual(p.returncode, code, p.stdout + p.stderr)
        self.assertNotIn("Traceback", p.stderr)
        return p.stdout + p.stderr

    def manifest(self):
        return json.loads((self.r / "manifest.json").read_text(encoding="utf-8"))

    def photo(self, name, seed):
        rng = np.random.default_rng(seed)
        img = np.full((200, 260, 3), 0.92)
        img[disk(200, 260, 90 + 10 * seed, 100, 40 + 3 * seed)] = rng.random(3) * 0.7
        return save_png(self.d / name, img)


class Workflow(ResearchCase):
    def test_init_creates_requested_structure_and_never_overwrites(self):
        self.cli("init", "--object", "jeruk navel")
        for f in ("references", "sources.md", "dimensions.md", "material-analysis.md", "motion-analysis.md", "visual-breakdown.md"):
            self.assertTrue((self.r / f).exists(), f)
        note = self.r / "material-analysis.md"
        note.write_text("catatan saya", encoding="utf-8")
        self.cli("init", "--object", "jeruk navel")
        self.assertEqual(note.read_text(encoding="utf-8"), "catatan saya")

    def test_gate_stays_closed_until_images_are_inspected(self):
        r = research.Research(self.r)
        r.init("bola", "")
        for i in range(3):
            r.register(self.photo(f"f{i}.png", i).read_bytes(), f"f{i}", source="foto pengguna")
        self.assertIn("0 dari 3", self.cli("status", "--min", 3, "--reason", "objek uji sederhana", code=1))
        for i in range(3):
            r.tag(f"ref-0{i + 1}", ["front"], "siluet bulat utuh, tepi tajam, latar putih merata")
        r.dimension("diameter", 73, "mm", "estimated", "ref-01", "")
        for f in research.TEMPLATES:
            (self.r / f).write_text("hasil pengamatan lengkap", encoding="utf-8")
        self.assertIn("LULUS", self.cli("status", "--min", 3, "--reason", "objek uji sederhana"))

    def test_lower_minimum_needs_a_reason(self):
        self.cli("init", "--object", "bola")
        self.assertIn("--reason", self.cli("status", "--min", 2, code=2))

    def test_unfilled_templates_keep_gate_closed(self):
        self.cli("init", "--object", "bola")
        self.assertIn("visual-breakdown.md", self.cli("status", code=1))

    def test_tag_requires_real_observation(self):
        self.cli("init", "--object", "bola")
        self.cli("add", self.photo("a.png", 1), "--source", "foto pengguna")
        self.assertIn("pengamatan", self.cli("tag", "ref-01", "--view", "front", "--note", "ok", code=2))
        self.assertIn("ref-09", self.cli("tag", "ref-09", "--view", "front", "--note", "siluet bulat utuh dan jelas", code=2))

    def test_verified_dimension_needs_a_source(self):
        self.cli("init", "--object", "bola")
        self.assertIn("sumber", self.cli("dimension", "diameter", 73, "mm", "--status", "verified", code=2))
        self.cli("dimension", "diameter", 73, "mm", "--status", "verified", "--source", "https://contoh.id/spesifikasi")
        self.assertIn("verified", (self.r / "dimensions.md").read_text(encoding="utf-8"))

    def test_analyze_reports_duplicates_and_builds_sheet(self):
        self.cli("init", "--object", "bola")
        a = self.photo("a.png", 1)
        self.cli("add", a, "--source", "foto pengguna")
        self.cli("add", self.photo("b.png", 5), "--source", "foto pengguna")
        self.assertIn("sudah ada", self.cli("add", a, "--source", "foto pengguna", code=2))
        self.cli("analyze")
        rep = json.loads((self.r / "analysis.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rep["references"]), 2)
        self.assertAlmostEqual(rep["references"][0]["silhouette"]["aspect_ratio"], 1.0, delta=0.05)
        self.assertTrue((self.r / "references-sheet.png").is_file())


class Download(ResearchCase):
    def setUp(self):
        super().setUp()
        web = self.d / "web"
        web.mkdir()
        save_png(web / "foto.png", np.full((60, 80, 3), 0.4))
        (web / "blokir.jpg").write_text("<html>Forbidden</html>")
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(web)))
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.srv.server_port}"
        self.cli("init", "--object", "bola")

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        super().tearDown()

    def test_download_is_logged_with_source_and_license(self):
        self.cli("fetch", "--url", f"{self.base}/foto.png", "--page", "https://contoh.id/foto", "--license", "CC BY 4.0", "--author", "A")
        ref = self.manifest()["references"][0]
        self.assertTrue((self.r / ref["file"]).is_file())
        self.assertFalse(ref["inspected"])
        text = (self.r / "sources.md").read_text(encoding="utf-8")
        self.assertIn("https://contoh.id/foto", text)
        self.assertIn("CC BY 4.0", text)

    def test_html_page_is_not_accepted_as_photo(self):
        self.cli("fetch", "--url", f"{self.base}/blokir.jpg", code=2)
        self.assertEqual(self.manifest()["references"], [])
        self.assertEqual(list((self.r / "references").iterdir()), [])

    def test_missing_file_is_reported(self):
        self.assertIn("404", self.cli("fetch", "--url", f"{self.base}/tidak-ada.png", code=2))


RED, GREEN, BLUE, WHITE = (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255)


class PdfPages(ResearchCase):
    def catalogue(self, copies=1):
        """Halaman 1 merah di kiri atas, halaman 2 biru di kanan bawah, halaman 3 tegak dan hijau di bawah."""
        return write_pdf(self.d / "katalog kaca.pdf", [(200, 100, "1 0 0 rg 0 50 100 50 re f"), (200, 100, "0 0 1 rg 100 0 100 50 re f"),
                                                       (100, 200, "0 1 0 rg 0 0 100 100 re f")] * copies)

    def read(self, name):
        with Image.open(self.r / "documents" / "katalog kaca" / name) as img:
            return img.convert("RGB")

    def test_a_pdf_given_as_photo_points_to_the_right_command(self):
        self.cli("init", "--object", "botol")
        self.assertIn("pages", self.cli("add", self.catalogue(), "--source", "katalog", code=2))

    def test_a_web_page_saved_as_pdf_is_refused(self):
        f = self.d / "blokir.pdf"
        f.write_text("<!doctype html><title>Access denied</title>", encoding="utf-8")
        self.assertIn("bukan PDF", self.cli("pages", f, "--pages", "1", code=2))

    @unittest.skipUnless(sys.platform == "win32", "perender PDF bawaan Windows")
    def test_chosen_pages_become_images_of_the_asked_width(self):
        self.cli("pages", self.catalogue(), "--pages", "2-3", "--width", 400)
        self.assertEqual(sorted(p.name for p in (self.r / "documents" / "katalog kaca").iterdir()), ["page-02.png", "page-03.png"])
        second, third = self.read("page-02.png"), self.read("page-03.png")
        self.assertEqual((second.size, third.size), ((400, 200), (400, 800)))
        self.assertEqual([second.getpixel(p) for p in ((100, 50), (300, 50), (100, 150), (300, 150))], [WHITE, WHITE, WHITE, BLUE])
        self.assertEqual([third.getpixel(p) for p in ((200, 200), (200, 600))], [WHITE, GREEN])

    @unittest.skipUnless(sys.platform == "win32", "perender PDF bawaan Windows")
    def test_a_short_pdf_needs_no_page_numbers_but_a_long_one_does(self):
        self.cli("pages", self.catalogue(), "--width", 300)
        self.assertEqual(self.read("page-01.png").getpixel((75, 40)), RED)
        self.assertEqual(len(list((self.r / "documents" / "katalog kaca").iterdir())), 3)
        self.assertIn("30 halaman", self.cli("pages", self.catalogue(copies=10), code=2))

    @unittest.skipUnless(sys.platform == "win32", "perender PDF bawaan Windows")
    def test_wrong_page_numbers_and_damaged_files_are_explained(self):
        pdf = self.catalogue()
        self.assertIn("3 halaman", self.cli("pages", pdf, "--pages", "2", "9", code=2))
        self.assertIn("5-8", self.cli("pages", pdf, "--pages", "dua", code=2))
        self.assertFalse((self.r / "documents").exists())
        pdf.write_bytes(b"%PDF-1.4\nterpotong saat diunduh")
        out = self.cli("pages", pdf, "--pages", "1", code=2)
        self.assertRegex(out, r"tidak bisa dibuka.*\(Windows: .+\)")

    @unittest.skipUnless(sys.platform == "win32", "perender PDF bawaan Windows")
    def test_an_unwritable_folder_is_not_blamed_on_the_pdf(self):
        pdf, taken = self.catalogue(), self.d / "sudah-ada.txt"
        taken.write_text("milik orang lain", encoding="utf-8")
        out = self.cli("pages", pdf, "--pages", "1", "--out", taken, code=2)
        self.assertIn("sudah-ada.txt", out)
        self.assertNotIn("rusak", out)
        self.assertEqual(taken.read_text(encoding="utf-8"), "milik orang lain")


class UnderLoad(unittest.TestCase):
    """Penyedia gambar sering sibuk. Pencarian tidak boleh tersandera olehnya."""

    def setUp(self):
        self.waits = []
        p = mock.patch.object(research.time, "sleep", self.waits.append)
        p.start()
        self.addCleanup(p.stop)

    def test_busy_provider_does_not_hold_up_the_other(self):
        def http(url, **_):
            if "openverse" in url:
                return json.dumps({"results": [{"title": "Botol", "url": "https://x/a.jpg", "license": "by", "license_version": "2.0", "width": 9, "height": 9}]}).encode()
            return b'{"error": {"info": "Search is currently too busy"}}'
        with mock.patch.object(research, "http", http):
            items, notes = research.search("perfume", "all", 5, False)
        self.assertEqual([x["title"] for x in items], ["Botol"])
        self.assertIn("too busy", notes[0])
        self.assertLessEqual(sum(self.waits), 5)

    def serve(self, *answers):
        left = list(answers)

        class Handler(SimpleHTTPRequestHandler):
            def do_GET(self):
                code, headers = left.pop(0)
                self.send_response(code)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(b"isi")

            def log_message(self, *_):
                pass
        srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        return f"http://127.0.0.1:{srv.server_port}/a"

    def test_rate_limit_waits_as_long_as_the_server_asks(self):
        self.assertEqual(research.http(self.serve((429, {"Retry-After": "7"}), (200, {}))), b"isi")
        self.assertEqual(self.waits, [7])

    def test_gives_up_without_a_pointless_last_wait(self):
        with self.assertRaisesRegex(research.UsageError, "HTTP 503"):
            research.http(self.serve(*[(503, {})] * 3))
        self.assertEqual(len(self.waits), 2)


class Measuring(ResearchCase):
    def test_measure_converts_pixels_with_known_length(self):
        self.cli("init", "--object", "bola")
        self.cli("add", self.photo("a.png", 1), "--source", "foto pengguna")
        out = self.cli("measure", "ref-01", "--known", "10,10,110,10=50", "--target", "20,20,20,80", "--name", "tinggi")
        self.assertIn("30.0", out)
        self.assertEqual(self.manifest()["dimensions"][0]["status"], "estimated")

    def test_track_reports_gravity_and_restitution(self):
        frames = self.d / "frames"
        frames.mkdir()
        t = np.arange(0, 1.9, 1 / 30)
        h, v, y = [], 0.0, 1.2
        for _ in t:  # integrasi halus, pantulan e = 0,7
            h.append(y)
            for _ in range(200):
                v -= 9.81 / 6000
                y += v / 6000
                if y < 0:
                    y, v = 0.0, -0.7 * v
        for i, y in enumerate(h):
            img = np.full((300, 120, 3), 0.3)
            img[disk(300, 120, 60, 280 - 24 - y * 200, 24)] = [0.9, 0.45, 0.1]
            save_png(frames / f"{i:04d}.png", img)
        out = self.d / "gerak.json"
        self.cli("track", frames, "--fps", 30, "--object-size", 0.24, "--gravity", 9.81, "--evidence", out)
        m = json.loads(out.read_text(encoding="utf-8"))["metrics"]
        self.assertAlmostEqual(m["restitution"][0], 0.7, delta=0.04)
        self.assertLess(m["gravity_relative_error"], 0.08)
        with open(out.with_suffix(".csv"), encoding="utf-8") as fh:
            self.assertEqual(len(list(csv.DictReader(fh))), len(t))



@unittest.skipUnless(environment.find("ffmpeg"), "FFmpeg tidak terpasang")
class VideoFrames(ResearchCase):
    def test_extracted_frame_n_shows_the_moment_n_over_fps(self):
        src = self.d / "asli"
        src.mkdir()
        for i in range(48):  # terang frame ke-i = i/50, jadi isi gambar menunjukkan waktunya
            save_png(src / f"{i:03d}.png", np.full((64, 64, 3), i / 50))
        clip = self.d / "klip.mkv"
        subprocess.run([environment.find("ffmpeg"), "-v", "error", "-framerate", "24", "-i", str(src / "%03d.png"), "-c:v", "ffv1", "-pix_fmt", "bgr0", str(clip)], check=True)
        self.assertEqual(video.probe(clip)["fps"], 24)
        self.cli("frames", clip, "--fps", 4, "--out", self.d / "hasil")
        shown = [round(float(im.load(f)[32, 32, 0]) * 50) for f in video.frame_files(self.d / "hasil")]
        self.assertEqual(shown, [0, 6, 12, 18, 24, 30, 36, 42])


if __name__ == "__main__":
    unittest.main()
