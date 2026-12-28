import tempfile
import tracemalloc
import unittest
from pathlib import Path

import numpy as np
from helpers import disk

from r3dlib import imaging as im
from r3dlib import motion as mo
from r3dlib import video


def bounce(h0=1.8, e=0.75, g=9.81, fps=60, seconds=5.0):
    """Tinggi dasar bola terhadap waktu, dari persamaan gerak analitis."""
    t = np.arange(0, seconds, 1 / fps)
    h = np.zeros_like(t)
    t0, v0, y0 = 0.0, 0.0, h0
    for i, ti in enumerate(t):
        while True:
            dt = ti - t0
            land = (v0 + np.sqrt(v0 * v0 + 2 * g * y0)) / g
            if dt <= land:
                h[i] = y0 + v0 * dt - 0.5 * g * dt * dt
                break
            t0 += land
            v0, y0 = e * (g * land - v0), 0.0
            if v0 < 0.05:
                h[i] = 0.0
                break
    return t, h


class Bounces(unittest.TestCase):
    def test_recovers_gravity_and_restitution(self):
        rng = np.random.default_rng(0)
        t, h = bounce()
        r = mo.analyse_bounces(t, h + rng.normal(0, 0.0007, h.shape))
        self.assertAlmostEqual(r["gravity"], 9.81, delta=0.3)
        self.assertAlmostEqual(r["restitution"][0], 0.75, delta=0.02)
        self.assertAlmostEqual(r["apex_heights"][0], 1.8 * 0.75 ** 2, delta=0.02)

    def test_apexes_strictly_decrease(self):
        t, h = bounce(e=0.8)
        a = mo.analyse_bounces(t, h)["apex_heights"]
        self.assertGreaterEqual(len(a), 3)
        self.assertTrue(all(x > y for x, y in zip(a, a[1:])))

    def test_flags_linear_motion_as_not_ballistic(self):
        t = np.arange(0, 2, 1 / 60)
        h = np.abs(1.0 - (t % 1.0) * 2.0)
        self.assertFalse(mo.analyse_bounces(t, h)["ballistic"])

    def test_no_contact_is_an_error(self):
        t = np.arange(0, 1, 1 / 60)
        with self.assertRaisesRegex(mo.MotionError, "pantulan"):
            mo.analyse_bounces(t, 2.0 + 0 * t)


class Tracking(unittest.TestCase):
    def test_tracks_moving_object_on_textured_background(self):
        rng = np.random.default_rng(1)
        bg = 0.35 + 0.1 * im.gaussian(rng.normal(0, 1, (180, 240, 3)), 2.0)
        frames, truth = [], []
        for i in range(12):
            cx, cy = 40 + 13 * i, 90 + 30 * np.sin(i / 3)
            f = bg.copy()
            f[disk(180, 240, cx, cy, 15)] = [0.85, 0.40, 0.12]
            frames.append(np.clip(f, 0, 1))
            truth.append((cx, cy))
        tr = mo.track(frames)
        err = np.hypot(tr["cx"] - [a for a, _ in truth], tr["cy"] - [b for _, b in truth])
        self.assertLess(err.max(), 0.8)
        self.assertAlmostEqual(float(np.median(tr["width"])), 31, delta=2)

    def test_glossy_floor_and_uneven_contrast_do_not_shift_the_centre(self):
        # Kiri: dinding cokelat yang mirip warna bola. Kanan: pintu putih. Lantai mengilap memantulkan keduanya beserta bolanya.
        h, w, floor, r = 240, 200, 180, 20
        ball, wood = np.array([0.78, 0.36, 0.10]), np.array([0.75, 0.55, 0.35])

        def scene(cx=None, cy=None):
            f = np.empty((h, w, 3))
            f[:, :100], f[:, 100:] = [0.52, 0.33, 0.21], [0.97, 0.97, 0.97]
            if cx is not None:
                f[disk(h, w, cx, cy, r)] = ball
            f[floor:] = 0.6 * wood + 0.4 * f[2 * floor - h:floor][::-1]
            return f

        fall = np.r_[np.linspace(0, 1, 16) ** 2, np.ones(6), 1 - np.linspace(0, 0.8, 10) ** 2, np.ones(6)]
        cy, cx = 40 + 120 * fall, np.linspace(35, 165, len(fall))
        rng = np.random.default_rng(4)
        tr = mo.track([np.clip(scene(x, y) + rng.normal(0, 0.006, (h, w, 3)), 0, 1) for x, y in zip(cx, cy)], scene())
        self.assertLess(np.abs(tr["cx"] - cx).max(), 1.5)
        self.assertLess(np.abs(tr["cy"] - cy).max(), 1.5)

    def test_long_recordings_are_not_held_in_memory(self):
        # 300 frame potret 960 px sebagai float memakan sekitar 1,9 GB bila dimuat sekaligus.
        with tempfile.TemporaryDirectory() as tmp:
            for i in range(120):
                f = np.full((90, 160, 3), 0.4)
                f[disk(90, 160, 20 + i, 45, 9)] = [0.9, 0.4, 0.1]
                im.save(Path(tmp) / f"f_{i:04d}.png", f)
            files = video.frame_files(tmp)
            one = im.load(files[0]).nbytes
            tracemalloc.start()
            try:
                tr = mo.track(video.load_frames(files))
                peak = tracemalloc.get_traced_memory()[1]
            finally:
                tracemalloc.stop()
        self.assertLess(np.abs(tr["cx"] - (20 + np.arange(120))).max(), 0.6)
        self.assertLess(peak / one, 60, "memori puncak dalam satuan frame")

    def test_static_sequence_is_an_error(self):
        f = np.full((40, 40, 3), 0.5)
        with self.assertRaises(mo.MotionError):
            mo.track([f] * 5)


class Temporal(unittest.TestCase):
    def test_flicker_is_zero_for_static_and_measures_brightness_pumping(self):
        base = np.full((32, 32), 0.5)
        self.assertEqual(mo.flicker([base] * 6), 0.0)
        pump = [base + (0.02 if i % 2 else 0.0) for i in range(8)]
        self.assertAlmostEqual(mo.flicker(pump), 0.02, delta=0.003)

    def test_flicker_ignores_slow_change(self):
        ramp = [np.full((32, 32), 0.4 + 0.01 * i) for i in range(10)]
        self.assertLess(mo.flicker(ramp), 0.001)

    def test_optical_flow_recovers_translation(self):
        rng = np.random.default_rng(2)
        a = im.gaussian(rng.random((160, 160)), 2.5)
        a = (a - a.min()) / (a.max() - a.min())
        b = np.roll(np.roll(a, 3, axis=1), -2, axis=0)
        flow, valid = mo.optical_flow(a, b)
        self.assertAlmostEqual(float(np.median(flow[valid][:, 0])), 3.0, delta=0.25)
        self.assertAlmostEqual(float(np.median(flow[valid][:, 1])), -2.0, delta=0.25)


class Trajectories(unittest.TestCase):
    def test_same_motion_at_other_scale_and_rate_matches(self):
        t1, h1 = bounce(fps=60)
        t2, h2 = bounce(fps=24)
        d = mo.trajectory_deviation(t1, h1[:, None], t2, 250 * h2[:, None] + 40)
        self.assertLess(d["rms_relative"], 0.02)

    def test_different_restitution_is_visible(self):
        t, a = bounce(e=0.75)
        _, b = bounce(e=0.6)
        self.assertGreater(mo.trajectory_deviation(t, a[:, None], t, b[:, None])["rms_relative"], 0.08)


if __name__ == "__main__":
    unittest.main()
