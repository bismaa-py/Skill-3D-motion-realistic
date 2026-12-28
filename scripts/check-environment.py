#!/usr/bin/env python3
"""Memeriksa tools dan sumber daya mesin sebelum teknologi dipilih.

Contoh:
  python check-environment.py                      ringkasan lengkap, termasuk perangkat render Blender
  python check-environment.py --quick --json env.json
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from r3dlib import cli, environment


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--project", default=".", help="folder proyek, untuk mengecek ruang disk")
    p.add_argument("--quick", action="store_true", help="lewati pemeriksaan perangkat render (tidak membuka Blender)")
    p.add_argument("--json", help="simpan hasil lengkap ke file JSON")
    a = p.parse_args()
    r = environment.report(a.project, a.quick)
    if a.json:
        cli.save_json(a.json, r)
    rows = [[t, r[t]["version"] or ("ada" if r[t]["found"] else "TIDAK ADA"), r[t]["path"] or "-"]
            for t in ("blender", "ffmpeg", "node", "browser")]
    print(cli.table(rows, ["Tool", "Versi", "Lokasi"]))
    mods = r["python"]["modules"]
    print(f"\nOS      {r['os']}   Python {r['python']['version']}")
    print("Modul   " + ", ".join(f"{k} {v or '(tidak ada)'}" for k, v in mods.items()))
    for g in r["gpu"]:
        print(f"GPU     {g['name']}, VRAM {g['vram_gb']} GB (bebas {g['vram_free_gb']} GB)")
    for kind, names in (r["blender"].get("devices") or {}).items():
        if names:
            print(f"Cycles  {kind}: {', '.join(names)}")
    print(f"RAM     bebas {r['memory']['free_gb']} dari {r['memory']['total_gb']} GB   Disk bebas {r['disk']['free_gb']} GB")
    if r["advice"]:
        print("\nPerlu diperhatikan:\n" + "\n".join(f"- {x}" for x in r["advice"]))


if __name__ == "__main__":
    cli.run(main)
