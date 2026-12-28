import tempfile
import unittest
from pathlib import Path

import numpy as np
from helpers import disk, ellipse, save_png
from PIL import Image

from r3dlib import imaging as im


class SilhouetteMetrics(unittest.TestCase):
    def test_iou_of_half_overlapping_rectangles_is_one_third(self):
        a = np.zeros((100, 200), bool)
        b = a.copy()
        a[20:80, 20:100] = True
        b[20:80, 60:140] = True
        self.assertAlmostEqual(im.iou(a, b), 1 / 3, places=6)

    def test_boundary_distance_of_shifted_square_equals_shift(self):
        a = np.zeros((200, 200), bool)
        a[50:150, 50:150] = True
        b = np.roll(a, 6, axis=1)
        d = im.boundary_distance(a, b)
        self.assertAlmostEqual(d["max_px"], 6.0, delta=0.01)
        self.assertLess(d["mean_px"], 6.0)

    def test_uniform_alignment_recovers_scale_and_shift(self):
        ref = disk(300, 300, 150, 150, 90)
        src = disk(300, 300, 110, 180, 60)
        sim = im.fit_similarity(src, ref)
        self.assertAlmostEqual(sim.scale, 1.5, delta=0.01)
        self.assertGreater(im.iou(im.warp_mask(src, sim, ref.shape), ref), 0.98)

    def test_alignment_does_not_hide_wrong_proportions(self):
        # Elips sama luas dengan rasio sumbu 1,2 terhadap lingkaran: IoU analitis 0,891.
        s = np.sqrt(1.2)
        ref = disk(400, 400, 200, 200, 120)
        src = ellipse(400, 400, 200, 200, 120 * s, 120 / s)
        sim = im.fit_similarity(src, ref)
        self.assertAlmostEqual(im.iou(im.warp_mask(src, sim, ref.shape), ref), 0.891, delta=0.01)

    def test_empty_mask_is_rejected(self):
        with self.assertRaises(im.ImageError):
            im.fit_similarity(np.zeros((10, 10), bool), disk(10, 10, 5, 5, 3))


class ColourMetrics(unittest.TestCase):
    def test_delta_e2000_matches_published_pairs(self):
        # Pasangan uji Sharma, Wu, Dalal (2005).
        pairs = [((50, 2.6772, -79.7751), (50, 0, -82.7485), 2.0425),
                 ((50, -1.3802, -84.2814), (50, 0, -82.7485), 1.0000),
                 ((50, 2.5, 0), (50, 0, -2.5), 4.3065),
                 ((50, 2.5, 0), (73, 25, -18), 27.1492),
                 ((60.2574, -34.0099, 36.2677), (60.4626, -34.1751, 39.4387), 1.2644),
                 ((22.7233, 20.0904, -46.6940), (23.0331, 14.9730, -42.5619), 2.0373),
                 ((2.0776, 0.0795, -1.1350), (0.9033, -0.0636, -0.5514), 0.9082)]
        for a, b, expected in pairs:
            got = float(im.delta_e2000(np.array([a], float), np.array([b], float))[0])
            self.assertAlmostEqual(got, expected, places=3, msg=f"{a} vs {b}")

    def test_srgb_red_converts_to_known_lab(self):
        lab = im.srgb_to_lab(np.array([[[1.0, 0.0, 0.0], [1.0, 1.0, 1.0]]]))
        np.testing.assert_allclose(lab[0, 0], [53.24, 80.09, 67.20], atol=0.05)
        np.testing.assert_allclose(lab[0, 1], [100, 0, 0], atol=0.02)


class Similarity(unittest.TestCase):
    def test_ssim_of_constant_images_matches_formula(self):
        a, b = np.full((64, 64), 0.5), np.full((64, 64), 0.25)
        self.assertAlmostEqual(im.ssim(a, b), (2 * 0.5 * 0.25 + 1e-4) / (0.5 ** 2 + 0.25 ** 2 + 1e-4), places=5)

    def test_ssim_is_one_for_identical_and_drops_with_noise(self):
        rng = np.random.default_rng(1)
        a = im.gaussian(rng.random((96, 96)), 2.0)
        self.assertAlmostEqual(im.ssim(a, a), 1.0, places=6)
        self.assertLess(im.ssim(a, np.clip(a + rng.normal(0, 0.1, a.shape), 0, 1)), 0.8)

    def test_texture_distance_separates_smooth_from_pored_surface(self):
        rng = np.random.default_rng(2)
        pores = np.clip(0.5 + im.gaussian(rng.normal(0, 1, (128, 128)), 1.2) * 0.4, 0, 1)
        other_pores = np.clip(0.5 + im.gaussian(rng.normal(0, 1, (128, 128)), 1.2) * 0.4, 0, 1)
        flat = np.full((128, 128), 0.5)
        mask = np.ones((128, 128), bool)
        self.assertLess(im.texture_distance(pores, other_pores, mask), 0.15)
        self.assertGreater(im.texture_distance(pores, flat, mask), 0.5)


