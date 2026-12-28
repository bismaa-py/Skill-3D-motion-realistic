#!/usr/bin/env python3
"""Memeriksa peta PBR sebelum dipakai, dan membersihkan cahaya dari foto permukaan.

  python texture-check.py check model.glb                      semua tekstur di dalam GLB
  python texture-check.py check kayu_albedo.png kayu_roughness.png --tile
  python texture-check.py flatten foto.jpg albedo.png          membuang cahaya dan bayangan yang lebar

"gagal" berarti pasti salah. "periksa" berarti ada petunjuk yang harus dilihat dengan mata.
Kode keluar: 0 tidak ada yang gagal, 1 ada yang gagal, 2 input salah.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from r3dlib import cli, imaging, textures
from r3dlib.cli import UsageError


def check(a):
    rows, table = [], []
    for f in a.files:
        found = textures.from_file(f, a.role)
        if not found:
            print(f"{f}: tidak ada tekstur di dalamnya")
        for name, role, img, size, metal in found:
            facts, notes = textures.check(role, img, tile=a.tile, metal=metal, size=size)
            rows.append({"file": str(f), "name": name, "role": role, **facts, "notes": [n._asdict() for n in notes]})
            table.append((name, role, f"{size[0]}x{size[1]}", f"{facts['gpu_mb']:.1f} MB", notes[0].level if notes else "ok"))
    if table:
        print(cli.table(table, ("Tekstur", "Peran", "Ukuran", "Memori GPU", "Hasil")))
        for r in rows:
            for n in r["notes"]:
                print(f"- {r['name']} {r['role']} [{n['level']}]: {n['text']}")
        print(f"Memori GPU seluruhnya, belum dikompresi: {sum(r['gpu_mb'] for r in rows):.1f} MB")
    if a.json:
        cli.save_json(a.json, {"tool": "texture-check", "textures": rows})
    return int(any(n["level"] == "gagal" for r in rows for n in r["notes"]))


def flatten(a):
    if a.out.resolve() == a.image.resolve():
        raise UsageError("hasilnya harus file lain, supaya foto aslinya tidak hilang")
    if not 0.02 <= a.size <= 0.5:
        raise UsageError("--size harus antara 0,02 dan 0,5")
    img = imaging.load(a.image)
    out = textures.flatten(img, a.size)
    before, after = (textures.check("base_color", x)[0]["light_stops"] for x in (img, out))
    print(f"{imaging.save(a.out, out)}: perubahan terang yang lebar {before:.2f} stop menjadi {after:.2f} stop")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    c = sub.add_parser("check", help="memeriksa peta tekstur atau GLB")
    c.add_argument("files", nargs="+", type=Path)
    c.add_argument("--role", choices=list(textures.ROLES), help="peran peta bila tidak terbaca dari nama filenya")
    c.add_argument("--tile", action="store_true", help="tekstur ini diulang, jadi tepinya harus menyambung")
    c.add_argument("--json", type=Path)
    c.set_defaults(run=check)
    f = sub.add_parser("flatten", help="membuang cahaya dan bayangan lebar dari foto permukaan")
    f.add_argument("image", type=Path)
    f.add_argument("out", type=Path)
    f.add_argument("--size", type=float, default=0.12, help="lebar perubahan cahaya yang dibuang, relatif terhadap sisi pendek (bawaan 0,12)")
    f.set_defaults(run=flatten)
    a = p.parse_args()
    return a.run(a)


if __name__ == "__main__":
    cli.run(main)
