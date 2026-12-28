"""Dijalankan di dalam Blender oleh test_blender.py. Menulis fakta mentah; penilaiannya dilakukan di luar Blender."""
import contextlib
import io
import json
import math
import sys
from pathlib import Path

out = Path(sys.argv[sys.argv.index("--") + 1])
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "templates" / "blender"))
import bpy
import r3d_blender as r3

facts = {}
scene = r3.reset()
facts["device"] = r3.use_cycles(samples=16, noise=0.1)

# Silinder berujung bulat: volume analitis diketahui.
profile = r3.fillet([(0, 0), (0.02, 0), (0.02, 0.08), (0, 0.08)], [0, 0.004, 0.004, 0], 8)
can = r3.lathe("kaleng", profile, segments=192)
# Botol persegi berongga: dinding 3 mm, dasar 6 mm.
outer = [(0.060, 0.030, 0.004, z) for z in (0, 0.05, 0.1)]
inner = [(0.054, 0.024, 0.0025, z) for z in (0.1, 0.05, 0.006)]
glass = r3.loft("kaca", [r3.ring(w, d, r, z, 512) for w, d, r, z in outer + inner])
ball = r3.sphere("bola", 0.0365, 5)
r3.displace(ball, lambda p, n: 0.0005 * __import__("numpy").sin(400 * p[:, 2]))
can.location.x, ball.location.x = -0.08, 0.08

r3.assign(can, r3.metal("aluminium", "aluminium", roughness=0.25, anisotropic=0.6))
r3.assign(glass, r3.glass("kaca", ior=1.52, tint=(0.75, 0.92, 0.85), attenuation_distance=0.03))
skin = r3.principled("kulit", **{"Roughness": 0.4, "Subsurface Weight": 0.3, "Subsurface Scale": 0.004})
r3.assign(ball, skin)
r3.attribute(ball, "atas", r3.coords(ball)[:, 2] > 0)
r3.connect(skin, r3.mix(skin, r3.read_attribute(skin, "atas"), (0.02, 0.05, 0.6), (0.8, 0.3, 0.03)), "Base Color")
import numpy as np
grid = np.random.default_rng(1).uniform(-0.05, 0.05, (20000, 3))
n1, n2, n3 = r3.noise(grid, 0.01, seed=3), r3.noise(grid, 0.01, seed=3), r3.noise(grid, 0.01, seed=4)
facts["noise"] = {"mean": float(n1.mean()), "std": float(n1.std()), "max": float(abs(n1).max()), "same": bool((n1 == n2).all()),
                  "other_seed": float(np.corrcoef(n1, n3)[0, 1]), "near": float(abs(r3.noise(grid + 1e-4, 0.01, 1, 3) - r3.noise(grid, 0.01, 1, 3)).max())}
floor = r3.backdrop(0.6, 0.5, 0.4, 0.1)
r3.softbox("key", (0.25, 0.25), (-0.3, -0.3, 0.4), (0, 0, 0.05), watts=6, kelvin=5200)
r3.world_hdri("studio", strength=0.4)
cam = r3.camera("kamera", (0.12, -0.45, 0.14), (0, 0, 0.045), lens=70, fstop=11)
scene.render.resolution_x, scene.render.resolution_y = 480, 270
pts = [(-0.03, -0.015, 0), (0.03, -0.015, 0), (0.03, 0.015, 0), (-0.03, -0.015, 0.1), (0.03, -0.015, 0.1), (0.03, 0.015, 0.1), (-0.03, 0.015, 0.1)]
facts["points"] = [{"xyz": p, "uv": uv} for p, uv in zip(pts, r3.project(cam, pts))]
facts["camera"] = {"location": list(cam.location), "lens": cam.data.lens, "size": [480, 270]}

r3.render(out / "beauty.png")
r3.render_mask(out / "mask.png", [glass])
facts["visible_after_mask"] = [o.name for o in scene.objects if o.type == "MESH" and not o.hide_render]
facts["glass_material_after_mask"] = glass.material_slots[0].material.name

