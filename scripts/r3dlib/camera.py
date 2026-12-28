"""Menghitung kamera dari pasangan titik 3D (model) dan 2D (foto), dengan konvensi Blender."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


class CameraError(ValueError):
    """Titik tidak cukup atau tidak bisa dijelaskan oleh satu kamera."""


@dataclass
class Camera:
    rotation: np.ndarray   # kolom: kanan, atas, belakang (kamera melihat ke -Z)
    location: np.ndarray
    focal_px: float
    size: tuple
    rms_px: float = 0.0
    errors_px: np.ndarray = None
    centre: tuple = None   # titik tengah lensa di gambar (px); berbeda dari tengah gambar bila fotonya dipotong
    warnings: list = field(default_factory=list)
    outline_rms_px: float = None  # terisi bila kamera dihaluskan dengan garis luar benda

    def __post_init__(self):
        if self.centre is None:
            self.centre = (self.size[0] / 2, self.size[1] / 2)

    @property
    def lens_mm(self):
        return self.focal_px * 36.0 / max(self.size)

    @property
    def rms_relative(self):
        return self.rms_px / float(np.hypot(*self.size))

    def project(self, points):
        q = (np.asarray(points, dtype=np.float64) - self.location) @ self.rotation
        cx, cy = self.centre
        return np.stack([cx - self.focal_px * q[:, 0] / q[:, 2], cy + self.focal_px * q[:, 1] / q[:, 2]], axis=1)

    def to_blender(self):
        m = np.eye(4)
        m[:3, :3], m[:3, 3] = self.rotation, self.location
        (w, h), (cx, cy) = self.size, self.centre
        outline = {} if self.outline_rms_px is None else {"fitted_to_outline": True, "outline_rms_px": float(self.outline_rms_px)}
        return {**outline, "matrix_world": m.tolist(), "lens_mm": float(self.lens_mm), "sensor_width_mm": 36.0,
                "sensor_fit": "AUTO", "resolution": [int(w), int(h)],
                "shift_x": float((w / 2 - cx) / max(w, h)), "shift_y": float((cy - h / 2) / max(w, h)),
                "rms_px": float(self.rms_px), "rms_relative": float(self.rms_relative)}


def _rodrigues(w):
    th = np.linalg.norm(w)
    k = np.array([[0, -w[2], w[1]], [w[2], 0, -w[0]], [-w[1], w[0], 0]])
    if th < 1e-12:
        return np.eye(3) + k
    return np.eye(3) + np.sin(th) / th * k + (1 - np.cos(th)) / th ** 2 * k @ k


def _residual(r, t, lens, x, uv):
    """lens: (focal, geser tengah x, geser tengah y) dalam piksel, +Y ke atas."""
    q, (f, cx, cy) = x @ r + t, lens
    if (q[:, 2] > -1e-6).any():
        return None
    return np.concatenate([cx - f * q[:, 0] / q[:, 2] - uv[:, 0], cy - f * q[:, 1] / q[:, 2] - uv[:, 1]])


def _refine(r, t, lens, residual, free, limits, steps=80):
    """Levenberg-Marquardt. free: nomor parameter yang dicari, 0-2 rotasi, 3-5 geseran, 6 log focal, 7-8 tengah lensa."""
    e = residual(r, t, lens)
    if e is None:
        return np.inf, r, t, lens
    lam, cost, n = 1e-3, e @ e, len(free)
    ok = lambda k: limits[0] <= k[0] <= limits[1] and abs(k[1]) <= limits[2] and abs(k[2]) <= limits[2]
    for _ in range(steps):
        def move(d):
            f, cx, cy = lens
            return r @ _rodrigues(d[:3]), t + d[3:6], (f * np.exp(np.clip(d[6], -0.5, 0.5)), cx + d[7], cy + d[8])
        jac = np.empty((len(e), n))
        for i, k in enumerate(free):
            d = np.zeros(9)
            d[k] = 1e-6 if k < 7 else 1e-3
            hi, lo = residual(*move(d)), residual(*move(-d))
            if hi is None or lo is None:
                return cost, r, t, lens
            jac[:, i] = (hi - lo) / (2 * d[k])
        a, g = jac.T @ jac, jac.T @ e
        improved = False
        for _ in range(8):
            d = np.zeros(9)
            try:
                d[free] = -np.linalg.solve(a + lam * np.diag(np.maximum(np.diag(a), 1e-12)), g)
            except np.linalg.LinAlgError:
                lam *= 10
                continue
            r2, t2, lens2 = move(d)
            e2 = residual(r2, t2, lens2) if ok(lens2) else None
            if e2 is not None and e2 @ e2 < cost:
                gain = cost - e2 @ e2
                r, t, lens, e, cost, lam, improved = r2, t2, lens2, e2, e2 @ e2, max(lam / 5, 1e-12), True
                break
            lam *= 5
        if not improved or gain < 1e-12 * max(cost, 1e-9):
            break
    u, _, vt = np.linalg.svd(r)
    return cost, u @ vt, t, lens


def solve(points3d, points2d, size, lens_mm=None, cropped=False):
    """Mencari kamera terbaik.

    points2d memakai piksel dengan (0, 0) di kiri atas. Tanpa lens_mm dibutuhkan minimal 6 titik, dengan lens_mm 4.
    cropped: foto sudah dipotong, jadi titik tengah lensa ikut dicari (minimal 7 titik).
    """
    x, uv = np.asarray(points3d, dtype=np.float64).reshape(-1, 3), np.asarray(points2d, dtype=np.float64).reshape(-1, 2)
    if len(x) != len(uv):
        raise CameraError(f"jumlah titik 3D ({len(x)}) dan 2D ({len(uv)}) berbeda")
    need = 7 if cropped else 4 if lens_mm else 6
    if len(x) < need:
        why = "foto terpotong" if cropped else "lensa diketahui" if lens_mm else "lensa belum diketahui"
        raise CameraError(f"butuh minimal {need} titik ({why}), "
                          f"baru ada {len(x)}")
    w, h = size
    centred = uv * [1, -1] + [-w / 2, h / 2]  # +Y ke atas, titik utama di tengah gambar
    centre = x.mean(0)
    radius = float(np.linalg.norm(x - centre, axis=1).max())
    if radius <= 0:
        raise CameraError("semua titik 3D berada di lokasi yang sama")
    xn = (x - centre) / radius
    spread = np.linalg.svd(xn, compute_uv=False)
    warnings = []
    if spread[2] < 0.03 * spread[0]:
        warnings.append("titik hampir sebidang; tambahkan titik di kedalaman berbeda agar lensa dan jarak bisa dipercaya")
    r2d = max(float(np.linalg.norm(centred - centred.mean(0), axis=1).max()), 1e-6)
    px = max(w, h) / 36.0
    lenses = [lens_mm] if lens_mm else [28.0, 60.0, 135.0]
    limits = (6.0 * px, 3000.0 * px, 1.5 * max(w, h))
    residual = lambda r, t, lens: _residual(r, t, lens, xn, centred)
    fixed = list(range(6 if lens_mm else 7))
    starts = []
    for lat in np.radians([-60, -25, 0, 25, 60]):
        for lon in np.radians(np.arange(0, 360, 30)):
            back = np.array([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)])
            right = np.array([-np.sin(lon), np.cos(lon), 0.0])
            for roll in np.radians([0, 90, 180, 270]):
                up = np.cross(back, right)
                r = np.stack([np.cos(roll) * right + np.sin(roll) * up, -np.sin(roll) * right + np.cos(roll) * up, back], 1)
                for lens in lenses:
                    f = float(lens * px)
                    z = -max(f / r2d, 1.2)
                    t = np.array([-centred[:, 0].mean() * z / f, -centred[:, 1].mean() * z / f, z])
                    e = residual(r, t, (f, 0.0, 0.0))
                    if e is not None:
                        starts.append((e @ e, r, t, (f, 0.0, 0.0)))
    starts.sort(key=lambda s: s[0])
    best = (np.inf, None, None, None)
    for i, (_, r, t, k) in enumerate(starts[:40]):
        got = _refine(r, t, k, residual, fixed, limits)
        if cropped:
            got = _refine(*got[1:], residual, fixed + [7, 8], limits, steps=200)
        if got[0] < best[0]:
            best = got
        if i >= 11 and best[0] / len(x) < (0.0005 * max(w, h)) ** 2:
            break
    cost, r, t, k = best
    if r is None:
        raise CameraError("tidak ada posisi kamera yang cocok; periksa urutan pasangan titik")
    cam = Camera(r, centre - radius * (r @ t), float(k[0]), (int(w), int(h)), centre=(w / 2 + float(k[1]), h / 2 - float(k[2])))
    cam.errors_px = np.linalg.norm(cam.project(x) - uv, axis=1)
    cam.rms_px = float(np.sqrt((cam.errors_px ** 2).mean()))
    if lens_mm is None and cam.lens_mm > 400:
        warnings.append("perspektif hampir ortografik; jarak kamera dan lensa tidak bisa dipisahkan dengan andal")
    if not cropped and len(x) >= 7 and cam.rms_relative > 0.001:
        free = np.sqrt(_refine(r, t, k, residual, fixed + [7, 8], limits, steps=200)[0] / len(x))
        if free < 0.4 * cam.rms_px:
            warnings.append(f"foto kemungkinan sudah dipotong: galat turun dari {cam.rms_px:.1f} ke {free:.1f} px bila titik tengah lensa "
                            'ikut dicari; tambahkan "cropped": true')
    if cam.rms_relative > 0.005:
        warnings.append("galat proyeksi lebih dari 0,5% diagonal; periksa titik yang salah pasang atau ukuran model")
    cam.warnings = warnings
    return cam


def _outermost(points, directions=4000):
    """Titik terluar saja, karena hanya titik itu yang bisa membentuk selubung garis luar dari sudut mana pun."""
    p, i = np.asarray(points, np.float64).reshape(-1, 3), np.arange(directions) + 0.5
    tilt, turn = np.arccos(1 - 2 * i / directions), np.pi * (1 + 5 ** 0.5) * i
    d = np.stack([np.cos(turn) * np.sin(tilt), np.sin(turn) * np.sin(tilt), np.cos(tilt)])
    return p[np.unique(np.concatenate([(p @ d[:, k:k + 100]).argmax(0) for k in range(0, directions, 100)]))]


def refine(cam, vertices, outline, points3d=(), points2d=(), free_lens=True, cropped=False, directions=180):
    """Menghaluskan kamera sampai garis luar model menempel pada garis luar benda di foto.

    outline: titik piksel di tepi benda. Yang dicocokkan selubung cembungnya, jadi lekukan tidak ikut dinilai. Titik klik
    tetap ikut dengan bobot kecil, supaya putaran yang tidak mengubah garis luar (bola, botol bundar) tidak bergeser.
    """
    v, (w, h) = _outermost(vertices), cam.size
    centre = v.mean(0)
    radius = float(np.linalg.norm(v - centre, axis=1).max())
    vn, xn = (v - centre) / radius, (np.asarray(points3d, np.float64).reshape(-1, 3) - centre) / radius
    flip = lambda uv: np.asarray(uv, np.float64).reshape(-1, 2) * [1, -1] + [-w / 2, h / 2]
    a = np.arange(directions) * 2 * np.pi / directions
    d = np.stack([np.cos(a), np.sin(a)])
    goal, clicks = (flip(outline) @ d).max(0), flip(points2d)

    def gap(r, t, lens):
        q, (f, cx, cy) = vn @ r + t, lens
        if (q[:, 2] > -1e-6).any():
            return None
        e = (np.stack([cx - f * q[:, 0] / q[:, 2], cy - f * q[:, 1] / q[:, 2]], 1) @ d).max(0) - goal
        near = _residual(r, t, lens, xn, clicks) if len(xn) else np.empty(0)
        return None if near is None else np.concatenate([e, 0.05 * near])

    px = max(w, h) / 36.0
    limits = (6.0 * px, 3000.0 * px, 1.5 * max(w, h))
    lens = (cam.focal_px, cam.centre[0] - w / 2, h / 2 - cam.centre[1])
    free = list(range(7 if free_lens else 6)) + ([7, 8] if cropped else [])
    _, r, t, k = _refine(cam.rotation, (centre - cam.location) @ cam.rotation / radius, lens, gap, free, limits, steps=200)
    out = Camera(r, centre - radius * (r @ t), float(k[0]), cam.size, centre=(w / 2 + float(k[1]), h / 2 - float(k[2])))
    out.rms_px = out.outline_rms_px = float(np.sqrt((gap(r, t, k)[:directions] ** 2).mean()))
    if len(xn):
        out.errors_px = np.linalg.norm(out.project(points3d) - np.asarray(points2d, np.float64).reshape(-1, 2), axis=1)
    if out.rms_relative > 0.005:
        out.warnings.append("garis luar model dan foto berselisih lebih dari 0,5% diagonal; periksa bentuk model, ukuran, atau maskernya")
    return out
