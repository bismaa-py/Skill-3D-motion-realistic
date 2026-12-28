"""Halaman PDF menjadi gambar. Angka di gambar teknik sering berupa garis, jadi tidak ikut terbaca sebagai teks."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

from PIL import Image

from .cli import UsageError

SCRIPT = Path(__file__).with_name("pdf-pages.ps1")
WHOLE = 20  # sampai sebanyak ini, semua halaman digambar tanpa perlu memilih


def is_pdf(head):
    return b"%PDF-" in head[:1024]


def _numbers(spec):
    out = []
    for part in spec:
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", part)
        first, last = (int(m[1]), int(m[2] or m[1])) if m else (0, 0)
        if not 1 <= first <= last or last - first >= 500:
            raise UsageError(f"nomor halaman tidak dikenal: {part}. Contoh: --pages 2 5-8")
        out += range(first, last + 1)
    return sorted(set(out))


def _windows(pdf, out, numbers, width):
    """Jumlah halaman PDF. Halaman yang diminta digambar ke folder out."""
    p = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT),
                        "-Pdf", str(pdf), "-Out", str(out), "-Pages", ",".join(map(str, numbers)), "-Width", str(width)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    count = re.match(r"\s*(\d+)", p.stdout)
    if p.returncode or not count:
        what = {3: f"{pdf.name} tidak bisa dibuka. Filenya rusak, terpotong, atau dikunci kata sandi",
                4: f"halaman {pdf.name} gagal digambar ke {out}"}.get(p.returncode, "perender PDF bawaan Windows tidak bisa dijalankan")
        raise UsageError(f"{what} (Windows: {p.stderr.strip()[:300] or 'tanpa penjelasan'})")
    return int(count[1])


def render(pdf, out, spec=(), width=2000):
    """Menggambar halaman terpilih menjadi out/page-NN.png dengan lebar tepat `width` piksel."""
    pdf, out, numbers = Path(pdf), Path(out), _numbers(spec)
    if not pdf.is_file():
        raise UsageError(f"file tidak ditemukan: {pdf}")
    with open(pdf, "rb") as fh:
        if not is_pdf(fh.read(1024)):
            raise UsageError(f"{pdf.name} bukan PDF. Situsnya mungkin mengirim halaman web sebagai gantinya")
    if not 200 <= width <= 6000:
        raise UsageError("lebar gambar harus 200 sampai 6000 piksel")
    if sys.platform != "win32":
        raise UsageError("perintah ini memakai perender bawaan Windows. Di macOS atau Linux pasang poppler, lalu buka PDF-nya langsung")
    draw = lambda chosen: _windows(pdf.resolve(), out.resolve(), chosen, width)
    count = draw(numbers)
    if not numbers:
        if count > WHOLE:
            raise UsageError(f"{pdf.name} berisi {count} halaman. Pilih yang diperlukan, misalnya --pages 2 5-8")
        numbers = list(range(1, count + 1))
        draw(numbers)
    if numbers[-1] > count:
        raise UsageError(f"{pdf.name} hanya berisi {count} halaman")
    files = [out / f"page-{n:02d}.png" for n in numbers]
    for f in files:
        with Image.open(f) as img:
            if img.width == width:
                continue
            exact = img.convert("RGB").resize((width, round(img.height * width / img.width)), Image.LANCZOS)
        exact.save(f)  # layar berskala 125% membuat gambarnya 1,25 kali lebih besar daripada yang diminta
    return files
