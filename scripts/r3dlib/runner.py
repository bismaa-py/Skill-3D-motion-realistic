"""Menjalankan Blender tanpa menghabiskan memori mesin, dan melanjutkan render yang terputus."""
from __future__ import annotations

import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

from . import environment, video

STOP_GB = 0.35  # di bawah ini Windows mulai menutup program sembarang, termasuk render yang sedang berjalan
CHATTER = re.compile(r"\s*$|Blender (\d|quit)|Fra:|Saved:|Time:|Read prefs|Info: |\d\d:\d\d\.\d{3}\s+\S+\s+\|(?!.*(ERROR|FATAL))")


class NoMemory(RuntimeError):
    """RAM bebas tidak cukup untuk merender dengan aman."""


def free_gb():
    return environment.memory()["free_gb"] or float("inf")


def launch(command, cwd=None, log=None, need=1.6, wait=900.0, poll=1.0, free=free_gb, say=print):
    """Menjalankan perintah dengan prioritas rendah. Hasil: kode keluar, atau None bila dihentikan karena RAM hampir habis."""
    limit = time.monotonic() + wait
    if free() < need:
        say(f"Menunggu RAM: bebas {free():.2f} GB, butuh {need:g} GB")
    while free() < need:
        if time.monotonic() > limit:
            raise NoMemory(f"RAM bebas hanya {free():.2f} GB, butuh {need:g} GB. Tutup program lain, atau turunkan resolusi dan tekstur adegan")
        time.sleep(min(poll * 5, wait))
    quiet = {"creationflags": subprocess.BELOW_NORMAL_PRIORITY_CLASS} if os.name == "nt" else {"preexec_fn": lambda: os.nice(10)}
    with tempfile.TemporaryDirectory() as t:
        path = Path(log or Path(t) / "blender.log")
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as out, open(path, encoding="utf-8", errors="replace") as text:
            p = subprocess.Popen(command, cwd=cwd, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **quiet)
            tail = ""

            def tell(last=False):
                nonlocal tail
                *lines, tail = (tail + text.read()).split("\n")
                for line in lines + ([tail] if last else []):
                    if not CHATTER.match(line):
                        say(line.rstrip())
            try:
                while p.poll() is None:
                    if free() < STOP_GB:
                        say(f"Dihentikan: RAM bebas tinggal {free():.2f} GB")
                        return None
                    try:
                        p.wait(poll)
                    except subprocess.TimeoutExpired:
                        tell()
                tell(True)
                return p.returncode
            finally:
                if p.poll() is None:
                    p.kill()
                    p.wait()


def frames(run, folder, first, last, size=24, say=print):
    """Merender frame per kelompok lewat run(awal, akhir) sampai lengkap. Hasil: 0, atau kode galat bila sebuah kelompok tidak maju."""
    folder = Path(folder)
    name = lambda n: folder / f"f_{n:04d}.png"

    def missing():
        there = [name(n) for n in range(first, last + 1) if name(n).is_file()]
        for p in video.unreadable(there):
            say(f"{p.name} terpotong, dibuat ulang")
            p.unlink()
        return [n for n in range(first, last + 1) if not name(n).is_file()]

    left, idle, spent, made = missing(), 0, 0.0, 0
    while left:
        end = [n for n in left if n < left[0] + size][-1]
        t = time.monotonic()
        code = run(left[0], end)
        now = missing()
        done = len(left) - len(now)
        spent, made = spent + time.monotonic() - t, made + done
        if not done:
            idle += 1
            if code is not None or idle == 3:
                if code is None:
                    raise NoMemory("RAM habis tiga kali sebelum satu frame pun selesai. Tutup program lain, atau kecilkan tekstur dan geometry adegan")
                say(f"Frame {left[0]} sampai {end} tidak terbentuk, render dihentikan")
                return code or 1
        else:
            idle = 0
            pace = spent / made
            say(f"{last - first + 1 - len(now)} dari {last - first + 1} frame selesai, {pace:.1f} dtk per frame" + (f", sisa sekitar {len(now) * pace / 60:.0f} menit" if now else ""))
        left = now
    return 0
