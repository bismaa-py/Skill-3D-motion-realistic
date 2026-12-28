"""Menemukan Blender, FFmpeg, Node, browser, dan sumber daya mesin. Tidak ada yang diasumsikan tersedia."""
from __future__ import annotations

import ctypes
import glob
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

HOME = Path.home()


def _env(name, default=""):
    return os.environ.get(name, default)


def _windows(*patterns):
    return [os.path.expandvars(p) for p in patterns]


_PLACES = {
    "blender": {
        "win32": _windows(r"%ProgramFiles%\Blender Foundation\Blender*\blender.exe",
                          r"%ProgramFiles(x86)%\Steam\steamapps\common\Blender\blender.exe",
                          r"%LOCALAPPDATA%\Programs\Blender*\blender.exe", r"C:\blender*\blender.exe"),
        "darwin": ["/Applications/Blender*.app/Contents/MacOS/Blender", f"{HOME}/Applications/Blender*.app/Contents/MacOS/Blender"],
        "linux": ["/usr/bin/blender", "/usr/local/bin/blender", "/snap/bin/blender", "/opt/blender*/blender", f"{HOME}/blender*/blender"]},
    "ffmpeg": {
        "win32": _windows(r"%LOCALAPPDATA%\Microsoft\WinGet\Links\ffmpeg.exe",
                          r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\*FFmpeg*\*\bin\ffmpeg.exe",
                          r"%ProgramFiles%\ffmpeg*\bin\ffmpeg.exe", r"C:\ffmpeg*\bin\ffmpeg.exe",
                          r"%USERPROFILE%\scoop\shims\ffmpeg.exe", r"%ProgramData%\chocolatey\bin\ffmpeg.exe"),
        "darwin": ["/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"], "linux": ["/usr/bin/ffmpeg", "/usr/local/bin/ffmpeg"]},
    "node": {"win32": _windows(r"%ProgramFiles%\nodejs\node.exe"), "darwin": ["/opt/homebrew/bin/node", "/usr/local/bin/node"],
             "linux": ["/usr/bin/node", "/usr/local/bin/node"]},
    "browser": {
        "win32": _windows(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe", r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
                          r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe", r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
                          r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
        "darwin": ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"],
        "linux": ["/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser", "/snap/bin/chromium"]},
}
_NAMES = {"blender": ["blender"], "ffmpeg": ["ffmpeg"], "node": ["node"], "browser": ["google-chrome", "chromium", "chrome"]}


def _version_key(path):
    return [int(n) for n in re.findall(r"\d+", Path(path).parent.name)]


def find(tool):
    """Lokasi program: variabel R3D_<NAMA>, lalu PATH, lalu lokasi pemasangan umum (versi terbaru dulu)."""
    forced = _env(f"R3D_{tool.upper()}")
    if forced:
        return forced if Path(forced).is_file() else None
    for name in _NAMES[tool]:
        hit = shutil.which(name)
        if hit:
            return hit
    for pattern in _PLACES[tool].get("linux" if sys.platform.startswith("linux") else sys.platform, []):
        hits = sorted((p for p in glob.glob(pattern) if Path(p).is_file()), key=_version_key, reverse=True)
        if hits:
            return hits[0]
    return None


def ffprobe():
    f = find("ffmpeg")
    if not f:
        return None
    p = Path(f).with_name("ffprobe" + Path(f).suffix)
    return str(p) if p.is_file() else shutil.which("ffprobe")


def _run(cmd, timeout=30):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        return p.stdout + p.stderr
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _match(pattern, text):
    m = re.search(pattern, text)
    return m.group(1) if m else None


def memory():
    if os.name == "nt":
        class Status(ctypes.Structure):
            _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in (
                "total", "free", "page_total", "page_free", "virt_total", "virt_free", "ext")]
        s = Status()
        s.size = ctypes.sizeof(s)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
        return {"total_gb": round(s.total / 2 ** 30, 1), "free_gb": round(s.free / 2 ** 30, 2)}
    if Path("/proc/meminfo").exists():
        t = Path("/proc/meminfo").read_text()
        kb = lambda k: int(_match(rf"{k}:\s+(\d+)", t) or 0) / 2 ** 20
        return {"total_gb": round(kb("MemTotal"), 1), "free_gb": round(kb("MemAvailable"), 2)}
    total = _run(["sysctl", "-n", "hw.memsize"]).strip()
    return {"total_gb": round(int(total) / 2 ** 30, 1) if total.isdigit() else None, "free_gb": None}


