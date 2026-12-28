"""Jeruk manis utuh, dibangun dari pengukuran foto. Daftar acuannya (ref-01 dan seterusnya) ada di README.md.

  python "SKILL/scripts/run-blender.py" jeruk.py -- --shot poster --scale 0.5
Shot: acuan, tangkai (tiruan foto acuan), poster, makro, sudut (delapan arah), glb (bentuk saja, untuk diukur),
web (jaring ringan dengan warna, roughness, dan relief yang dipanggang dari model detail).
"""
import argparse
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "templates" / "blender")]  # pustakanya di sebelah script ini, atau di dalam skill
import bpy
import numpy as np
import r3d_blender as r3
from mathutils import Matrix
from mathutils.kdtree import KDTree

MM = r3.MM
W, D, H = 77.0 * MM, 78.0 * MM, 82.1 * MM  # diameter ekuator dan sumbu tangkai
PORES = 11000
# Kurva kontras seperti kamera. AgX memucatkan jingga pekat, jadi tidak dipakai untuk jeruk.
PHOTO = [(0, 0), (0.04, 0.012), (0.25, 0.24), (0.6, 0.66), (1, 0.95)]
# Arah tangkai pada kamera ref-01 (kanan, atas, ke kamera) dan simpangan siluetnya terhadap elipsoid, harmonik 2 sampai 7.
STEM_VIEW = np.array([0.188, 0.856, 0.481])
SILHOUETTE = {2: (-.0031, -.0128), 3: (-.0092, -.0131), 4: (.0025, .0001), 5: (-.0011, -.0053), 6: (.0009, .0028), 7: (-.0014, .003)}


