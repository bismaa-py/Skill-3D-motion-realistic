"""Menjalankan setiap contoh Python di panduan, masing-masing di adegan baru. Argumen: folder kerja berisi contoh.json."""
import json
import math
import os
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "templates" / "blender")]
import bpy
import numpy as np

import material_recipes as recipes
import r3d_blender as r3

out = Path(r3.script_args()[0])
os.chdir(out)
failed = {}
for where, code in json.loads(Path("contoh.json").read_text(encoding="utf-8")):
    r3.reset(60)
    r3.use_cycles(2)
    r3.resolution(48, 48)
    bpy.context.scene.frame_end = 200
    lantai = r3.mesh("lantai", [(-2, -2, 0), (2, -2, 0), (2, 2, 0), (-2, 2, 0)], [(0, 1, 2, 3)])
    cube = [(x, y, z) for z in (-0.08, 0.08) for y in (-0.08, 0.08) for x in (-0.08, 0.08)]
    bola, kotak = r3.sphere("bola", 0.1, 3), r3.mesh("kotak", cube, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])
    bola.location, kotak.location = (0, 0, 0.6), (0.6, 0, 0.6)
    side = np.linspace(-0.3, 0.3, 13)
    kain = r3.mesh("kain", [(x, y, 0.75) for y in side for x in side], [(j * 13 + i, j * 13 + i + 1, j * 13 + i + 14, j * 13 + i + 13) for j in range(12) for i in range(12)])
    benda = r3.sphere("benda", 36.5 * r3.MM, 5)
    telapak = bpy.data.objects.new("telapak", None)
    telapak.location = (0, -0.12, 0.10)
    bpy.context.collection.objects.link(telapak)
    r3.camera("kamera", (0, -3, 1), (0, 0, 0.3))
    names = dict(bpy=bpy, np=np, math=math, r3=r3, recipes=recipes, MM=r3.MM, lantai=lantai, bola=bola, kotak=kotak, kain=kain, benda=benda, telapak=telapak)
    try:
        exec(compile(code.replace("2048", "64"), where, "exec"), names)
        bpy.context.view_layer.update()
        if "ik" in names:  # ujung betis harus sampai di telapak, bukan hanya kendalanya terpasang
            tip = names["rig"].matrix_world @ names["rig"].pose.bones["betis"].tail
            assert (tip - telapak.location).length < 1e-3, f"ujung kaki meleset {(tip - telapak.location).length * 1000:.1f} mm"
    except Exception:
        failed[where] = traceback.format_exc()[-700:]
Path("hasil.json").write_text(json.dumps(failed), encoding="utf-8")