json.dump({"matrix_world": [list(r) for r in cam.matrix_world], "lens_mm": 70, "sensor_width_mm": 36, "resolution": [480, 270]},
          open(out / "cam.json", "w"))
cam2 = r3.apply_camera(out / "cam.json")
facts["reapplied"] = r3.project(cam2, pts)
# Foto terpotong: titik proyeksi harus sama dengan hitungan Blender sendiri.
d = json.load(open(out / "cam.json"))
json.dump({**d, "shift_x": 0.12, "shift_y": -0.07}, open(out / "cam-potong.json", "w"))
cam3 = r3.apply_camera(out / "cam-potong.json")
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
view = [world_to_camera_view(scene, cam3, Vector(p)) for p in pts]
facts["shifted"] = {"ours": r3.project(cam3, pts), "blender": [[v.x * 480, (1 - v.y) * 270] for v in view]}
scene.camera = cam2

r3.keys(can, "rotation_euler", [1, 25], [0.0, math.pi], index=2, interpolation="LINEAR")
scene.frame_set(13)
facts["angle_mid"] = can.rotation_euler[2]
scene.frame_set(1)

r3.export_glb(out / "kaleng.glb", [can])
r3.export_glb(out / "kaca.glb", [glass])
floor.location.z = -0.001  # sedikit di bawah kaleng, supaya dari bawah benar-benar menutupi
views = r3.render_views(out / "views", [can], ["front", "bottom", "three-quarter"], resolution=(120, 120), samples=4, masks=True)
facts["views"] = [str(v) for v in views]
facts["floor_after_views"] = [floor.hide_render, floor.hide_viewport]
maps = r3.bake_pbr(ball, out / "bake", size=64, samples=4)
facts["bake"] = {k: str(v) for k, v in maps.items()}
r3.save(out / "adegan.blend")

path = [(0, 0), (1, 0), (1.5, 2), (1.5, 6), (0, 7)]
line = np.array(r3.curve(path, 10))
turns = np.degrees(np.abs(np.diff(np.unwrap(np.arctan2(*np.diff(line, axis=0).T[::-1])))))
facts["curve"] = {"count": len(line), "miss": float(max(np.linalg.norm(line - p, axis=1).min() for p in path)), "sharpest": float(turns.max())}

ob = r3.sphere("uji_vektor", 0.05, 2)
rest = r3.coords(ob)
r3.attribute(ob, "asal", rest)
back = np.empty(rest.size, np.float32)
ob.data.attributes["asal"].data.foreach_get("vector", back)
m = r3.principled("uji_vektor")
facts["vector_attribute"] = {"miss": float(np.abs(back.reshape(-1, 3) - rest).max()), "kinds": [r3.read_attribute(m, "asal", vector=True).type, r3.read_attribute(m, "asal").type]}
bpy.data.objects.remove(ob)

# Masukan Geometry Nodes yang dianimasikan harus benar-benar menggerakkan mesh.
ob = r3.sphere("uji_nodes", 0.05, 2)
g = bpy.data.node_groups.new("geser", "GeometryNodeTree")
g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
g.interface.new_socket("Naik", in_out="INPUT", socket_type="NodeSocketFloat")
g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
i, o, p, c = (g.nodes.new(k) for k in ("NodeGroupInput", "NodeGroupOutput", "GeometryNodeSetPosition", "ShaderNodeCombineXYZ"))
for a, b in ((i.outputs[0], p.inputs[0]), (i.outputs[1], c.inputs[2]), (c.outputs[0], p.inputs["Offset"]), (p.outputs[0], o.inputs[0])):
    g.links.new(a, b)
nm = ob.modifiers.new("geser", "NODES")
nm.node_group = g
r3.keys(ob, r3.nodes_input(nm, "Naik"), [1, 11], [0.0, 0.2], interpolation="LINEAR")
scene.frame_set(6)
facts["nodes_input"] = {"height": r3.points([ob])[:, 2].mean().item()}
scene.frame_set(1)
errors = []
for attempt in (lambda: r3.keys(ob, 'modifiers["geser"]["Naikk"]', [1], [0.0]), lambda: r3.nodes_input(nm, "Tidak ada")):
    try:
        attempt()
        errors.append("")
    except (ValueError, KeyError) as exc:
        errors.append(str(exc))
