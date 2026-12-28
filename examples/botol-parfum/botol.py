"""Botol parfum kaca 100 ml: badan Stoelzle Paris 535713, tutup zamak 30 x 28,2 mm, pompa FEA 15.

python "SKILL/scripts/run-blender.py" botol.py -- --shot hero --scale 0.5

Ukuran, sumber, dan daftar acuannya (ref-01 dan seterusnya) ada di README.md. Tebal dinding depan tidak terlihat di foto mana pun,
jadi dihitung: kedalaman rongga dicari sampai volume kacanya setara 250 g.
"""
import argparse
import math
import sys
from pathlib import Path

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "templates" / "blender")]  # pustakanya di sebelah script ini, atau di dalam skill
import r3d_blender as r3

MM = r3.MM
W, D, TOTAL = 60.7, 32.0, 118.2
GLASS_CM3, FILL_ML = 250 / 2.5, 100.0
IOR_GLASS, IOR_LIQUID = 1.52, 1.365
# Garis dinding dalam (setengah lebar, tinggi) dalam mm, diukur di foto depan resmi (ref-01) dan dirata-rata kiri dan kanan.
ROOF = [(7.6, 107.35), (11.0, 106.3), (16.0, 105.95), (21.0, 106.3), (24.8, 106.75), (26.7, 106.6), (27.35, 105.9)]
WALL = [(27.3, 104.8), (26.6, 101.6), (26.15, 98.0), (26.15, 92.0), (26.3, 82.0), (26.4, 70.0), (26.3, 58.0), (26.0, 47.5), (25.4, 34.8), (24.75, 28.4), (23.85, 22.4)]
FLOOR = [(22.7, 20.0), (20.9, 18.3), (18.2, 17.1), (15.2, 16.68), (11.0, 16.6), (5.0, 16.6), (1.2, 16.6)]


def circle(radius, z, n):
    return r3.ring(2 * radius, 2 * radius, radius, z, n)


def outer_rings(n):
    """Dari pusat alas yang cekung, ke tumit, badan, bahu, leher FEA 15, sampai bibir."""
    rings = []
    for inset, z in [(0.94, 1.48), (0.8, 1.45), (0.6, 1.25), (0.42, 0.9), (0.28, 0.45), (0.2, 0.14), (0.165, 0.02)]:  # cekungan alas
        a = inset * D / 2
        rings.append(r3.ring(W - 2 * a, D - 2 * a, max(1.1 - a, 0.35), z, n))
    side = r3.fillet([(1.9, 0.0), (0.0, 0.0), (0.0, 108.9), (2.2, 108.95)], [0, 1.2, 1.0, 0], 10)  # (inset, z)
    body = [r3.ring(W - 2 * a, D - 2 * a, max(1.1 - 0.6 * a, 0.35), z, n) for a, z in side]
    straight = [r3.ring(W, D, 1.1, z, n) for z in np.linspace(4, 105, 24)]
    k = max(i for i, (a, z) in enumerate(side) if z < 50)
    rings += body[:k + 1] + straight + body[k + 1:]
    for t in (0.25, 0.5, 0.72, 0.88, 0.97):  # bahu: persegi panjang berubah menjadi lingkaran kaki leher
        w, d = W - 4.4 + (19.0 - W + 4.4) * t, D - 4.4 + (19.0 - D + 4.4) * t
        rings.append(r3.ring(w, d, 0.4 + (9.5 - 0.4) * t ** 2, 108.95 + 0.65 * t ** 2, n))
    neck = r3.fillet([(9.4, 109.65), (6.6, 109.75), (6.6, 115.2), (7.65, 115.2), (7.65, 117.8), (6.4, 117.85), (6.0, 118.2), (5.1, 118.2)],
                     [0, 2.4, 0.45, 0.3, 0.5, 0.15, 0.15, 0], 6)
    return rings + [circle(r, z, n) for r, z in neck]


