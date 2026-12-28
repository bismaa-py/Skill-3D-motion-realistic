"""Dijalankan di dalam Blender oleh test_blender_materials.py: mengukur resep material dari gambar hasil rendernya."""
import json
import sys
from pathlib import Path

out = Path(sys.argv[sys.argv.index("--") + 1])
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "templates" / "blender"))
import bpy
import numpy as np
import r3d_blender as r3

facts = {}


def picture(name):
    """Terang per piksel hasil render, dengan baris 0 di atas."""
    p = r3.render(out / f"{name}.png")
    img = bpy.data.images.load(str(p))
    a = np.array(img.pixels[:]).reshape(img.size[1], img.size[0], -1)[::-1, :, :3].mean(-1)
    bpy.data.images.remove(img)
    return a


def from_above(size, pixels):
    """Kamera ortografis yang melihat bidang selebar `size` meter tepat dari atas: X ke kanan, Y ke atas."""
    r3.resolution(pixels, pixels)
    cam = r3.camera("atas", (0, 0, 1.0), (0, 1e-6, 0), lens=100)
    cam.data.type, cam.data.ortho_scale = "ORTHO", size
    return cam


# Goresan menyebarkan kilap tegak lurus arahnya. Lampu ada di arah +X, setinggi 45 derajat.
r3.reset()
r3.use_cycles(samples=32, noise=0.05, denoise=False)
r3.world_color((0, 0, 0), 0)
r3.color("Standard")
disc = r3.lathe("cakram", [(0, 0), (0.05, 0), (0.05, 0.004), (0, 0.004)], 96)
r3.softbox("lampu", (0.05, 0.05), (0.45, 0, 0.45), (0, 0, 0), watts=0.25)
from_above(0.12, 96)
yy, xx = np.mgrid[0:96, 0:96] - 47.5
r, ang = np.hypot(xx, yy), np.degrees(np.abs(np.arctan2(yy, xx)))
ring = (r > 10) & (r < 34)
for lines in ("RADIAL", "X", "Y"):
    r3.assign(disc, r3.metal(f"gores_{lines}", "steel", roughness=0.3, anisotropic=0.8, lines=lines))
    p = picture(f"gores-{lines}")
    facts[f"streak_{lines}"] = {"toward_lamp": float(p[ring & ((ang < 20) | (ang > 160))].mean()), "across": float(p[ring & (ang > 70) & (ang < 110)].mean()),
                                "mean": float(p[r < 34].mean())}

# Resep: ukuran ciri harus benar dalam meter, dan arah seratnya sesuai permintaan.
import material_recipes as recipes

r3.reset()
r3.use_cycles(samples=24, noise=0.05, denoise=False)
r3.world_color((1, 1, 1), 0.6)
r3.color("Standard")
r3.softbox("kunci", (0.2, 0.2), (0.3, 0.25, 0.4), (0, 0, 0), watts=2)
plate = r3.mesh("pelat", [(-0.02, -0.02, 0), (0.02, -0.02, 0), (0.02, 0.02, 0), (-0.02, 0.02, 0)], [(0, 1, 2, 3)])
from_above(0.010, 256)
r3.assign(plate, recipes.fabric("kain", (0.45, 0.42, 0.36), thread=0.0005))
p = picture("anyaman")
p = p - p.mean()
spectrum = np.abs(np.fft.rfft2(p)) ** 2
rows, cols = spectrum[:, 0][1:64], spectrum[0, :][1:64]  # daya sepanjang sumbu tegak dan mendatar
facts["weave"] = {"per_width_x": int(np.argmax(cols)) + 1, "per_width_y": int(np.argmax(rows)) + 1, "contrast": float(p.std())}
for axis in ("X", "Y"):
    r3.assign(plate, recipes.brushed_metal("sikat", "steel", lines=axis))
    p = picture(f"sikat-{axis}")
    # Rata-rata sepanjang satu sumbu menghapus derau render, tetapi garis yang sejajar sumbu itu tetap terlihat.
    facts[f"brushed_{axis}"] = {"lines_along_x": float(np.abs(np.diff(p.mean(axis=1))).mean()), "lines_along_y": float(np.abs(np.diff(p.mean(axis=0))).mean())}

# Tepi bayangan tajam di atas pelat tebal: cahaya harus merembes ke sisi teduh sejauh panjang difusi yang diminta.
r3.reset()
r3.use_cycles(samples=256, noise=0.006, denoise=False)
r3.world_color((0, 0, 0), 0)
r3.color("Standard")
half = 0.06
slab = r3.mesh("tebal", [(x, y, z) for z in (-half, 0) for x, y in ((-half, -half), (half, -half), (half, half), (-half, half))],
               [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
card = r3.mesh("kartu", [(-0.2, -0.2, 1e-4), (0, -0.2, 1e-4), (0, 0.2, 1e-4), (-0.2, 0.2, 1e-4)], [(0, 1, 2, 3)], flip=False)
r3.assign(card, r3.principled("hitam", **{"Base Color": (0, 0, 0, 1), "Specular IOR Level": 0.0}))
card.visible_camera = False
r3.sun("sinar", 0, 90, strength=2.2, kelvin=6500, angle=0.01)
skin = r3.principled("kulit", **{"Base Color": (0.799, 0.485, 0.347, 1), "Roughness": 1.0, "Specular IOR Level": 0.0})
asked = (4.82e-3, 1.69e-3, 1.09e-3)
r3.assign(slab, r3.scatter(skin, asked))
cam = from_above(0.048, 480)
cam.location.x = -0.012
r3.resolution(480, 48)
img = bpy.data.images.load(str(r3.render(out / "rembes.png", depth=16)))
img.colorspace_settings.name = "Non-Color"
row = np.array(img.pixels[:]).reshape(48, 480, -1)[:, :, :3].mean(0)
row = np.where(row <= 0.04045, row / 12.92, ((row + 0.055) / 1.055) ** 2.4)
x = (np.arange(480) + 0.5) / 480 * 0.048 - 0.036
facts["scatter"] = []
for c, length in enumerate(asked):
    fade = (x < -0.8 * length) & (x > -2.6 * length) & (row[:, c] > 0.002)
    facts["scatter"].append(float(1 / np.polyfit(x[fade], np.log(row[fade, c]), 1)[0] / length))

# Setiap resep dirender dari dekat: tidak boleh rata, hitam, atau memantulkan lebih banyak cahaya daripada yang datang.
r3.reset()
r3.use_cycles(samples=24, noise=0.05, denoise=False)
r3.world_color((1, 1, 1), 1.0)
r3.color("Standard")
ball = r3.sphere("bola", 0.02, 6)
r3.unwrap(ball)
from_above(0.024, 128)
facts["recipes"] = {}
for name, make in recipes.RECIPES.items():
    mat = make()
    r3.assign(ball, mat)
    p = picture(f"resep-{name}")
    core = p[34:94, 34:94]
    facts["recipes"][name] = {"mean": float(core.mean()), "max": float(p.max()), "detail": float((core - (np.roll(core, 1, 0) + np.roll(core, 1, 1)) / 2).std()),
                              "type": mat.rna_type.identifier}
(out / "facts.json").write_text(json.dumps(facts))
print("PROBE SELESAI")