def view_basis(stem, spin=0.0):
    """Baris: kanan, atas, dan arah kamera dalam koordinat jeruk (tangkai = +Z), untuk arah tangkai di gambar."""
    stem = np.asarray(stem, float) / np.linalg.norm(stem)
    e = math.asin(stem[2])
    right, up, back = np.array([1.0, 0, 0]), np.array([0, math.sin(e), math.cos(e)]), np.array([0, -math.cos(e), math.sin(e)])
    r = math.atan2(stem[0], stem[1])
    m = np.array([math.cos(r) * right + math.sin(r) * up, -math.sin(r) * right + math.cos(r) * up, back])
    c, s = math.cos(spin), math.sin(spin)
    return m @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def fruit(detail, pores=True):
    ob = r3.sphere("jeruk", 1.0, detail)
    u = r3.coords(ob)
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    p = u * [W / 2, D / 2, H / 2]
    # Bentuk besar: simpangan siluet terukur, ditambah asimetri ringan.
    q = u @ view_basis(STEM_VIEW).T
    th, edge = np.arctan2(q[:, 1], q[:, 0]), np.hypot(q[:, 0], q[:, 1]) ** 3
    p *= (1 + edge * sum(a * np.cos(k * th) + b * np.sin(k * th) for k, (a, b) in SILHOUETTE.items()))[:, None]
    # Cekungan tangkai dan lipatan radial.
    s = np.arccos(np.clip(u[:, 2], -1, 1)) * 39.5 * MM
    phi = np.arctan2(u[:, 1], u[:, 0])
    ring = np.stack([np.cos(phi), np.sin(phi), np.zeros_like(phi)], 1)
    # Kulit di sekitar tangkai berkumpul menjadi sekitar sembilan gelembir, dipisah lekuk yang panjang dan dalamnya berbeda-beda.
    rng = np.random.default_rng(8)
    valleys = np.arange(9) / 9 * 2 * math.pi + rng.uniform(-0.20, 0.20, 9)
    wander = phi + 0.24 * r3.noise(p, 5 * MM, 3, 11)
    cut, puff = np.zeros(len(p)), np.ones(len(p))
    for angle, deep, reach in zip(valleys, rng.uniform(0.6, 1.25, 9), rng.uniform(10, 17, 9)):
        off = np.abs((wander - angle + math.pi) % (2 * math.pi) - math.pi) * np.minimum(s, 9 * MM)
        fade = deep * (1 - smooth(0.45 * reach * MM, reach * MM, s))
        cut = np.maximum(cut, fade * np.exp(-(off / (0.62 * MM)) ** 2))
        puff = np.minimum(puff, 1 - np.clip(fade, 0, 1) * np.exp(-(off / (2.0 * MM)) ** 2))
    zone = np.exp(-((s - 6.0 * MM) / (5.2 * MM)) ** 2)
    lumps = np.exp(-((s - 8.5 * MM) / (6.5 * MM)) ** 2) * r3.noise(p, 3.4 * MM, 2, 18)
    height = -2.6 * MM * np.exp(-(s / (5.2 * MM)) ** 2) + 0.62 * MM * zone * puff - 0.70 * MM * cut * smooth(1.5 * MM, 4 * MM, s) + 0.30 * MM * lumps
    height += 0.16 * MM * r3.noise(p, 15 * MM, 2, 13) + 0.08 * MM * r3.noise(p, 3.6 * MM, 2, 14) + 0.075 * MM * r3.noise(p, 1.25 * MM, 3, 17)
    # Ujung bunga: bekas putik kecil.
    low = np.arccos(np.clip(-u[:, 2], -1, 1)) * 39.5 * MM
    height -= 0.35 * MM * np.exp(-(low / (1.3 * MM)) ** 2)
    # Pori: ukuran dan kedalaman tiap pori berbeda, mengecil di dekat tangkai.
    rng = np.random.default_rng(5)
    centres = r3.scatter_sphere(PORES, seed=5, relax=8)
    tree = KDTree(PORES)
    for i, c in enumerate(centres):
        tree.insert(c, i)
    tree.balance()
    near = [tree.find(v) for v in u] if pores else [(None, 0, 1.0)] * len(u)
    idx, dist = np.array([n[1] for n in near]), np.array([n[2] for n in near]) * 39.5 * MM
    radius = rng.normal(0.44, 0.10, PORES).clip(0.20, 0.70)[idx] * MM
    depth = rng.normal(0.20, 0.06, PORES).clip(0.06, 0.34)[idx] * MM
    pit = 0.75 * np.exp(-(dist / (1.05 * radius)) ** 2) + 0.25 * (1 - smooth(0.2, 1.0, dist / radius))  # cekungan lunak yang menyatu dengan tetangganya
    calm = 1 - 0.6 * np.exp(-(s / (5 * MM)) ** 2)
    height -= depth * calm * pit
    n = np.empty(len(p) * 3, np.float32)
    r3.set_coords(ob, p)
    ob.data.vertex_normals.foreach_get("vector", n)
    r3.set_coords(ob, p + n.reshape(-1, 3) * height[:, None])
    # Topeng untuk material.
    spots = rng.normal(size=(60, 3))
    spots /= np.linalg.norm(spots, axis=1, keepdims=True)
    size = rng.uniform(0.12, 0.34, 60) * MM
    speck = np.zeros(len(u))
    for c, r in zip(spots, size):
        d = np.linalg.norm(u - c, axis=1) * 39.5 * MM
        speck = np.maximum(speck, 1 - smooth(0.5 * r, 1.4 * r, d))
    r3.attribute(ob, "pori", 0.55 * np.exp(-(dist / radius) ** 2) * calm * np.clip(depth / (0.2 * MM), 0.3, 1.2))
    r3.attribute(ob, "bintik", np.maximum(speck, 0.8 * np.exp(-(low / (0.8 * MM)) ** 4)))
    r3.attribute(ob, "lipatan", np.clip(0.55 * cut + 0.40 * np.exp(-(s / (3.8 * MM)) ** 4), 0, 1))
    r3.attribute(ob, "rona", 0.5 + 0.5 * r3.noise(p, 22 * MM, 3, 15))

    m = r3.principled("kulit", **{"IOR": 1.46, "Specular IOR Level": 0.3, "Subsurface Weight": 0.35, "Subsurface Scale": 0.8 * MM, "Subsurface Radius": (1.0, 0.45, 0.1)})
    base = r3.mix(m, r3.read_attribute(m, "rona"), (0.79, 0.248, 0.002), (0.87, 0.345, 0.003))
    pores = r3.mix(m, r3.read_attribute(m, "pori"), base, (0.74, 0.225, 0.001))
    folds = r3.mix(m, r3.read_attribute(m, "lipatan"), pores, (0.60, 0.20, 0.012))
    r3.connect(m, r3.mix(m, r3.read_attribute(m, "bintik"), folds, (0.10, 0.045, 0.018)), "Base Color")
    r3.drive(m, r3.texture(m, "noise", 420, Detail=5.0).outputs[0], "Roughness", 0.11, 0.23, 0.3, 0.7)
    r3.bump(m, r3.texture(m, "noise", 5200, Detail=3.0).outputs[0], 0.006 * MM, 0.6)
    return r3.assign(ob, m)


