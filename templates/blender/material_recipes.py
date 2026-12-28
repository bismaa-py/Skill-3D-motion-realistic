"""Resep material prosedural di atas r3d_blender.py. Salin keduanya ke proyek, lalu sesuaikan dengan foto acuannya.

    import material_recipes as recipes
    r3.assign(kain, recipes.fabric("linen", (0.45, 0.42, 0.36), thread=0.0005))

Semua ukuran ciri dalam meter pada koordinat Object, jadi skalanya benar di benda mana pun asalkan skala objeknya 1. Warna linear.
Ini titik awal yang masuk akal secara fisik, bukan pengganti foto acuan: ukuran ciri, kontras, dan warna tetap diukur dari referensi.

Melihat semua contoh:
    blender -b --factory-startup --python-exit-code 1 --python material_recipes.py -- --out render/material
"""
import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import r3d_blender as r3

MM = r3.MM
# physicallybased.info (CC0): warna linear tipe kulit Fitzpatrick 1 sampai 6, dan panjang difusinya (Jensen dkk. 2001).
SKIN = {1: (0.847, 0.638, 0.552), 2: (0.799, 0.485, 0.347), 3: (0.623, 0.433, 0.343), 4: (0.436, 0.227, 0.131), 5: (0.283, 0.148, 0.079), 6: (0.090, 0.050, 0.020)}
SKIN_LIGHT, SKIN_DARK = (4.82 * MM, 1.69 * MM, 1.09 * MM), (3.67 * MM, 1.37 * MM, 0.68 * MM)
MARBLE = (8.51 * MM, 5.57 * MM, 3.95 * MM)


# ================================================================ rumus pola

