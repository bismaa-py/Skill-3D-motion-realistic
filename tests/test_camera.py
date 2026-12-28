import unittest

import numpy as np
from helpers import box, sphere

from r3dlib import camera as cam

W, H = 1920, 1080


def synthetic(location, target, lens, roll=0.0):
    """Kamera acuan independen dari kode yang diuji: konvensi Blender (-Z depan, +Y atas)."""
    loc, tgt = np.array(location, float), np.array(target, float)
    back = (loc - tgt) / np.linalg.norm(loc - tgt)
    right = np.cross([0, 0, 1.0], back)
    right /= np.linalg.norm(right)
    up = np.cross(back, right)
    c, s = np.cos(roll), np.sin(roll)
    r = np.stack([c * right + s * up, -s * right + c * up, back], axis=1)
    f = lens / 36.0 * W

    def project(p):
        q = (np.asarray(p, float) - loc) @ r
        return np.stack([W / 2 + f * q[:, 0] / -q[:, 2], H / 2 - f * q[:, 1] / -q[:, 2]], axis=1)
    return project


class SolveCamera(unittest.TestCase):
    def setUp(self):
        self.pts = box(0.06, 0.03, 0.10)[0]

    def test_recovers_exact_camera_and_lens(self):
        loc = np.array([0.18, -0.42, 0.16])
        project = synthetic(loc, [0, 0, 0.0], 85.0, roll=0.05)
        c = cam.solve(self.pts, project(self.pts), (W, H))
        self.assertLess(c.rms_px, 0.05)
        self.assertLess(np.linalg.norm(c.location - loc) / np.linalg.norm(loc), 0.01)
        self.assertAlmostEqual(c.lens_mm, 85.0, delta=0.85)
        np.testing.assert_allclose(c.project(self.pts), project(self.pts), atol=0.1)

    def test_known_lens_needs_only_four_points(self):
        loc = np.array([-0.2, -0.5, 0.25])
        project = synthetic(loc, [0, 0, 0.01], 50.0)
        idx = [0, 1, 4, 6]
        c = cam.solve(self.pts[idx], project(self.pts[idx]), (W, H), lens_mm=50.0)
        self.assertLess(np.linalg.norm(c.location - loc) / np.linalg.norm(loc), 0.02)

    def test_survives_one_pixel_click_noise(self):
        rng = np.random.default_rng(0)
        loc = np.array([0.25, -0.35, 0.2])
        project = synthetic(loc, [0, 0, 0], 70.0)
        c = cam.solve(self.pts, project(self.pts) + rng.normal(0, 1.0, (8, 2)), (W, H))
        self.assertLess(c.rms_px, 2.0)
        self.assertLess(np.linalg.norm(c.location - loc) / np.linalg.norm(loc), 0.08)

    def test_too_few_points_is_an_error(self):
        project = synthetic([0.2, -0.4, 0.2], [0, 0, 0], 50.0)
        with self.assertRaisesRegex(cam.CameraError, "titik"):
            cam.solve(self.pts[:3], project(self.pts[:3]), (W, H))

    def test_blender_export_reproduces_projection(self):
        project = synthetic([0.18, -0.42, 0.16], [0, 0, 0], 85.0)
        b = cam.solve(self.pts, project(self.pts), (W, H)).to_blender()
        m = np.array(b["matrix_world"])
        self.assertAlmostEqual(np.linalg.det(m[:3, :3]), 1.0, places=6)
        q = (self.pts - m[:3, 3]) @ m[:3, :3]
        f = b["lens_mm"] / b["sensor_width_mm"] * W
        uv = np.stack([W / 2 + f * q[:, 0] / -q[:, 2], H / 2 - f * q[:, 1] / -q[:, 2]], axis=1)
        np.testing.assert_allclose(uv, project(self.pts), atol=0.1)

    def test_cropped_photo_needs_a_free_image_centre(self):
        # Foto produk hampir selalu dipotong rapat, jadi sumbu lensa tidak lagi di tengah gambar.
        loc, size = np.array([-0.15, -0.35, 0.40]), (700, 900)
        uv = synthetic(loc, [0.07, 0.03, -0.03], 85.0)(self.pts) - [90, 0]  # objek di pinggir foto asli
        plain, free = cam.solve(self.pts, uv, size), cam.solve(self.pts, uv, size, cropped=True)
        self.assertGreater(plain.rms_px, 20 * free.rms_px)
        self.assertTrue(any("dipotong" in w for w in plain.warnings), plain.warnings)
        self.assertLess(free.rms_px, 0.05)
        self.assertLess(np.linalg.norm(free.location - loc) / np.linalg.norm(loc), 0.01)
        np.testing.assert_allclose(free.centre, [W / 2 - 90, H / 2], atol=2.0)
        self.assertFalse(any("dipotong" in w for w in free.warnings))

    def test_cropped_solution_reaches_blender_as_lens_shift(self):
        uv = synthetic([-0.15, -0.35, 0.40], [0, 0, 0], 85.0)(self.pts) - [420, 90]
        b = cam.solve(self.pts, uv, (700, 900), cropped=True).to_blender()
        self.assertAlmostEqual(b["shift_x"], (350 - (W / 2 - 420)) / 900, delta=0.003)
        self.assertAlmostEqual(b["shift_y"], ((H / 2 - 90) - 450) / 900, delta=0.003)

    def test_cropped_photo_needs_seven_points(self):
        uv = synthetic([-0.15, -0.35, 0.40], [0, 0, 0], 85.0)(self.pts)
        with self.assertRaisesRegex(cam.CameraError, "7 titik"):
            cam.solve(self.pts[:6], uv[:6], (700, 900), cropped=True)

    def rounded(self):
        """Balok 60 x 30 x 100 mm dengan rusuk radius 4 mm: titik di sudutnya tidak pernah tepat."""
        ball = sphere(0.004, 24, 48)[0]
        return np.vstack([ball + np.sign(c) * (np.abs(c) - 0.004) for c in self.pts])

    def test_outline_corrects_clicks_on_rounded_corners(self):
        loc = np.array([-0.15, -0.35, 0.40])
        project = synthetic(loc, [0, 0, 0], 85.0)
        body = self.rounded()
        clicks = project(np.sign(self.pts) * (np.abs(self.pts) - 0.004 + 0.004 / 3 ** 0.5))  # puncak rusuk yang membulat
        rough = cam.solve(self.pts, clicks, (W, H))
        fine = cam.refine(rough, body, project(body), self.pts, clicks)
        miss = lambda c: np.linalg.norm(c.location - loc) / np.linalg.norm(loc)
        self.assertGreater(rough.rms_px, 2)
        self.assertLess(fine.rms_px, 0.5)
        self.assertLess(miss(fine), 0.02)
        self.assertLess(miss(fine), 0.4 * miss(rough))

    def test_outline_keeps_the_rotation_it_cannot_see(self):
        # Garis luar bola sama dari segala putaran; putaran dari titik harus bertahan.
        ball = sphere(0.04, 48, 96)[0]
        project = synthetic([0.1, -0.5, 0.2], [0, 0, 0], 85.0)
        marks = np.array([[0.04, 0, 0], [0, -0.04, 0], [0, 0, 0.04], [0.023, -0.023, 0.023], [0.0283, -0.0283, 0], [0, -0.0283, 0.0283]])
        rough = cam.solve(marks, project(marks) + [3, -2], (W, H))
        fine = cam.refine(rough, ball, project(ball), marks, project(marks) + [3, -2])
        self.assertLess(np.linalg.norm(fine.project(marks) - project(marks), axis=1).max(), 6)

    def test_portrait_image_uses_long_side_for_lens(self):
        # Blender memakai sensor_fit AUTO: lebar sensor berlaku untuk sisi gambar terpanjang.
        loc, w, h = np.array([0.0, -0.6, 0.05]), 1080, 1920
        f = 85.0 / 36.0 * h
        q = self.pts - loc
        r = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)
        q = q @ r
        uv = np.stack([w / 2 + f * q[:, 0] / -q[:, 2], h / 2 - f * q[:, 1] / -q[:, 2]], axis=1)
        self.assertAlmostEqual(cam.solve(self.pts, uv, (w, h)).lens_mm, 85.0, delta=2.0)


if __name__ == "__main__":
    unittest.main()
