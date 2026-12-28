"""Memeriksa peta PBR: rentang albedo, cahaya yang ikut terekam, sambungan, roughness rata, dan peta normal yang rusak."""
from __future__ import annotations

import io
import re
from collections import namedtuple
from pathlib import Path

import numpy as np
from PIL import Image

from . import imaging, meshes
from .imaging import ImageError

Note = namedtuple("Note", "level code text")  # level: "gagal" pasti salah, "periksa" petunjuk yang harus dilihat mata
ROLES = {"base_color": r"base_?colou?r|albedo|diffuse|diff|colou?r|col", "roughness": r"roughness|rough|rgh", "metallic": r"metallic|metalness|metal",
         "normal": r"normal|nor|nrm", "height": r"height|displacement|disp|bump"}
WORK = 2048  # sisi terpanjang saat dianalisis, supaya peta 8K tidak memenuhi memori


def role_of(name):
    for role, words in ROLES.items():
        if re.search(rf"(?:^|[_\-. ])(?:{words})(?=$|[_\-. ])", Path(name).stem.lower()):
            return role
    return None


def _light(linear, size, used=None):
    """Terang rata-rata di sekitar tiap piksel. Dihitung pada gambar kecil karena yang dicari hanya perubahan yang lebar.

    used: piksel yang berisi warna. Area kosong di antara potongan UV tidak ikut dirata-rata."""
    gray = imaging.luma(linear)
    h, w = gray.shape
    k = 192 / max(h, w)
    fit = lambda a: imaging.resize(a, (max(8, round(w * k)), max(8, round(h * k)))) if k < 1 else a
    if used is None or used.all():
        small = np.clip(fit(gray), 1e-5, None)
        return imaging.gaussian(small, size * min(small.shape)), (w, h)
    weight = np.clip(fit(used.astype(np.float64)), 0, 1)
    around = imaging.gaussian(weight, size * min(weight.shape))
    light = imaging.gaussian(np.clip(fit(gray * used), 0, None), size * min(weight.shape)) / np.clip(around, 1e-3, None)
    return np.clip(light[(weight > 0.99) & (around > 0.3)], 1e-5, None), (w, h)


def flatten(img, size=0.12):
    """Membuang cahaya dan bayangan lebar dari foto permukaan, warna rata-ratanya tetap. size = lebar cahaya terhadap sisi pendek.

    Hanya untuk permukaan yang warnanya memang seragam. Perbedaan warna asli yang lebar ikut diratakan."""
    linear = imaging.srgb_to_linear(np.asarray(imaging.rgb(img), dtype=np.float64))
    mean = imaging.luma(linear).mean()
    for _ in range(3):  # tepi gambar baru rata setelah diulang, karena blur di sana hanya melihat satu sisi
        light, full = _light(linear, size)
        linear = linear * (mean / np.clip(imaging.resize(light, full), 1e-5, None))[..., None]
    linear = np.clip(linear * mean / imaging.luma(linear).mean(), 0, 1)
    return np.where(linear <= 0.0031308, linear * 12.92, 1.055 * linear ** (1 / 2.4) - 0.055)


def _seam(img):
    """Selisih di sambungan dibagi selisih wajar antar piksel bertetangga, nilai terburuk dari dua arah."""
    a = np.asarray(img, dtype=np.float64)
    a = a[..., None] if a.ndim == 2 else a
    ratio = []
    for m in (a, a.swapaxes(0, 1)):
        usual = np.abs(np.diff(m, axis=1)).mean()
        ratio.append(np.abs(m[:, 0] - m[:, -1]).mean() / max(usual, 1 / 255))
    return float(max(ratio))


