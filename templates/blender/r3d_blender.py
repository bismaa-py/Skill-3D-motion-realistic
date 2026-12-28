"""Pustaka Blender untuk objek realistis: bentuk parametrik, material PBR, cahaya studio, kamera fisik, render, ekspor.

Salin ke proyek di sebelah script adegan, lalu:
    blender -b --factory-startup --python-exit-code 1 --python adegan.py -- --out render
Semua panjang dalam meter (pakai MM), sudut dalam radian, Z ke atas, sisi depan objek menghadap -Y. Diuji di Blender 5.2.
"""
import json
import math
import sys
from contextlib import contextmanager
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

MM = 0.001
# Reflektansi F0 linear, sumber: physicallybased.info
METALS = {"aluminium": (0.916, 0.923, 0.924), "brass": (0.910, 0.778, 0.423), "chromium": (0.654, 0.685, 0.701),
          "copper": (0.932, 0.623, 0.522), "gold": (1.0, 0.773, 0.307), "iron": (0.530, 0.513, 0.494), "nickel": (0.697, 0.641, 0.563),
          "platinum": (0.765, 0.730, 0.676), "silver": (0.991, 0.985, 0.974), "steel": (0.669, 0.639, 0.598), "titanium": (0.441, 0.400, 0.361),
          "zinc": (0.808, 0.844, 0.865)}
VIEWS = {"front": (-90, 0), "right": (0, 0), "back": (90, 0), "left": (180, 0), "top": (-90, 89.9), "bottom": (-90, -89.9),
         "three-quarter": (-50, 25), "three-quarter-back": (130, 25), "heldout-low": (-115, 12), "heldout-high": (20, 40)}


def script_args():
    """Argumen setelah tanda -- pada baris perintah Blender."""
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


# ================================================================ adegan

def reset(fps=30):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.unit_settings.system, s.unit_settings.scale_length = "METRIC", 1.0
    s.render.fps = fps
    if s.world is None:
        s.world = bpy.data.worlds.new("World")
    color()
    return s


def use_cycles(samples=256, noise=0.01, denoise=True, device="AUTO", bounces=16, caustics=False, clamp=10.0):
    """Mengaktifkan Cycles pada GPU terbaik yang benar-benar terdeteksi. Hasil: nama jenis perangkat."""
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    chosen = "CPU"
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI") if device == "AUTO" else (device,):
        try:
            found = [d for d in prefs.get_devices_for_type(kind) if d.type == kind]
        except (ValueError, TypeError):
            continue
        if found:
            prefs.compute_device_type = chosen = kind
            for d in prefs.devices:
                d.use = d.type == kind
            break
    c = s.cycles
    c.device = "CPU" if chosen == "CPU" else "GPU"
    c.samples, c.use_adaptive_sampling, c.adaptive_threshold = samples, True, noise
    c.use_denoising = denoise
    if denoise:
        c.denoiser, c.denoising_input_passes, c.denoising_prefilter = "OPENIMAGEDENOISE", "RGB_ALBEDO_NORMAL", "ACCURATE"
        c.denoising_use_gpu = chosen != "CPU"
    c.max_bounces = bounces
    c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = min(bounces, 6), min(bounces, 8), bounces
    c.transparent_max_bounces = max(bounces, 16)
    c.caustics_reflective = c.caustics_refractive = caustics
    c.sample_clamp_indirect = clamp
    s.render.use_persistent_data = True
    return chosen


def color(view="AgX", look="None", exposure=0.0, curve=None):
    """AgX untuk tampilan fotografis; 'Standard' bila hasilnya dibandingkan langsung dengan foto.

    curve: titik [(masuk, keluar), ...] pada nilai linear, untuk meniru kurva kontras kamera foto acuan.
    """
    v = bpy.context.scene.view_settings
    v.view_transform, v.look, v.exposure = view, look, exposure
    v.use_curve_mapping = curve is not None
    if curve:
        line = v.curve_mapping.curves[3].points
        while len(line) > 2:
            line.remove(line[1])
        line[0].location, line[-1].location = curve[0], curve[-1]
        for x, y in curve[1:-1]:
            line.new(x, y)
        v.curve_mapping.update()


def resolution(width, height):
    r = bpy.context.scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = int(width), int(height), 100


# ================================================================ geometri

def fillet(points, radii, segments=8):
    """Membulatkan sudut garis 2D. radii satu angka per titik; 0 berarti sudut tajam."""
    pts = [np.asarray(p, float) for p in points]
    out = []
    for i, (p, r) in enumerate(zip(pts, radii)):
        if r <= 0 or i in (0, len(pts) - 1):
            out.append(tuple(p))
            continue
        a, b = pts[i - 1] - p, pts[i + 1] - p
        la, lb = np.linalg.norm(a), np.linalg.norm(b)
        a, b = a / la, b / lb
        half = math.acos(np.clip(a @ b, -1, 1)) / 2
        cut = r / math.tan(half)
        if cut > min(la, lb) * 1.0001:
            raise ValueError(f"radius {r:g} di titik {i} lebih besar dari sisi di sebelahnya")
        centre = p + (a + b) / np.linalg.norm(a + b) * r / math.sin(half)
        s, e = p + a * cut - centre, p + b * cut - centre
        t0 = math.atan2(s[1], s[0])
        turn = (math.atan2(e[1], e[0]) - t0 + math.pi) % (2 * math.pi) - math.pi
        out += [tuple(centre + r * np.array([math.cos(t0 + turn * k / segments), math.sin(t0 + turn * k / segments)])) for k in range(segments + 1)]
    return out


def curve(points, per=8):
    """Garis halus yang melewati semua titik ukur (Catmull-Rom sentripetal), untuk profil yang diukur dari foto."""
    p = np.asarray(points, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        t0 = 0.0
        t1 = t0 + max(np.linalg.norm(b - a), 1e-12) ** 0.5
        t2 = t1 + max(np.linalg.norm(c - b), 1e-12) ** 0.5
        t3 = t2 + max(np.linalg.norm(d - c), 1e-12) ** 0.5
        for t in t1 + (t2 - t1) * np.arange(per) / per:
            ab, bc, cd = ((t1 - t) * a + (t - t0) * b) / (t1 - t0), ((t2 - t) * b + (t - t1) * c) / (t2 - t1), ((t3 - t) * c + (t - t2) * d) / (t3 - t2)
            abc, bcd = ((t2 - t) * ab + (t - t0) * bc) / (t2 - t0), ((t3 - t) * bc + (t - t1) * cd) / (t3 - t1)
            out.append(tuple(((t2 - t) * abc + (t - t1) * bcd) / (t2 - t1)))
    return out + [tuple(p[-2])]


def ring(width, depth, radius, z, count=256, exponent=2.0, corner=0.5):
    """Penampang persegi bersudut bulat pada tinggi z. radius = lebar/2 menghasilkan lingkaran.

    corner: bagian titik yang dibagikan menurut belokan garis, sisanya menurut panjangnya. Dengan begitu rusuk
    beradius 1 mm pada badan 60 mm tetap bulat, dan titik yang bernomor sama tetap searah antar penampang.
    """
    r = min(radius, width / 2, depth / 2)
    hx, hy = width / 2 - r, depth / 2 - r
    t = np.linspace(0, math.pi / 2, 65)
    arc = np.stack([np.abs(np.cos(t)) ** (2 / exponent), np.abs(np.sin(t)) ** (2 / exponent)], 1) * r + [hx, hy]
    quarter = np.vstack([[[hx + r, 0]], arc, [[0, hy + r]]])
    path = np.vstack([quarter, quarter[::-1] * [-1, 1], quarter * [-1, -1], quarter[::-1] * [1, -1]])
    path = path[np.r_[True, np.linalg.norm(np.diff(path, axis=0), axis=1) > 1e-9 * max(width, depth)]]
    step = np.diff(path, axis=0)
    length, heading = np.linalg.norm(step, axis=1), np.arctan2(step[:, 1], step[:, 0])
    turn = np.abs((np.diff(np.r_[heading, heading[0]]) + math.pi) % (2 * math.pi) - math.pi)
    turn = (turn + np.roll(turn, 1)) / 2
    seg = np.r_[0, np.cumsum((1 - corner) * length / length.sum() + corner * turn / turn.sum())]
    want = np.arange(count) / count * seg[-1]
    return np.stack([np.interp(want, seg, path[:, 0]), np.interp(want, seg, path[:, 1]), np.full(count, float(z))], 1)


def mesh(name, verts, faces, uvs=None, smooth=30.0, flip=None):
    """Membuat objek mesh. uvs: satu pasangan per sudut wajah, berurutan. smooth: batas sudut halus dalam derajat.

    flip: None berarti arah wajah dibetulkan sendiri dari tanda volumenya; isi False untuk kulit terbuka yang arahnya sudah pasti.
    """
    verts = np.asarray(verts, float)
    if flip is None:
        vol = 0.0
        for f in faces:
            p = verts[list(f)]
            vol += np.einsum("ij,ij->", np.cross(p[1:-1], p[2:]), np.broadcast_to(p[0], (len(f) - 2, 3)))
        flip = vol < 0
    if flip:
        faces = [tuple(reversed(f)) for f in faces]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts.tolist(), [], [tuple(int(i) for i in f) for f in faces])
    if uvs is not None:
        if flip:
            fixed, k = [], 0
            for f in faces:
                fixed += list(reversed(uvs[k:k + len(f)]))
                k += len(f)
            uvs = fixed
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uvs, np.float32).ravel())
    if me.validate():
        print(f"Peringatan: mesh {name} berisi elemen tidak valid yang dibuang")
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    shade(ob, smooth)
    return ob