def calyx(nr=72, nt=360):
    """Kelopak kering: mangkuk pendek berbibir tebal tak rata, alur melingkar, dan sumbat kayu bekas tangkai di tengahnya."""
    t = np.linspace(0, 1, nr)[1:, None]
    a = np.arange(nt) / nt * 2 * math.pi
    ring = np.stack([np.cos(a), np.sin(a), np.zeros(nt)], 1)
    rough = r3.noise(ring, 0.35, 4, 21)
    lobes = np.maximum(np.cos(2.5 * a + 0.5) ** 2, 0.0) ** 1.5
    rim = 3.1 * MM * (1 + 0.06 * lobes + 0.13 * rough)
    r = t * rim[None, :]
    uneven = r3.noise(ring, 0.9, 3, 24)
    groove = np.clip(0.55 + 1.3 * r3.noise(ring, 0.7, 2, 25), 0.08, 1.1)
    z = 1.25 * MM * smooth(1.0, 0.74, t) - 0.9 * MM * smooth(0.90, 1.0, t)
    z = z * (0.85 + 0.45 * rough) - 1.0 * MM * groove * np.exp(-((t - 0.50 - 0.07 * uneven) / 0.075) ** 2) - 0.25 * MM * smooth(0.46, 0.30, t)
    p = np.stack([r * np.cos(a), r * np.sin(a), z * np.ones(nt)], -1).reshape(-1, 3)
    fibre = np.tile(r3.noise(ring, 0.09, 3, 22), nr - 1)
    grit = r3.noise(p, 0.7 * MM, 4, 23)
    inside = np.repeat(smooth(0.52, 0.42, t)[:, 0], nt)
    p[:, 2] += 0.10 * MM * fibre * (1 - inside) + (0.16 + 0.34 * inside) * MM * grit
    verts = np.vstack([[0, 0, float(z[0].mean())], p])
    faces = [(0, 1 + j, 1 + (j + 1) % nt) for j in range(nt)]
    faces += [(1 + i * nt + j, 1 + (i + 1) * nt + j, 1 + (i + 1) * nt + (j + 1) % nt, 1 + i * nt + (j + 1) % nt) for i in range(nr - 2) for j in range(nt)]
    ob = r3.mesh("kelopak", verts, faces, smooth=60)
    flat = np.r_[0, np.repeat(t[:, 0], nt)]
    r3.attribute(ob, "pucat", np.clip(0.5 + 0.9 * np.r_[0, fibre] + 0.5 * np.r_[0, grit], 0, 1) * 1.0)
    r3.attribute(ob, "gelap", np.clip(0.75 * np.r_[0, np.tile(groove, nr - 1)] * np.exp(-((flat - 0.50 - 0.07 * np.r_[0, np.tile(uneven, nr - 1)]) / 0.07) ** 2) + np.r_[0, inside * np.clip(-1.4 * grit, 0, 1)] + 0.7 * smooth(0.93, 1.0, flat), 0, 1))
    m = r3.principled("kelopak", **{"Roughness": 0.88, "Subsurface Weight": 0.1, "Subsurface Scale": 0.4 * MM})
    colour = r3.mix(m, r3.read_attribute(m, "pucat"), (0.15, 0.095, 0.036), (0.50, 0.39, 0.20))
    r3.connect(m, r3.mix(m, r3.read_attribute(m, "gelap"), colour, (0.040, 0.020, 0.008)), "Base Color")
    return r3.assign(ob, m)


def build(detail):
    body, cap = fruit(detail), calyx()
    pole = r3.coords(body)
    top = pole[(np.hypot(pole[:, 0], pole[:, 1]) < 2.6 * MM) & (pole[:, 2] > 0)]
    cap.location = (*top[:, :2].mean(0), top[:, 2].mean() + 0.45 * MM)
    cap.parent = body
    return body, cap


def rest(body, basis, elevation):
    """Memutar jeruk agar terlihat seperti di foto dari kamera setinggi `elevation`, lalu meletakkannya di lantai."""
    e = math.radians(elevation)
    camera = np.array([[1, 0, 0], [0, math.sin(e), math.cos(e)], [0, -math.cos(e), math.sin(e)]])
    rot = camera.T @ basis
    body.matrix_world = Matrix(np.block([[rot, np.zeros((3, 1))], [np.zeros((1, 3)), np.ones((1, 1))]]).tolist())
    body.location.z = -float((r3.coords(body) @ rot.T)[:, 2].min())
    bpy.context.view_layer.update()
    return camera


