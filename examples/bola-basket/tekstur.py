"""Membuat peta kulit bola dan lantai maple dalam ukuran nyata. python tekstur.py --out tekstur

bola_butir.png    16 bit, equirect: tinggi butir kulit, 0 sampai 1 (alurnya geometry sungguhan di bola.py)
bola_warna.png    equirect: kulit, alur karet, cetakan
lantai_warna.jpg, lantai_tinggi.png   4,1148 m x 4,1148 m, bisa diulang tanpa sambungan
"""
import argparse
import math
import time
from pathlib import Path

import numpy as np

R = 760 / (2 * math.pi)  # mm
SPACING, SEAM, DEPTH = 3.0, 6.0, 1.3
WIDE, NARROW = 72, 44     # bentuk alur samping dalam derajat, dicocokkan dengan ref-08
rng = np.random.default_rng(7)


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def pebbles(spacing):
    """Titik butir: kisi heksagonal di bola (Fibonacci) yang diguncang lalu direnggangkan, rapat tetapi tidak berpola."""
    n = int(4 * math.pi * R * R / (0.866 * spacing ** 2))
    i = np.arange(n) + 0.5
    lat, lon = np.arccos(1 - 2 * i / n), math.pi * (1 + 5 ** 0.5) * i
    p = np.stack([np.cos(lon) * np.sin(lat), np.sin(lon) * np.sin(lat), np.cos(lat)], 1)
    p += rng.normal(0, 0.30 * spacing / R, p.shape)
    p /= np.linalg.norm(p, axis=1, keepdims=True)
    cell = 1.6 * spacing / R
    for _ in range(14):  # saling mendorong bila terlalu dekat
        key = np.floor((p + 1) / cell).astype(np.int64)
        code = key @ [1, 4096, 4096 ** 2]
        order = np.argsort(code, kind="stable")
        code_s, push = code[order], np.zeros_like(p)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    want = code + dx + 4096 * dy + 4096 ** 2 * dz
                    lo, hi = np.searchsorted(code_s, want, "left"), np.searchsorted(code_s, want, "right")
                    for k in range(int((hi - lo).max())):
                        ok = np.flatnonzero(lo + k < hi)
                        j = order[lo[ok] + k]
                        d = p[ok] - p[j]
                        r = np.linalg.norm(d, axis=1)
                        near = (r > 0) & (r < cell / 1.6)
                        push[ok[near]] += d[near] / r[near, None] * (cell / 1.6 - r[near])[:, None] * 0.45
        p += push
        p /= np.linalg.norm(p, axis=1, keepdims=True)
    return p


def seam_distance(d):
    """Jarak (mm) dari arah satuan d ke alur terdekat."""
    x, y, z = d[..., 0], d[..., 1], d[..., 2]
    best = np.minimum(np.abs(np.arcsin(np.clip(x, -1, 1))), np.abs(np.arcsin(np.clip(z, -1, 1))))
    f = np.linspace(0, 2 * math.pi, 721)
    t = np.radians(NARROW + (WIDE - NARROW) * np.cos(f) ** 2)
    slope = np.abs(np.gradient(t, f))
    ang, phi = np.arccos(np.clip(np.abs(x), -1, 1)), np.arctan2(z, y) % (2 * math.pi)
    want, s = np.interp(phi, f, t), np.interp(phi, f, slope)
    side = np.abs(ang - want) / np.sqrt(1 + (s / np.maximum(np.sin(ang), 0.2)) ** 2)  # jarak tegak lurus kurva
    return np.minimum(best, side) * R


