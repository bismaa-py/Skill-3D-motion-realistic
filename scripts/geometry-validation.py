#!/usr/bin/env python3
"""Memeriksa ukuran, volume, topologi, dan UV sebuah mesh terhadap data riset.

  python geometry-validation.py model.glb --targets research/targets.json --evidence qa/geometry.json
  python geometry-validation.py model.glb --reference scan.stl --align icp

Isi targets.json (sumbu Z ke atas, seperti Blender):
  {"unit": "mm", "targets": [
    {"name": "tinggi", "measure": "size", "axis": "z", "value": 102, "status": "verified", "source": "URL"},
    {"name": "diameter leher", "measure": "section", "axis": "z", "at": 0.92, "extent": "x", "value": 15, "status": "estimated"},
    {"name": "rasio tinggi/lebar", "measure": "ratio", "axes": ["z", "x"], "value": 1.7, "status": "estimated"},
    {"name": "volume cairan", "measure": "volume", "part": "cairan", "value": 100, "unit": "ml", "status": "verified", "source": "URL"}]}
Posisi irisan: "at" 0..1 dari bawah, atau "offset" berupa jarak dari bawah dalam satuan target. "part" membatasi pengukuran ke satu objek di dalam GLB/OBJ.
Kode keluar: 0 lulus, 1 ada yang gagal, 2 input salah.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from r3dlib import cli, evidence, meshes
from r3dlib.cli import UsageError

LENGTH = {"mm": 1e-3, "cm": 1e-2, "m": 1.0, "in": 0.0254}
VOLUME = {"ml": 1e-6, "cm3": 1e-6, "l": 1e-3, "m3": 1.0, "mm3": 1e-9}
AXES = {"x": 0, "y": 1, "z": 2}
STATUSES = ("verified", "estimated", "assumed")


def need(t, key, options=None):
    v = t.get(key)
    if v is None or (options is not None and v not in options):
        raise UsageError(f"target '{t.get('name', '?')}': {key} harus " + (f"salah satu dari {', '.join(options)}" if options else "diisi"))
    return v


def measure(mesh, t, unit):
    kind = need(t, "measure", ("size", "section", "ratio", "volume"))
    m = mesh.part(t["part"]) if t.get("part") else mesh
    if kind == "volume":
        return abs(meshes.volume(m)), VOLUME[need({"unit": "ml", **t}, "unit", VOLUME)]
    if kind == "ratio":
        a, b = (AXES[need({"name": t.get("name"), "axes": x}, "axes", AXES)] for x in need(t, "axes"))
        return float(m.dimensions[a] / m.dimensions[b]), 1.0
    axis = AXES[need(t, "axis", AXES)]
    scale = LENGTH[need({"unit": unit, **t}, "unit", LENGTH)]
    if kind == "size":
        return float(m.dimensions[axis]), scale
    lo, hi = m.bounds
    if "offset" in t:
        place = lo[axis] + float(t["offset"]) * scale
    elif 0 <= float(t.get("at", -1)) <= 1:
        place = lo[axis] + float(t["at"]) * (hi[axis] - lo[axis])
    else:
        raise UsageError(f"target '{t.get('name', '?')}': isi \"at\" (0..1 dari bawah) atau \"offset\" (jarak dari bawah dalam satuan target)")
    s = meshes.section(m, axis, float(place))
    return s["extent"][s["axes"].index(AXES[need(t, "extent", AXES)])], scale


def check_targets(mesh, path, tolerance, loose):
    try:
        spec = json.loads(Path(path).read_text(encoding="utf-8"))
        targets = spec["targets"]
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise UsageError(f"{Path(path).name}: isi target tidak valid ({type(exc).__name__}: {exc})") from exc
    rows, results, failed, factors = [], [], [], []
    for t in targets:
        status = need({"status": "estimated", **t}, "status", STATUSES)
        value = float(need(t, "value"))
        got, scale = measure(mesh, t, spec.get("unit", "mm"))
        got /= scale
        err = (got - value) / value
        limit = t.get("tolerance", tolerance if status == "verified" else loose)
        ok = abs(err) <= limit
        unit = "" if t["measure"] == "ratio" else t.get("unit", "ml" if t["measure"] == "volume" else spec.get("unit", "mm"))
        rows.append([t["name"], f"{value:g} {unit}", f"{got:.4g} {unit}", f"{err:+.2%}", status, "lulus" if ok else "GAGAL"])
        results.append({"name": t["name"], "measure": t["measure"], "target": value, "measured": got, "unit": unit, "status": status,
                        "source": t.get("source", ""), "relative_error": abs(err)})
        if not ok:
            failed.append(f"{t['name']} meleset {err:+.1%} (batas {limit:.0%})")
            if t["measure"] in ("size", "section"):
                factors.append(got / value)
    if factors and len(factors) == sum(t["measure"] in ("size", "section") for t in targets):
        f = float(np.median(factors))
        for k, text in ((1000, "mesh dalam mm tetapi dibaca sebagai meter"), (0.001, "mesh 1000x terlalu kecil"), (100, "mesh dalam cm"),
                        (10, "mesh 10x terlalu besar"), (0.1, "mesh 10x terlalu kecil"), (0.01, "mesh 100x terlalu kecil"), (39.37, "mesh dalam inci")):
            if abs(f / k - 1) < 0.15:
                failed.append(f"kemungkinan salah satuan: {text}. Perbaiki skala, atau pakai --mesh-unit")
    return rows, results, failed


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mesh", help="GLB, GLTF, OBJ, STL, atau PLY tanpa kompresi")
    p.add_argument("--targets", help="JSON ukuran acuan")
    p.add_argument("--reference", help="mesh acuan (scan atau CAD) untuk jarak permukaan")
    p.add_argument("--align", choices=["none", "center", "icp"], default="none")
    p.add_argument("--samples", type=int, default=12000)
    p.add_argument("--part", help="periksa satu bagian saja")
    p.add_argument("--mesh-unit", choices=LENGTH, default="m", help="satuan koordinat di file (bawaan meter, seperti glTF)")
    p.add_argument("--up", choices=["auto", "y", "z"], default="auto")
    p.add_argument("--tolerance", type=float, default=0.01, help="batas error ukuran verified (0.01 = 1%%)")
    p.add_argument("--loose-tolerance", type=float, default=0.05, help="batas error ukuran estimated/assumed")
    p.add_argument("--allow-open", action="store_true", help="terima permukaan terbuka (kain, dekal, lantai)")
    p.add_argument("--evidence", help="simpan hasil sebagai bukti untuk quality-check.py")
    a = p.parse_args()

    def read(path):
        m = meshes.z_up(meshes.load(path), a.up)
        m.vertices = m.vertices * LENGTH[a.mesh_unit]
        return m

    mesh = read(a.mesh)
    whole = mesh
    if a.part:
        mesh = mesh.part(a.part)
    size, topo = mesh.dimensions, meshes.topology(mesh)
    print(f"{Path(a.mesh).name}: {topo['faces']:,} segitiga, {topo['components']} komponen, "
          f"ukuran {size[0] * 1000:.2f} x {size[1] * 1000:.2f} x {size[2] * 1000:.2f} mm (X x Y x Z)")
    if len(whole.parts) > 1:
        print("Bagian: " + ", ".join(n for n, _, _ in whole.parts))
    failed, where = [], f" di bagian {', '.join(topo['problem_parts'])}" if topo["problem_parts"] else ""
    if topo["boundary_edges"] and not a.allow_open:
        failed.append(f"mesh terbuka: {topo['boundary_edges']} tepi tanpa pasangan{where} (pakai --allow-open bila memang disengaja)")
    if topo["non_manifold_edges"]:
        failed.append(f"{topo['non_manifold_edges']} tepi dipakai lebih dari dua permukaan{where}")
    if topo["inconsistent_edges"]:
        failed.append(f"{topo['inconsistent_edges']} tepi dengan arah normal yang bertentangan{where}")
    if topo["watertight"] and topo["inverted"]:
        failed.append(f"normal menghadap ke dalam{where}")
    for key, text in (("degenerate_faces", "segitiga tanpa luas"), ("duplicate_faces", "segitiga ganda")):
        if topo[key]:
            print(f"Peringatan: {topo[key]} {text}")
    m = {"dimensions": [], "watertight": topo["watertight"], "topology": topo, "size_mm": (size * 1000).tolist(),
         "surface_area_cm2": meshes.area(mesh) * 1e4, "volume_ml": abs(meshes.volume(mesh)) * 1e6 if topo["watertight"] else None}
    if m["volume_ml"] is not None:
        print(f"Volume {m['volume_ml']:.2f} ml, luas permukaan {m['surface_area_cm2']:.1f} cm2")
    uv = meshes.uv_report(mesh)
    m["uv"] = uv
    if uv:
        print(f"UV: regangan rata-rata {uv['stretch_mean']:.2f} (p95 {uv['stretch_p95']:.2f}), variasi kerapatan {uv['density_variation']:.0%}, "
              f"tumpang tindih {uv['overlap_fraction']:.1%}")
    if a.targets:
        rows, results, bad = check_targets(mesh, a.targets, a.tolerance, a.loose_tolerance)
        print("\n" + cli.table(rows, ["Ukuran", "Target", "Hasil", "Selisih", "Status acuan", "Nilai"]))
        failed += bad
        m["dimensions"] = [r for r in results if r["measure"] != "volume"]
        vol = [r["relative_error"] for r in results if r["measure"] == "volume" and r["status"] == "verified"]
        if vol:
            m["volume_relative_error"] = float(np.mean(vol))
        m["volumes"] = [r for r in results if r["measure"] == "volume"]
    if a.reference:
        d = meshes.surface_distance(mesh, read(a.reference), a.samples, align=a.align)
        m.update(surface_mean=d["mean"], surface_mean_relative=d["mean_relative"], surface=d)
        print(f"\nJarak permukaan: rata-rata {d['mean'] * 1000:.3f} mm, p95 {d['p95'] * 1000:.3f} mm, maks {d['max'] * 1000:.3f} mm "
              f"({d['mean_relative']:.2%} diagonal, penyelarasan {a.align})")
    if a.evidence:
        inputs = [a.mesh] + [x for x in (a.targets, a.reference) if x]
        evidence.write(a.evidence, "geometry-validation", "geometry", m, inputs, {"part": a.part})
        print(f"Bukti: {a.evidence}")
    print("\n" + ("LULUS" if not failed else "GAGAL\n" + "\n".join(f"- {x}" for x in failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    cli.run(main)