def inner_rings(n, half_depth, wobble=0.10):
    """Dari lubang leher ke atap rongga, dinding, sampai lantai. half_depth: setengah kedalaman rongga di tengah badan."""
    rings = [circle(r, z, n) for r, z in r3.fillet([(4.7, 118.15), (4.7, 116.6), (5.1, 112.5), (5.3, 109.2), (7.6, 107.35)], [0, 0.6, 2, 1.2, 0], 5)]
    neck = len(rings)
    for w, z in r3.curve(ROOF + WALL + FLOOR, 5):
        if z > 105.5 and w < 24:  # atap: dari lingkaran lubang leher ke persegi panjang
            t = max((w - 7.6) / (24 - 7.6), 0)
            d, corner = 7.6 + (half_depth - 2.3 - 7.6) * t, 7.6 + (3.2 - 7.6) * t
        else:  # dinding dan lantai: menjorok sama jauh ke arah lebar dan tebal
            inset = 26.3 - w
            d = max(half_depth - (0.9 if inset < 3 else 1.0) * inset, 0.12 * w)
            corner = min(3.2 + 0.3 * max(inset, 0), 0.95 * d)
        rings.append(r3.ring(2 * w, 2 * d, corner, z, n))
    # Dinding dalam kaca tiup tidak pernah rata sempurna: gelombang rendah 0,1 mm, terlihat di ref-02.
    for r in rings[neck:]:
        p = r * [1, 1, 0.55]
        push = wobble * r3.noise(p, 17.0, 2, seed=6)[:, None]
        away = r[:, :2] / np.maximum(np.linalg.norm(r[:, :2], axis=1, keepdims=True), 1e-6)
        r[:, :2] += away * push * min(1, abs(r[:, 0]).max() / 20)
    return rings


def volume(rings):
    """Volume kulit loft tertutup, mm3."""
    r = np.asarray(rings)
    a, b, c, d = r[:-1], np.roll(r[:-1], -1, 1), np.roll(r[1:], -1, 1), r[1:]
    six = lambda p, q, s: np.einsum("ijk,ijk->", p, np.cross(q, s))
    v = six(a, b, c) + six(a, c, d)
    for cap, sign in ((r[0], -1), (r[-1], 1)):
        m = cap.mean(0)
        v += sign * np.einsum("ij,ij->", np.broadcast_to(m, cap.shape), np.cross(cap, np.roll(cap, -1, 0)))
    return v / 6


def solve(f, lo, hi, goal):
    """Bagi dua untuk fungsi naik."""
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) < goal else (lo, mid)
    return (lo + hi) / 2


def design(n=192):
    """Mencari kedalaman rongga dari berat kaca, lalu tinggi cairan dari isi 100 ml."""
    out = outer_rings(n)
    half = solve(lambda h: volume([*inner_rings(n, h)[::-1]]), 9, 14.5, volume(out) - GLASS_CM3 * 1000)
    inner = inner_rings(n, half)
    z = np.array([r[:, 2].mean() for r in inner])
    area = np.array([0.5 * abs(np.sum(r[:, 0] * np.roll(r[:, 1], -1) - np.roll(r[:, 0], -1) * r[:, 1])) for r in inner])
    around = np.array([np.linalg.norm(np.diff(np.vstack([r, r[:1]]), axis=0), axis=1).sum() for r in inner])
    order = np.argsort(z, kind="stable")
    zs = np.linspace(16.6, 106, 4000)
    a = np.interp(zs, z[order], area[order])
    v = np.r_[0, np.cumsum((a[1:] + a[:-1]) / 2 * np.diff(zs))]
    level = solve(lambda h: np.interp(h, zs, v) + np.interp(h, z[order], around[order]) * 2.4 * 1.7, 40, 104, FILL_ML * 1000)
    return half, level, volume(inner[::-1])


