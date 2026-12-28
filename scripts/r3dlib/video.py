"""Membaca urutan frame dari folder atau video (lewat FFmpeg)."""
from __future__ import annotations

import json
import re
import subprocess
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from . import environment
from . import imaging as im
from .cli import UsageError

IMAGES = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"}


def natural(path):
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", Path(path).name)]


def frame_files(folder):
    files = sorted((p for p in Path(folder).iterdir() if p.suffix.lower() in IMAGES), key=natural)
    if not files:
        raise UsageError(f"tidak ada gambar di folder {folder}")
    return files


def _decode(path):
    """(ukuran, terang rata-rata) sebuah gambar, atau None bila filenya terpotong."""
    try:
        with Image.open(path) as img:
            img.load()
            return img.size, float(np.asarray(img.convert("L").reduce(max(min(img.size) // 64, 1)), float).mean() / 255)
    except (OSError, SyntaxError, ValueError):
        return None


def unreadable(files):
    with ThreadPoolExecutor(4) as pool:
        return [f for f, hit in zip(files, pool.map(_decode, files)) if hit is None]


def check_frames(files):
    """Frame yang hilang, terpotong, berbeda ukuran, atau berkedip terang/gelap sendirian. Hasil: [(nama, masalah)]."""
    files = [Path(f) for f in files]
    with ThreadPoolExecutor(4) as pool:
        got = dict(zip(files, pool.map(lambda f: _decode(f) if f.is_file() else "hilang", files)))
    out = {f.name: "tidak ada" if v == "hilang" else "terpotong atau rusak" for f, v in got.items() if v in ("hilang", None)}
    good = [(f, *v) for f, v in got.items() if f.name not in out]
    number = lambda f: int(re.findall(r"\d+", f.stem)[-1]) if re.search(r"\d", f.stem) else None
    numbered = {number(f): f for f in files if number(f) is not None}
    if len(numbered) == len(files) > 1:
        like = files[0]
        digits = re.findall(r"\d+", like.stem)[-1]
        head, tail = like.stem.rsplit(digits, 1)
        for n in range(min(numbered), max(numbered) + 1):
            if n not in numbered:
                out[f"{head}{n:0{len(digits)}d}{tail}{like.suffix}"] = "tidak ada"
    sizes = Counter(s for _, s, _ in good)
    for f, size, _ in good:
        if size != sizes.most_common(1)[0][0]:
            out[f.name] = "ukurannya {}x{}, yang lain {}x{}".format(*size, *sizes.most_common(1)[0][0])
    for (_, _, a), (f, _, m), (_, _, b) in zip(good, good[1:], good[2:]):
        if abs(m - (a + b) / 2) > 0.08 > 2 * abs(a - b):
            out.setdefault(f.name, f"lompat terang sendirian ({m:.2f}, tetangganya {(a + b) / 2:.2f})")
    return sorted(out.items(), key=lambda x: natural(x[0]))


def probe(path):
    tool = environment.ffprobe()
    if not tool:
        raise UsageError("FFprobe tidak ditemukan. Pasang FFmpeg atau isi variabel R3D_FFMPEG")
    p = subprocess.run([tool, "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,avg_frame_rate,nb_frames:format=duration", "-of", "json", str(path)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        d = json.loads(p.stdout)
        s = d["streams"][0]
        a, b = s["avg_frame_rate"].split("/")
        return {"width": s["width"], "height": s["height"], "fps": float(a) / float(b), "duration": float(d["format"]["duration"])}
    except (KeyError, IndexError, ValueError, ZeroDivisionError) as exc:
        raise UsageError(f"{Path(path).name}: bukan video yang bisa dibaca. {p.stderr.strip()[:200]}") from exc


def extract(path, out, fps=None, start=None, duration=None, width=None):
    tool = environment.find("ffmpeg")
    if not tool:
        raise UsageError("FFmpeg tidak ditemukan. Pasang FFmpeg atau isi variabel R3D_FFMPEG")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise UsageError(f"folder {out} tidak kosong; pilih folder lain agar frame lama tidak tercampur")
    cmd = [tool, "-v", "error"]
    if start is not None:
        cmd += ["-ss", str(start)]
    cmd += ["-i", str(path)]
    if duration is not None:
        cmd += ["-t", str(duration)]
    # round=up: frame ke-n adalah gambar yang tampil tepat pada detik n/fps. Pembulatan bawaan FFmpeg meleset sampai setengah langkah.
    filters = ([f"fps={fps}:round=up"] if fps else []) + ([f"scale='min({width},iw)':-2"] if width else [])
    if filters:
        cmd += ["-vf", ",".join(filters)]
    p = subprocess.run(cmd + ["-fps_mode", "passthrough" if not fps else "cfr", str(out / "frame_%05d.png")],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode:
        raise UsageError(f"FFmpeg gagal: {p.stderr.strip()[:300]}")
    return frame_files(out)


class Frames:
    """Urutan frame yang dibaca dari disk saat dipakai, supaya rekaman panjang tidak memenuhi memori."""

    def __init__(self, files, max_side):
        self.files, self.max_side = list(files), max_side

    def __len__(self):
        return len(self.files)

    def __getitem__(self, i):
        return im.load(self.files[i], max_side=self.max_side)

    def __iter__(self):
        """Berurutan, dengan beberapa frame berikutnya sudah dibaca paralel."""
        with ThreadPoolExecutor(4) as pool:
            ahead = deque()
            for i in range(len(self)):
                ahead.append(pool.submit(self.__getitem__, i))
                if len(ahead) == 6:
                    yield ahead.popleft().result()
            while ahead:
                yield ahead.popleft().result()


def load_frames(files, max_side=640):
    return Frames(files, max_side)