def photo_set(body, basis, elevation=12, softbox=(-0.38, 0.36, 0.85)):
    """Meniru foto acuan: Canon 20D, 150 mm, jarak sekitar 2,46 m, satu softbox tinggi, latar putih."""
    cam_axes = rest(body, basis, elevation)
    centre = np.array(body.location)
    r3.resolution(610, 620)
    r3.camera("kamera", tuple(centre + 2.46 * cam_axes[2]), tuple(centre), lens=150, sensor=5.70)
    white = r3.principled("latar", **{"Base Color": (0.93, 0.93, 0.93, 1), "Roughness": 0.7})
    r3.backdrop(1.3, 2.6, 1.6, 0.4, white)
    key = centre + 1.05 * (np.array(softbox) @ cam_axes) / np.linalg.norm(softbox)
    r3.softbox("softbox", (0.40, 1.30), tuple(key), tuple(centre), watts=15, kelvin=6500)
    r3.softbox("latar", (1.2, 0.5), (0, 0.55, 1.25), (0, 1.3, 0.35), watts=14, kelvin=6500, spread=110)
    r3.world_color((1, 1, 1), 0.20)
    r3.color("Standard", curve=[(0, 0), (0.04, 0.004), (0.25, 0.215), (0.55, 0.60), (0.85, 0.95), (1, 1)])


def still_life(body, elevation=16):
    """Alam benda di atas batu pucat, matahari dari kiri, latar hijau keabu-abuan di luar fokus."""
    rest(body, view_basis((0.30, 0.60, 0.74)), elevation)
    centre = np.array(body.location)
    stone = r3.principled("batu", **{"Roughness": 0.55, "Specular IOR Level": 0.4})
    grain = r3.texture(stone, "noise", 38, Detail=8.0, Roughness=0.62).outputs[0]
    fleck = r3.texture(stone, "noise", 900, Detail=2.0).outputs[0]
    r3.connect(stone, r3.mix(stone, grain, (0.56, 0.52, 0.46), (0.74, 0.70, 0.64)), "Base Color")
    r3.drive(stone, grain, "Roughness", 0.70, 0.88, 0.3, 0.7)
    r3.bump(stone, fleck, 0.12 * MM, 0.5)
    r3.bump(stone, grain, 0.5 * MM, 0.4)
    table = r3.mesh("meja", [(-0.9, -0.5, 0), (0.9, -0.5, 0), (0.9, 0.42, 0), (-0.9, 0.42, 0), (-0.9, -0.5, -0.04), (0.9, -0.5, -0.04), (0.9, 0.42, -0.04), (-0.9, 0.42, -0.04)],
                    [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])
    r3.assign(table, stone)
    wall = r3.mesh("dinding", [(-1.6, 1.0, -0.6), (1.6, 1.0, -0.6), (1.6, 1.0, 1.6), (-1.6, 1.0, 1.6)], [(0, 1, 2, 3)])
    r3.assign(wall, r3.principled("dinding", **{"Base Color": (0.20, 0.25, 0.185, 1), "Roughness": 0.9}))
    r3.sun("matahari", 196, 36, strength=4.6, kelvin=4900, angle=1.6)  # dari kiri: menyapu relief pori di dekat batas teduh
    r3.world_hdri("courtyard", strength=0.42, rotation=180, background=(0.05, 0.06, 0.05))
    return centre


def poster(body, cap):
    centre = still_life(body)
    for part in (body, cap):  # buah kedua di belakang: mesh yang sama, posisi dan putaran berbeda
        twin = part.copy()
        bpy.context.collection.objects.link(twin)
        if part is body:
            other = twin
        else:
            twin.parent = other
            twin.matrix_parent_inverse = part.matrix_parent_inverse
    turn = Matrix.Rotation(2.3, 4, (0.35, 0.8, 0.45))
    other.matrix_world = turn @ body.matrix_world.to_3x3().to_4x4()
    rot = np.array(other.matrix_world.to_3x3())
    other.location = (0.080, 0.190, -float((r3.coords(body) @ rot.T)[:, 2].min()))
    r3.resolution(1440, 1800)
    r3.camera("kamera", tuple(centre + np.array([0.03, -0.47, 0.150])), tuple(centre + np.array([0.013, 0, 0.004])), lens=122, fstop=22, focus=tuple(centre + np.array([-0.004, -0.030, 0.018])))
    r3.color("Standard", curve=PHOTO)


def macro(body):
    centre = still_life(body)
    spot = centre + np.array([-0.010, -0.0335, 0.014])
    r3.resolution(1600, 1000)
    r3.camera("kamera", tuple(spot + np.array([-0.035, -0.150, 0.055])), tuple(spot), lens=100, fstop=16, focus=tuple(spot))
    r3.color("Standard", curve=PHOTO)