def tube(name, path, radius, wall, n=24):
    """Selang berongga mengikuti jalur titik (mm)."""
    p = np.asarray(path, float)
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    x = np.cross(t, [0, 1, 0])
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    y = np.cross(t, x)
    a = np.arange(n) / n * 2 * math.pi
    around = lambda r: [c + r * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * v) for c, u, v in zip(p, x, y)]
    rings = around(radius) + around(radius - wall)[::-1]
    verts = np.vstack(rings) * MM
    faces = [(i * n + j, i * n + (j + 1) % n, ((i + 1) % len(rings)) * n + (j + 1) % n, ((i + 1) % len(rings)) * n + j) for i in range(len(rings)) for j in range(n)]
    return r3.mesh(name, verts, faces, smooth=40)


def bottle(n=512, filled=True, closed=False, web=False):
    """Semua bagian. closed=True: kaca dan cairan sebagai kulit tertutup terpisah, untuk pengukuran dan web."""
    half, level, room = design()
    print(f"RANCANGAN setengah kedalaman rongga {half:.3f} mm (dinding depan {D / 2 - half:.2f} mm), rongga {room / 1000:.1f} ml, permukaan cairan z={level:.2f} mm")
    outer, inner = [r * MM for r in outer_rings(n)], [r * MM for r in inner_rings(n, half)]
    if web:
        outer, inner = (r3.thin_rings(r, 0.03 * MM) for r in (outer, inner))
    glass, drink = r3.vessel("kaca", outer, inner, level=level * MM if filled else None, steps=9 if web else 26)
    if closed:
        bpy.data.objects.remove(glass)
        glass, _ = r3.vessel("kaca", outer, inner)
    clear = r3.glass("kaca", ior=IOR_GLASS, tint=(0.976, 0.988, 0.984), attenuation_distance=0.02)
    r3.assign(glass, clear)
    parts = {"kaca": glass}
    if filled:
        parts["cairan"] = r3.assign(drink, r3.liquid("parfum", ior=IOR_LIQUID, wall_ior=IOR_GLASS, tint=(0.965, 0.80, 0.33), attenuation_distance=0.022))
    return parts, level