def gpu():
    out = _run(["nvidia-smi", "--query-gpu=name,memory.total,memory.free,driver_version", "--format=csv,noheader,nounits"], 15)
    cards = []
    for line in out.splitlines():
        c = [x.strip() for x in line.split(",")]
        if len(c) == 4 and c[1].isdigit():
            cards.append({"name": c[0], "vram_gb": round(int(c[1]) / 1024, 1), "vram_free_gb": round(int(c[2]) / 1024, 1), "driver": c[3]})
    return cards


_PROBE = ("import bpy,json;p=bpy.context.preferences.addons['cycles'].preferences;"
          "print('R3D'+json.dumps({t:[d.name for d in p.get_devices_for_type(t) if d.type==t] "
          "for t in ('OPTIX','CUDA','HIP','ONEAPI','METAL') if t in [i[0] for i in p.get_device_types(bpy.context)]}))")


def report(project=".", quick=False):
    r = {"os": f"{platform.system()} {platform.release()}", "python": {"version": platform.python_version(), "modules": {}}}
    for mod in ("numpy", "PIL", "scipy", "torch", "lpips"):
        try:
            r["python"]["modules"][mod] = __import__(mod).__version__
        except Exception:  # paket opsional: cukup dicatat tidak ada
            r["python"]["modules"][mod] = None
    flags = {"blender": "--version", "ffmpeg": "-version", "node": "--version"}
    for tool in ("blender", "ffmpeg", "node", "browser"):
        path = find(tool)
        r[tool] = {"found": bool(path), "path": path, "version": None}
        if path and tool in flags:
            r[tool]["version"] = _match(r"(\d+\.\d+(?:\.\d+)?)", _run([path, flags[tool]]))
    r["gpu"], r["memory"] = gpu(), memory()
    r["disk"] = {"free_gb": round(shutil.disk_usage(project).free / 2 ** 30, 1), "path": str(Path(project).resolve())}
    if r["blender"]["found"] and not quick:
        out = _run([r["blender"]["path"], "-b", "--factory-startup", "--python-expr", _PROBE], 90)
        line = _match(r"R3D(\{.*\})", out)
        r["blender"]["devices"] = json.loads(line) if line else None
    r["advice"] = advise(r)
    return r


def advise(r):
    """Saran yang diturunkan dari hasil pemeriksaan, bukan angka performa."""
    out = []
    v = r["blender"]["version"]
    if not r["blender"]["found"]:
        out.append("Blender tidak ditemukan: jalur offline tidak tersedia. Pasang dari blender.org atau isi R3D_BLENDER.")
    elif v and int(v.split(".")[0]) < 5:
        out.append(f"Blender {v}: template diuji di 5.2, periksa perbedaan API sebelum memakainya.")
    if not r["ffmpeg"]["found"]:
        out.append("FFmpeg tidak ditemukan: ekstraksi frame dan encode video tidak tersedia.")
    if not r["browser"]["found"] or not r["node"]["found"]:
        out.append("Node atau Chrome/Edge tidak ditemukan: capture-web.mjs tidak bisa dijalankan.")
    vram = max((g["vram_gb"] for g in r["gpu"]), default=0)
    if vram and vram <= 8:
        out.append(f"VRAM {vram:g} GB: tekstur 2K sebagai dasar, 4K hanya untuk objek utama, hindari adegan di atas sekitar 5 juta segitiga.")
    elif not vram:
        out.append("GPU NVIDIA tidak terdeteksi: periksa perangkat HIP/oneAPI/Metal di Blender, atau render dengan CPU.")
    free = r["memory"]["free_gb"]
    if free is not None and free < 6:
        out.append(f"RAM bebas {free:g} GB: jalankan satu proses Blender pada satu waktu.")
    if r["disk"]["free_gb"] < 10:
        out.append(f"Disk bebas {r['disk']['free_gb']:g} GB: render frame ke PNG, bukan EXR, dan hapus frame setelah video jadi.")
    if not r["python"]["modules"]["lpips"]:
        out.append("LPIPS tidak terpasang: kemiripan perseptual akan dilaporkan unverified.")
    return out
