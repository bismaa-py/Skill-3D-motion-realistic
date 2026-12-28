#!/usr/bin/env python3
"""Menjalankan semua test script skill secara paralel, satu proses per kelas test.

  python tests/run.py            semua
  python tests/run.py camera web hanya modul atau kelas yang namanya memuat 'camera' atau 'web'

Test Blender dan web memakan waktu lebih lama. R3D_WEB_MODULES mengaktifkan test yang membangun kedua template web.
"""
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(target, limit=240):
    t = time.perf_counter()
    try:
        p = subprocess.run([sys.executable, "-W", "error::ResourceWarning", "-m", "unittest", target], cwd=HERE,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=limit)
    except subprocess.TimeoutExpired:
        return target, 0, 1, time.perf_counter() - t, f"dihentikan karena belum selesai setelah {limit:g} dtk"
    m = re.search(r"Ran (\d+) tests?", p.stderr)
    return target, int(m.group(1)) if m else 0, p.returncode, time.perf_counter() - t, p.stderr


def main():
    want = [w.lower() for w in sys.argv[1:]] or [""]
    targets = [f"{f.stem}.{c}" for f in sorted(HERE.glob("test_*.py"))
               for c in re.findall(r"^class (\w+)\((?!SimpleHTTP)", f.read_text(encoding="utf-8"), re.M)]
    if unknown := [w for w in want if not any(w in t.lower() for t in targets)]:
        print(f"Tidak ada test yang namanya memuat: {', '.join(unknown)}")
        return 2
    targets = [t for t in targets if any(w in t.lower() for w in want)]
    start = time.perf_counter()
    heavy = [t for t in targets if t.startswith(("test_blender", "test_examples"))]  # Blender satu per satu, supaya RAM dan GPU tidak berebut
    with ThreadPoolExecutor(5) as pool, ThreadPoolExecutor(1) as blender:
        jobs = blender.map(run, heavy), pool.map(run, [t for t in targets if t not in heavy])
        results = [r for job in jobs for r in job]
    total = failed = 0
    for target, n, code, sec, err in sorted(results, key=lambda r: -r[3]):
        if n == 0 and code in (0, 5):  # kelas dasar tanpa test
            continue
        total += n
        if code:
            failed += 1
            print(f"GAGAL {target}\n{err}")
        else:
            print(f"ok    {target:<44} {n:>2} test {sec:5.1f} dtk")
    print(f"\n{total} test, {failed} kelas gagal, {time.perf_counter() - start:.1f} dtk")
    return 1 if failed or not total else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