def shade(ob, angle=30.0):
    me = ob.data
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    me.set_sharp_from_angle(angle=math.radians(angle))
    return ob


def thin_rings(rings, tolerance):
    """Membuang penampang yang bisa diganti garis lurus antar tetangganya dengan selisih di bawah tolerance (meter).

    Untuk versi web: jumlah segitiga turun, tetapi baris dan kolom titiknya tetap teratur. Penyederhanaan otomatis
    mengacak susunan itu, dan pantulan pada permukaan mengilap lalu tampak bergerigi.
    """
    r = np.asarray(rings, float)

    def split(a, b):
        if b - a < 2:
            return []
        base, way = r[a], r[b] - r[a]
        t = np.clip(((r[a + 1:b] - base) * way).sum((1, 2)) / max((way ** 2).sum(), 1e-30), 0, 1)
        miss = np.linalg.norm(r[a + 1:b] - (base + t[:, None, None] * way), axis=2).max(1)
        k = int(miss.argmax())
        return [] if miss[k] <= tolerance else split(a, a + 1 + k) + [a + 1 + k] + split(a + 1 + k, b)

    return [r[i] for i in [0, *split(0, len(r) - 1), len(r) - 1]]


def loft(name, rings, cap_start=True, cap_end=True, smooth=30.0, flip=None):
    """Menghubungkan penampang berurutan menjadi satu kulit.

    Untuk wadah berongga, urutkan penampang luar dari bawah ke atas, lalu penampang dalam dari atas ke bawah:
    hasilnya satu mesh tertutup yang tebal dindingnya nyata.
    """
    rings = [np.asarray(r, float) for r in rings]
    n = len(rings[0])
    if any(len(r) != n for r in rings):
        raise ValueError("semua penampang harus punya jumlah titik yang sama")
    edges = [np.linalg.norm(np.diff(np.vstack([r, r[:1]]), axis=0), axis=1) for r in rings]
    widest = max(edges, key=np.sum)
    around, u = widest.sum(), np.r_[0, np.cumsum(widest)] / widest.sum()
    along = np.r_[0, np.cumsum([np.linalg.norm(b - a, axis=1).mean() for a, b in zip(rings, rings[1:])])] / around
    faces, uvs = [], []
    for i in range(len(rings) - 1):
        for j in range(n):
            k = (j + 1) % n
            faces.append((i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j))
            uvs += [(u[j], along[i]), (u[j + 1], along[i]), (u[j + 1], along[i + 1]), (u[j], along[i + 1])]
    for use, base, r in ((cap_start, 0, rings[0]), (cap_end, (len(rings) - 1) * n, rings[-1])):
        if use:
            order = list(range(n))[::-1] if base == 0 else list(range(n))
            faces.append(tuple(base + j for j in order))
            c = r.mean(0)
            uvs += [tuple((r[j] - c)[:2] / around + [0.5, -0.5 if base == 0 else along[-1] + 0.5]) for j in order]
    return mesh(name, np.vstack(rings), faces, uvs, smooth, flip)


def vessel(name, outer, inner, level=None, meniscus=0.0024, capillary=0.0017, smooth=30.0, steps=26):
    """Wadah berdinding nyata dari penampang luar (bawah ke atas) dan dalam (atas ke bawah). Hasil: (wadah, cairan).

    Tanpa `level`, wadahnya kulit tertutup dan cairannya None; pakai ini untuk mengukur volume atau mengekspor GLB.
    Dengan `level`, dinding dalam yang basah dipindahkan ke objek cairan sehingga tiap batas kaca-cairan-udara ada
    tepat satu kali. Dua kulit yang berimpit atau bercelah tipis akan memantulkan cahaya dua kali dan tampak palsu.
    Pasangkan dengan material glass() dan liquid(). meniscus dan capillary (meter) bawaan cocok untuk etanol pada kaca bersih.
    steps: jumlah lingkaran pada permukaan cairan; 8 cukup untuk web.
    """
    outer, inner = [np.asarray(r, float) for r in outer], [np.asarray(r, float) for r in inner]
    if outer[0][:, 2].mean() > outer[-1][:, 2].mean() or inner[0][:, 2].mean() < inner[-1][:, 2].mean():
        raise ValueError("urutkan penampang luar dari bawah ke atas, dan penampang dalam dari atas ke bawah")
    if level is None:
        return loft(name, outer + inner, smooth=smooth), None
    z = [r[:, 2].mean() for r in inner]
    shore_z = level + meniscus
    if not z[-1] < shore_z < z[0]:
        raise ValueError(f"tepi cairan {shore_z:g} m di luar rongga ({z[-1]:g} sampai {z[0]:g} m)")
    i = max(k for k, v in enumerate(z) if v > shore_z)
    t = (z[i] - shore_z) / (z[i] - z[i + 1])
    shore = inner[i] * (1 - t) + inner[i + 1] * t
    wall = loft(name, outer + inner[:i + 1] + [shore], cap_end=False, smooth=smooth, flip=False)
    side = [shore] + inner[i + 1:]
    if t > 1 - 1e-6:
        side.pop(1)
    # Permukaan bebas: penampang tepi yang diperkecil, tingginya turun eksponensial menjauhi dinding.
    centre = shore.mean(0)
    half = np.abs(shore - centre)[:, :2].max(0).min()
    away = np.r_[np.geomspace(capillary / 25, half * 0.96, steps)] if meniscus > 0 else np.array([half * 0.5])
    a, b = shore[:, :2], np.roll(shore[:, :2], -1, axis=0)
    top = []
    for d in away / half:
        r = centre + (shore - centre) * (1 - d)
        k = np.clip(np.einsum("ijk,jk->ij", r[:, None, :2] - a, b - a) / np.einsum("ij,ij->i", b - a, b - a), 0, 1)
        gap = np.linalg.norm(r[:, None, :2] - (a + k[..., None] * (b - a)), axis=2).min(1)
        r[:, 2] = level + meniscus * np.exp(-gap / capillary)
        top.append(r)
    drink = loft(name + "_cairan", side[::-1] + top, smooth=smooth, flip=False)
    walls = (len(side) - 1) * len(shore)
    wet = np.zeros(len(drink.data.polygons))
    wet[:walls] = wet[-2] = 1  # sisi yang menempel pada dinding, dan alasnya
    attribute(drink, "dinding", wet, "FACE")
    return wall, drink


