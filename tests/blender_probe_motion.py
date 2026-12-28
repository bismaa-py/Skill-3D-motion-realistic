"""Dijalankan di dalam Blender oleh test_blender_motion.py: simulasi kecil yang hasilnya bisa dihitung dengan rumus."""
import json
import sys
from pathlib import Path

out = Path(sys.argv[sys.argv.index("--") + 1])
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "templates" / "blender"))
import bpy
import numpy as np
import r3d_blender as r3

facts = {}


def world(ob):
    e = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m = e.to_mesh()
    p = np.empty(len(m.vertices) * 3, np.float32)
    m.vertices.foreach_get("co", p)
    w = np.array(e.matrix_world)
    e.to_mesh_clear()
    return p.reshape(-1, 3) @ w[:3, :3].T + w[:3, 3]


def floor(size=1.0):
    return r3.mesh("lantai", [(-size, -size, 0), (size, -size, 0), (size, size, 0), (-size, size, 0)], [(0, 1, 2, 3)], flip=False)


# Bola jatuh 1 m, dan kotak miring yang terguling di sebelahnya.
scene = r3.reset(60)
ball, box = r3.sphere("bola", 0.05, 4), r3.mesh("kotak", [(x, y, z) for z in (-.04, .04) for x, y in ((-.05, -.03), (.05, -.03), (.05, .03), (-.05, .03))],
                                                [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
ball.location, box.location, box.rotation_euler = (0, 0, 1.05), (0.4, 0, 0.5), (0.5, 0.6, 0.2)
r3.rigid(floor())
r3.rigid(ball, mass=0.2, bounce=0.7, shape="SPHERE")
r3.rigid(box, mass=0.5, bounce=0.3)
path, tumble = r3.bake_motion([ball, box], 1, 300)
facts["ball_z"] = path[:, 2].tolist()
facts["box_bottom_mm"] = []
for f in range(1, 301, 3):
    scene.frame_set(f)
    facts["box_bottom_mm"].append(float(world(box)[:, 2].min() * 1000))
jump = []
for f in (250, 40, 111):  # urutan acak, seperti render berkelompok
    scene.frame_set(f)
    jump.append(float(np.linalg.norm(np.array(ball.matrix_world.translation) - path[f - 1])))
facts["jump_error"] = max(jump)
turn = lambda f: (scene.frame_set(int(f), subframe=f % 1), box.matrix_world.to_quaternion())[1]
angle = lambda a, b: min(x := a.rotation_difference(b).angle, 2 * np.pi - x)  # arah terpendek
steps = [(angle(turn(f), turn(f + 0.5)), angle(turn(f), turn(f + 1))) for f in range(20, 60)]
facts["half_turn"] = [a / b for a, b in steps if b > 0.01]
r3.export_glb(out / "jatuh.glb", [ball, box], animations=True)

# Empat puluh bola dari ketinggian berbeda: pantulan mesin fisikanya acak, jadi yang dinilai sebarannya.
for want in (0.5, 0.8):
    r3.reset(60)
    r3.rigid(floor(9))
    drops, balls = np.linspace(0.4, 2.0, 40), []
    for i, h in enumerate(drops):
        balls.append(r3.sphere(f"b{i}", 0.05, 3))
        balls[-1].location = (i % 8 * 0.3, i // 8 * 0.3, h + 0.05)
        r3.rigid(balls[-1], mass=0.2, bounce=want, shape="SPHERE")
    found = []
    for h, p in zip(drops, r3.bake_motion(balls, 1, 100)):
        z = p[:, 2] - 0.05
        k = next(i for i in range(1, len(z) - 1) if z[i] > z[i - 1] and z[i] >= z[i + 1])
        a, b, c = z[k - 1:k + 2]
        found.append(((b - (a - c) ** 2 / (8 * (a - 2 * b + c))) / h) ** 0.5)  # puncak parabola di antara tiga frame
    facts[f"rebound_{want}"] = found

# Kain 40 cm jatuh di atas bola 12 cm.
r3.reset(30)
n, w = 32, 0.4
rest = [((i / n - .5) * w, (j / n - .5) * w, 0.20) for j in range(n + 1) for i in range(n + 1)]
sheet = r3.mesh("kain", rest, [(k, k + 1, k + n + 2, k + n + 1) for j in range(n) for i in range(n) for k in [j * (n + 1) + i]], smooth=180, flip=False)
ball = r3.sphere("bola", 0.08, 5)
ball.location.z = 0.10
r3.cloth(sheet, [ball, floor()])
r3.freeze(sheet, 45)
p = r3.coords(sheet)
grid = p.reshape(n + 1, n + 1, 3)
edge = np.concatenate([np.linalg.norm(np.diff(grid, axis=a), axis=2).ravel() for a in (0, 1)]) / (w / n) - 1
facts["cloth"] = {"to_ball_mm": float((np.linalg.norm(p - [0, 0, 0.10], axis=1) - 0.08).min() * 1000), "to_floor_mm": float(p[:, 2].min() * 1000),
                  "stretch_max": float(edge.max()), "top_mm": float(p[:, 2].max() * 1000), "drop_mm": float((0.20 - p[:, 2].min()) * 1000), "modifiers": len(sheet.modifiers)}
bpy.context.scene.frame_set(1)
facts["cloth"]["moves_after_freeze_mm"] = float(abs(world(sheet) - p).max() * 1000)
(out / "facts.json").write_text(json.dumps(facts))
print("PROBE SELESAI")