facts["nodes_input"]["errors"] = errors
bpy.data.objects.remove(ob)

# Yang tidak ikut ke GLB harus disebutkan: node prosedural dan shader selain Principled.
ob = r3.sphere("uji_hilang", 0.05, 2)
m = r3.metal("emas_bergaris", "gold")
r3.drive(m, r3.texture(m, "noise", 40).outputs[0], "Roughness", 0.05, 0.1)
r3.assign(ob, m, r3.liquid("cairan_uji"), r3.metal("polos", "steel"))
facts["lost_in_glb"] = r3.lost_in_glb([ob])
bpy.data.objects.remove(ob)

# Penampang berlebih dibuang untuk web; bentuknya tidak boleh bergeser melebihi toleransi.
z = np.linspace(0, 0.1, 81)
bulge = 0.02 + 0.006 * np.sin(z / 0.1 * math.pi)
barrel = [r3.ring(2 * r, 2 * r, r, h, 48) for r, h in zip(bulge, z)]
slim = r3.thin_rings(barrel, 5e-5)
heights = np.array([r[0, 2] for r in slim])
facts["thin_rings"] = {"straight": len(r3.thin_rings([r3.ring(0.04, 0.02, 0.002, h, 48) for h in z], 5e-5)), "barrel": len(slim),
                       "ends": [float(heights[0]), float(heights[-1])], "miss": float(np.abs(np.interp(z, heights, [r[:, 0].max() for r in slim]) - bulge).max())}

# Titik penampang harus rapat di sudut kecil, dan rata pada lingkaran.
box, circle = r3.ring(0.060, 0.032, 0.001, 0, 256), r3.ring(0.013, 0.013, 0.0065, 0, 256)
gaps = np.linalg.norm(np.diff(np.vstack([circle, circle[:1]]), axis=0), axis=1)
facts["ring"] = {"corner_points": int(((box[:, 0] > 0.029) & (box[:, 1] > 0.015)).sum()), "circle_spread": float(gaps.max() / gaps.min())}

# Wadah berdinding 5 mm berisi cairan sampai 60 mm.
r3.reset()
r3.use_cycles(samples=96, noise=0.02)
wide = [r3.ring(0.050, 0.030, 0.001, z, 256) for z in (0, 0.04, 0.08)]
bore = [r3.ring(0.040, 0.020, 0.004, z, 256) for z in (0.08, 0.05, 0.010)]
closed, none = r3.vessel("tertutup", wide, bore)
facts["vessel_without_level"] = none is None
r3.assign(closed, r3.glass("kaca_uji", ior=1.52, tint=(0.90, 0.97, 0.95), attenuation_distance=0.02))
r3.export_glb(out / "wadah.glb", [closed])
wall, drink = r3.vessel("isi", wide, bore, level=0.060, meniscus=0.002, capillary=0.0017)
r3.assign(drink, r3.liquid("parfum_uji", ior=1.365, tint=(0.95, 0.80, 0.33), attenuation_distance=0.022))
before = sorted(n.type for n in drink.material_slots[0].material.node_tree.nodes)
r3.export_glb(out / "cairan.glb", [drink])
facts["liquid_untouched"] = [before == sorted(n.type for n in drink.material_slots[0].material.node_tree.nodes),
                             r3.output(drink.material_slots[0].material).inputs["Surface"].links[0].from_node.type]
facts["drink_top"] = float(r3.coords(drink)[:, 2].max())
for o in (closed, wall, drink):
    bpy.data.objects.remove(o)