def lathe(name, profile, segments=128, smooth=30.0):
    """Memutar profil [(radius, tinggi), ...] pada sumbu Z. Titik dengan radius 0 menjadi kutub."""
    p = [(max(float(r), 0.0), float(z)) for r, z in profile]
    loop = len(p) > 3 and np.allclose(p[0], p[-1]) and p[0][0] > 0
    if loop:
        p = p[:-1]
    a = np.arange(segments) / segments * 2 * math.pi
    verts, rows = [], []
    for r, z in p:
        if r < 1e-9:
            rows.append([len(verts)] * segments)
            verts.append((0, 0, z))
        else:
            rows.append(list(range(len(verts), len(verts) + segments)))
            verts += list(zip(r * np.cos(a), r * np.sin(a), np.full(segments, z)))
    big = 2 * math.pi * max(r for r, _ in p)
    v = np.r_[0, np.cumsum([math.dist(x, y) for x, y in zip(p, p[1:] + p[:1])])] / big
    faces, uvs = [], []
    for i in range(len(p) if loop else len(p) - 1):
        lo, hi = rows[i], rows[(i + 1) % len(p)]
        for j in range(segments):
            k = (j + 1) % segments
            quad = [(lo[j], j, v[i]), (lo[k], j + 1, v[i]), (hi[k], j + 1, v[i + 1]), (hi[j], j, v[i + 1])]
            keep = [q for n, q in enumerate(quad) if q[0] not in [x[0] for x in quad[:n]]]
            if len(keep) > 2:
                faces.append(tuple(q[0] for q in keep))
                uvs += [(q[1] / segments, q[2]) for q in keep]
    for i, row in ((0, rows[0]), (-1, rows[-1])):
        if not loop and p[i][0] >= 1e-9:  # ujung terbuka ditutup datar
            order = row[::-1] if i == 0 else row
            faces.append(tuple(order))
            uvs += [(0.5 + 0.5 * p[i][0] / big * math.cos(a[j % segments]), 0.5 + 0.5 * p[i][0] / big * math.sin(a[j % segments])) for j in range(segments)]
    return mesh(name, verts, faces, uvs, smooth)


def sphere(name, radius, subdivisions=5):
    """Bola dari ikosahedron: segitiga merata, cocok untuk displacement. 5 = 20 ribu, 7 = 327 ribu segitiga."""
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdivisions, radius=radius)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return shade(ob, 180)


def coords(ob):
    p = np.empty(len(ob.data.vertices) * 3, np.float32)
    ob.data.vertices.foreach_get("co", p)
    return p.reshape(-1, 3).astype(float)


def set_coords(ob, p):
    ob.data.vertices.foreach_set("co", np.asarray(p, np.float32).ravel())
    ob.data.update()


def displace(ob, fn):
    """Menggeser vertex sepanjang normal sejauh fn(posisi, normal) meter. Detail ini ikut terlihat di siluet."""
    p = coords(ob)
    n = np.empty(len(p) * 3, np.float32)
    ob.data.vertex_normals.foreach_get("vector", n)
    n = n.reshape(-1, 3).astype(float)
    set_coords(ob, p + n * np.asarray(fn(p, n), float).reshape(-1, 1))
    return ob


def scatter_sphere(count, seed=0, relax=12):
    """Arah satuan yang tersebar acak tetapi berjarak wajar (pori, bintik), bukan kisi dan bukan noise mentah."""
    rng = np.random.default_rng(seed)
    i = np.arange(count) + 0.5
    phi, th = np.arccos(1 - 2 * i / count), math.pi * (1 + 5 ** 0.5) * i
    p = np.stack([np.cos(th) * np.sin(phi), np.sin(th) * np.sin(phi), np.cos(phi)], 1)
    p += rng.normal(0, 1.1 / math.sqrt(count), p.shape)
    p /= np.linalg.norm(p, axis=1, keepdims=True)
    from mathutils.kdtree import KDTree
    want = 1.9 / math.sqrt(count) * 1.35
    for _ in range(relax):
        t = KDTree(count)
        for k, q in enumerate(p):
            t.insert(q, k)
        t.balance()
        push = np.zeros_like(p)
        for k, q in enumerate(p):
            for near, j, d in t.find_n(q, 5):
                if j != k and d < want:
                    push[k] += (q - np.array(near)) / max(d, 1e-9) * (want - d) * 0.25
        p += push
        p /= np.linalg.norm(p, axis=1, keepdims=True)
    return p


def noise(p, size, octaves=4, seed=0, gain=0.5):
    """Noise halus sekitar -1..1 untuk bentuk organik. size = ukuran ciri terbesar dalam meter, p = (n, 3) titik."""
    rng = np.random.default_rng(seed)
    perm = np.tile(rng.permutation(256), 2)
    grad = rng.normal(size=(256, 3))
    grad /= np.linalg.norm(grad, axis=1, keepdims=True)
    q = np.asarray(p, float) / size + rng.uniform(0, 256, 3)
    out, total, amp = np.zeros(len(q)), 0.0, 1.0
    for _ in range(octaves):
        i = np.floor(q).astype(np.int64)
        f = q - i
        w = f ** 3 * (f * (f * 6 - 15) + 10)
        for c in np.ndindex(2, 2, 2):
            j = (i + c) & 255
            g = grad[perm[perm[perm[j[:, 0]] + j[:, 1]] + j[:, 2]]]
            out += amp * np.einsum("ij,ij->i", f - c, g) * np.prod(np.where(c, w, 1 - w), axis=1)
        total, amp, q = total + amp, amp * gain, q * 2.03 + 17.1
    return out / total * 1.7


def attribute(ob, name, values, domain="POINT"):
    """Menyimpan angka per vertex (pori, bintik, keausan) atau per wajah ("FACE"), dibaca material lewat read_attribute.

    values (N, 3) disimpan sebagai vektor, misalnya posisi asal: tekstur yang memakainya ikut menempel saat benda berubah bentuk.
    """
    v = np.asarray(values, np.float32)
    kind, field = ("FLOAT_VECTOR", "vector") if v.ndim == 2 else ("FLOAT", "value")
    a = ob.data.attributes.get(name) or ob.data.attributes.new(name, kind, domain)
    a.data.foreach_set(field, v.ravel())
    ob.data.update()


def modifier(ob, kind, **settings):
    m = ob.modifiers.new(kind.title(), kind)
    for k, v in settings.items():
        setattr(m, k, v)
    return m


def unwrap(ob, margin=0.003, angle=66.0):
    _only(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin)
    bpy.ops.object.mode_set(mode="OBJECT")


def _only(*objects):
    bpy.context.view_layer.update()  # objek yang baru dihapus masih tercatat sebagai None sampai daftarnya disegarkan
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]


# ================================================================ material

def principled(name, **inputs):
    """Material Principled BSDF. Nama input persis seperti di Blender, misalnya **{"Base Color": (r, g, b, 1)}."""
    m = bpy.data.materials.new(name)
    if not m.node_tree or not m.node_tree.nodes:
        m.use_nodes = True
    b = shader(m)
    for k, v in inputs.items():
        if k not in b.inputs:
            raise KeyError(f"Principled BSDF tidak punya input aktif '{k}'. Yang aktif: {', '.join(i.name for i in b.inputs if i.enabled)}")
        b.inputs[k].default_value = v
    return m


def shader(mat):
    for n in mat.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return n
    b = mat.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
    mat.node_tree.links.new(b.outputs[0], output(mat).inputs["Surface"])
    return b


def output(mat):
    for n in mat.node_tree.nodes:
        if n.type == "OUTPUT_MATERIAL":
            return n
    return mat.node_tree.nodes.new("ShaderNodeOutputMaterial")


def metal(name, kind="steel", roughness=0.2, anisotropic=0.0, lines="Z"):
    """Konduktor dengan F0 terukur. anisotropic > 0 untuk logam bergores searah, dan kilapnya menyebar tegak lurus goresan.
    lines: arah goresan pada objek, "X", "Y", "Z", atau "RADIAL" untuk goresan melingkar hasil bubut mengelilingi sumbu Z."""
    m = principled(name, **{"Base Color": (*METALS[kind], 1), "Metallic": 1.0, "Roughness": roughness, "Anisotropic": anisotropic})
    if lines not in ("X", "Y", "Z", "RADIAL"):
        raise ValueError(f"lines harus X, Y, Z, atau RADIAL, bukan '{lines}'")
    if anisotropic:
        nt, b = m.node_tree, shader(m)
        if lines == "RADIAL":
            t = nt.nodes.new("ShaderNodeTangent")
            t.direction_type, t.axis = "RADIAL", "Z"
        else:
            t = nt.nodes.new("ShaderNodeVectorTransform")
            t.vector_type, t.convert_from, t.convert_to = "VECTOR", "OBJECT", "WORLD"
            # Sedikit miring, supaya tetap punya arah pada permukaan yang persis tegak lurus goresan.
            t.inputs[0].default_value = [1.0 if axis == lines else tilt for axis, tilt in zip("XYZ", (0.020, 0.013, 0.017))]
        nt.links.new(t.outputs[0], b.inputs["Tangent"])
        b.inputs["Anisotropic Rotation"].default_value = 0.25  # Cycles memanjangkan kilap sepanjang Tangent, jadi diputar 90 derajat dari goresan
    return m


