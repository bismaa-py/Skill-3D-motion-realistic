#!/usr/bin/env python3
"""Menjalankan script Blender dengan aman: Blender dicari sendiri, RAM dijaga, dan render yang terputus dilanjutkan.

  python run-blender.py adegan.py -- --shot hero
  python run-blender.py adegan.py --frames 1 144 -- --shot frames --samples 96

Semua yang ada setelah -- diteruskan ke script. Dengan --frames, script dipanggil per kelompok dengan tambahan --start dan --end,
dan harus menulis f_0001.png dan seterusnya ke --folder (render_frames() di r3d_blender.py sudah begitu). Frame yang sudah ada
dilewati, dan frame yang terpotong dibuat ulang.
Kode keluar: 0 selesai, 1 script gagal atau ada frame rusak, 2 pemakaian salah, 3 RAM tidak cukup.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from r3dlib import cli, environment, runner, video
from r3dlib.cli import UsageError


def main():
    own, _, rest = sys.argv[1:], None, []
    if "--" in own:
        i = own.index("--")
        own, rest = own[:i], own[i + 1:]
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("script", type=Path)
    p.add_argument("--frames", nargs=2, type=int, metavar=("AWAL", "AKHIR"), help="render urutan frame per kelompok")
    p.add_argument("--batch", type=int, default=24, help="jumlah frame per kelompok; memori dilepas di antaranya")
    p.add_argument("--folder", type=Path, default=Path("render/frames"), help="tempat frame ditulis")
    p.add_argument("--need-gb", type=float, default=1.6, help="RAM bebas minimal sebelum Blender dijalankan")
    p.add_argument("--wait", type=float, default=15, help="berapa menit menunggu RAM longgar")
    p.add_argument("--log", type=Path, help="simpan log lengkap Blender")
    a = p.parse_args(own)
    if not a.script.is_file():
        raise UsageError(f"{a.script} tidak ditemukan")
    blender = environment.find("blender")
    if not blender:
        raise UsageError("Blender tidak ditemukan. Pasang dari blender.org, atau isi variabel R3D_BLENDER")

    def run(*extra):
        command = [blender, "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(a.script), "--", *rest, *map(str, extra)]
        return runner.launch(command, log=a.log, need=a.need_gb, wait=a.wait * 60)

    try:
        if not a.frames:
            code = run()
            return 3 if code is None else code
        first, last = a.frames
        if not 0 <= first <= last or a.batch < 1:
            raise UsageError("--frames harus AWAL <= AKHIR, dan --batch minimal 1")
        code = runner.frames(lambda s, e: run("--start", s, "--end", e), a.folder, first, last, a.batch)
        if code:
            return 1
    except runner.NoMemory as exc:
        print(f"Galat: {exc}", file=sys.stderr)
        return 3
    files = [a.folder / f"f_{n:04d}.png" for n in range(first, last + 1)]
    bad = video.check_frames(files)
    print("\n".join(f"- {n}: {why}" for n, why in bad) or f"{len(files)} frame lengkap, semua terbaca dan berukuran sama: {a.folder}")
    return 1 if bad else 0


if __name__ == "__main__":
    cli.run(main)