def check(role, img, tile=False, metal=False, size=None):
    """(angka, daftar Note) untuk satu peta. img bernilai 0..1 seperti tersimpan di file. size = resolusi asli bila img sudah diperkecil."""
    img = np.asarray(img)
    w, h = size or (img.shape[1], img.shape[0])
    facts, notes = {"width": w, "height": h, "gpu_mb": w * h * 4 * 4 / 3 / 1e6}, []

    def note(level, code, text):
        notes.append(Note(level, code, text))

    if w % 4 or h % 4:
        note("periksa", "ukuran", f"{w}x{h} bukan kelipatan 4, sehingga tidak bisa dikompresi untuk GPU")
    if tile:
        facts["seam"] = _seam(img)
        if facts["seam"] > 2.5:
            note("gagal", "sambungan", f"tepinya tidak menyambung: loncatan di sambungan {facts['seam']:.1f} kali selisih biasa")
    used = np.ones((img.shape[0], img.shape[1]), dtype=bool)
    if role in ("base_color", "roughness"):  # pada metallic, nol berarti bukan logam
        blank = (img if img.ndim == 2 else img.max(2)) < 1.5 / 255
        if 0.01 < blank.mean() < 0.99:
            used = ~blank
            note("periksa", "kosong", f"{blank.mean():.0%} piksel hitam murni: area kosong di antara potongan UV. Isi dengan warna sekitarnya, "
                                      "karena hitamnya merembes ke tepi saat teksturnya mengecil")
    if role == "base_color":
        linear = imaging.srgb_to_linear(np.asarray(imaging.rgb(img), dtype=np.float64))
        light, _ = _light(linear, 0.12, used)
        gray = imaging.luma(linear)[used]
        spread = np.percentile(np.log2(light), [5, 95])
        facts |= {"mean": float(gray.mean()), "low": float(np.percentile(gray, 1)), "high": float(np.percentile(gray, 99)), "light_stops": float(spread[1] - spread[0])}
        if (gray < 0.01).mean() > 0.02:
            note("periksa", "terlalu_gelap", f"{(gray < 0.01).mean():.0%} piksel lebih gelap daripada arang (linear 0,01): mungkin bayangan ikut terekam")
        if (gray > 0.9).mean() > 0.02 and not metal:
            note("periksa", "terlalu_terang", f"{(gray > 0.9).mean():.0%} piksel lebih terang daripada salju (linear 0,9): mungkin sorotan ikut terekam")
        if facts["light_stops"] > 0.5:
            note("periksa", "cahaya_terekam", f"terangnya berubah {facts['light_stops']:.1f} stop dari satu sisi ke sisi lain: cahaya terekam di albedo, atau warnanya memang berbeda")
    elif role in ("roughness", "metallic"):
        gray = (img if img.ndim == 2 else imaging.rgb(img).mean(2))[used]
        facts |= {"mean": float(gray.mean()), "std": float(gray.std())}
        if role == "roughness" and gray.std() < 0.01:
            note("periksa", "rata", f"satu nilai {gray.mean():.2f} di seluruh permukaan: sorotannya akan seragam seperti plastik")
        half = ((gray > 0.1) & (gray < 0.9)).mean()
        if role == "metallic" and half > 0.05:
            note("periksa", "setengah_logam", f"{half:.0%} piksel bernilai di antara 0 dan 1: bahan itu logam atau bukan, kecuali di batas karat dan debu")
    elif role == "normal":
        v = np.asarray(imaging.rgb(img), dtype=np.float64) * 2 - 1
        length, inward = np.linalg.norm(v, axis=2), (v[..., 2] < 0).mean()
        facts |= {"length": float(length.mean()), "relief": float(v[..., :2].std())}
        if (np.abs(length - 1) > 0.15).mean() > 0.05 or inward > 0.01:
            note("gagal", "bukan_normal", "arahnya bukan vektor satuan yang menghadap keluar: salah file, salah ruang warna, atau rusak oleh kompresi")
        elif facts["relief"] < 0.004:
            note("periksa", "rata", "tidak ada relief di dalamnya: peta ini hanya memakan memori")
    return facts, notes


def _open(source, name):
    """(gambar RGB 0..1 paling besar WORK piksel, ukuran asli) dari path atau BytesIO."""
    try:
        with Image.open(source) as im:
            size = im.size
            if isinstance(source, io.BytesIO):
                im = im.convert("RGB")
                im.thumbnail((WORK, WORK), Image.Resampling.LANCZOS)
                return np.asarray(im, dtype=np.float32) / 255.0, size
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ImageError(f"{name}: bukan gambar yang bisa dibaca Pillow. Periksa petanya sebelum dikompresi ke KTX2") from exc
    return imaging.rgb(imaging.load(source, WORK)), size


def from_file(path, role=None):
    """[(nama, peran, gambar, ukuran asli, logam?)] dari satu gambar, atau semua tekstur material di dalam GLB/glTF."""
    path = Path(path)
    if not path.is_file():
        raise ImageError(f"{path.name}: file tidak ditemukan di {path.parent}")
    if path.suffix.lower() not in (".glb", ".gltf"):
        role = role or role_of(path.name)
        if role is None:
            raise ImageError(f"{path.name}: peran petanya tidak terbaca dari nama file. Beri --role {'|'.join(ROLES)}")
        img, size = _open(path, path.name)
        return [(path.name, role, img, size, False)]
    js, buffers = meshes.container(path)
    cache, out = {}, []

    def picture(info):
        t = js["textures"][info["index"]]
        i = t.get("source", next((e["source"] for e in t.get("extensions", {}).values() if "source" in e), None))
        if i not in cache:
            im = js["images"][i]
            if "bufferView" in im:
                b = js["bufferViews"][im["bufferView"]]
                at = b.get("byteOffset", 0)
                cache[i] = _open(io.BytesIO(buffers[b["buffer"]][at:at + b["byteLength"]]), im.get("name") or f"gambar {i}")
            else:
                cache[i] = _open(path.parent / im["uri"], im["uri"])
        return cache[i]

    for k, m in enumerate(js.get("materials", [])):
        name, pbr = m.get("name") or f"material {k}", m.get("pbrMetallicRoughness", {})
        metal = pbr.get("metallicFactor", 1.0)
        if "metallicRoughnessTexture" in pbr:
            img, size = picture(pbr["metallicRoughnessTexture"])
            out.append((name, "roughness", img[..., 1] * pbr.get("roughnessFactor", 1.0), size, False))
            if metal > 0:
                out.append((name, "metallic", img[..., 2] * metal, size, False))
            metal *= float(img[..., 2].mean())
        if "baseColorTexture" in pbr:
            img, size = picture(pbr["baseColorTexture"])
            out.append((name, "base_color", img, size, metal > 0.5))
        if "normalTexture" in m:
            out.append((name, "normal", *picture(m["normalTexture"]), False))
    return out
