"""Pengukuran gambar: siluet, warna, tekstur, noise. Semua nilai piksel berskala 0..1 (sRGB)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError


class ImageError(ValueError):
    """Gambar tidak bisa dipakai; pesannya menyebut file dan penyebabnya."""


# ---------------------------------------------------------------- baca / tulis

def load(path, max_side=None):
    """Membaca gambar menjadi float32 (H, W, 3) atau (H, W, 4), sudah mengikuti orientasi EXIF."""
    path = Path(path)
    if not path.is_file():
        raise ImageError(f"{path.name}: file tidak ditemukan di {path.parent}")
    try:
        with Image.open(path) as img:
            img = ImageOps.exif_transpose(img)
            if img.mode in ("I;16", "I;16B", "I", "F"):
                raw = np.asarray(img, dtype=np.float32)
                raw = raw / (65535.0 if raw.max() > 255 else 255.0)
                img = Image.fromarray((np.clip(raw, 0, 1) * 255 + 0.5).astype(np.uint8))
            alpha = img.mode in ("RGBA", "LA", "PA") or "transparency" in img.info
            img = img.convert("RGBA" if alpha else "RGB")
            if max_side and max(img.size) > max_side:
                img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
            return np.asarray(img, dtype=np.float32) / 255.0
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ImageError(f"{path.name}: bukan gambar yang bisa dibaca ({type(exc).__name__})") from exc


def to_pil(img):
    return Image.fromarray(np.clip(np.asarray(img, dtype=np.float64) * 255 + 0.5, 0, 255).astype(np.uint8))


def save(path, img):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    to_pil(img).save(path)
    return Path(path)


def rgb(img, background=0.5):
    """Membuang alpha dengan menumpuk gambar di atas abu-abu netral."""
    img = np.asarray(img)
    if img.ndim == 2:
        return np.repeat(img[..., None], 3, axis=2)
    if img.shape[2] == 4:
        a = img[..., 3:4]
        return img[..., :3] * a + background * (1 - a)
    return img


def luma(img):
    img = np.asarray(img)
    return img if img.ndim == 2 else rgb(img) @ np.array([0.2126, 0.7152, 0.0722], dtype=img.dtype)


def resize(img, size):
    """size = (lebar, tinggi)."""
    w, h = int(size[0]), int(size[1])
    img = np.asarray(img, dtype=np.float32)
    planes = [img] if img.ndim == 2 else [img[..., i] for i in range(img.shape[2])]
    out = [np.asarray(Image.fromarray(p).resize((w, h), Image.Resampling.BICUBIC)) for p in planes]
    return out[0] if img.ndim == 2 else np.stack(out, axis=2)


# ---------------------------------------------------------------- filter

def gaussian(img, sigma):
    """Blur Gaussian terpisah per sumbu, tepi dipantulkan."""
    img = np.asarray(img, dtype=np.float64)
    radius = max(1, int(np.ceil(3.0 * sigma + 0.5)))
    k = np.exp(-0.5 * (np.arange(-radius, radius + 1) / sigma) ** 2)
    k /= k.sum()
    for axis in (0, 1):
        n = img.shape[axis]
        pad = [(0, 0)] * img.ndim
        pad[axis] = (radius, radius)
        p = np.pad(img, pad, mode="reflect" if n > 1 else "edge")
        out = np.zeros_like(img)
        for i, w in enumerate(k):
            out += w * (p[i:i + n] if axis == 0 else p[:, i:i + n])
        img = out
    return img


def masked_blur(img, mask, sigma):
    """Blur yang tidak tercampur piksel di luar mask."""
    m = np.asarray(mask, dtype=np.float64)
    return gaussian(np.asarray(img) * m, sigma) / np.maximum(gaussian(m, sigma), 1e-6)


def sharpness(gray):
    g = np.asarray(gray, dtype=np.float64)
    lap = g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:] - 4 * g[1:-1, 1:-1]
    return float(lap.var())


# ---------------------------------------------------------------- siluet

def label(mask, diagonal=True):
    """Komponen terhubung lewat union-find atas potongan baris. Hasil: (label, ukuran per label)."""
    mask = np.asarray(mask, dtype=bool)
    h, w = mask.shape
    padded = np.zeros((h, w + 2), dtype=np.int8)
    padded[:, 1:-1] = mask
    d = np.diff(padded, axis=1)
    rows, starts = np.nonzero(d == 1)
    _, ends = np.nonzero(d == -1)
    n = len(rows)
    if n == 0:
        return np.zeros((h, w), dtype=np.int32), np.zeros(1, dtype=np.int64)
    first = np.searchsorted(rows, np.arange(h + 1)).tolist()
    s, e = starts.tolist(), ends.tolist()
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    reach = 1 if diagonal else 0
    for r in range(1, h):
        i, i1, j, j1 = first[r - 1], first[r], first[r], first[r + 1]
        while i < i1 and j < j1:
            if s[i] < e[j] + reach and s[j] < e[i] + reach:
                a, b = find(i), find(j)
                if a != b:
                    parent[max(a, b)] = min(a, b)
            if e[i] < e[j]:
                i += 1
            else:
                j += 1
    roots = np.array([find(i) for i in range(n)])
    _, ids = np.unique(roots, return_inverse=True)
    ids = ids + 1
    flat = np.zeros(h * w + 1, dtype=np.int64)
    np.add.at(flat, rows * w + starts, ids)
    np.add.at(flat, rows * w + ends, -ids)
    labels = np.cumsum(flat)[:-1].reshape(h, w).astype(np.int32)
    sizes = np.bincount(ids, weights=ends - starts).astype(np.int64)
    return labels, sizes


def largest_component(mask):
    labels, sizes = label(mask)
    return labels == int(np.argmax(sizes)) if sizes.max(initial=0) else np.zeros_like(mask, dtype=bool)


def fill_holes(mask):
    labels, sizes = label(~np.asarray(mask, dtype=bool), diagonal=False)
    outside = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    keep = np.ones(len(sizes), dtype=bool)
    keep[outside] = False
    keep[0] = False
    return np.asarray(mask, dtype=bool) | keep[labels]


@dataclass
class MaskResult:
    mask: np.ndarray
    method: str
    confidence: float


def _otsu(values):
    hist, edges = np.histogram(values, bins=256)
    p = hist / max(hist.sum(), 1)
    mid = (edges[:-1] + edges[1:]) / 2
    w0 = np.cumsum(p)
    m0 = np.cumsum(p * mid)
    total = m0[-1]
    between = np.zeros_like(w0)
    ok = (w0 > 1e-9) & (w0 < 1 - 1e-9)
    between[ok] = (total * w0[ok] - m0[ok]) ** 2 / (w0[ok] * (1 - w0[ok]))
    i = int(np.argmax(between))
    var = float((p * (mid - total) ** 2).sum())
    return float(edges[i + 1]), float(between[i] / var) if var > 1e-12 else 0.0


def extract_mask(img, threshold=None):
    """Memisahkan objek dari latar.

    Alpha dipakai bila ada. Kalau tidak, latar dimodelkan sebagai permukaan warna halus yang dicocokkan ke
    tepi gambar. `confidence` rendah berarti latar terlalu ramai: sediakan mask sendiri, jangan pakai hasil ini.
    """
    img = np.asarray(img)
    if img.ndim == 3 and img.shape[2] == 4 and img[..., 3].min() < 0.5 < img[..., 3].max():
        return MaskResult(img[..., 3] > 0.5, "alpha", 1.0)
    lab = srgb_to_lab(rgb(img)) * np.array([0.6, 1.0, 1.0])  # bobot L lebih kecil agar bayangan tidak ikut
    h, w = lab.shape[:2]
    yy, xx = np.mgrid[-1:1:h * 1j, -1:1:w * 1j]
    basis = np.stack([np.ones_like(xx), xx, yy, xx * yy, xx ** 2, yy ** 2], axis=-1)
    band = max(2, int(round(0.04 * min(h, w))))
    frame = np.ones((h, w), dtype=bool)
    frame[band:-band, band:-band] = False
    a, y = basis[frame], lab[frame]
    keep = np.ones(len(a), dtype=bool)
    for _ in range(3):  # buang piksel tepi yang ternyata milik objek
        coef, *_ = np.linalg.lstsq(a[keep], y[keep], rcond=None)
        res = np.linalg.norm(y - a @ coef, axis=1)
        keep = res <= max(np.percentile(res, 85), 1e-6)
    spread = float(np.sqrt(np.mean(res[keep] ** 2)))
    dist = np.linalg.norm(lab - basis @ coef, axis=2)
    cut, separation = _otsu(dist)
    cut = threshold if threshold is not None else max(min(cut, 0.5 * np.percentile(dist, 99)), 3.0 * spread, 2.0)
    mask = fill_holes(largest_component(dist > cut))
    touch = float((mask & frame).sum()) / max(int(frame.sum()), 1)
    return MaskResult(mask, "border", float(np.clip(separation * np.exp(-spread / 10.0) * (1 - min(1, 2 * touch)), 0, 1)))


def iou(a, b):
    a, b = np.asarray(a, dtype=bool), np.asarray(b, dtype=bool)
    union = np.count_nonzero(a | b)
    return np.count_nonzero(a & b) / union if union else 0.0


def boundary(mask):
    m = np.pad(np.asarray(mask, dtype=bool), 1)
    inner = m[1:-1, 1:-1] & m[:-2, 1:-1] & m[2:, 1:-1] & m[1:-1, :-2] & m[1:-1, 2:]
    return np.asarray(mask, dtype=bool) & ~inner


def _nearest(a, b, chunk=1500):
    out = np.empty(len(a))
    bb = (b ** 2).sum(1)
    for i in range(0, len(a), chunk):
        q = a[i:i + chunk]
        d2 = (q ** 2).sum(1)[:, None] + bb[None] - 2 * q @ b.T
        out[i:i + chunk] = np.sqrt(np.maximum(d2.min(1), 0))
    return out


def boundary_distance(a, b, max_points=6000):
    """Jarak dua arah antar garis tepi, dalam piksel dan relatif terhadap diagonal objek."""
    pa, pb = np.argwhere(boundary(a)).astype(np.float64), np.argwhere(boundary(b)).astype(np.float64)
    if not len(pa) or not len(pb):
        raise ImageError("siluet kosong: tidak ada garis tepi untuk dibandingkan")
    step = lambda p: p[:: max(1, len(p) // max_points)]
    d = np.concatenate([_nearest(step(pa), pb), _nearest(step(pb), pa)])
    diag = float(np.hypot(*(pb.max(0) - pb.min(0)))) or 1.0
    return {"mean_px": float(d.mean()), "p95_px": float(np.percentile(d, 95)), "max_px": float(d.max()),
            "p95_relative": float(np.percentile(d, 95) / diag), "object_diagonal_px": diag}


@dataclass
class Similarity:
    """Penyelarasan skala seragam + geser. Sengaja tanpa skala per sumbu agar salah proporsi tetap terlihat."""
    scale: float
    tx: float
    ty: float


def fit_similarity(src, ref):
    src, ref = np.asarray(src, dtype=bool), np.asarray(ref, dtype=bool)
    if not src.any() or not ref.any():
        raise ImageError("siluet kosong: objek tidak ditemukan di salah satu gambar")
    ys, xs = np.nonzero(src)
    yr, xr = np.nonzero(ref)
    s = float(np.sqrt(len(xr) / len(xs)))
    return Similarity(s, float(xr.mean() - s * xs.mean()), float(yr.mean() - s * ys.mean()))


def warp(img, sim, shape, fill=0.0):
    img = np.asarray(img, dtype=np.float64)
    h, w = shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    x, y = (xx - sim.tx) / sim.scale, (yy - sim.ty) / sim.scale
    return sample(img, x, y, fill)


def sample(img, x, y, fill=0.0):
    """Interpolasi bilinear di koordinat pecahan."""
    h, w = img.shape[:2]
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    if img.ndim == 3:
        fx, fy = fx[..., None], fy[..., None]
    inside = (x >= 0) & (y >= 0) & (x <= w - 1) & (y <= h - 1)
    c = lambda yy, xx: img[np.clip(yy, 0, h - 1), np.clip(xx, 0, w - 1)]
    out = (c(y0, x0) * (1 - fx) + c(y0, x0 + 1) * fx) * (1 - fy) + (c(y0 + 1, x0) * (1 - fx) + c(y0 + 1, x0 + 1) * fx) * fy
    out[~inside] = fill
    return out


def warp_mask(mask, sim, shape):
    return warp(np.asarray(mask, dtype=np.float64), sim, shape) > 0.5


# ---------------------------------------------------------------- warna

_XYZ = np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]])


def srgb_to_linear(c):
    c = np.asarray(c, dtype=np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((np.maximum(c, 0) + 0.055) / 1.055) ** 2.4)


def srgb_to_lab(img):
    xyz = srgb_to_linear(img) @ _XYZ.T / _XYZ.sum(1)
    f = np.where(xyz > (6 / 29) ** 3, np.cbrt(xyz), xyz / (3 * (6 / 29) ** 2) + 4 / 29)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], axis=-1)


def delta_e2000(lab1, lab2):
    """Selisih warna CIEDE2000. Sekitar 1 adalah batas beda yang terlihat mata."""
    l1, a1, b1 = np.moveaxis(np.asarray(lab1, dtype=np.float64), -1, 0)
    l2, a2, b2 = np.moveaxis(np.asarray(lab2, dtype=np.float64), -1, 0)
    c7 = ((np.hypot(a1, b1) + np.hypot(a2, b2)) / 2) ** 7
    g = 0.5 * (1 - np.sqrt(c7 / (c7 + 25.0 ** 7)))
    a1p, a2p = a1 * (1 + g), a2 * (1 + g)
    c1, c2 = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1, h2 = np.degrees(np.arctan2(b1, a1p)) % 360, np.degrees(np.arctan2(b2, a2p)) % 360
    gray = c1 * c2 == 0
    dh = h2 - h1
    dh = np.where(dh > 180, dh - 360, np.where(dh < -180, dh + 360, dh))
    dh = np.where(gray, 0, dh)
    dhp = 2 * np.sqrt(c1 * c2) * np.sin(np.radians(dh / 2))
    lm, cm = (l1 + l2) / 2, (c1 + c2) / 2
    hs = h1 + h2
    hm = np.where(np.abs(h1 - h2) <= 180, hs / 2, np.where(hs < 360, (hs + 360) / 2, (hs - 360) / 2))
    hm = np.where(gray, hs, hm)
    t = (1 - 0.17 * np.cos(np.radians(hm - 30)) + 0.24 * np.cos(np.radians(2 * hm))
         + 0.32 * np.cos(np.radians(3 * hm + 6)) - 0.20 * np.cos(np.radians(4 * hm - 63)))
    sl = 1 + 0.015 * (lm - 50) ** 2 / np.sqrt(20 + (lm - 50) ** 2)
    sc, sh = 1 + 0.045 * cm, 1 + 0.015 * cm * t
    rt = -2 * np.sqrt(cm ** 7 / (cm ** 7 + 25.0 ** 7)) * np.sin(np.radians(60 * np.exp(-(((hm - 275) / 25) ** 2))))
    dl, dc, dh = (l2 - l1) / sl, (c2 - c1) / sc, dhp / sh
    return np.sqrt(np.maximum(dl ** 2 + dc ** 2 + dh ** 2 + rt * dc * dh, 0))


def palette(img, mask=None, k=5):
    """Warna dominan (k-means di ruang Lab, awal deterministik). Hasil: [(hex, porsi)]."""
    px = rgb(img).reshape(-1, 3) if mask is None else rgb(img)[np.asarray(mask, dtype=bool)]
    if not len(px):
        return []
    px = px[:: max(1, len(px) // 20000)].astype(np.float64)
    lab = srgb_to_lab(px)
    centres = lab[np.argsort(lab[:, 0])][np.linspace(0, len(lab) - 1, k).astype(int)]
    for _ in range(12):
        near = np.argmin(((lab[:, None] - centres[None]) ** 2).sum(2), axis=1)
        centres = np.array([lab[near == i].mean(0) if (near == i).any() else centres[i] for i in range(k)])
    out = []
    for i in range(k):
        if (near == i).any():
            c = np.clip(px[near == i].mean(0) * 255 + 0.5, 0, 255).astype(int)
            out.append(("#%02x%02x%02x" % tuple(c), round(float((near == i).mean()), 4)))
    return sorted(out, key=lambda x: -x[1])


# ---------------------------------------------------------------- kemiripan

def ssim(a, b, mask=None):
    """SSIM Wang dkk. (2004): jendela Gaussian sigma 1,5, K1=0,01, K2=0,03."""
    a, b = luma(np.asarray(a, dtype=np.float64)), luma(np.asarray(b, dtype=np.float64))
    if a.shape != b.shape:
        raise ImageError(f"ukuran gambar berbeda: {a.shape} dan {b.shape}")
    c1, c2 = 0.01 ** 2, 0.03 ** 2
    ma, mb = gaussian(a, 1.5), gaussian(b, 1.5)
    va, vb = gaussian(a * a, 1.5) - ma * ma, gaussian(b * b, 1.5) - mb * mb
    cov = gaussian(a * b, 1.5) - ma * mb
    s = ((2 * ma * mb + c1) * (2 * cov + c2)) / ((ma ** 2 + mb ** 2 + c1) * (va + vb + c2))
    return float(s.mean() if mask is None else s[np.asarray(mask, dtype=bool)].mean())


def texture_energy(gray, mask, sigmas=(0.7, 1.4, 2.8, 5.6, 11.2)):
    """Kontras per ukuran detail (halus ke kasar), relatif terhadap kecerahan rata-rata objek."""
    mask = np.asarray(mask, dtype=bool)
    blurred = [masked_blur(gray, mask, s) for s in sigmas]
    mean = max(float(np.asarray(gray)[mask].mean()), 0.02)
    return np.array([float((x - y)[mask].std()) / mean for x, y in zip(blurred, blurred[1:])])


def texture_distance(a, b, mask, mask_b=None):
    """0 = karakter detail sama, 1 = berbeda total. Tidak menuntut pola yang identik posisinya."""
    ea, eb = texture_energy(luma(a), mask), texture_energy(luma(b), mask if mask_b is None else mask_b)
    return float(np.abs(ea - eb).sum() / (ea + eb).sum()) if (ea + eb).sum() > 1e-4 else 0.0


def luma_correlation(a, b, mask):
    """Korelasi pola terang-gelap berskala besar: apakah arah dan bentuk cahaya cocok."""
    mask = np.asarray(mask, dtype=bool)
    sigma = max(2.0, 0.04 * np.sqrt(mask.sum()))
    x, y = masked_blur(luma(a), mask, sigma)[mask], masked_blur(luma(b), mask, sigma)[mask]
    return float(np.corrcoef(x, y)[0, 1]) if x.std() > 1e-6 and y.std() > 1e-6 else 0.0


# ---------------------------------------------------------------- mutu render

def noise_sigma(gray, block=16):
    """Sigma noise dari blok-blok paling polos (operator Immerkaer), sehingga tekstur asli tidak ikut terhitung."""
    g = np.asarray(gray, dtype=np.float64)
    r = (g[:-2, :-2] + g[:-2, 2:] + g[2:, :-2] + g[2:, 2:] + 4 * g[1:-1, 1:-1]
         - 2 * (g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:]))
    h, w = (r.shape[0] // block) * block, (r.shape[1] // block) * block
    if not h or not w:
        raise ImageError("gambar terlalu kecil untuk mengukur noise")
    cells = lambda x: x[:h, :w].reshape(h // block, block, w // block, block).swapaxes(1, 2).reshape(-1, block * block)
    med = np.median(np.abs(cells(r)), axis=1) / 0.6745 / 6.0
    lum = cells(g[1:-1, 1:-1]).mean(1)
    usable = med[(lum > 0.02) & (lum < 0.98)]
    return float(np.percentile(usable if len(usable) else med, 25))


def count_fireflies(gray, threshold=0.25, max_size=4, repeat=None):
    """Jumlah titik terang terisolasi, ciri khas path tracing yang belum konvergen.

    Pembandingnya piksel paling terang di tepi jendela 5x5: garis kilau pada rusuk kaca atau logam selalu melintasi tepi itu,
    sehingga tidak terhitung, sedangkan titik yang berdiri sendiri tidak.
    repeat: render adegan yang sama dengan seed lain. Titik yang muncul di tempat yang sama adalah kilau asli (pori, butir), bukan firefly.
    """
    def stands_out(image):
        g = np.asarray(image, dtype=np.float64)
        ring = np.full_like(g, -np.inf)
        p = np.pad(g, 2, mode="reflect")
        for dy in range(5):
            for dx in range(5):
                if max(abs(dy - 2), abs(dx - 2)) == 2:
                    np.maximum(ring, p[dy:dy + g.shape[0], dx:dx + g.shape[1]], out=ring)
        return g - ring

    labels, sizes = label(stands_out(gray) > threshold)
    alone = (sizes > 0) & (sizes <= max_size)
    alone[0] = False
    if repeat is not None:
        again = np.pad(stands_out(repeat) > threshold / 2, 1)
        near = np.max([again[1 + dy:again.shape[0] - 1 + dy, 1 + dx:again.shape[1] - 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1)], axis=0)
        alone[np.unique(labels[near])] = False
    return int(np.count_nonzero(alone))


def clipped(img):
    """Porsi piksel yang kehilangan detail: (terlalu terang, terlalu gelap)."""
    c = rgb(img)
    return float((c.min(axis=2) >= 0.996).mean()), float((c.max(axis=2) <= 0.004).mean())


def dhash(gray):
    g = resize(np.asarray(gray, dtype=np.float32), (72, 64))
    small = g.reshape(8, 8, 9, 8).mean((1, 3))
    return int("".join("1" if x else "0" for x in (small[:, 1:] > small[:, :-1]).ravel()), 2)


def hash_distance(a, b):
    return (a ^ b).bit_count()


# ---------------------------------------------------------------- lembar gambar

def font(size):
    return ImageFont.load_default(size=size)


def contact_sheet(paths, labels, out, columns=4, cell=360):
    """Menyusun gambar berlabel dalam satu lembar supaya bisa diperiksa sekaligus."""
    if not paths:
        raise ImageError("tidak ada gambar untuk disusun")
    strip, gap = max(18, cell // 16), 6
    rows = -(-len(paths) // columns)
    columns = min(columns, len(paths))
    sheet = Image.new("RGB", (columns * (cell + gap) + gap, rows * (cell + strip + gap) + gap), (32, 32, 32))
    draw, f = ImageDraw.Draw(sheet), font(max(11, strip - 7))
    for i, (p, text) in enumerate(zip(paths, labels)):
        x, y = gap + (i % columns) * (cell + gap), gap + (i // columns) * (cell + strip + gap)
        tile = to_pil(rgb(load(p, max_side=cell)))
        sheet.paste(tile, (x + (cell - tile.width) // 2, y + strip + (cell - tile.height) // 2))
        draw.text((x + 3, y + 2), str(text)[: cell // 7], fill=(235, 235, 235), font=f)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out