def glass(name="kaca", ior=1.52, roughness=0.0, tint=(1, 1, 1), attenuation_distance=1.0):
    """Kaca padat. tint adalah warna cahaya setelah menembus kaca setebal attenuation_distance meter (hukum Beer)."""
    return absorb(principled(name, **{"Base Color": (1, 1, 1, 1), "Roughness": roughness, "IOR": ior, "Transmission Weight": 1.0}), tint, attenuation_distance)


def absorb(mat, tint, attenuation_distance):
    """Penyerapan Beer-Lambert: bagian yang tebal lebih pekat daripada bagian yang tipis."""
    sigma = -np.log(np.clip(tint, 1e-4, 1.0)) / attenuation_distance
    if sigma.max() > 0:
        # Cycles menyerap exp(-(1 - warna) x kerapatan), glTF warna ^ kerapatan. Keduanya bertemu bila warnanya hampir putih dan
        # kerapatannya besar, jadi warna yang sama muncul di render dan di GLB (selisih di bawah 0,5%).
        v, density = mat.node_tree.nodes.new("ShaderNodeVolumeAbsorption"), 100 * float(sigma.max())
        v.inputs["Density"].default_value = density
        v.inputs["Color"].default_value = (*(1 - sigma / density), 1)
        mat.node_tree.links.new(v.outputs[0], output(mat).inputs["Volume"])
    return mat


# Panjang difusi dibagi Subsurface Radius untuk tiap albedo, diukur di Cycles 5.2 (random walk): peluruhan cahaya di sisi teduh sebuah
# tepi bayangan tajam, pada jarak 0,8 sampai 2,6 kali panjang difusinya.
SCATTER = ((0.05, 0.1, 0.2, 0.3, 0.35, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95), (0.501, 0.602, 0.743, 0.881, 0.955, 1.050, 1.274, 1.544, 1.907, 2.607, 3.516, 3.753))


def scatter(mat, lengths, weight=1.0):
    """Cahaya merambat di bawah permukaan (kulit, lilin, marmer, susu, buah). lengths = panjang difusi R, G, B dalam meter dari data ukur.
    Subsurface Radius dihitung dari warna dasarnya, sebab di Cycles jarak rembesannya ikut bergantung pada albedo."""
    b = shader(mat)
    b.inputs["Subsurface Weight"].default_value, b.inputs["Subsurface Scale"].default_value = weight, 1.0
    b.inputs["Subsurface Radius"].default_value = [float(n / np.interp(a, *SCATTER)) for n, a in zip(lengths, b.inputs["Base Color"].default_value)]
    return mat


def liquid(name="cairan", ior=1.36, wall_ior=1.52, tint=(1, 1, 1), attenuation_distance=1.0):
    """Cairan dari vessel(). Dinding basah memakai indeks relatif ior/wall_ior, permukaan bebas memakai ior terhadap udara."""
    m = principled(name)
    nt = m.node_tree
    nt.nodes.remove(shader(m))
    b, f = nt.nodes.new("ShaderNodeBsdfGlass"), nt.nodes.new("ShaderNodeMapRange")
    b.inputs["Color"].default_value, b.inputs["Roughness"].default_value = (1, 1, 1, 1), 0.0
    nt.links.new(read_attribute(m, "dinding"), f.inputs["Value"])
    f.inputs["To Min"].default_value, f.inputs["To Max"].default_value = ior, ior / wall_ior
    b.inputs["IOR"].default_value = ior  # tertutup sambungan di bawah; dibaca export_glb()
    nt.links.new(f.outputs[0], b.inputs["IOR"])
    nt.links.new(b.outputs[0], output(m).inputs["Surface"])
    return absorb(m, tint, attenuation_distance)


def texture(mat, kind="noise", scale=50.0, coordinates="Object", **inputs):
    """Node tekstur prosedural siap pakai. scale = jumlah pola per meter untuk koordinat Object."""
    nt = mat.node_tree
    tc, mp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeMapping")
    t = nt.nodes.new({"noise": "ShaderNodeTexNoise", "voronoi": "ShaderNodeTexVoronoi", "wave": "ShaderNodeTexWave"}[kind])
    nt.links.new(tc.outputs[coordinates], mp.inputs["Vector"])
    nt.links.new(mp.outputs[0], t.inputs["Vector"])
    t.inputs["Scale"].default_value = scale
    for k, v in inputs.items():
        t.inputs[k].default_value = v
    return t


def read_attribute(mat, name, vector=False):
    """Keluaran node dari data yang disimpan attribute(): angka, atau vektor bila vector=True."""
    n = mat.node_tree.nodes.new("ShaderNodeAttribute")
    n.attribute_name = name
    return n.outputs["Vector" if vector else "Fac"]


def mix(mat, factor, a, b):
    """Mencampur dua warna. a dan b boleh warna linear (r, g, b) atau keluaran node; hasilnya keluaran node."""
    nt = mat.node_tree
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    sockets = [next(i for i in n.inputs if i.enabled and i.name == k) for k in ("Factor", "A", "B")]
    for sock, v in zip(sockets, (factor, a, b)):
        if hasattr(v, "is_output"):
            nt.links.new(v, sock)
        else:
            sock.default_value = v if sock is sockets[0] else (*v[:3], 1)
    return next(o for o in n.outputs if o.enabled)


def connect(mat, source, socket):
    """Menyambungkan keluaran node ke input Principled BSDF."""
    mat.node_tree.links.new(source, shader(mat).inputs[socket])


def drive(mat, source, socket, low, high, start=0.0, end=1.0):
    """Mengatur sebuah input material dari tekstur: nilai start..end dipetakan ke low..high."""
    nt = mat.node_tree
    r = nt.nodes.new("ShaderNodeMapRange")
    for k, v in (("From Min", start), ("From Max", end), ("To Min", low), ("To Max", high)):
        r.inputs[k].default_value = v
    nt.links.new(source, r.inputs["Value"])
    nt.links.new(r.outputs[0], shader(mat).inputs[socket])
    return r


def bump(mat, source, depth, strength=1.0):
    """Tonjolan semu setinggi depth meter. Hanya untuk detail yang tidak memengaruhi siluet atau bayangan."""
    nt, b = mat.node_tree, shader(mat)
    n = nt.nodes.new("ShaderNodeBump")
    n.inputs["Distance"].default_value, n.inputs["Strength"].default_value = depth, strength
    nt.links.new(source, n.inputs["Height"])
    if b.inputs["Normal"].is_linked:  # bertumpuk dengan bump sebelumnya
        nt.links.new(b.inputs["Normal"].links[0].from_socket, n.inputs["Normal"])
    nt.links.new(n.outputs[0], b.inputs["Normal"])
    return n


def textured(name, maps, **inputs):
    """Material dari peta hasil bake_pbr atau file PBR. Inilah bentuk yang ikut terbawa ke GLB."""
    m = principled(name, **inputs)
    nt, b = m.node_tree, shader(m)
    for key, socket in (("base_color", "Base Color"), ("roughness", "Roughness"), ("metallic", "Metallic"), ("normal", "Normal")):
        if key not in maps:
            continue
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(Path(maps[key]).resolve()), check_existing=True)
        if key != "base_color":
            t.image.colorspace_settings.name = "Non-Color"
        if key == "normal":
            n = nt.nodes.new("ShaderNodeNormalMap")
            nt.links.new(t.outputs[0], n.inputs["Color"])
            nt.links.new(n.outputs[0], b.inputs[socket])
        else:
            nt.links.new(t.outputs[0], b.inputs[socket])
    return m