class Num:
    """Angka di dalam node tree, supaya rumus pola ditulis seperti Python biasa: (x / 0.001).floor() % 2."""

    def __init__(self, mat, out):
        self.mat, self.out = mat, out

    def op(self, kind, *others):
        n = self.mat.node_tree.nodes.new("ShaderNodeMath")
        n.operation = kind
        for socket, v in zip(n.inputs, (self, *others)):
            if isinstance(v, Num):
                self.mat.node_tree.links.new(v.out, socket)
            else:
                socket.default_value = v
        return Num(self.mat, n.outputs[0])

    __add__ = __radd__ = lambda a, b: a.op("ADD", b)
    __mul__ = __rmul__ = lambda a, b: a.op("MULTIPLY", b)
    __sub__ = lambda a, b: a.op("SUBTRACT", b)
    __rsub__ = lambda a, b: a.op("MULTIPLY", -1.0).op("ADD", b)
    __truediv__ = lambda a, b: a.op("DIVIDE", b)
    __mod__ = lambda a, b: a.op("FLOORED_MODULO", b)
    __abs__ = lambda a: a.op("ABSOLUTE")
    floor = lambda a: a.op("FLOOR")
    cos = lambda a: a.op("COSINE")
    sqrt = lambda a: a.op("MAXIMUM", 0.0).op("SQRT")
    maximum = lambda a, b: a.op("MAXIMUM", b)
    above = lambda a, b: a.op("GREATER_THAN", b)

    def remap(self, start, end, low=0.0, high=1.0, smooth=True):
        """start..end menjadi low..high, dijepit di kedua ujung."""
        n = self.mat.node_tree.nodes.new("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP" if smooth else "LINEAR"
        for k, v in (("From Min", start), ("From Max", end), ("To Min", low), ("To Max", high)):
            n.inputs[k].default_value = v
        self.mat.node_tree.links.new(self.out, n.inputs["Value"])
        return Num(self.mat, n.outputs[0])

    def into(self, socket):
        r3.connect(self.mat, self.out, socket)
        return self


def position(mat, uv_size=None):
    """(x, y, z) dalam meter: koordinat Object, atau UV bila uv_size = (lebar, tinggi) lembaran diberikan."""
    nt = mat.node_tree
    tc, s = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV" if uv_size else "Object"], s.inputs[0])
    x, y, z = (Num(mat, o) for o in s.outputs)
    return (x * uv_size[0], y * uv_size[1], z) if uv_size else (x, y, z)


def _pattern(mat, kind, at, settings, inputs, output):
    nt = mat.node_tree
    n, c = nt.nodes.new(kind), nt.nodes.new("ShaderNodeCombineXYZ")
    for k, v in settings.items():
        setattr(n, k, v)
    for socket, v in zip(c.inputs, at):
        nt.links.new(v.out, socket) if isinstance(v, Num) else setattr(socket, "default_value", v)
    nt.links.new(c.outputs[0], n.inputs["Vector"])
    for k, v in {"Scale": 1.0, **inputs}.items():
        n.inputs[k].default_value = v
    return Num(mat, n.outputs[output])


def noise(mat, *at, detail=2.0, roughness=0.5):
    """Noise halus 0..1. at = koordinat yang sudah dibagi ukuran cirinya."""
    return _pattern(mat, "ShaderNodeTexNoise", at, {}, {"Detail": detail, "Roughness": roughness}, 0)


def cells(mat, *at):
    """Jarak ke batas sel terdekat, dalam satuan sel: 0 di alur, sekitar 0,4 di tengah sel."""
    return _pattern(mat, "ShaderNodeTexVoronoi", at, {"feature": "DISTANCE_TO_EDGE"}, {}, "Distance")


def tint(mat, factor, low, high):
    """Warna dasar yang bergeser dari low ke high menurut factor."""
    r3.connect(mat, r3.mix(mat, factor.out, low, high), "Base Color")


def shade(color, k):
    return tuple(min(c * k, 1.0) for c in color)


# ================================================================ resep

def polished_metal(name, kind="steel", roughness=0.06):
    """Logam poles: bekas usap lebar dan goresan rambut acak yang hanya terlihat di sekitar sorotan."""
    m = r3.metal(name, kind)
    x, y, z = position(m)
    smudge = noise(m, x / (14 * MM), y / (14 * MM), z / (14 * MM), detail=4).remap(0.42, 0.68)
    hair = None
    for c, s, seed in ((0.94, 0.34, 3.1), (0.42, -0.91, 8.7), (-0.71, 0.70, 5.3)):  # tiga arah, supaya tidak terbaca sebagai pola
        along, across = x * c + y * s + z * 0.31, y * c - x * s + z * 0.87
        h = noise(m, across / (0.06 * MM), along / (9 * MM), seed, detail=1).remap(0.70, 0.76)
        hair = h if hair is None else hair.maximum(h)
    (smudge * 0.05 + hair * 0.16 + roughness).into("Roughness")
    return m


def brushed_metal(name, kind="steel", lines="Z", roughness=0.30, width=0.12 * MM, length=18 * MM):
    """Logam sikat atau bubut. lines = arah goresan: X, Y, Z, atau RADIAL (melingkari sumbu Z)."""
    m = r3.metal(name, kind, roughness, anisotropic=0.75, lines=lines)
    x, y, z = position(m)
    if lines == "RADIAL":
        r = (x * x + y * y).sqrt()
        safe = r.maximum(1e-5)
        strand = lambda w, l, seed: noise(m, r / w, x / safe * (20 * MM / l), y / safe * (20 * MM / l) + z / w + seed, detail=3, roughness=0.7)
    else:
        along, a, b = {"X": (x, y, z), "Y": (y, x, z), "Z": (z, x, y)}[lines]
        strand = lambda w, l, seed: noise(m, along / l + seed, a / w, b / w, detail=3, roughness=0.7)
    fine, broad = strand(width, length, 0.0), strand(width * 9, length * 2.5, 4.7)
    tint(m, (fine * 0.75 + broad * 0.25).remap(0.32, 0.68), shade(r3.METALS[kind], 0.80), shade(r3.METALS[kind], 1.04))
    fine.remap(0.3, 0.7, roughness * 0.8, roughness * 1.25).into("Roughness")
    r3.bump(m, fine.out, 0.004 * MM)
    return m


def plastic(name, color=(0.16, 0.17, 0.18), roughness=0.32, texture=0.9 * MM, depth=0.03 * MM, seam=None):
    """Plastik cetak. texture = jarak antar tonjolan cetakan, 0 untuk permukaan halus. seam = sumbu yang dibelah garis cetakan."""
    m = r3.principled(name, **{"Base Color": (*color, 1), "Roughness": roughness, "IOR": 1.5, "Subsurface Weight": 0.06, "Subsurface Scale": 0.4 * MM})
    x, y, z = position(m)
    noise(m, x / (18 * MM), y / (18 * MM), z / (18 * MM), detail=3).remap(0.35, 0.65, roughness * 0.88, roughness * 1.12).into("Roughness")
    if texture:  # tonjolan berkelok: jalur sempit di sekitar nilai tengah noise, terputus-putus
        n = noise(m, x / texture, y / texture, z / texture, detail=0.5)
        worm = abs(n - 0.5).remap(0.075, 0.03) * noise(m, x / texture + 9.0, y / texture, z / texture, detail=0).remap(0.30, 0.40)
        r3.bump(m, worm.out, depth)
    if seam:
        r3.bump(m, abs(dict(X=x, Y=y, Z=z)[seam]).remap(0.12 * MM, 0.03 * MM).out, 0.05 * MM)
    return m


def fabric(name, color=(0.45, 0.42, 0.36), thread=0.5 * MM, uv_size=None):
    """Anyaman polos, thread = jarak antar benang. Untuk kain berlipat, beri UV dan uv_size = ukuran lembarannya dalam meter."""
    m = r3.principled(name, **{"Roughness": 0.85, "Sheen Weight": 0.35, "Sheen Roughness": 0.45, "Specular IOR Level": 0.3})
    x, y, _ = position(m, uv_size)
    u, v = x / thread, y / thread
    iu, iv = u.floor(), v.floor()
    # Benang lusi (sejajar y) dan pakan (sejajar x) bergantian di atas. Tebal tiap benang sedikit berbeda, seperti kain tenun asli.
    turn = 1.0 - ((iu + iv) % 2.0) * 2.0
    fu, fv = u - iu - 0.5, v - iv - 0.5
    round_ = lambda f: (1.0 - (f * 2.15) * (f * 2.15)).sqrt()
    warp = round_(fu) * ((fv * math.pi).cos() * turn * 0.4 + 0.6) * noise(m, iu * 1.37, v * 0.07, 0.3, detail=1).remap(0.3, 0.7, 0.82, 1.1)
    weft = round_(fv) * ((fu * math.pi).cos() * turn * -0.4 + 0.6) * noise(m, u * 0.07, iv * 1.37, 7.9, detail=1).remap(0.3, 0.7, 0.82, 1.1)
    top = warp.above(weft)
    fibre = noise(m, u * 13.0, v * 1.1, 1.0, detail=1) * top + noise(m, u * 1.1, v * 13.0, 2.0, detail=1) * (1.0 - top)
    height = warp.maximum(weft) * (fibre * 0.35 + 0.82)
    tint(m, height.remap(0.25, 1.0, smooth=False), shade(color, 0.22), color)  # celah antar benang gelap: bayangannya tidak dihasilkan bump
    r3.bump(m, height.out, thread * 0.45)
    return m


def wood(name, light=(0.43, 0.275, 0.15), dark=(0.20, 0.105, 0.048), lines="X", ring=3.4 * MM, pith=(48 * MM, -75 * MM), rings=1.0, varnish=0.0):
    """Kayu berpori melingkar seperti oak. lines = arah serat, pith = letak pusat batang di luar papan, rings = tegasnya cincin tahun
    (0 untuk kayu berpori menyebar seperti mahoni), varnish 0..1 = pernis."""
    m = r3.principled(name, **{"Specular IOR Level": 0.4, "Coat Weight": varnish, "Coat Roughness": 0.12, "Coat IOR": 1.5})
    x, y, z = position(m)
    along, a, b = {"X": (x, y, z), "Y": (y, x, z), "Z": (z, x, y)}[lines]
    bend = noise(m, along / (110 * MM), a / (50 * MM), b / (50 * MM), detail=2) * (11 * MM)
    p, q = a - pith[0] + bend, b - pith[1]
    d = (p * p + q * q).sqrt()
    phase = (d / ring + noise(m, d / (ring * 3.2), 0.0, 0.0, detail=2) * 2.4 + noise(m, along / (70 * MM), a / (16 * MM), b / (16 * MM), detail=2) * 0.7) % 1.0  # lebar cincin tidak seragam
    early = phase.remap(0.42, 0.10) * rings + (1.0 - rings) * 0.45  # awal musim: deretan pori besar
    late = phase.remap(0.35, 0.80) * phase.remap(1.0, 0.86) * rings
    grain = lambda length, width, seed, detail: noise(m, along / length + seed, a / width, b / width, detail=detail, roughness=0.62)
    fibre, streak = grain(26 * MM, 0.16 * MM, 0.0, 3), grain(120 * MM, 1.7 * MM, 3.0, 4)
    pore = (grain(3.0 * MM, 0.17 * MM, 6.0, 1).remap(0.52, 0.62) * early).maximum(grain(1.6 * MM, 0.09 * MM, 9.0, 0.5).remap(0.62, 0.72) * 0.4)
    ray = noise(m, along / (9 * MM), a / (0.24 * MM), b / (5 * MM), detail=0.5).remap(0.70, 0.76) * 0.5
    tone = late * 0.20 + streak.remap(0.3, 0.7) * 0.34 + fibre.remap(0.3, 0.7) * 0.20 + pore.maximum(ray) * 0.62
    tint(m, tone.remap(0.0, 1.0, smooth=False), light, dark)
    (pore * 0.22 + fibre * 0.14 + 0.42).into("Roughness")
    r3.bump(m, (fibre * 0.15 - pore).out, 0.05 * MM)
    return m


def skin(name, tone=2, cell=0.75 * MM):
    """Kulit manusia: jaring alur poligon, kilap hanya di puncaknya, cahaya merambat di bawah permukaan."""
    c = SKIN[tone]
    # Sebagian cahaya sudah terpantul di lapisan terluar, jadi bobotnya tidak penuh: tanpa itu alur halusnya lenyap.
    m = r3.scatter(r3.principled(name, **{"Base Color": (*c, 1), "IOR": 1.4}), SKIN_LIGHT if tone <= 3 else SKIN_DARK, weight=0.55)
    x, y, z = position(m)
    wob = lambda seed: noise(m, x / (1.8 * cell) + seed, y / (1.8 * cell), z / (1.8 * cell), detail=2) * 0.9
    at = lambda s: (x / (cell * s) + wob(0.0), y / (cell * s * 0.72) + wob(5.0), z / (cell * s) + wob(9.0))
    plate, small = cells(m, *at(1.0)).remap(0.0, 0.24), cells(m, *at(0.40)).remap(0.0, 0.28)
    relief = plate * 0.7 + small * 0.3
    blotch = noise(m, x / (12 * MM), y / (12 * MM), z / (12 * MM), detail=5, roughness=0.6).remap(0.35, 0.70)
    tint(m, blotch * 0.45 + (1.0 - relief) * 0.55, c, (c[0] * 0.88, c[1] * 0.72, c[2] * 0.66))  # alur dan bercak lebih merah, bukan lebih hitam
    (relief * -0.12 + noise(m, x / (6 * MM), y / (6 * MM), z / (6 * MM)) * 0.12 + 0.46).into("Roughness")
    r3.bump(m, relief.out, 0.10 * MM)
    return m


def leather(name, color=(0.020, 0.016, 0.014), grain=1.1 * MM):
    """Kulit samak: butir tidak seragam dengan alur dalam, plus lipatan lebar."""
    m = r3.principled(name, **{"IOR": 1.5, "Specular IOR Level": 0.55})
    x, y, z = position(m)
    wob = lambda seed, k: noise(m, x / (2.2 * grain) + seed, y / (2.2 * grain), z / (2.2 * grain), detail=3) * k
    pebble = cells(m, x / grain + wob(0.0, 1.3), y / grain + wob(4.0, 1.3), z / grain + wob(8.0, 1.3)).remap(0.0, 0.32)
    crease = abs(noise(m, x / (13 * grain), y / (13 * grain), z / (13 * grain), detail=5) - 0.5).remap(0.0, 0.028)
    relief = pebble * (crease * 0.6 + 0.4)
    tint(m, relief, shade(color, 0.45), color)
    (relief * -0.17 + noise(m, x / (20 * MM), y / (20 * MM), z / (20 * MM), detail=3) * 0.16 + 0.50).into("Roughness")
    r3.bump(m, relief.out, grain * 0.14)
    return m


def rubber(name, color=(0.023, 0.023, 0.023)):
    """Karet: gelap, kasar, dengan debu tipis yang memucatkan sebagian permukaan."""
    m = r3.principled(name, **{"IOR": 1.5})
    x, y, z = position(m)
    dust = noise(m, x / (9 * MM), y / (9 * MM), z / (9 * MM), detail=6, roughness=0.6).remap(0.45, 0.75)
    fine = noise(m, x / (0.22 * MM), y / (0.22 * MM), z / (0.22 * MM), detail=2)
    tint(m, dust * (fine * 0.6 + 0.4), color, tuple(c + 0.022 for c in color))
    (dust * 0.12 + fine * 0.12 + 0.60).into("Roughness")
    r3.bump(m, fine.out, 0.018 * MM)
    return m


def ceramic(name, color=(0.745, 0.745, 0.723), body=None):
    """Keramik berglasir: badan buram di bawah lapisan kaca yang tidak rata sempurna, dengan lubang jarum sesekali.
    body = warna tanah liat yang menembus di rusuk, tempat glasirnya menipis (perlu mesh yang rapat di rusuk)."""
    m = r3.principled(name, **{"Roughness": 0.5, "Coat Weight": 1.0, "Coat Roughness": 0.03, "Coat IOR": 1.5})
    x, y, z = position(m)
    flow = noise(m, x / (7 * MM), y / (7 * MM), z / (7 * MM), detail=2)
    speck = noise(m, x / (0.55 * MM), y / (0.55 * MM), z / (0.55 * MM), detail=1).remap(0.74, 0.80)
    pool = noise(m, x / (16 * MM), y / (16 * MM), z / (9 * MM), detail=4).remap(0.35, 0.68)
    glaze = r3.mix(m, (speck * 0.7).maximum(pool * 0.55).out, color, shade(color, 0.42 if body else 0.80))
    if body:
        g = m.node_tree.nodes.new("ShaderNodeNewGeometry")
        thin = (Num(m, g.outputs["Pointiness"]) + (flow - 0.5) * 0.03).remap(0.515, 0.56)
        glaze = r3.mix(m, (thin * 0.85).out, glaze, body)
    r3.connect(m, glaze, "Base Color")
    r3.bump(m, flow.out, 0.10 * MM)
    r3.bump(m, (1.0 - speck).out, 0.03 * MM)
    b = r3.shader(m)
    m.node_tree.links.new(b.inputs["Normal"].links[0].from_socket, b.inputs["Coat Normal"])
    return m


def marble(name, color=(0.83, 0.791, 0.753), vein=(0.30, 0.29, 0.29)):
    """Marmer poles: urat bercabang dengan tebal berubah-ubah, cahaya sedikit menembus."""
    m = r3.scatter(r3.principled(name, **{"Base Color": (*color, 1), "Roughness": 0.08, "IOR": 1.5}), MARBLE, weight=0.5)
    x, y, z = position(m)
    warp = lambda seed: noise(m, x / (38 * MM) + seed, y / (38 * MM), z / (38 * MM), detail=5) * 1.7
    at = lambda s: (x / s + warp(0.0), y / s + warp(3.0), z / s + warp(6.0))
    main = abs(noise(m, *at(42 * MM), detail=4, roughness=0.6) - 0.5).remap(0.035, 0.0)
    thin = abs(noise(m, *at(16 * MM), detail=5, roughness=0.65) - 0.5).remap(0.014, 0.0) * 0.45
    cloud = noise(m, *at(60 * MM), detail=5).remap(0.4, 0.75) * 0.22
    tint(m, main.maximum(thin).maximum(cloud) * noise(m, *at(25 * MM), detail=2).remap(0.32, 0.62, 0.35, 1.0), color, vein)
    return m


def concrete(name, color=(0.42, 0.41, 0.39)):
    """Beton cor: awan warna besar, butir pasir, dan lubang udara cekung dengan ukuran beragam."""
    m = r3.principled(name, **{"IOR": 1.5, "Specular IOR Level": 0.35})
    x, y, z = position(m)
    cloud = noise(m, x / (28 * MM), y / (28 * MM), z / (28 * MM), detail=6, roughness=0.6)
    sand = noise(m, x / (0.45 * MM), y / (0.45 * MM), z / (0.45 * MM), detail=3, roughness=0.7)
    pit = lambda size, seed: noise(m, x / size + seed, y / size, z / size, detail=0).remap(0.70, 0.86)  # landai di tepi, dalam di tengah
    hole = pit(4.2 * MM, 0.0).maximum(pit(1.7 * MM, 6.0) * 0.6)
    tint(m, (cloud * 0.55 + sand * 0.45).remap(0.35, 0.66) * 0.7 + hole * 0.9, shade(color, 1.18), shade(color, 0.55))
    (sand * 0.2 + 0.72).into("Roughness")
    r3.bump(m, (sand * 0.07 + cloud * 0.09 - hole).out, 0.9 * MM)
    return m


def paper(name, color=(0.794, 0.834, 0.884)):
    """Kertas kantor: serat pendek acak dan bintik rapat, hampir tanpa kilap."""
    m = r3.principled(name, **{"Roughness": 0.8, "IOR": 1.5, "Specular IOR Level": 0.35})
    x, y, z = position(m)
    fibre = noise(m, x / (0.09 * MM), y / (0.9 * MM), z / (0.3 * MM), detail=2).maximum(noise(m, x / (0.9 * MM), y / (0.09 * MM), z / (0.3 * MM) + 4.0, detail=2))
    cloud = noise(m, x / (3.5 * MM), y / (3.5 * MM), z / (3.5 * MM), detail=4)
    tint(m, (fibre * 0.5 + cloud * 0.5).remap(0.35, 0.72), color, shade(color, 0.90))
    r3.bump(m, (fibre * 0.6 + cloud * 0.8).out, 0.030 * MM)
    return m


RECIPES = {
    "logam_poles": lambda: polished_metal("logam_poles"),
    "logam_sikat": lambda: brushed_metal("logam_sikat", lines="X"),
    "logam_bubut": lambda: brushed_metal("logam_bubut", "aluminium", lines="RADIAL"),
    "plastik_cetak": lambda: plastic("plastik_cetak", seam="X"),
    "kain_linen": lambda: fabric("kain_linen"),
    "kayu_oak": lambda: wood("kayu_oak"),
    "kayu_pernis": lambda: wood("kayu_pernis", light=(0.27, 0.105, 0.042), dark=(0.075, 0.024, 0.011), rings=0.25, varnish=1.0),
    "kulit_manusia": lambda: skin("kulit_manusia"),
    "kulit_sapi": lambda: leather("kulit_sapi"),
    "karet": lambda: rubber("karet"),
    "keramik": lambda: ceramic("keramik", color=(0.18, 0.36, 0.33), body=(0.26, 0.15, 0.085)),
    "marmer": lambda: marble("marmer"),
    "beton": lambda: concrete("beton"),
    "kertas": lambda: paper("kertas"),
}


# ================================================================ lembar contoh

def sample(name):
    """Benda contoh: kenop bubut, lembaran kain berlipat, atau balok bersudut bulat yang punya bidang datar dan lengkungan."""
    if name == "logam_bubut":
        return r3.lathe("contoh", [(0, 0), (22 * MM, 0), *r3.fillet([(24 * MM, 0), (24 * MM, 24 * MM), (0, 24 * MM)], [0, 2.5 * MM, 0], 10)[1:]], 256), {}
    if name == "keramik":
        wall = r3.fillet([(0, 0), (15, 0), (15, 3), (17, 4), (28, 13), (31, 26), (28.4, 26), (25.6, 14.5), (14, 6.5), (0, 6)], [0, 0.6, 0.6, 5, 9, 1.25, 1.25, 9, 9, 0], 10)
        return r3.lathe("contoh", r3.curve([(p[0] * MM, p[1] * MM) for p in wall], 4), 360, smooth=180), {}
    if name in ("kain_linen", "kertas"):
        n, w = 180, 80 * MM
        cloth = lambda x, y: 6 * MM * math.sin(x / (9 * MM) + 1.4 * math.sin(y / (30 * MM))) * math.exp(-((x + 6 * MM) / (30 * MM)) ** 2) + 8 * MM
        curl = lambda x, y: 0.2 * MM + 14 * MM * max((x - y) / (80 * MM) - 0.12, 0) ** 2
        fold = curl if name == "kertas" else cloth
        at = [((i / n - 0.5) * w, (j / n - 0.5) * w) for j in range(n + 1) for i in range(n + 1)]
        faces = [(k, k + 1, k + n + 2, k + n + 1) for j in range(n) for i in range(n) for k in [j * (n + 1) + i]]
        ob = r3.mesh("contoh", [(x, y, fold(x, y)) for x, y in at], faces, uvs=[(at[k][0] / w + 0.5, at[k][1] / w + 0.5) for f in faces for k in f], smooth=180, flip=False)
        return ob, {} if name == "kertas" else {"uv_size": (w, w)}
    z = [0.0, 0.4, 1.4, 3.0, 5.0]
    side = lambda h: 5 * MM - math.sqrt(max((5 * MM) ** 2 - (5 * MM - h * MM) ** 2, 0))
    rings = [(h * MM, side(h)) for h in z] + [((28 - h) * MM, side(h)) for h in reversed(z)]
    ob = r3.loft("contoh", [r3.ring(62 * MM - 2 * s, 46 * MM - 2 * s, max(9 * MM - s, 1 * MM), h, 256) for h, s in rings], smooth=60)
    return ob, {}


def preview(name, out, size, samples, zoom=1.0):
    r3.reset()
    r3.use_cycles(samples, noise=0.02)
    ob, extra = sample(name)
    r3.assign(ob, fabric(name, **extra) if extra else RECIPES[name]())
    r3.backdrop(1.2, 1.0, 0.8, 0.2, r3.principled("latar", **{"Base Color": (0.20, 0.20, 0.205, 1), "Roughness": 0.7}))
    r3.softbox("kunci", (0.22, 0.30), (-0.26, -0.06, 0.30), (0, 0, 0.012), watts=3.2, kelvin=5400)
    r3.softbox("tepi", (0.05, 0.40), (0.30, 0.12, 0.16), (0, 0, 0.012), watts=1.4, kelvin=6200)
    r3.softbox("kartu", (0.50, 0.30), (0.05, -0.55, 0.45), (0, 0, 0.012), watts=1.6, kelvin=5600)
    r3.world_color((1, 1, 1), 0.06)
    r3.resolution(size, size)
    near = 0.0 if zoom == 1 else -0.012  # dari dekat, bingkai berpindah ke rusuk depan: bidang datar dan lengkungan sekaligus
    r3.camera("kamera", (0.02, -0.22, 0.17), (0, near, 0.014 - near), lens=100 * zoom, fstop=16 * zoom, focus=(0, -0.012, 0.026))
    r3.color("AgX", "AgX - Medium High Contrast", 0.35)
    return r3.render(Path(out) / f"{name}.png")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--out", type=Path, default=Path("render/material"))
    a.add_argument("--only", nargs="+", choices=sorted(RECIPES), default=list(RECIPES))
    a.add_argument("--size", type=int, default=520)
    a.add_argument("--samples", type=int, default=96)
    a.add_argument("--zoom", type=float, default=1.0, help="misalnya 4 untuk memeriksa detail permukaan")
    a = a.parse_args(r3.script_args())
    for name in a.only:
        print(preview(name, a.out, a.size, a.samples, a.zoom))


if __name__ == "__main__":
    main()
