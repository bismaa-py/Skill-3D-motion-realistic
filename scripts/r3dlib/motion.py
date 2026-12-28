"""Pengukuran gerak: pelacakan objek, pantulan, lintasan, aliran optik, dan kedipan antar frame."""
from __future__ import annotations

import numpy as np

from . import imaging as im


class MotionError(ValueError):
    """Gerakan tidak bisa diukur dari data yang diberikan."""


def _fit(t, h):
    c = np.polyfit(t - t.mean(), h, 2)
    res = h - np.polyval(c, t - t.mean())
    var = float(((h - h.mean()) ** 2).sum())
    return c, float(t.mean()), 1 - float((res ** 2).sum()) / var if var > 0 else 0.0


def analyse_bounces(t, h, min_samples=6):
    """Mencocokkan parabola di antara kontak lantai.

    `h` adalah tinggi bagian bawah objek (satuan bebas, makin besar makin tinggi). Hasil: gravitasi dalam
    satuan/detik^2, koefisien restitusi, dan tinggi puncak di atas lantai.
    """
    t, h = np.asarray(t, dtype=np.float64), np.asarray(h, dtype=np.float64)
    ok = np.isfinite(h)
    t, h = t[ok], h[ok]
    if len(t) < 8:
        raise MotionError("terlalu sedikit frame untuk menganalisis pantulan")
    span = float(h.max() - h.min())
    if span <= 1e-9:
        raise MotionError("tidak ada pantulan yang terdeteksi: ketinggian tidak berubah")
    low = h.min() + 0.12 * span
    contacts = [i for i in range(1, len(h) - 1) if h[i] <= h[i - 1] and h[i] < h[i + 1] and h[i] <= low]
    keep = []
    for i in contacts:
        if keep and i - keep[-1] < 3:
            if h[i] < h[keep[-1]]:
                keep[-1] = i
        else:
            keep.append(i)
    if not keep:
        raise MotionError("tidak ada pantulan yang terdeteksi: objek tidak pernah menyentuh lantai lalu naik lagi")
    edges = [-1] + keep + [len(h)]
    segments = []
    for a, b in zip(edges, edges[1:]):
        i = np.arange(a + 1, b)
        # Di dekat kontak bola sedang memampat, jadi sampel terendah tidak ikut dicocokkan.
        if len(i) >= 3:
            i = i[(h[i] - h.min()) > 0.06 * (h[i].max() - h.min())]
        if len(i) < min_samples:
            break
        segments.append(_fit(t[i], h[i]))
    if len(segments) < 2:
        raise MotionError("pantulan terdeteksi, tetapi frame di antaranya terlalu sedikit untuk dicocokkan")
    floors, speeds = [], []
    for (c1, m1, _), (c2, m2, _), k in zip(segments, segments[1:], keep):
        a = c1[0] - c2[0]
        b = (c1[1] - 2 * c1[0] * m1) - (c2[1] - 2 * c2[0] * m2)
        c = (c1[2] - c1[1] * m1 + c1[0] * m1 ** 2) - (c2[2] - c2[1] * m2 + c2[0] * m2 ** 2)
        roots = np.roots([a, b, c]) if abs(a) > 1e-9 else np.array([-c / b])
        roots = roots.real[np.abs(roots.imag) < 1e-9] if len(roots) else roots
        tc = float(roots[np.argmin(np.abs(roots - t[k]))]) if len(roots) else float(t[k])
        if abs(tc - t[k]) > 3 * np.median(np.diff(t)):
            tc = float(t[k])
        floors.append(float(np.polyval(c1, tc - m1)))
        speeds.append((2 * c1[0] * (tc - m1) + c1[1], 2 * c2[0] * (tc - m2) + c2[1]))
    floor = float(np.median(floors))
    apex = [float(c[2] - c[1] ** 2 / (4 * c[0]) - floor) if c[0] < 0 else float("nan") for c, _, _ in segments[1:]]
    g = [-2 * c[0] for c, _, _ in segments]
    r2 = [r for _, _, r in segments]
    return {"gravity": float(np.median(g)), "gravity_per_segment": [float(x) for x in g],
            "restitution": [float(abs(o / i)) if i else 0.0 for i, o in speeds], "apex_heights": apex, "floor": floor,
            "contact_times": [float(t[k]) for k in keep], "fit_r2": [float(x) for x in r2],
            "ballistic": bool(min(r2) > 0.995 and min(g) > 0)}