def assign(ob, *materials):
    ob.data.materials.clear()
    for m in materials:
        ob.data.materials.append(m)
    return ob


# ================================================================ cahaya

def blackbody(kelvin):
    """Warna cahaya linear untuk suhu warna tertentu, dinormalkan ke 6500 K = putih."""
    def raw(k):
        x = k / 100
        r = 255 if x <= 66 else 329.7 * (x - 60) ** -0.1332
        g = 99.47 * math.log(x) - 161.12 if x <= 66 else 288.12 * (x - 60) ** -0.0755
        b = 255 if x >= 66 else (0 if x <= 19 else 138.52 * math.log(x - 10) - 305.04)
        return np.clip([r, g, b], 0, 255) / 255
    c = (raw(kelvin) / raw(6500)) ** 2.2
    return tuple(float(v) for v in c / max(c.max(), 1e-6))


def softbox(name, size, location, target, watts, kelvin=5600, shape="RECTANGLE", spread=180):
    """Lampu area seperti softbox studio. Makin besar dan dekat, makin lembut bayangannya."""
    d = bpy.data.lights.new(name, "AREA")
    d.shape, d.size, d.size_y = shape, size[0], size[1]
    d.energy, d.color, d.spread = watts, blackbody(kelvin), math.radians(spread)
    ob = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(ob)
    ob.location = location
    aim(ob, target)
    return ob


def sun(name, azimuth, elevation, strength=4.0, kelvin=5200, angle=0.53):
    """Matahari. Azimut derajat seperti kompas adegan: -90 = dari depan (-Y), 0 = dari kanan (+X), 90 = dari belakang."""
    d = bpy.data.lights.new(name, "SUN")
    d.energy, d.color, d.angle = strength, blackbody(kelvin), math.radians(angle)
    ob = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(ob)
    a, e = math.radians(azimuth), math.radians(elevation)
    ob.location = (math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e))
    aim(ob, (0, 0, 0))
    return ob


def world_hdri(source="studio", strength=1.0, rotation=0.0, background=None):
    """HDRI bawaan Blender (city, courtyard, forest, interior, night, studio, sunrise, sunset) atau path file.

    HDRI bawaan beresolusi rendah: cukup untuk pencahayaan, kurang tajam untuk pantulan cermin. background = warna
    yang dilihat kamera sebagai pengganti gambar HDRI.
    """
    p = Path(bpy.utils.resource_path("LOCAL")) / "datafiles" / "studiolights" / "world" / f"{source}.exr"
    p = p if p.is_file() else Path(source)
    if not p.is_file():
        raise FileNotFoundError(f"HDRI tidak ditemukan: {source}")
    nt = _world_tree()
    tc, mp, env, bg, out = (nt.nodes.new(f"ShaderNode{n}") for n in ("TexCoord", "Mapping", "TexEnvironment", "Background", "OutputWorld"))
    env.image = bpy.data.images.load(str(p), check_existing=True)
    mp.inputs["Rotation"].default_value[2] = rotation
    bg.inputs["Strength"].default_value = strength
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs[0], env.inputs["Vector"])
    nt.links.new(env.outputs[0], bg.inputs["Color"])
    last = bg
    if background is not None:
        flat, mix, lp = nt.nodes.new("ShaderNodeBackground"), nt.nodes.new("ShaderNodeMixShader"), nt.nodes.new("ShaderNodeLightPath")
        flat.inputs["Color"].default_value = (*background, 1)
        nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
        nt.links.new(bg.outputs[0], mix.inputs[1])
        nt.links.new(flat.outputs[0], mix.inputs[2])
        last = mix
    nt.links.new(last.outputs[0], out.inputs["Surface"])


def world_color(rgb=(0, 0, 0), strength=1.0):
    nt = _world_tree()
    bg, out = nt.nodes.new("ShaderNodeBackground"), nt.nodes.new("ShaderNodeOutputWorld")
    bg.inputs["Color"].default_value, bg.inputs["Strength"].default_value = (*rgb, 1), strength
    nt.links.new(bg.outputs[0], out.inputs["Surface"])


def haze(name, size, location, visibility, forward=0.6):
    """Kotak udara berkabut, supaya berkas cahaya terlihat. Kamera dan lampu boleh berada di dalamnya.
    visibility: jarak pandang dalam meter, dari rumus Koschmieder (koefisien pudar = 3,912 / jarak pandang).
    forward: seberapa kuat cahaya dihamburkan ke depan, 0 merata sampai mendekati 1."""
    x, y, z = (v / 2 for v in size)
    corners = [(a, b, c) for c in (-z, z) for a, b in ((-x, -y), (x, -y), (x, y), (-x, y))]
    ob = mesh(name, corners, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    ob.location = location
    m = principled(name)
    m.node_tree.nodes.remove(shader(m))
    v = m.node_tree.nodes.new("ShaderNodeVolumeScatter")
    v.inputs["Color"].default_value = (1, 1, 1, 1)  # bawaannya 0,8, dan kerapatannya ikut dikalikan angka itu
    v.inputs["Density"].default_value, v.inputs["Anisotropy"].default_value = 3.912 / visibility, forward
    m.node_tree.links.new(v.outputs[0], output(m).inputs["Volume"])
    return assign(ob, m)


def _world_tree():
    w = bpy.context.scene.world
    if not w.node_tree:
        w.use_nodes = True
    w.node_tree.nodes.clear()
    return w.node_tree


def backdrop(width, depth, height, radius, material=None):
    """Latar studio melengkung tanpa garis sudut. Lantai di z=0, dinding di belakang (+Y)."""
    line = [(-depth / 2, 0.0)] + [(depth / 2 - radius + radius * math.sin(t), radius - radius * math.cos(t)) for t in np.linspace(0, math.pi / 2, 24)] + [(depth / 2, height)]
    verts = [(x, y, z) for y, z in line for x in (-width / 2, width / 2)]
    faces = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(line) - 1)]
    me = bpy.data.meshes.new("backdrop")
    me.from_pydata(verts, [], faces)
    ob = bpy.data.objects.new("backdrop", me)
    bpy.context.collection.objects.link(ob)
    shade(ob, 60)
    return assign(ob, material or principled("backdrop", **{"Base Color": (0.7, 0.7, 0.7, 1), "Roughness": 0.6}))


# ================================================================ kamera

def aim(ob, target):
    d = Vector(target) - Vector(ob.location)
    ob.rotation_mode = "XYZ"
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def camera(name, location, target, lens=70.0, sensor=36.0, fstop=None, focus=None):
    """Kamera fisik. fstop mengaktifkan depth of field; focus = titik fokus (bawaan: target)."""
    d = bpy.data.cameras.new(name)
    d.lens, d.sensor_width, d.clip_start = lens, sensor, 0.001
    ob = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(ob)
    ob.location = location
    aim(ob, target)
    if fstop:
        d.dof.use_dof, d.dof.aperture_fstop = True, fstop
        d.dof.focus_distance = (Vector(focus or target) - Vector(location)).dot((Vector(target) - Vector(location)).normalized())
    bpy.context.scene.camera = ob
    bpy.context.view_layer.update()
    return ob


def apply_camera(path):
    """Memasang kamera hasil render-comparison.py solve-camera, termasuk resolusi fotonya."""
    c = json.loads(Path(path).read_text(encoding="utf-8"))
    d = bpy.data.cameras.new("kamera_foto")
    d.lens, d.sensor_width, d.sensor_fit, d.clip_start = c["lens_mm"], c["sensor_width_mm"], "AUTO", 0.001
    d.shift_x, d.shift_y = c.get("shift_x", 0.0), c.get("shift_y", 0.0)  # foto yang dipotong tidak berpusat di sumbu lensa
    ob = bpy.data.objects.new("kamera_foto", d)
    bpy.context.collection.objects.link(ob)
    ob.matrix_world = Matrix(c["matrix_world"])
    resolution(*c["resolution"])
    bpy.context.scene.camera = ob
    bpy.context.view_layer.update()
    return ob