def web(body, cap, folder, size):
    """Versi ringan. Pori terlalu halus untuk jaring ini, jadi bentuknya dipindahkan ke peta normal bersama warnanya."""
    skin, stem = fruit(5, pores=False), calyx(26, 120)
    skin.name, stem.name, stem.location = "jeruk_web", "kelopak_web", cap.location
    r3.assign(skin)
    r3.unwrap(skin)
    maps = r3.bake_pbr(skin, folder / "tekstur", size, samples=8, high=body, extrusion=0.8 * MM)
    r3.assign(skin, r3.textured("kulit_web", maps, IOR=1.46))
    # Kelopak dilihat dari atas tidak punya bagian yang saling menutupi: UV-nya proyeksi dari atas, bentuknya sudah ada di jaringnya.
    flat, corner = r3.coords(stem)[:, :2], np.empty(len(stem.data.loops), np.int32)
    stem.data.loops.foreach_get("vertex_index", corner)
    stem.data.uv_layers.new(name="UVMap").data.foreach_set("uv", (flat[corner] / (2.05 * abs(flat).max()) + 0.5).astype(np.float32).ravel())
    maps = r3.bake_pbr(stem, folder / "tekstur", size // 4, samples=8)
    for role in ("normal", "roughness"):  # keduanya rata, jadi cukup ditulis sebagai angka
        maps.pop(role).unlink()
    r3.assign(stem, r3.textured("tangkai_web", maps, Roughness=0.88))
    for ob in (skin, stem):  # berdiri di lantai, seperti yang diharapkan template web
        ob.location.z += H / 2
    r3.export_glb(folder / "jeruk-web.glb", [skin, stem])
    print(sum(len(p.vertices) - 2 for ob in (skin, stem) for p in ob.data.polygons), "segitiga")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--shot", required=True, choices=["acuan", "tangkai", "poster", "makro", "sudut", "glb", "web"])
    a.add_argument("--out", type=Path, default=Path("render"))
    a.add_argument("--samples", type=int, default=128)
    a.add_argument("--scale", type=float, default=1.0)
    a.add_argument("--detail", type=int, default=8)
    a.add_argument("--spin", type=float, default=0.0, help="putaran pada sumbu tangkai, derajat (shot tangkai)")
    a.add_argument("--mask", action="store_true")
    a.add_argument("--texture", type=int, default=2048, help="sisi peta tekstur versi web")
    a.add_argument("--seed", type=int, default=0, help="pola noise; render kedua dengan seed lain dipakai render-comparison.py inspect --repeat")
    a.add_argument("--blend", type=Path, help="simpan adegan sebagai .blend, tanpa render")
    a = a.parse_args(r3.script_args())
    scene = r3.reset()
    print("Perangkat:", r3.use_cycles(a.samples, noise=0.012))
    scene.cycles.seed = a.seed
    body, cap = build(a.detail)
    if a.shot in ("acuan", "tangkai"):
        basis = view_basis(STEM_VIEW) if a.shot == "acuan" else view_basis((-0.158, -0.011, 0.987), math.radians(a.spin))
        photo_set(body, basis)
    if a.shot == "poster":
        poster(body, cap)
    if a.shot == "makro":
        macro(body)
    if a.shot == "sudut":
        body.location.z = H / 2
        r3.backdrop(3, 3, 2, 0.5, r3.principled("latar", **{"Base Color": (0.55, 0.55, 0.55, 1), "Roughness": 0.8})).location.z = -0.25
        r3.softbox("kunci", (0.5, 0.8), (-0.6, -0.7, 0.7), (0, 0, 0.04), watts=11)
        r3.softbox("isi", (0.8, 0.8), (0.9, -0.3, 0.3), (0, 0, 0.04), watts=3)
        r3.world_color((1, 1, 1), 0.25)
        r3.color("Standard", curve=PHOTO)
        r3.render_views(a.out / "sudut", [body, cap], resolution=(500, 500), samples=a.samples)
        return
    if a.shot == "glb":
        r3.export_glb(a.out / "jeruk.glb", [body, cap])
        return
    if a.shot == "web":
        web(body, cap, a.out, a.texture)
        return
    if a.blend:
        r3.save(a.blend)
        return
    scene.render.resolution_percentage = round(100 * a.scale)
    r3.render(a.out / f"{a.shot}.png")
    if a.mask:
        r3.render_mask(a.out / f"{a.shot}-mask.png", [body, cap])


main()