def track(frames, background=None, threshold=None):
    """Melacak satu objek bergerak lewat selisih terhadap latar (median contoh frame bila tidak diberikan).

    Kalau objek diam di tempat yang sama lebih dari separuh durasi, berikan `background` berupa foto latar kosong.
    `frames` boleh berupa video.load_frames(): hanya contoh frame untuk latar yang dipegang bersamaan.
    Ambang bawaannya sedikit di atas noise, supaya bagian objek yang warnanya mirip latar tetap ikut.
    """
    if len(frames) < 3:
        raise MotionError("butuh minimal 3 frame")
    few = np.unique(np.linspace(0, len(frames) - 1, min(len(frames), 25)).round().astype(int))
    if background is None:
        stack = np.stack([im.rgb(frames[i]) for i in few])
        background = np.median(stack, axis=0, overwrite_input=True)
        del stack
    background = im.rgb(background)
    difference = lambda f: np.sqrt(((im.rgb(f) - background) ** 2).sum(2))
    level = [np.percentile(difference(frames[i]), (50, 99.9)) for i in few]
    if max(p for _, p in level) < 0.04:
        raise MotionError("tidak ada objek bergerak yang terdeteksi")
    cut = threshold if threshold is not None else max(0.05, 4 * float(np.median([m for m, _ in level])))
    found = []
    for f in frames:
        d = difference(f)
        labels, sizes = im.label(d > cut)
        mass = np.bincount(labels.ravel(), weights=d.ravel(), minlength=len(sizes))
        mass[0] = 0
        m = labels == int(np.argmax(mass))
        if not mass.any() or np.count_nonzero(m) < 12:
            found.append(None)
            continue
        y, x = np.flatnonzero(m.any(1)), np.flatnonzero(m.any(0))
        box = np.s_[y[0]:y[-1] + 1, x[0]:x[-1] + 1]
        found.append((im.fill_holes(np.pad(m[box], 1))[1:-1, 1:-1], y[0], x[0]))
    typical = np.percentile([m.shape[0] for m, _, _ in filter(None, found)] or [0], 30)
    out = {k: [] for k in ("cx", "cy", "width", "height", "top", "bottom", "area")}
    for hit in found:
        add_mask(out, _without_reflection(hit[0], typical), hit[1], hit[2]) if hit else add_mask(out, np.zeros((1, 1), bool))
    return {k: np.array(v, dtype=np.float64) for k, v in out.items()}


def _without_reflection(mask, typical):
    """Memotong bayangan atau pantulan lantai yang menempel di bawah objek.

    Lebar objek menyempit ke arah titik sentuh lalu melebar lagi di pantulannya; mask dipotong di lekuk itu. Hanya berlaku bila mask
    lebih tinggi daripada biasanya, supaya objek yang memang berpinggang tidak terpotong.
    """
    w = mask.sum(1)
    if len(w) <= 1.12 * typical:
        return mask
    widest = int(np.argmax(w[:max(int(0.8 * typical), 1)]))
    below = w[widest:]
    grows = np.flatnonzero(below > np.minimum.accumulate(below) + 0.1 * w[widest])
    if len(grows):
        mask = mask.copy()
        mask[widest + int(np.argmin(below[:grows[0] + 1])):] = False
    return mask


def add_mask(out, mask, row=0, column=0):
    if np.count_nonzero(mask) < 12:
        for v in out.values():
            v.append(np.nan)
        return
    y, x = np.nonzero(mask)
    y, x = y + row, x + column
    out["cx"].append(x.mean())
    out["cy"].append(y.mean())
    out["width"].append(x.max() - x.min() + 1)
    out["height"].append(y.max() - y.min() + 1)
    out["top"].append(y.min())
    out["bottom"].append(y.max() + 1)
    out["area"].append(len(x))


def track_masks(masks):
    """Seperti track(), tetapi dari mask objek yang sudah pasti (misalnya pass mask Blender)."""
    out = {k: [] for k in ("cx", "cy", "width", "height", "top", "bottom", "area")}
    for m in masks:
        add_mask(out, np.asarray(m, dtype=bool))
    return {k: np.array(v, dtype=np.float64) for k, v in out.items()}