# Uji fisika: cairan berindeks bias sama dengan kaca tidak boleh terlihat batasnya, sama seperti kaca pejal.
scene = bpy.context.scene
r3.world_hdri("studio", strength=1.0)
scene.render.resolution_x = scene.render.resolution_y = 120
r3.camera("k2", (0.10, -0.30, 0.12), (0, 0, 0.035), lens=95)
clear = r3.glass("bening", ior=1.52)


def picture(name, *parts):
    r3.render(out / f"{name}.png")
    for o in parts:
        bpy.data.objects.remove(o)


solid, _ = r3.vessel("pejal", wide, [bore[0], r3.ring(0.040, 0.020, 0.004, 0.060, 256)])
r3.assign(solid, clear)
picture("batas-pejal", solid)
for name, ior in (("batas-sama", 1.52), ("batas-parfum", 1.365)):
    wall, drink = r3.vessel("isi", wide, bore, level=0.060, meniscus=0.0)
    r3.assign(wall, clear)
    r3.assign(drink, r3.liquid("isi", ior=ior, wall_ior=1.52))
    picture(name, wall, drink)

# Sinar yang tidak mengenai model detail harus dilaporkan, karena area kosongnya kini terisi dan tidak lagi terlihat sebagai bercak.
r3.reset()
r3.use_cycles(samples=2)
low = r3.sphere("ringan", 0.050, 4)
r3.unwrap(low)
r3.assign(low, r3.principled("dasar"))
facts["bake_misses"] = []
for radius in (0.0505, 0.0530):
    high = r3.sphere("detail", radius, 5)
    points = r3.coords(high)
    points[points[:, 0] > 0] *= 0.0505 / radius  # separuh kanan selalu terjangkau, separuh kiri hanya bila radiusnya dekat
    r3.set_coords(high, points)
    r3.assign(high, r3.principled("detail", **{"Base Color": (0.8, 0.3, 0.1, 1)}))
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        r3.bake_pbr(low, out / "meleset", size=64, samples=2, high=high, extrusion=0.001)
    facts["bake_misses"].append([x for x in said.getvalue().splitlines() if "Peringatan" in x])
    bpy.data.objects.remove(high)

# Kabut 2 m di depan lampu kecil: yang tembus harus sesuai jarak pandangnya, dan berkas dari samping harus terlihat.
r3.reset()
r3.use_cycles(samples=128, noise=0.005)
r3.color("Standard")
r3.world_color((0, 0, 0))
r3.resolution(120, 120)
glow = r3.principled("nyala", **{"Base Color": (0, 0, 0, 1), "Emission Color": (1, 1, 1, 1), "Emission Strength": 0.8, "Specular IOR Level": 0.0})
lamp = r3.assign(r3.sphere("nyala", 0.03, 3), glow)
lamp.location = (0, 3, 0)
beam = r3.softbox("berkas", (0.05, 0.05), (0, 1, 1.4), (0, 1, -1), watts=20, spread=4)
for name, seen in (("bening", None), ("kabut", 8.0)):
    if seen:
        r3.haze("kabut", (2, 2, 2), (0, 1, 0), visibility=seen)
    beam.hide_render = True
    r3.camera(f"lurus-{name}", (0, -1, 0), (0, 3, 0), lens=200)
    r3.render(out / f"lurus-{name}.png")
    beam.hide_render = False
    r3.camera(f"samping-{name}", (-4, 1, 0), (0, 1, 0), lens=100)
    r3.render(out / f"samping-{name}.png")

# File .blend yang diserahkan harus membawa teksturnya sendiri.
r3.reset()
low = r3.sphere("ringan", 0.050, 4)
r3.unwrap(low)
r3.assign(low, r3.textured("bergambar", {k: out / "meleset" / f"ringan_{k}.png" for k in ("base_color", "roughness")}))
r3.save(out / "mandiri.blend")
bpy.ops.wm.open_mainfile(filepath=str(out / "mandiri.blend"))
facts["packed"] = [bool(i.packed_file) for i in bpy.data.images if i.source == "FILE"]
(out / "facts.json").write_text(json.dumps(facts))
print("PROBE SELESAI")