def closure(level, turn=320):
    """Pompa, selang, kerah, dan tutup. Hanya bagian yang benar-benar ada pada pompa FEA 15."""
    top = TOTAL
    housing = [(0, top + 6), (2.2, top + 6), (2.2, top + 1), (3.6, top + 1), (3.835, top), (3.835, top - 11.5), (1.5, top - 12.2), (1.3, top - 13.2), (1.3, top - 17.74), (0, top - 17.74)]
    pump = r3.lathe("pompa", [(r * MM, z * MM) for r, z in r3.fillet(housing, [0, 0.3, 0.2, 0.3, 0.2, 0.7, 0.3, 0.3, 0.2, 0], 5 if turn > 200 else 3)], turn // 3)
    r3.assign(pump, r3.principled("pom", **{"Base Color": (0.80, 0.81, 0.80, 1), "Roughness": 0.32, "Subsurface Weight": 0.4, "Subsurface Scale": 1.2 * MM}))
    t = np.linspace(0, 1, 60)
    path = np.stack([13.5 * t ** 2.2, 1.5 * t ** 2, (top - 15) + (18.6 - (top - 15)) * t], 1)
    dip = tube("selang", path if turn > 200 else path[::4], 0.80, 0.22, 24 if turn > 200 else 12)
    pe = r3.principled("pe", **{"Base Color": (0.96, 0.97, 0.97, 1), "Roughness": 0.12, "Transmission Weight": 0.75, "IOR": 1.51})
    wet = r3.principled("pe basah", **{"Base Color": (0.96, 0.97, 0.97, 1), "Roughness": 0.12, "Transmission Weight": 0.75, "IOR": 1.51 / IOR_LIQUID})
    dip.data.materials.append(pe)
    dip.data.materials.append(wet)
    dip.data.polygons.foreach_set("material_index", [int(f.center.z < level * MM) for f in dip.data.polygons])
    collar = [(5.0, top + 0.7), (6.9, top + 0.7), (8.15, top + 0.7), (8.15, top - 5.06), (7.75, top - 5.06), (7.75, top + 0.3), (5.0, top + 0.3), (5.0, top + 0.7)]
    ferrule = r3.lathe("kerah", [(r * MM, z * MM) for r, z in collar], turn * 2 // 5)
    r3.assign(ferrule, r3.metal("aluminium", "aluminium", roughness=0.12))
    z0 = 110.35  # celah tipis di atas kaki leher
    shell = [(0, z0 + 28.2), (15.0, z0 + 28.2), (15.0, z0 + 4.2), (13.0, z0), (11.6, z0), (11.6, z0 + 26.4), (0, z0 + 26.4)]
    cap = r3.lathe("tutup", [(r * MM, z * MM) for r, z in r3.fillet(shell, [0, 0.45, 0.25, 0.3, 0.2, 0.4, 0], 8 if turn > 200 else 4)], turn, smooth=24)
    gold = r3.metal("emas", "gold", roughness=0.055)
    b = r3.shader(gold)
    b.inputs["Base Color"].default_value = (0.98, 0.735, 0.36, 1)  # lapis emas pucat pada zamak, mengikuti ref-03 dan ref-04
    hair = r3.texture(gold, "noise", 1, Detail=3.0)
    hair.inputs["Scale"].default_value = 1.0
    for node in gold.node_tree.nodes:
        if node.type == "MAPPING":
            node.inputs["Scale"].default_value = (60, 60, 900)  # riak poles lebar; garis yang lebih rapat dari piksel akan berkedip di video
    r3.drive(gold, hair.outputs[0], "Roughness", 0.05, 0.07, 0.35, 0.65)
    r3.assign(cap, gold)
    lining = [(8.5, z0 + 0.6), (11.5, z0 + 0.6), (11.5, z0 + 26), (8.5, z0 + 26), (8.5, z0 + 0.6)]
    insert = r3.lathe("lapisan_pp", [(r * MM, z * MM) for r, z in lining], turn // 3)
    r3.assign(insert, r3.principled("pp", **{"Base Color": (0.55, 0.55, 0.54, 1), "Roughness": 0.45}))
    return {"pompa": pump, "selang": dip, "kerah": ferrule, "tutup": cap, "lapisan": insert}


def photo_front():
    """Meniru foto resmi tampak depan: kamera jauh, latar putih dari belakang, sisi gelap memberi garis rusuk."""
    r3.resolution(774, 1552)
    top_px, base_px = 1, 1487
    scale = TOTAL * MM / (base_px - top_px)
    height = 1552 * scale
    mid = TOTAL * MM / 2 - (1552 / 2 - (top_px + base_px) / 2) * scale
    r3.camera("kamera", (0.02 * MM, -4.0, mid), (0.02 * MM, 0, mid), lens=36 * 4.0 / height, sensor=36)
    light_table()


def light_table(floor=False):
    """Ruang putih di sekeliling botol dengan dua kartu hitam sempit: cara memotret kaca bening di atas putih."""
    def glow(name, corners, color, strength):
        m = r3.principled(name, **{"Base Color": (0, 0, 0, 1), "Emission Color": (*color, 1), "Emission Strength": strength, "Specular IOR Level": 0.0})
        return r3.assign(r3.mesh(name, corners, [(0, 1, 2, 3)]), m)
    if floor:
        z = -0.0002
        glow("alas", [(-0.6, -0.6, z), (0.6, -0.6, z), (0.6, 0.6, z), (-0.6, 0.6, z)], (0.97, 0.98, 1.0), 1.0)
    else:
        y = 0.45
        glow("latar_atas", [(-0.17, y, 0.09), (0.17, y, 0.09), (0.17, y, 0.40), (-0.17, y, 0.40)], (0.97, 0.98, 1.0), 1.02)
        glow("latar_bawah", [(-0.17, y, -0.20), (0.17, y, -0.20), (0.17, y, 0.09), (-0.17, y, 0.09)], (0.80, 0.86, 0.95), 1.0)
    for side in (-1, 1):  # garis gelap di dinding dalam pada foto berasal dari kartu seperti ini
        x = side * 0.24
        glow("kartu", [(x, 0.10, 0.03), (x, 0.17, 0.03), (x, 0.17, 0.30), (x, 0.10, 0.30)], (0.02, 0.02, 0.022), 1.0)
    r3.world_color((0.90, 0.93, 0.97), 0.92)
    r3.color("Standard")


def studio(parts):
    """Susunan ref-05: meja akrilik mengilap, latar abu-abu bergradasi, softbox kiri lebar dan strip kanan sempit."""
    acrylic = r3.principled("akrilik", **{"Base Color": (0.055, 0.057, 0.061, 1), "Roughness": 0.03, "IOR": 1.49})
    table = r3.mesh("meja", [(-0.8, -0.5, 0), (0.8, -0.5, 0), (0.8, 0.55, 0), (-0.8, 0.55, 0)], [(0, 1, 2, 3)])
    r3.assign(table, acrylic)
    wall = r3.mesh("latar", [(-1.6, 1.3, -0.6), (1.6, 1.3, -0.6), (1.6, 1.3, 1.6), (-1.6, 1.3, 1.6)], [(0, 1, 2, 3)])
    r3.assign(wall, r3.principled("kertas", **{"Base Color": (0.075, 0.08, 0.088, 1), "Roughness": 0.95}))
    r3.softbox("sorot_latar", (0.55, 0.08), (0.03, 1.06, -0.11), (0.03, 1.3, 0.06), watts=11, kelvin=5600)
    r3.softbox("kunci", (0.26, 0.85), (-0.52, -0.10, 0.34), (0, 0, 0.07), watts=9, kelvin=5400)
    r3.softbox("tepi", (0.09, 0.80), (0.46, 0.20, 0.30), (0, 0, 0.07), watts=5, kelvin=5600)
    r3.softbox("tembus", (0.05, 0.05), (0.30, 0.52, 0.36), (0, 0, 0.05), watts=7, kelvin=4800)  # menembus cairan, membentuk kaustik di meja
    r3.softbox("atas", (0.35, 0.35), (0.02, 0.05, 0.62), (0, 0, 0.05), watts=2.0, kelvin=5400)
    # Logam hanya memperlihatkan pantulan. Kartu lebar redup di sisi kamera memberi gradasi emas, celah di kanannya memberi pita gelap.
    r3.softbox("kartu_kiri", (0.80, 0.90), (-0.75, -1.00, 0.42), (0, 0, 0.10), watts=4.5, kelvin=5200, spread=70)
    r3.softbox("kartu_kanan", (0.35, 0.90), (0.95, -0.55, 0.42), (0, 0, 0.10), watts=3.0, kelvin=5200, spread=70)
    r3.world_color((1, 1, 1), 0.02)
    r3.color("AgX", "AgX - Medium High Contrast", 0.0)


def ease(t, ramp=1 / 6):
    """Kurva S meja putar: percepatan naik dan turun halus selama `ramp` bagian awal dan akhir, kecepatan tetap di tengah."""
    t = np.clip(np.asarray(t, float), 0, 1)
    speed = lambda x: np.clip(np.minimum(x, 1 - x) / ramp, 0, 1)
    grid = np.linspace(0, 1, 4001)
    s = speed(grid)
    s = s * s * (3 - 2 * s)
    area = np.r_[0, np.cumsum((s[1:] + s[:-1]) / 2 * np.diff(grid))]
    return np.interp(t, grid, area / area[-1])


SECONDS, FPS = 6, 24
ELEVATION = 3.0  # kamera rendah: cairan mendapat cahaya latar, dan meja memantul kuat karena sudut pandangnya landai
TURN = (-52.0, 12.0)  # derajat; 64 derajat dalam 6 detik, kecepatan tetap di tengah 12,8 derajat per detik atau 2,1 RPM


def stage(parts, t):
    """Pose adegan pada waktu relatif t (0 sampai 1): putaran botol dan jarak kamera."""
    s = float(ease(t))
    return math.radians(TURN[0] + (TURN[1] - TURN[0]) * s), 0.98 * (1 - 0.06 * s)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--shot", required=True, choices=["kosong-depan", "kosong-34", "hero", "frames", "glb", "ukur", "sudut"])
    a.add_argument("--out", type=Path, default=Path("render"))
    a.add_argument("--samples", type=int, default=128)
    a.add_argument("--scale", type=float, default=1.0)
    a.add_argument("--at", type=float, nargs="+", default=[0.62], help="waktu relatif untuk hero, boleh beberapa")
    a.add_argument("--start", type=int, default=1)
    a.add_argument("--end", type=int, default=SECONDS * FPS)
    a.add_argument("--camera", type=Path, help="kamera hasil render-comparison.py solve-camera (kosong-34)")
    a.add_argument("--mask", action="store_true")
    a.add_argument("--blend", type=Path)
    a = a.parse_args(r3.script_args())
    scene = r3.reset(FPS)
    print("Perangkat:", r3.use_cycles(a.samples, noise=0.012, bounces=28, caustics=True, clamp=8.0))
    scene.cycles.blur_glossy = 0.4
    if a.shot in ("glb", "ukur"):
        web = a.shot == "glb"
        parts, level = bottle(n=96 if web else 512, closed=True, web=web)
        parts |= closure(level, 144 if web else 320)
        rough = r3.shader(bpy.data.materials["emas"]).inputs["Roughness"]  # riak poles prosedural tidak bisa dibawa GLB
        bpy.data.materials["emas"].node_tree.links.remove(rough.links[0])
        rough.default_value = 0.06
        r3.export_glb(a.out / ("botol-ukur.glb" if a.shot == "ukur" else "botol.glb"), list(parts.values()))
        return
    if a.shot.startswith("kosong"):
        parts, _ = bottle(filled=False)
        photo_front() if a.shot == "kosong-depan" else (r3.apply_camera(a.camera), light_table(floor=True))
    else:
        parts, level = bottle()
        parts |= closure(level)
        root = bpy.data.objects.new("meja_putar", None)
        bpy.context.collection.objects.link(root)
        for o in parts.values():
            o.parent = root
        studio(parts)
        r3.resolution(1920, 1080)
        aim = np.array([0, 0, 0.0660])
        away = np.array([0, -math.cos(math.radians(ELEVATION)), math.sin(math.radians(ELEVATION))])
        cam = r3.camera("kamera", tuple(aim + away * 0.98), tuple(aim), lens=100, fstop=11, focus=(0, -0.016, 0.07))
        frames = np.arange(1, SECONDS * FPS + 1)
        poses = [stage(parts, (f - 1) / (len(frames) - 1)) for f in frames]
        r3.keys(root, "rotation_euler", frames, [p[0] for p in poses], index=2, interpolation="LINEAR")
        for i in range(3):
            r3.keys(cam, "location", frames, [float((aim + away * p[1])[i]) for p in poses], index=i, interpolation="LINEAR")
        scene.frame_start, scene.frame_end = 1, len(frames)
    if a.blend:
        r3.save(a.blend)
        return
    scene.render.resolution_percentage = round(100 * a.scale)
    if a.shot == "frames":
        r3.render_frames(a.out / "frames", a.start, a.end)
        return
    if a.shot == "sudut":
        r3.render_views(a.out / "sudut", [o for k, o in parts.items() if k in ("kaca", "tutup")], resolution=(500, 500), samples=a.samples)
        return
    if a.shot == "hero":
        for t in a.at:
            scene.frame_set(int(round(1 + t * (len(frames) - 1))))
            r3.render(a.out / (f"hero-{t:.2f}.png" if len(a.at) > 1 else "hero.png"))
        return
    r3.render(a.out / f"{a.shot}.png")
    if a.mask:
        r3.render_mask(a.out / f"{a.shot}-mask.png", [o for k, o in parts.items() if k in ("kaca", "tutup")])


main()
