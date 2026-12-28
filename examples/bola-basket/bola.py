"""Bola basket ukuran 7 jatuh dari 1,8 m ke lantai maple, 5 detik, 60 fps, potret 1080 x 1920.

python simulasi.py
python tekstur.py
python "SKILL/scripts/run-blender.py" bola.py -- --shot frame --frame 38 --scale 0.5

Gerak dan bentuk gepeng berasal dari simulasi.py; tidak ada keyframe yang dikarang di sini.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "templates" / "blender")]  # pustakanya di sebelah script ini, atau di dalam skill
import r3d_blender as r3
import tekstur

R = 0.760 / (2 * math.pi)
DIST = 5.0  # jarak kamera ke bidang gerak bola


def image(mat, name, color=False, sphere=False):
    n = mat.node_tree.nodes.new("ShaderNodeTexEnvironment" if sphere else "ShaderNodeTexImage")
    n.image = bpy.data.images.load(str(HERE / "tekstur" / name), check_existing=True)
    n.image.colorspace_settings.name = "sRGB" if color else "Non-Color"
    n.interpolation = "Cubic"
    return n


def ball(detail):
    ob = r3.sphere("bola", R, detail)
    d = r3.coords(ob) / R
    # Alur adalah geometry sungguhan: ikut membentuk siluet dan bayangan. Butir 0,3 mm cukup sebagai bump.
    dist = np.concatenate([tekstur.seam_distance(d[i:i + 200000]) for i in range(0, len(d), 200000)])
    r3.set_coords(ob, d * (R - tekstur.DEPTH * r3.MM * (1 - tekstur.smooth(dist, tekstur.SEAM / 2, tekstur.SEAM / 2 + 1.6)))[:, None])
    r3.attribute(ob, "asal", d)
    m = r3.principled("kulit", **{"Roughness": 0.56, "Specular IOR Level": 0.42})
    rest = r3.read_attribute(m, "asal", vector=True)
    color, relief = image(m, "bola_warna.png", color=True, sphere=True), image(m, "bola_butir.png", sphere=True)
    for n in (color, relief):
        m.node_tree.links.new(rest, n.inputs["Vector"])
    r3.connect(m, color.outputs[0], "Base Color")
    r3.bump(m, relief.outputs[0], 0.34 * r3.MM)
    r3.drive(m, relief.outputs[0], "Roughness", 0.66, 0.50)  # puncak butir lebih licin karena sering dipegang
    r3.assign(ob, m)
    return ob


def squash(ob):
    """Memutar bola lalu memotongnya dengan lantai: bentuk tudung bola yang teramati pada bola basket asli (arXiv 1708.01282)."""
    g = bpy.data.node_groups.new("pantul", "GeometryNodeTree")
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    for k in ("W", "X", "Y", "Z", "Tinggi"):
        g.interface.new_socket(k, in_out="INPUT", socket_type="NodeSocketFloat")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = g.nodes, g.links
    src, dst = N.new("NodeGroupInput"), N.new("NodeGroupOutput")

    def math_(op, a, b=0.0):
        n = N.new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]

    q, turn = N.new("FunctionNodeQuaternionToRotation"), N.new("FunctionNodeRotateVector")
    for i, k in enumerate(("W", "X", "Y", "Z")):
        L.new(src.outputs[k], q.inputs[i])
    L.new(N.new("GeometryNodeInputPosition").outputs[0], turn.inputs[0])
    L.new(q.outputs[0], turn.inputs[1])
    cut, join, place = N.new("ShaderNodeSeparateXYZ"), N.new("ShaderNodeCombineXYZ"), N.new("GeometryNodeSetPosition")
    L.new(turn.outputs[0], cut.inputs[0])
    over = math_("ADD", cut.outputs[2], src.outputs["Tinggi"])  # tinggi titik di atas lantai
    soft = 0.0012  # radius lipatan kulit di tepi bidang kontak
    flat = math_("MULTIPLY", math_("ADD", over, math_("SQRT", math_("ADD", math_("MULTIPLY", over, over), soft ** 2))), 0.5)
    L.new(cut.outputs[0], join.inputs[0])
    L.new(cut.outputs[1], join.inputs[1])
    L.new(math_("SUBTRACT", flat, src.outputs["Tinggi"]), join.inputs[2])
    L.new(src.outputs["Geometry"], place.inputs["Geometry"])
    L.new(join.outputs[0], place.inputs["Position"])
    L.new(place.outputs[0], dst.inputs[0])
    m = ob.modifiers.new("pantul", "NODES")
    m.node_group = g
    return m


def animate(ob, mod, sim):
    s = np.array(sim["samples"])
    t, xyz, q = s[:, 0], s[:, 1:4], s[:, 4:8].copy()
    for i in range(1, len(q)):  # q dan -q putaran yang sama; tanda yang berganti akan memutar bola terbalik di antara dua sampel
        if q[i] @ q[i - 1] < 0:
            q[i] = -q[i]
    frames = 1 + t * sim["fps"]
    for i in range(3):
        r3.keys(ob, "location", frames, xyz[:, i], index=i, interpolation="LINEAR")
    for i, k in enumerate(("W", "X", "Y", "Z")):
        r3.keys(ob, r3.nodes_input(mod, k), frames, q[:, i], interpolation="LINEAR")
    r3.keys(ob, r3.nodes_input(mod, "Tinggi"), frames, xyz[:, 2], interpolation="LINEAR")


ANGLE = math.radians(25)  # ruangan menyerong terhadap kamera: garis dan tribun memberi kedalaman, pintu terang memantul di lantai


def room(u, v, z=0.0):
    """Koordinat ruangan (u melintang, v memanjang) ke koordinat dunia. Bola jatuh di titik nol."""
    return (u * math.cos(ANGLE) + v * math.sin(ANGLE), v * math.cos(ANGLE) - u * math.sin(ANGLE), z)


def put(ob, mat):
    ob.rotation_euler.z = -ANGLE
    r3.assign(ob, mat)
    return ob


def gym():
    """Ruang olahraga dari ref-09 sampai ref-11: maple berpernis, bidang marun, tribun kayu terlipat, ring samping, pintu terbuka ke luar."""
    left, right, near, far = -6.0, 10.0, -8.0, 14.0
    m = r3.principled("maple", **{"Roughness": 0.42, "Coat Weight": 1.0, "Coat Roughness": 0.09, "Coat IOR": 1.5, "Coat Tint": (1.0, 0.87, 0.62, 1)})
    nt = m.node_tree
    here, cut, swap, scale = (nt.nodes.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeCombineXYZ", "ShaderNodeVectorMath"))
    nt.links.new(here.outputs["Object"], cut.inputs[0])
    nt.links.new(cut.outputs[1], swap.inputs[0])  # papan memanjang searah lapangan
    nt.links.new(cut.outputs[0], swap.inputs[1])
    scale.operation = "SCALE"
    scale.inputs["Scale"].default_value = 1 / 4.1148
    nt.links.new(swap.outputs[0], scale.inputs[0])
    color, height = image(m, "lantai_warna.jpg", color=True), image(m, "lantai_tinggi.png")
    for n in (color, height):
        n.extension = "REPEAT"
        nt.links.new(scale.outputs[0], n.inputs["Vector"])

    def band(axis, centre, width):  # cat di bawah pernis; serat kayunya masih terbaca samar
        d = nt.nodes.new("ShaderNodeMath")
        d.operation, d.inputs[1].default_value, d.inputs[2].default_value = "COMPARE", centre, width / 2
        nt.links.new(cut.outputs[axis], d.inputs[0])
        k = nt.nodes.new("ShaderNodeMath")
        k.operation, k.inputs[1].default_value = "MULTIPLY", 0.92
        nt.links.new(d.outputs[0], k.inputs[0])
        return k.outputs[0]

    paint = color.outputs[0]
    for axis, centre, width, tone in ((0, -5.32, 1.36, (0.090, 0.016, 0.020)), (0, -4.60, 0.05, (0.74, 0.72, 0.66)), (1, 1.15, 0.05, (0.74, 0.72, 0.66)),
                                      (1, 13.2, 1.6, (0.090, 0.016, 0.020)), (1, 12.4, 0.05, (0.74, 0.72, 0.66))):
        paint = r3.mix(m, band(axis, centre, width), paint, tone)
    r3.connect(m, paint, "Base Color")
    b = r3.bump(m, height.outputs[0], 1.0 * r3.MM)
    nt.links.new(b.outputs[0], r3.shader(m).inputs["Coat Normal"])
    put(r3.mesh("lantai", [(left, near, 0), (right, near, 0), (right, far, 0), (left, far, 0)], [(0, 1, 2, 3)]), m)

    wood = r3.principled("tribun", **{"Roughness": 0.4})
    g = r3.texture(wood, "noise", 1.0, Detail=4.0)
    for node in nt_nodes(wood, "MAPPING"):
        node.inputs["Scale"].default_value = (9, 0.6, 9)
    r3.connect(wood, r3.mix(wood, g.outputs[0], (0.060, 0.034, 0.020), (0.125, 0.074, 0.044)), "Base Color")
    for i in range(12):  # tribun terlipat: tiap baris mundur sedikit dari baris di bawahnya
        z0 = 0.06 + i * 0.262
        put(box(f"tribun_{i}", (left, near, z0), (left + 0.62 - 0.028 * i, 11.6, z0 + 0.226)), wood)
    dark = r3.principled("gelap", **{"Base Color": (0.012, 0.010, 0.009, 1), "Roughness": 0.8})
    put(box("celah", (left, near, 0), (left + 0.24, 11.56, 3.18)), dark)
    cream = r3.principled("cat dinding", **{"Base Color": (0.50, 0.47, 0.42, 1), "Roughness": 0.7})
    maroon = r3.principled("marun", **{"Base Color": (0.095, 0.013, 0.018, 1), "Roughness": 0.55})
    put(box("dinding samping", (left - 0.1, near, 0), (left, far, 9)), cream)
    put(box("sabuk samping", (left, near, 3.9), (left + 0.02, far, 4.25)), maroon)
    door = (-5.55, -3.65, 2.15)  # tepi kiri, tepi kanan, tinggi bukaan
    for name, a, c in (("kiri", (left, far, 0), (door[0], far + 0.1, 9)), ("kanan", (door[1], far, 0), (right, far + 0.1, 9)), ("atas", (door[0], far, door[2]), (door[1], far + 0.1, 9))):
        put(box(f"dinding {name}", a, c), cream)
    put(box("sabuk ujung", (left, far - 0.02, 3.9), (right, far, 4.25)), maroon)
    for u in (door[0], (door[0] + door[1]) / 2, door[1]):
        put(box(f"kusen {u:.1f}", (u - 0.05, far - 0.04, 0), (u + 0.05, far + 0.1, door[2])), dark)
    put(box("kusen atas", (door[0], far - 0.04, door[2] - 0.05), (door[1], far + 0.1, door[2] + 0.05)), dark)
    hoop(left, 10.4)
    middle = (door[0] + door[1]) / 2
    day = r3.softbox("siang", (door[1] - door[0], door[2]), room(middle, far + 0.12, door[2] / 2), room(middle, 0, door[2] / 2), watts=95, kelvin=7000)
    day.visible_camera = True
    for u in (-4.2, -0.4, 3.4, 7.2):
        for v in (-4.6, -0.7, 3.2, 7.1, 11.0):
            r3.softbox(f"lampu {u} {v}", (0.46, 0.46), room(u, v, 7.4), room(u, v, 0), watts=150, kelvin=5200, shape="DISK", spread=130)
    r3.world_color((1.0, 0.98, 0.95), 0.05)
    r3.color("AgX", "AgX - Medium High Contrast", 0.0)


def hoop(wall, v):
    """Ring latihan di dinding samping, seperti di ref-09: papan 1,80 x 1,05 m, ring 450 mm setinggi 3,05 m (aturan FIBA)."""
    face = wall + 1.5
    board = r3.principled("papan pantul", **{"Base Color": (0.62, 0.62, 0.60, 1), "Roughness": 0.25})
    line = r3.principled("garis papan", **{"Base Color": (0.10, 0.014, 0.018, 1), "Roughness": 0.4})
    steel = r3.principled("rangka", **{"Base Color": (0.05, 0.05, 0.05, 1), "Roughness": 0.4})
    orange = r3.principled("ring", **{"Base Color": (0.72, 0.10, 0.015, 1), "Roughness": 0.35})
    put(box("papan", (face - 0.03, v - 0.9, 2.90), (face, v + 0.9, 3.95)), board)
    for name, half, low, high in (("luar", 0.9, 2.90, 3.95), ("dalam", 0.295, 3.05, 3.50)):
        for i, (a, c) in enumerate((((v - half, low), (v + half, low + 0.05)), ((v - half, high - 0.05), (v + half, high)), ((v - half, low), (v - half + 0.05, high)), ((v + half - 0.05, low), (v + half, high)))):
            put(box(f"garis {name} {i}", (face, a[0], a[1]), (face + 0.004, c[0], c[1])), line)
    for dv in (-0.5, 0.5):
        put(box(f"lengan {dv}", (wall, v + dv - 0.03, 3.4), (face - 0.03, v + dv + 0.03, 3.46)), steel)
    t = np.linspace(0, 2 * math.pi, 49)[:-1]
    centre = np.array([face + 0.15 + 0.225, v, 3.05])
    rings = [centre + np.stack([np.cos(t) * (0.234 + 0.009 * math.cos(p)), np.sin(t) * (0.234 + 0.009 * math.cos(p)), np.full(48, 0.009 * math.sin(p))], 1) for p in np.linspace(0, 2 * math.pi, 9)]
    put(r3.loft("ring", rings, cap_start=False, cap_end=False), orange)
    put(box("dudukan ring", (face, v - 0.08, 3.0), (face + 0.16, v + 0.08, 3.06)), orange)
    net = r3.principled("jaring", **{"Base Color": (0.8, 0.78, 0.74, 1), "Roughness": 0.8})
    v_, f_ = [], []
    for turn in (1, -1):  # dua belas tali berpilin ke dua arah, menyempit ke bawah
        for k in range(12):
            for j in range(9):
                a, r = 2 * math.pi * (k + turn * j * 0.5) / 12, 0.23 - 0.10 * math.sin(j / 8 * math.pi / 2)
                p = centre + [r * math.cos(a), r * math.sin(a), -0.05 * j]
                v_ += [tuple(p + [0, 0, 0.004]), tuple(p - [0, 0, 0.004])]
                if j:
                    n = len(v_)
                    f_.append((n - 4, n - 3, n - 1, n - 2))
    put(r3.mesh("jaring", v_, f_), net)


def nt_nodes(mat, kind):
    return [n for n in mat.node_tree.nodes if n.type == kind]


def box(name, a, b):
    v = [(x, y, z) for z in (a[2], b[2]) for y in (a[1], b[1]) for x in (a[0], b[0])]
    return r3.mesh(name, v, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])


def tripod():
    """Kamera diam setinggi 0,62 m, tegak lurus lantai. Bingkai digeser lewat lensa, jadi skala vertikalnya sama dari lantai sampai puncak."""
    low, high = -0.24, 2.14  # bagian bidang gerak yang masuk bingkai (m)
    eye = 0.62
    cam = r3.camera("kamera", (0, -DIST, eye), (0, 0, eye), lens=36 * DIST / (high - low), sensor=36, fstop=1.8, focus=(0, -0.05, eye))
    cam.data.shift_y = ((high + low) / 2 - eye) / (high - low)
    return cam


def check(ob, frames):
    """Memeriksa mesh yang benar-benar dirender: tidak menembus lantai, gepeng sesuai simulasi, volume wajar."""
    s, worst = bpy.context.scene, 0.0
    for f in frames:
        s.frame_set(int(f), subframe=float(f % 1))
        e = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me = e.to_mesh()
        p = np.empty(len(me.vertices) * 3, np.float64)
        me.vertices.foreach_get("co", p)
        p = p.reshape(-1, 3) + np.array(e.matrix_world.translation)
        t = np.empty(len(me.polygons) * 3, np.int64)
        me.polygons.foreach_get("vertices", t)
        a, b, c = (p[t.reshape(-1, 3)[:, i]] for i in range(3))
        vol = float(np.einsum("ij,ij->", a, np.cross(b, c)) / 6)
        size = np.ptp(p, axis=0) * 1000
        worst = min(worst, float(p[:, 2].min()))
        print(f"CEK frame {f:7.3f}: ukuran {size[0]:.1f} x {size[1]:.1f} x {size[2]:.1f} mm, titik terendah {p[:, 2].min() * 1000:+.3f} mm, volume {vol / (4 / 3 * math.pi * R ** 3):.3%}")
        e.to_mesh_clear()
    print(f"CEK penetrasi terdalam {worst * 1000:.3f} mm")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--shot", required=True, choices=["cek", "frame", "frames", "kontak", "latar", "sudut", "glb"])
    a.add_argument("--out", type=Path, default=Path("render"))
    a.add_argument("--frame", type=float, nargs="+", default=[38])
    a.add_argument("--samples", type=int, default=64)
    a.add_argument("--scale", type=float, default=1.0)
    a.add_argument("--detail", type=int, default=7)
    a.add_argument("--start", type=int, default=1)
    a.add_argument("--end", type=int, default=300)
    a.add_argument("--blend", type=Path)
    a = a.parse_args(r3.script_args())
    sim = json.loads((HERE / "gerak.json").read_text())
    scene = r3.reset(sim["fps"])
    ob = ball(a.detail)
    animate(ob, squash(ob), sim)
    ob.cycles.use_motion_blur, ob.cycles.use_deform_motion, ob.cycles.motion_steps = True, True, 3
    scene.frame_start, scene.frame_end = 1, 300
    hit = 1 + (sim["shift_s"] + sim["hits"][0]["time"] + sim["hits"][0]["contact_ms"] / 2000) * sim["fps"]
    if a.shot == "cek":
        check(ob, [1, 20, hit - 0.35, hit, hit + 0.35, 60, *[1 + (sim["shift_s"] + h["time"] + h["contact_ms"] / 2000) * sim["fps"] for h in sim["hits"][1:4]], 300])
        return
    print("Perangkat:", r3.use_cycles(a.samples, noise=0.02, bounces=8))
    gym()
    r3.resolution(1080, 1920)
    tripod()
    scene.render.resolution_percentage = round(100 * a.scale)
    if a.blend:
        r3.save(a.blend)
        return
    if a.shot == "frames":
        r3.render_frames(a.out / ("frames" if a.scale == 1 else "pratinjau"), a.start, a.end)
        return
    if a.shot == "latar":  # untuk memisahkan bola dari latar saat mengukur geraknya
        ob.hide_render = True
        r3.render(a.out / "latar.png")
        return
    if a.shot == "kontak":  # potret 1/4.000 detik pada saat bola paling gepeng
        scene.frame_set(int(hit), subframe=hit % 1)
        r3.resolution(1500, 1000)
        scene.render.resolution_percentage = round(100 * a.scale)
        x = ob.matrix_world.translation.x
        r3.camera("dekat", (x + 0.10, -1.25, 0.10), (x, 0, 0.095), lens=95, fstop=5.6, focus=(x, -R * 0.8, 0.1))
        r3.render(a.out / "kontak.png")
        return
    if a.shot == "sudut":
        scene.frame_set(1)
        r3.render_views(a.out / "sudut", [ob], resolution=(500, 500), samples=a.samples)
        return
    if a.shot == "glb":
        r3.export_glb(a.out / "bola.glb", [ob])
        return
    for f in a.frame:
        scene.render.use_motion_blur, scene.render.motion_blur_shutter = True, 0.5
        scene.frame_set(int(f))
        r3.render(a.out / f"frame-{int(f):03d}.png")


main()