def project(cam, points):
    """Koordinat piksel (kiri atas = 0, 0) dari titik dunia."""
    r = bpy.context.scene.render
    w, h = r.resolution_x * r.resolution_percentage / 100, r.resolution_y * r.resolution_percentage / 100
    side = max(w, h)
    f, cx, cy = cam.data.lens / cam.data.sensor_width * side, w / 2 - cam.data.shift_x * side, h / 2 + cam.data.shift_y * side
    inv = cam.matrix_world.inverted()
    out = []
    for p in points:
        q = inv @ Vector(p)
        out.append([cx - f * q.x / q.z, cy + f * q.y / q.z])
    return out


def bounds(objects):
    """Kotak pembatas dunia setelah semua modifier diterapkan."""
    dg = bpy.context.evaluated_depsgraph_get()
    pts = np.array([o.matrix_world @ Vector(c) for o in objects for c in o.evaluated_get(dg).bound_box])
    return pts.min(0), pts.max(0)


def points(objects):
    """Semua titik mesh dalam koordinat dunia, setelah modifier diterapkan."""
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for o in objects:
        e = o.evaluated_get(dg)
        m = e.to_mesh()
        co = np.empty(len(m.vertices) * 3, np.float32)
        m.vertices.foreach_get("co", co)
        e.to_mesh_clear()
        w = np.array(o.matrix_world)
        out.append(co.reshape(-1, 3) @ w[:3, :3].T + w[:3, 3])
    return np.concatenate(out)


def sphere_around(objects):
    """Pusat dan jari-jari bola yang memuat objek dari arah mana pun."""
    p = points(objects)
    centre = (p.min(0) + p.max(0)) / 2
    return centre, float(np.linalg.norm(p - centre, axis=1).max())


def orbit(objects, azimuth, elevation, lens=85.0, fill=0.82, name="kamera_putar", around=None):
    """Kamera mengelilingi objek pada sudut derajat, jaraknya dihitung agar objek mengisi `fill` sisi pendek gambar.

    around: hasil sphere_around, bila beberapa sudut harus berbagi pusat dan skala yang sama.
    """
    centre, radius = around or sphere_around(objects)
    r = bpy.context.scene.render
    fov = 2 * math.atan(36.0 / 2 / lens * min(r.resolution_x, r.resolution_y) / max(r.resolution_x, r.resolution_y))
    dist = radius / math.sin(fov * fill / 2)
    a, e = math.radians(azimuth), math.radians(elevation)
    return camera(name, tuple(centre + dist * np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])), tuple(centre), lens)


# ================================================================ animasi

def fcurve(owner, path, index=0):
    """F-Curve untuk satu kanal; menangani Action berlapis (Blender 4.4+) dan yang lama."""
    try:
        owner.path_resolve(path)
    except ValueError as exc:  # tanpa pemeriksaan ini Blender menerima jalur mati dan animasinya diam saja
        raise ValueError(f"jalur animasi '{path}' tidak ada di {owner.name}; untuk Geometry Nodes pakai nodes_input()") from exc
    ad = owner.animation_data or owner.animation_data_create()
    if ad.action is None:
        ad.action = bpy.data.actions.new(f"{owner.name}_gerak")
    if hasattr(ad.action, "fcurve_ensure_for_datablock"):
        return ad.action.fcurve_ensure_for_datablock(owner, path, index=index)
    return ad.action.fcurves.find(path, index=index) or ad.action.fcurves.new(path, index=index)


def nodes_input(mod, name):
    """Jalur animasi masukan modifier Geometry Nodes menurut namanya, untuk keys() dan fcurve(). Letaknya berubah di Blender 5.2."""
    found = {s.name: s.identifier for s in mod.node_group.interface.items_tree if s.item_type == "SOCKET" and s.in_out == "INPUT"}
    for form in ('modifiers["{}"].properties.inputs.{}.value', 'modifiers["{}"]["{}"]'):
        path = form.format(mod.name, found.get(name, "-"))
        try:
            mod.id_data.path_resolve(path)
            return path
        except ValueError:
            continue
    raise KeyError(f"masukan '{name}' tidak ada di modifier {mod.name}; yang tersedia: {', '.join(found)}")


def keys(owner, path, frames, values, index=0, interpolation="BEZIER"):
    """Menulis banyak keyframe sekaligus. Pakai LINEAR untuk data simulasi yang sudah padat per frame."""
    c = fcurve(owner, path, index)
    c.keyframe_points.clear()
    c.keyframe_points.add(len(frames))
    c.keyframe_points.foreach_set("co", np.stack([np.asarray(frames, float), np.asarray(values, float)], 1).ravel())
    for k in c.keyframe_points:
        k.interpolation = interpolation
        if interpolation == "BEZIER":
            k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
    c.update()
    return c


def rigid(ob, mass=None, bounce=1.0, friction=0.5, shape=None, substeps=60):
    """Benda kaku yang jatuh, terguling, dan bertumbukan. mass dalam kg; tanpa mass, benda itu diam (lantai, dinding).

    Blender MENGALIKAN bounce kedua benda: biarkan lantainya 1, lalu isi koefisien pantul sebenarnya pada benda yang jatuh.
    Mesin fisikanya menambah 0 sampai 0,2 secara acak pada tiap pantulan, berapa pun substep-nya. Rata-ratanya (0,1) sudah
    dikurangi di sini, tetapi sebarannya tetap ada. Cukup untuk tumpukan dan serpihan; satu bola yang ditonton dari dekat dihitung
    sendiri, seperti examples/bola-basket/simulasi.py. Bentuk "BOX" dan "SPHERE" berpusat di titik asal objek, bukan di tengah mesh.
    """
    s = bpy.context.scene
    if s.rigidbody_world is None:
        bpy.ops.rigidbody.world_add()
    s.rigidbody_world.substeps_per_frame, s.rigidbody_world.solver_iterations = substeps, 20
    _only(ob)
    bpy.ops.rigidbody.object_add(type="PASSIVE" if mass is None else "ACTIVE")
    b = ob.rigid_body
    b.collision_shape = shape or ("MESH" if mass is None else "CONVEX_HULL")
    b.restitution, b.friction, b.use_margin, b.collision_margin = bounce, friction, True, 0.0
    if mass is not None:
        b.restitution = max(bounce - 0.1, 0.0)
        b.mass, b.linear_damping, b.angular_damping = mass, 0.0, 0.0
    return b


def bake_motion(objects, start, end):
    """Menjalankan simulasi dan constraint dari awal, lalu menuliskannya sebagai keyframe biasa. Hasil: posisi (n, 3) tiap benda.

    Wajib sebelum render berkelompok dan ekspor GLB: Blender yang baru dibuka di frame 100 tidak tahu apa yang terjadi sebelumnya.
    Semua benda yang saling bertumbukan dipanggang sekaligus.
    """
    s = bpy.context.scene
    if s.rigidbody_world:
        c = s.rigidbody_world.point_cache
        c.frame_start, c.frame_end = start, max(end, start + 1)
    at, turn = [[] for _ in objects], [[] for _ in objects]
    for f in range(start, end + 1):
        s.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        for ob, p, r in zip(objects, at, turn):
            m = ob.evaluated_get(dg).matrix_world
            q = m.to_quaternion()
            if r:
                q.make_compatible(r[-1])  # q dan -q putaran yang sama; tanda yang berganti memutar benda ke arah sebaliknya
            p.append(m.translation.copy())
            r.append(q)
    for ob, p, r in zip(objects, at, turn):
        if ob.rigid_body:
            _only(ob)
            bpy.ops.rigidbody.object_remove()
        for c in ob.constraints:
            c.enabled = False
        ob.parent, ob.rotation_mode = None, "QUATERNION"  # yang dicatat adalah letak dunia
        for path, rows in (("location", p), ("rotation_quaternion", r)):
            for i, line in enumerate(np.array([tuple(v) for v in rows]).T):
                keys(ob, path, range(start, end + 1), line, index=i, interpolation="LINEAR")
    return [np.array([tuple(v) for v in p]) for p in at]