def ball(out, w):
    h = w // 2
    lon = ((np.arange(w) + 0.5) / w * 2 * math.pi - math.pi).astype(np.float32)
    lat = (math.pi / 2 - (np.arange(h) + 0.5) / h * math.pi).astype(np.float32)
    dist = np.empty((h, w), np.float32)
    for a in range(0, h, 256):
        la = lat[a:a + 256, None]
        # Arah untuk Environment Texture Blender: u = 0,5 berada di +X, u naik ke arah -Y.
        d = np.stack([np.cos(la) * np.cos(lon), -np.cos(la) * np.sin(lon), np.broadcast_to(np.sin(la), (len(la), w))], -1)
        dist[a:a + 256] = seam_distance(d)
    p = pebbles(SPACING)
    size = SPACING * rng.uniform(0.40, 0.47, len(p))
    relief, tone = np.zeros((h, w), np.float32), np.zeros((h, w), np.float32)
    plat, plon = np.arcsin(p[:, 2]), np.arctan2(-p[:, 1], p[:, 0])
    row, col = (0.5 - plat / math.pi) * h - 0.5, (plon + math.pi) / (2 * math.pi) * w - 0.5
    px = 2 * math.pi * R / w
    for k in range(len(p)):
        reach = size[k] * 1.05
        dr = int(reach / px) + 1
        r0, r1 = max(int(row[k]) - dr, 0), min(int(row[k]) + dr + 2, h)
        c = max(math.cos(plat[k]), 0.02)
        dc = min(int(reach / px / c) + 1, w // 2)
        cols = np.arange(int(col[k]) - dc, int(col[k]) + dc + 2)
        la, lo = lat[r0:r1, None], (cols + 0.5) / w * 2 * math.pi - math.pi
        dot = np.sin(la) * p[k, 2] + np.cos(la) * c * np.cos(lo - plon[k])
        q = np.arccos(np.clip(dot, -1, 1)) * R / size[k]
        dome = np.where(q < 1, (1 - q ** 3.2), 0).astype(np.float32)  # puncak agak rata, tepi curam, seperti ref-07
        cc = cols % w
        block = relief[r0:r1, cc]
        relief[r0:r1, cc] = np.maximum(block, dome)
    shrink = smooth(dist, SEAM / 2 + 0.3, SEAM / 2 + 3.0)  # butir mengecil ke arah alur, seperti ref-06
    Image.fromarray((np.clip(relief * shrink, 0, 1) * 65535 + 0.5).astype(np.uint16)).save(out / "bola_butir.png")

    wide = Image.fromarray((rng.random((h // 64, w // 64)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    blot = np.asarray(wide, np.float32) / 255 - 0.5
    top, low, rubber = np.array([0.43, 0.150, 0.036]), np.array([0.27, 0.080, 0.018]), np.array([0.018, 0.017, 0.016])
    img = np.empty((h, w, 3), np.uint8)
    ink = prints(w, h, lat, lon)
    for a in range(0, h, 256):
        s = slice(a, a + 256)
        m = (relief[s] * shrink[s])[..., None]
        c = (low + (top - low) * m) * (1 + 0.16 * blot[s][..., None])
        c = c * (1 - 0.86 * ink[s][..., None] * np.clip(0.35 + m, 0, 1))  # tinta menempel di puncak butir
        c = rubber + (c - rubber) * smooth(dist[s], SEAM / 2 - 0.2, SEAM / 2 + 0.5)[..., None]
        srgb = np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.maximum(c, 1e-6) ** (1 / 2.4) - 0.055)
        img[s] = (np.clip(srgb, 0, 1) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(img).save(out / "bola_warna.png")
    print(f"bola: {len(p)} butir, {w} x {h} px, {px:.3f} mm per texel")


def prints(w, h, lat, lon):
    """Tanda yang diwajibkan aturan: nomor ukuran dan tekanan. Tanpa merek."""
    ink = np.zeros((h, w), np.float32)
    font = lambda s: ImageFont.truetype("arialbd.ttf", s)
    for text, size, azimuth, elevation, width in (("7", 300, 152, 29, 17), ("OFFICIAL SIZE 7\nINFLATE 8 PSI", 60, 152, 15, 60)):
        box = [round(v) for v in ImageDraw.Draw(Image.new("L", (10, 10))).multiline_textbbox((0, 0), text, font(size), align="center", spacing=18)]
        im = Image.new("L", (box[2] - box[0] + 20, box[3] - box[1] + 20))
        ImageDraw.Draw(im).multiline_text((10 - box[0], 10 - box[1]), text, 255, font(size), align="center", spacing=18)
        t, scale = np.asarray(im, np.float32) / 255, im.width / width  # px per mm
        a, e = math.radians(azimuth), math.radians(elevation)
        r0, r1 = int((0.5 - (e + 0.35) / math.pi) * h), int((0.5 - (e - 0.35) / math.pi) * h)
        la = lat[r0:r1, None]
        dx = (lon + a + math.pi) % (2 * math.pi) - math.pi
        cols = np.flatnonzero(np.abs(dx) < 0.45)
        # Bidang singgung di titik pusat cetakan, x ke kanan bila dilihat dari luar.
        cx, cy = np.cos(la) * np.sin(-dx[cols]), np.sin(la) * math.cos(e) - np.cos(la) * np.cos(dx[cols]) * math.sin(e)
        u, v = cx * R * scale + t.shape[1] / 2, t.shape[0] / 2 - cy * R * scale
        ok = (u >= 0) & (u < t.shape[1] - 1) & (v >= 0) & (v < t.shape[0] - 1)
        val = np.where(ok, t[np.clip(v, 0, t.shape[0] - 1).astype(int), np.clip(u, 0, t.shape[1] - 1).astype(int)], 0)
        ink[r0:r1, cols] = np.maximum(ink[r0:r1, cols], val)
    return ink


def floor(out, n, strips=72):
    """Lantai strip maple 57,15 mm. Panjang papan acak dan berputar di tepi, jadi teksturnya bisa diulang."""
    size = strips * 57.15
    px = size / n
    color, height = np.zeros((n, n, 3), np.uint8), np.zeros((n, n), np.uint16)
    edges = np.round(np.arange(strips + 1) * n / strips).astype(int)
    base = np.array([0.56, 0.345, 0.165])
    for s in range(strips):
        a, b = edges[s], edges[s + 1]
        cuts, x = [], rng.uniform(0, 900)
        while x < size:
            cuts.append(x)
            x += float(np.clip(rng.gamma(2.6, 330), 230, 2100))
        c = np.round(np.array(cuts) / px).astype(int)
        for k in range(len(c)):
            i0, i1 = c[k], c[k + 1] if k + 1 < len(c) else c[0] + n
            m, wide = i1 - i0, b - a
            if m <= 0:
                continue
            y, x = np.mgrid[:wide, :m].astype(np.float32)
            grain = np.zeros((wide, m), np.float32)
            for along, across, amp in ((420, 9, 0.5), (150, 2.6, 0.35), (46, 1.0, 0.25)):  # mm: serat memanjang
                g = rng.normal(size=(max(int(57.15 / across), 2) + 3, max(int(m * px / along), 2) + 3)).astype(np.float32)
                grain += amp * np.asarray(Image.fromarray(g).resize((m, wide), Image.BICUBIC))
            tone = 1 + rng.normal(0, 0.085)
            warm = rng.normal(0, 0.035)
            v = tone * (1 + 0.075 * grain - 0.10 * np.clip(grain - 1.1, 0, 1))
            rgb = base * np.array([1 + warm * 0.3, 1, 1 - warm]) * v[..., None]
            edge = np.minimum(np.minimum(y, wide - 1 - y), np.minimum(x, m - 1 - x)) * px  # mm ke tepi papan
            seam = 1 - smooth(edge, 0.05, 0.75)
            rgb *= (1 - 0.62 * seam)[..., None]
            srgb = np.where(rgb <= 0.0031308, 12.92 * rgb, 1.055 * np.maximum(rgb, 1e-6) ** (1 / 2.4) - 0.055)
            q = (y + 0.5) / wide * 2 - 1
            tilt = rng.normal(0, 0.030) * q + 0.035 * (1 - q * q)  # tiap papan sedikit miring dan melengkung (mm)
            hh = 0.5 + tilt - 0.22 * seam + 0.004 * grain
            cols = np.arange(i0, i1) % n
            color[a:b, cols] = (np.clip(srgb, 0, 1) * 255 + 0.5).astype(np.uint8)
            height[a:b, cols] = (np.clip(hh, 0, 1) * 65535).astype(np.uint16)
    Image.fromarray(color).save(out / "lantai_warna.jpg", quality=93)
    Image.fromarray(height).save(out / "lantai_tinggi.png")
    print(f"lantai: {strips} strip, {size / 1000:.4f} m, {px:.3f} mm per texel")


if __name__ == "__main__":
    from PIL import Image, ImageDraw, ImageFont  # tidak ada di Python bawaan Blender, yang juga memakai seam_distance

    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--out", type=Path, default=Path("tekstur"))
    a.add_argument("--ball", type=int, default=8192)
    a.add_argument("--floor", type=int, default=8192)
    a = a.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    t = time.time()
    ball(a.out, a.ball)
    print(f"{time.time() - t:.0f} dtk")
    floor(a.out, a.floor)
    print(f"{time.time() - t:.0f} dtk")