class MaskExtraction(unittest.TestCase):
    def test_uses_alpha_channel_when_present(self):
        m = disk(120, 160, 80, 60, 40)
        rgba = np.dstack([np.full((120, 160, 3), 0.5), m.astype(float)])
        r = im.extract_mask(rgba)
        self.assertEqual(r.method, "alpha")
        self.assertGreater(im.iou(r.mask, m), 0.99)

    def test_segments_object_on_gradient_background(self):
        h, w = 240, 320
        bg = np.repeat(np.linspace(0.86, 0.96, h)[:, None], w, 1)[..., None] * np.ones(3)
        m = disk(h, w, 160, 120, 70)
        img = bg.copy()
        img[m] = [0.93, 0.48, 0.06]
        img[disk(h, w, 140, 100, 8)] = [0.97, 0.94, 0.90]  # highlight mirip latar harus tetap terisi
        r = im.extract_mask(img)
        self.assertEqual(r.method, "border")
        self.assertGreater(im.iou(r.mask, m), 0.97)
        self.assertGreater(r.confidence, 0.6)

    def test_reports_low_confidence_when_background_is_cluttered(self):
        rng = np.random.default_rng(3)
        img = im.gaussian(rng.random((160, 160, 3)), 3.0)
        img = (img - img.min()) / (img.max() - img.min())
        self.assertLess(im.extract_mask(img).confidence, 0.4)


class ImageQuality(unittest.TestCase):
    def test_noise_estimate_matches_added_sigma(self):
        rng = np.random.default_rng(4)
        img = np.repeat(np.linspace(0.3, 0.6, 200)[:, None], 200, 1) + rng.normal(0, 0.02, (200, 200))
        self.assertAlmostEqual(im.noise_sigma(img), 0.02, delta=0.003)

    def test_counts_planted_fireflies(self):
        img = np.full((120, 120), 0.2)
        for y, x in [(10, 10), (40, 90), (77, 33), (100, 100), (60, 60)]:
            img[y, x] = 1.0
        self.assertEqual(im.count_fireflies(img), 5)

    def test_fireflies_ignore_real_highlight_edges(self):
        img = np.full((120, 120), 0.2)
        img[disk(120, 120, 60, 60, 12)] = 1.0
        self.assertEqual(im.count_fireflies(img), 0)

    def test_fireflies_ignore_thin_glints_along_an_edge(self):
        img = np.full((120, 120), 0.2)
        img[60, :] = 0.5 + 0.12 * np.sin(np.arange(120) * 0.9)  # garis kilau di rusuk kaca, terangnya naik turun
        img[np.arange(100), np.arange(100)] = 0.5 + 0.12 * np.cos(np.arange(100) * 0.7)
        self.assertEqual(im.count_fireflies(img), 0)
        img[20, 90] = 1.0
        self.assertEqual(im.count_fireflies(img), 1)

    def test_second_seed_separates_fireflies_from_real_glints(self):
        # Kilau pori jeruk ada di tempat yang sama pada kedua render; firefly berpindah mengikuti seed.
        rng = np.random.default_rng(8)
        spots = rng.integers(8, 112, (30, 2))
        a, b = np.full((120, 120), 0.2), np.full((120, 120), 0.2)
        for y, x in spots:
            a[y, x], b[y, x] = 0.9, 0.5
        a[5, 60] = a[115, 3] = b[60, 5] = 1.0
        self.assertGreater(im.count_fireflies(a), 20)
        self.assertEqual(im.count_fireflies(a, repeat=b), 2)

    def test_sharp_image_scores_higher_than_blurred(self):
        rng = np.random.default_rng(5)
        a = rng.random((100, 100))
        self.assertGreater(im.sharpness(a), 5 * im.sharpness(im.gaussian(a, 2.0)))

    def test_hash_groups_resized_copies_only(self):
        rng = np.random.default_rng(6)
        a = im.gaussian(rng.random((256, 256)), 12)
        b = im.gaussian(rng.random((256, 256)), 12)
        norm = lambda x: (x - x.min()) / (x.max() - x.min())
        a, b = norm(a), norm(b)
        small = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((128, 128))) / 255.0
        self.assertLessEqual(im.hash_distance(im.dhash(a), im.dhash(small)), 6)
        self.assertGreater(im.hash_distance(im.dhash(a), im.dhash(b)), 12)


class Loading(unittest.TestCase):
    def test_non_image_gives_readable_error(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "palsu.jpg"
            p.write_text("<html>403</html>")
            with self.assertRaisesRegex(im.ImageError, "palsu.jpg"):
                im.load(p)

    def test_roundtrip_keeps_values(self):
        with tempfile.TemporaryDirectory() as d:
            p = save_png(Path(d) / "a.png", np.full((8, 9, 3), 0.5))
            img = im.load(p)
            self.assertEqual(img.shape, (8, 9, 3))
            self.assertAlmostEqual(float(img.mean()), 0.5, delta=0.01)

    def test_contact_sheet_contains_every_image(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            ps = [save_png(d / f"{i}.png", np.full((60, 80, 3), 0.1 * i)) for i in range(1, 6)]
            out = im.contact_sheet(ps, [f"foto {i}" for i in range(5)], d / "sheet.png", columns=3, cell=100)
            with Image.open(out) as sheet:
                w, h = sheet.size
            self.assertGreaterEqual(w, 300)
            self.assertGreaterEqual(h, 200)


if __name__ == "__main__":
    unittest.main()