def cloth(ob, obstacles, gap=2 * MM, stiffness=80.0, bending=0.5):
    """Kain yang jatuh dan terlipat di atas `obstacles`. Mesh-nya butuh petak yang rapat, kira-kira 1 cm.

    Massa di Blender dihitung per titik. Massa kain sebenarnya (sekitar 0,03 gram per titik) membuat kain nyaris tidak jatuh, jadi
    dipakai 0,3 kg. Kekakuan 80 menahan regangan di sekitar 3%; bawaannya (15) meregang sampai 28%.
    """
    for o in obstacles:
        if o.collision is None or not any(m.type == "COLLISION" for m in o.modifiers):
            o.modifiers.new("halangan", "COLLISION")
        o.collision.thickness_outer, o.collision.cloth_friction = gap, 15
    m = ob.modifiers.new("kain", "CLOTH")
    c, hit = m.settings, m.collision_settings
    c.quality, c.mass, c.air_damping, c.bending_stiffness = 12, 0.3, 1.0, bending
    c.tension_stiffness = c.compression_stiffness = stiffness
    c.shear_stiffness = stiffness / 3
    hit.collision_quality, hit.distance_min, hit.use_self_collision, hit.self_distance_min = 4, gap, True, gap
    return m


def freeze(ob, frame):
    """Menjalankan simulasi kain atau benda lunak dari frame 1 sampai `frame`, lalu menyimpan bentuknya sebagai mesh biasa."""
    s = bpy.context.scene
    for m in ob.modifiers:
        if getattr(m, "point_cache", None):
            m.point_cache.frame_start, m.point_cache.frame_end = 1, max(frame, 2)
    for f in range(1, frame + 1):
        s.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    shape = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
    ob.modifiers.clear()
    ob.data = shape
    return ob


# ================================================================ render