def flicker(frames, mask=None, moving=0.15):
    """Kedipan bolak-balik antar frame di daerah yang seharusnya diam. Perubahan halus tidak dihitung."""
    g = np.stack([im.luma(f) for f in frames]).astype(np.float64)
    if len(g) < 3:
        raise MotionError("butuh minimal 3 frame untuk mengukur kedipan")
    region = (g.max(0) - g.min(0)) < moving
    if mask is not None:
        region &= np.asarray(mask, dtype=bool)
    if not region.any():
        raise MotionError("tidak ada daerah diam untuk mengukur kedipan; gunakan rekaman dengan kamera diam")
    return float(np.abs(g[2:] - 2 * g[1:-1] + g[:-2])[:, region].mean() / 2)


def optical_flow(a, b, levels=4, sigma=4.0, iterations=6):
    """Lucas-Kanade bertingkat. Hasil: aliran (H, W, 2) dalam piksel (x, y) dan mask daerah yang bisa dipercaya."""
    a, b = im.luma(a).astype(np.float64), im.luma(b).astype(np.float64)
    if a.shape != b.shape:
        raise MotionError("ukuran kedua frame berbeda")
    pyr = [(a, b)]
    while len(pyr) < levels and min(pyr[-1][0].shape) >= 48:
        pyr.append(tuple(im.gaussian(x, 1.0)[::2, ::2] for x in pyr[-1]))
    flow = np.zeros(pyr[-1][0].shape + (2,))
    for level, (x, y) in enumerate(reversed(pyr)):
        h, w = x.shape
        if level:
            flow = np.stack([im.resize(flow[..., i], (w, h)) for i in (0, 1)], axis=2).astype(np.float64) * 2
        gy, gx = np.gradient(x)
        sxx, syy, sxy = im.gaussian(gx * gx, sigma), im.gaussian(gy * gy, sigma), im.gaussian(gx * gy, sigma)
        det = sxx * syy - sxy ** 2
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
        for _ in range(iterations):
            px, py = np.clip(xx + flow[..., 0], 0, w - 1), np.clip(yy + flow[..., 1], 0, h - 1)
            it = im.sample(y, px, py) - x
            bx, by = im.gaussian(gx * it, sigma), im.gaussian(gy * it, sigma)
            den = np.maximum(det, 1e-12)
            flow -= np.clip(np.stack([(syy * bx - sxy * by) / den, (sxx * by - sxy * bx) / den], axis=2), -2, 2)
    eig = (sxx + syy) / 2 - np.sqrt(((sxx - syy) / 2) ** 2 + sxy ** 2)
    valid = eig > max(1e-6, 0.02 * float(eig.max()))
    m = max(8, int(3 * sigma))
    valid[:m] = valid[-m:] = valid[:, :m] = valid[:, -m:] = False
    return flow, valid


def trajectory_deviation(t_ref, p_ref, t, p):
    """Selisih dua lintasan setelah disamakan skala seragam dan posisinya. Waktu tidak diregangkan."""
    t_ref, t = np.asarray(t_ref, float), np.asarray(t, float)
    p_ref, p = np.asarray(p_ref, float).reshape(len(t_ref), -1), np.asarray(p, float).reshape(len(t), -1)
    t_ref, t = t_ref - t_ref[0], t - t[0]
    use = (t_ref <= t[-1]) & np.isfinite(p_ref).all(1)
    good = np.isfinite(p).all(1)
    if use.sum() < 5 or good.sum() < 5:
        raise MotionError("rentang waktu yang sama terlalu pendek untuk dibandingkan")
    a = p_ref[use]
    b = np.stack([np.interp(t_ref[use], t[good], p[good, i]) for i in range(p.shape[1])], axis=1)
    ca, cb = a.mean(0), b.mean(0)
    s = float(((a - ca) * (b - cb)).sum() / max(((b - cb) ** 2).sum(), 1e-30))
    d = np.linalg.norm(a - (s * (b - cb) + ca), axis=1)
    size = float(np.linalg.norm(a.max(0) - a.min(0))) or 1.0
    return {"rms": float(np.sqrt((d ** 2).mean())), "rms_relative": float(np.sqrt((d ** 2).mean()) / size),
            "max_relative": float(d.max() / size), "scale": s, "samples": int(use.sum())}