def render(path, depth=8):
    s = bpy.context.scene
    f = s.render.image_settings
    if hasattr(f, "media_type"):
        f.media_type = "IMAGE"
    f.file_format, f.color_mode, f.color_depth = "PNG", "RGBA" if s.render.film_transparent else "RGB", str(depth)
    path = Path(path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    s.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    if not path.is_file():
        raise RuntimeError(f"render gagal, file tidak terbentuk: {path}")
    return path


class _Keep:
    """Mengembalikan setelan yang diubah sementara."""

    def __init__(self):
        self.saved = []

    def set(self, owner, name, value):
        self.saved.append((owner, name, getattr(owner, name)))
        setattr(owner, name, value)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        for owner, name, value in reversed(self.saved):
            setattr(owner, name, value)


def render_mask(path, objects):
    """Siluet objek saja (alpha), dari kamera aktif. Objek transparan tetap dihitung utuh."""
    s, vl = bpy.context.scene, bpy.context.view_layer
    white = bpy.data.materials.get("_mask") or principled("_mask", **{"Emission Color": (1, 1, 1, 1), "Emission Strength": 1.0})
    with _Keep() as k:
        for o in s.objects:
            if o.type not in ("LIGHT", "CAMERA", "EMPTY") and o not in objects:
                k.set(o, "hide_render", True)
        k.set(vl, "material_override", white)
        k.set(s.render, "film_transparent", True)
        k.set(s.render, "use_motion_blur", False)
        k.set(s.cycles, "samples", 16)
        k.set(s.cycles, "use_denoising", False)
        k.set(s.camera.data.dof, "use_dof", False)
        return render(path)


def _blockers(cam, objects, around):
    """Objek lain, misalnya lantai, yang berdiri di antara kamera dan objek."""
    s, vl = bpy.context.scene, bpy.context.view_layer
    centre, radius = around
    side = np.array(cam.matrix_world.to_3x3())[:, :2]
    aims = [centre] + [centre + 0.6 * radius * side @ np.array(d) for d in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    names, found = {o.name for o in objects}, []
    with _Keep() as k:  # sembunyikan satu per satu supaya penghalang di belakangnya ikut ketemu
        while True:
            vl.update()
            dg = bpy.context.evaluated_depsgraph_get()
            hit = None
            for a in aims:
                ray = Vector(a) - cam.location
                ok, _, _, _, ob, _ = s.ray_cast(dg, cam.location, ray.normalized(), distance=max(ray.length - radius * 0.2, 0))
                if ok and ob.name not in names:
                    hit = s.objects[ob.name]
                    break
            if hit is None:
                break
            found.append(hit)
            k.set(hit, "hide_viewport", True)
    vl.update()
    return found


def render_views(folder, objects, views=("front", "right", "back", "left", "top", "bottom", "three-quarter", "heldout-low"),
                 resolution=(640, 640), samples=48, lens=85.0, masks=False):
    """Render objek dari sudut-sudut bernama (lihat VIEWS) untuk validasi 360 derajat."""
    s = bpy.context.scene
    out = []
    with _Keep() as k:
        k.set(s.render, "resolution_x", resolution[0])
        k.set(s.render, "resolution_y", resolution[1])
        k.set(s.cycles, "samples", samples)
        k.set(s, "camera", s.camera)
        around = sphere_around(objects)
        for v in views:
            cam = orbit(objects, *VIEWS[v], lens=lens, around=around)
            with _Keep() as aside:
                for o in _blockers(cam, objects, around):
                    print(f"Tampak {v}: '{o.name}' disembunyikan karena menutupi objek")
                    aside.set(o, "hide_render", True)
                out.append(render(Path(folder) / f"{v}.png"))
            if masks:
                render_mask(Path(folder) / f"{v}-mask.png", objects)
            bpy.data.objects.remove(cam)
    return out


def render_frames(folder, start, end, shutter=0.5):
    """Urutan PNG. Frame yang sudah ada dilewati, jadi render yang terputus bisa dilanjutkan."""
    s = bpy.context.scene
    f = s.render.image_settings
    if hasattr(f, "media_type"):
        f.media_type = "IMAGE"
    f.file_format, f.color_mode = "PNG", "RGB"
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    s.frame_start, s.frame_end = start, end
    s.render.use_motion_blur, s.render.motion_blur_shutter = shutter > 0, max(shutter, 0.01)
    s.render.use_overwrite, s.render.use_placeholder = False, False
    s.render.filepath = str(folder / "f_####")
    bpy.ops.render.render(animation=True)
    return sorted(folder.glob("f_*.png"))


# ================================================================ bake dan ekspor

def _fill_gaps(rgb, empty, reach):
    """Meneruskan warna tepi sejauh `reach` piksel ke area kosong di antara potongan UV, lalu mengisi sisanya dengan warna rata-rata.

    Tanpa ini warna latar petanya merembes ke tepi potongan saat teksturnya mengecil, dan terlihat sebagai garis gelap.
    """
    average, (h, w) = rgb[~empty].mean(0), empty.shape
    y, x = np.nonzero(empty)
    for _ in range(reach):
        total, count = np.zeros((len(y), 3), np.float32), np.zeros(len(y), np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            ny, nx = np.clip(y + dy, 0, h - 1), np.clip(x + dx, 0, w - 1)
            full = ~empty[ny, nx]
            total[full] += rgb[ny[full], nx[full]]
            count[full] += 1
        hit = count > 0
        rgb[y[hit], x[hit]] = total[hit] / count[hit, None]
        empty[y[hit], x[hit]] = False
        y, x = y[~hit], x[~hit]
    rgb[y, x] = average


def bake_pbr(ob, folder, size=2048, samples=16, high=None, extrusion=0.002, margin=8):
    """Memanggang material prosedural menjadi base_color, roughness, dan normal.

    high: objek detail tinggi yang dipanggang ke `ob` yang ringan (untuk web). Tanpa itu, `ob` memanggang dirinya sendiri.
    """
    s = bpy.context.scene
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    if not ob.data.uv_layers:
        unwrap(ob)
    if not ob.material_slots:
        assign(ob, principled(f"{ob.name}_bake"))
    source = high or ob
    maps, me = {}, ob.data
    corners, uv = np.empty(len(me.loop_triangles) * 3, np.int32), np.empty(len(me.loops) * 2, np.float32)
    me.loop_triangles.foreach_get("loops", corners)
    me.uv_layers.active.data.foreach_get("uv", uv)
    a, b, c = np.moveaxis(uv.reshape(-1, 2)[corners.reshape(-1, 3)], 1, 0)
    covered = float(np.abs((b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])).sum() / 2)  # bagian peta yang seharusnya terisi
    with _Keep() as k:
        k.set(s.cycles, "samples", samples)
        k.set(s.cycles, "use_denoising", False)
        # Blender 5.2.1: dengan persistent data aktif, bake pertama setelah render menghasilkan peta hitam tanpa galat.
        k.set(s.render, "use_persistent_data", False)
        b = s.render.bake
        k.set(b, "use_selected_to_active", high is not None)
        k.set(b, "cage_extrusion", extrusion if high else 0.0)
        k.set(b, "max_ray_distance", 2 * extrusion if high else 0.0)  # tanpa batas, sinar yang luput menembus sampai sisi seberang benda
        k.set(b, "margin", 0)  # tepinya diteruskan _fill_gaps(); filter bawaannya mencampur warna penanda
        k.set(b, "use_clear", False)
        _only(*([ob, high] if high else [ob]))
        for key, kind, socket in (("base_color", "EMIT", "Base Color"), ("roughness", "EMIT", "Roughness"), ("normal", "NORMAL", None)):
            img = bpy.data.images.new(f"{ob.name}_{key}", size, size, alpha=False)
            img.colorspace_settings.name = "sRGB" if key == "base_color" else "Non-Color"
            px = np.tile(np.array((1, 0, 1, 1), np.float32), size * size)
            img.pixels.foreach_set(px)  # warna penanda: piksel yang tetap begini berada di luar potongan UV
            undo = []
            for slot in ob.material_slots:
                nt = slot.material.node_tree
                t = nt.nodes.new("ShaderNodeTexImage")
                t.image = img
                nt.nodes.active = t
                undo.append(lambda nt=nt, t=t: nt.nodes.remove(t))
            if socket:  # nilai input disalurkan lewat emisi supaya logam dan subsurface pun terpanggang benar
                for slot in source.material_slots:
                    m = slot.material
                    nt, out = m.node_tree, output(m)
                    old = out.inputs["Surface"].links[0].from_socket
                    e, src = nt.nodes.new("ShaderNodeEmission"), shader(m).inputs[socket]
                    if src.is_linked:
                        nt.links.new(src.links[0].from_socket, e.inputs["Color"])
                    else:
                        v = src.default_value
                        e.inputs["Color"].default_value = tuple(v) if hasattr(v, "__len__") else (v, v, v, 1)
                    nt.links.new(e.outputs[0], out.inputs["Surface"])

                    def back(nt=nt, out=out, old=old, e=e):
                        nt.links.new(old, out.inputs["Surface"])
                        nt.nodes.remove(e)
                    undo.append(back)
            bpy.ops.object.bake(type=kind)
            for f in reversed(undo):
                f()
            img.pixels.foreach_get(px)
            rgba = px.reshape(size, size, 4)
            empty = (rgba[..., 0] > 0.999) & (rgba[..., 1] < 0.001) & (rgba[..., 2] > 0.999)
            if empty.all():
                raise RuntimeError(f"tidak ada yang terpanggang ke {ob.name}: periksa UV, dan naikkan extrusion bila memakai high")
            missed = 1 - (1 - empty.mean()) / covered
            if missed > 0.03 and not maps:
                print(f"Peringatan bake: {missed:.0%} permukaan {ob.name} tidak terisi dan hanya mendapat warna sekitarnya. "
                      + ("Naikkan extrusion, atau dekatkan bentuk ringan ke model detailnya" if high else "Periksa UV yang bertumpuk atau keluar bidang 0-1"))
            _fill_gaps(rgba[..., :3], empty, margin)
            img.pixels.foreach_set(px)
            p = folder / f"{ob.name}_{key}.png"
            img.filepath_raw, img.file_format = str(p), "PNG"
            img.save()
            bpy.data.images.remove(img)
            maps[key] = p
    return maps


def lost_in_glb(objects):
    """Setelan material yang tidak bisa dibawa GLB: pengekspor membuangnya tanpa pesan dan memakai nilai bawaan."""
    lost = []
    for mat in {s.material for o in objects for s in o.material_slots if s.material}:
        final = next((n for n in mat.node_tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
        surface = final.inputs["Surface"].links[0].from_node if final and final.inputs["Surface"].is_linked else None
        if surface and surface.type == "BSDF_GLASS":
            lost.append(f"{mat.name}: bidang basah tidak ikut. Penampil biasa juga tidak menggambar cairan di balik kaca; template web melacak sinarnya sendiri")
            continue
        if surface is None or surface.type != "BSDF_PRINCIPLED":
            lost.append(f"{mat.name}: bukan Principled BSDF, jadi hanya namanya yang ikut")
            continue
        for socket in surface.inputs:
            node = socket.links[0].from_node if socket.is_linked else None
            while node and node.type in ("NORMAL_MAP", "SEPARATE_COLOR", "GAMMA", "MAPPING"):
                node = next((i.links[0].from_node for i in node.inputs if i.is_linked), None)
            if socket.is_linked and (node is None or node.type != "TEX_IMAGE"):
                lost.append(f"{mat.name}: {socket.name} memakai node prosedural; isi nilai tetap atau pakai bake_pbr()")
    return sorted(lost)


def _depth(ob):
    """Tebal bahan di bawah permukaan dalam meter: median jarak tembus ke arah dalam, sesuai arti thickness di glTF."""
    ob = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    tree, faces = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get()), ob.data.polygons
    found = []
    for i in np.unique(np.linspace(0, len(faces) - 1, 2000).astype(int)):
        f = faces[int(i)]
        far = tree.ray_cast(f.center - 1e-6 * f.normal, -f.normal)[3]
        if far:
            found.append((far, f.area))
    if not found:
        return 0.0
    far, area = np.array(sorted(found)).T
    return float(far[np.searchsorted(np.cumsum(area), area.sum() / 2)])


@contextmanager
def _clear_materials(objects):
    """Selama ekspor saja: menulis tebal bahan bening, yang tanpanya pengekspor membuang warnanya, dan mengganti cairan dengan Principled."""
    group, undo = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree"), []
    for k in ("Occlusion", "Thickness"):  # tanpa soket Occlusion, pengekspor 5.2 meratakan node grup ini sebelum membacanya
        group.interface.new_socket(k, socket_type="NodeSocketFloat")
    try:
        for ob in objects:
            for mat in {s.material for s in ob.material_slots if s.material}:
                nt, out = mat.node_tree, output(mat).inputs["Surface"]
                node = out.links[0].from_node if out.is_linked else None
                clear = node and (node.type == "BSDF_GLASS" or (node.type == "BSDF_PRINCIPLED" and node.inputs["Transmission Weight"].default_value > 0))
                if not clear or any(n.type == "GROUP" and n.node_tree == group for n in nt.nodes):
                    continue
                n = nt.nodes.new("ShaderNodeGroup")
                n.node_tree = group
                n.inputs["Thickness"].default_value = _depth(ob)
                undo.append(lambda nt=nt, n=n: nt.nodes.remove(n))
                if node.type == "BSDF_GLASS":
                    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
                    for k, v in (("Base Color", node.inputs["Color"].default_value), ("Roughness", node.inputs["Roughness"].default_value),
                                 ("IOR", node.inputs["IOR"].default_value), ("Transmission Weight", 1.0)):
                        b.inputs[k].default_value = v
                    nt.links.new(b.outputs[0], out)
                    undo.append(lambda nt=nt, b=b, node=node, out=out: (nt.nodes.remove(b), nt.links.new(node.outputs[0], out)))
        yield
    finally:
        for f in reversed(undo):
            f()
        bpy.data.node_groups.remove(group)


def export_glb(path, objects, animations=False):
    """GLB tanpa kompresi, supaya bisa diukur geometry-validation.py. Kompres setelah lulus validasi."""
    for x in lost_in_glb(objects):
        print("Peringatan GLB:", x)
    path = Path(path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    _only(*objects)
    with _clear_materials(objects):
        bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_apply=True, export_animations=animations)
    return path


def save(path):
    """Menyimpan .blend beserta gambar yang dipakainya, jadi filenya tetap utuh saat dipindah ke komputer lain."""
    path = Path(path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    for img in bpy.data.images:
        if img.source == "FILE" and not img.packed_file and Path(bpy.path.abspath(img.filepath)).is_file():
            img.pack()
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True)
    return path
