#!/usr/bin/env python3
"""Riset referensi: mencari, mengunduh, melihat, mengukur, dan mencatat objek asli sebelum modeling.

Alur biasa:
  python reference-analysis.py init --object "botol parfum persegi 100 ml"
  python reference-analysis.py search "square glass perfume bottle"      -> lihat research/candidates.png
  python reference-analysis.py fetch 1 3 4
  (buka tiap foto di research/references, lalu catat yang benar-benar terlihat)
  python reference-analysis.py tag ref-01 --view front macro --note "dinding kaca tebal di dasar, sekitar 1/6 tinggi"
  python reference-analysis.py dimension "tinggi" 102 mm --status verified --source https://...
  python reference-analysis.py status                                      -> gerbang sebelum modeling
"""
import argparse
import csv
import json
import math
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from r3dlib import cli, documents, evidence, motion, research, video
from r3dlib import imaging as im
from r3dlib.cli import UsageError


def init(a):
    r = research.Research(a.dir)
    r.init(a.object, a.variant)
    print(f"Riset untuk '{r.data['object']}' siap di {r.dir.resolve()}")


def search(a):
    r = research.Research.open(a.dir)
    items, notes = research.search(a.query, a.provider, a.limit, a.commercial)
    for n in notes:
        print(f"Peringatan: {n}", file=sys.stderr)
    if not items:
        raise UsageError("tidak ada hasil. Pakai 1-3 kata bahasa Inggris yang umum (kalimat panjang jarang cocok), atau fetch --url")
    (r.dir / "candidates.json").write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
    print(cli.table([[i, x["title"][:44], f"{x['width']}x{x['height']}", x["license"][:16], x["provider"]] for i, x in enumerate(items, 1)],
                    ["No", "Judul", "Ukuran", "Lisensi", "Sumber"]))
    if not a.no_sheet:
        folder = r.dir / ".thumbs"
        research.clear(folder)
        thumbs = research.thumbnails(items, folder)
        ok = [(p, f"{i}. {items[i - 1]['title']}") for i, p in enumerate(thumbs, 1) if p]
        if ok:
            im.contact_sheet([p for p, _ in ok], [t for _, t in ok], r.dir / "candidates.png", columns=5, cell=300)
            print(f"\nLihat {r.dir / 'candidates.png'}, lalu unduh yang relevan: fetch NOMOR ... (nomor hanya berlaku sampai search berikutnya)")
        research.clear(folder)


def fetch(a):
    r = research.Research.open(a.dir)
    if bool(a.numbers) == bool(a.url):
        raise UsageError("beri nomor hasil search, atau --url, salah satu")
    if a.url:
        jobs = [{"url": a.url, "page": a.page, "title": a.title or Path(a.url.split("?")[0]).stem, "author": a.author, "license": a.license, "provider": "url"}]
    else:
        f = r.dir / "candidates.json"
        if not f.is_file():
            raise UsageError("belum ada hasil pencarian; jalankan search dulu")
        items = json.loads(f.read_text(encoding="utf-8"))
        if any(not 1 <= n <= len(items) for n in a.numbers):
            raise UsageError(f"nomor harus 1 sampai {len(items)}")
        jobs = [items[n - 1] for n in a.numbers]
    failed = 0
    for x in jobs:
        try:
            ref = r.register(research.http(x["url"]), x["title"], url=x["url"], page=x["page"], author=x["author"], license=x["license"], source=x["provider"])
            print(f"{ref['id']}  {ref['width']}x{ref['height']}  {ref['file']}")
        except UsageError as exc:
            failed += 1
            print(f"Gagal: {x['title'][:50]}: {exc}", file=sys.stderr)
    if len(jobs) > failed:
        print("Buka setiap gambar di atas dan periksa isinya, lalu catat dengan: tag ref-NN --view ... --note \"...\"")
    return 2 if failed == len(jobs) else 0


def add(a):
    r = research.Research.open(a.dir)
    ref = r.register(research.copy_local(a.file), a.title or Path(a.file).stem, source=a.source, license=a.license, author=a.author, page=a.page)
    print(f"{ref['id']}  {ref['width']}x{ref['height']}  {ref['file']}")


def pages(a):
    files = documents.render(a.pdf, Path(a.out) if a.out else Path(a.dir) / "documents" / Path(a.pdf).stem, a.pages, a.width)
    print("\n".join(map(str, files)))
    print("Buka gambarnya dan baca angkanya. Untuk memakainya sebagai referensi: add FILE --source \"nama katalog, hal. N\" --page URL")


def tag(a):
    ref = research.Research.open(a.dir).tag(a.id, a.view, a.note)
    print(f"{ref['id']} dicatat: {', '.join(ref['views'])}")


def dimension(a):
    d = research.Research.open(a.dir).dimension(a.name, a.value, a.unit, a.status, a.source, a.note)
    print(f"{d['name']} = {d['value']:g} {d['unit']} ({d['status']})")


def status(a):
    r = research.Research.open(a.dir)
    if a.min < research.MINIMUM and not a.reason:
        raise UsageError(f"minimum di bawah {research.MINIMUM} butuh --reason, misalnya objek langka atau perubahan kecil pada model yang sudah ada")
    problems, missing = r.gate(a.min)
    r.data["gate"] = {"minimum": a.min, "reason": a.reason or "", "passed": not problems}
    r.save()
    dims = {s: sum(d["status"] == s for d in r.data["dimensions"]) for s in research.STATUSES}
    print("Gerbang riset: " + ("LULUS, modeling boleh dimulai" if not problems else "BELUM LULUS, jangan mulai modeling"))
    for x in problems:
        print(f"- {x}")
    print("Ukuran: " + ", ".join(f"{n} {s}" for s, n in dims.items()))
    if missing:
        print("Sudut yang belum ada referensinya: " + ", ".join(missing))
    if not problems and not dims["verified"]:
        print("Catatan: tidak ada ukuran verified, jadi akurasi dimensi nanti hanya bisa dilaporkan sebagai estimated.")
    return 1 if problems else 0


def analyze(a):
    r = research.Research.open(a.dir)
    rows = research.analyse(r)
    print(cli.table([[x["id"], f"{x['width']}x{x['height']}", f"{x['sharpness'] * 1000:.2f}",
                      f"{x['silhouette']['aspect_ratio']:.3f} ({x['silhouette']['confidence']:.2f})" if x["silhouette"] else "-",
                      " ".join(c for c, _ in x["palette"][:3]), x["duplicate_of"] or "-"] for x in rows],
                    ["ID", "Ukuran", "Tajam", "Lebar/tinggi (yakin)", "Warna dominan", "Mirip dengan"]))
    print(f"\nLembar referensi: {r.dir / 'references-sheet.png'}\nRasio siluet hanya bisa dipakai bila angka yakin di atas 0,6.")


def _segment(text):
    try:
        x = [float(v) for v in text.split(",")]
        assert len(x) == 4
        length = math.hypot(x[2] - x[0], x[3] - x[1])
        assert length > 0
        return length
    except (ValueError, AssertionError):
        raise UsageError(f"segmen harus berbentuk x1,y1,x2,y2: {text}") from None


def measure(a):
    r = research.Research.open(a.dir)
    ref = r.find(a.id)
    if "=" not in a.known:
        raise UsageError("--known harus berbentuk x1,y1,x2,y2=PANJANG_MM")
    seg, mm = a.known.rsplit("=", 1)
    known, target = _segment(seg), _segment(a.target)
    try:
        mm = float(mm)
    except ValueError:
        raise UsageError(f"panjang acuan bukan angka: {mm}") from None
    value = target * mm / known
    error = value * math.hypot(math.sqrt(2) / known, math.sqrt(2) / target)
    r.dimension(a.name, round(value, 3), "mm", "estimated", ref["id"], f"diukur dari piksel, ketelitian klik ±{error:.2f} mm")
    print(f"{a.name}: {value:.1f} mm (±{error:.1f} mm dari ketelitian klik)")
    print("Hanya sahih bila kedua segmen berada pada jarak yang sama dari kamera. Untuk selain itu pakai solve-camera.")


def frames(a):
    info = video.probe(a.video)
    out = Path(a.out) if a.out else Path(a.dir) / "frames" / Path(a.video).stem
    files = video.extract(a.video, out, a.fps, a.start, a.duration, a.width)
    pick = [files[round(i * (len(files) - 1) / max(min(24, len(files)) - 1, 1))] for i in range(min(24, len(files)))]
    im.contact_sheet(pick, [p.stem for p in pick], out.parent / f"{out.name}-sheet.png", columns=6, cell=300)
    print(f"{info['width']}x{info['height']}, {info['fps']:.3f} fps, {info['duration']:.2f} dtk -> {len(files)} frame di {out}")
    print(f"Lembar frame: {out.parent / (out.name + '-sheet.png')}")


def track(a):
    src = Path(a.source)
    if not src.exists():
        raise UsageError(f"tidak ditemukan: {src}")
    with tempfile.TemporaryDirectory() as tmp:
        if src.is_dir():
            if not a.fps:
                raise UsageError("folder frame butuh --fps")
            files, fps, inputs = video.frame_files(src), a.fps, None
        else:
            fps, inputs = video.probe(src)["fps"], [src]
            files = video.extract(src, Path(tmp) / "f", width=960)
        inputs = inputs or files
        if a.masks:
            frames = video.load_frames(files, None)
            tr = motion.track_masks((m[..., 3] if m.ndim == 3 and m.shape[2] == 4 else im.luma(m)) > 0.5 for m in frames)
        else:
            frames = video.load_frames(files, 960)
            tr = motion.track(frames, im.load(a.background, max_side=960) if a.background else None, a.threshold)
        height = frames[0].shape[0]
    t = [i / fps for i in range(len(files))]
    # Skala dari lebar objek: tinggi berubah saat objek memampat, lebar median hampir tidak.
    scale = float(im.np.nanmedian(tr["width"])) / a.object_size if a.object_size else None
    h = (height - tr["cy"]) / (scale or 1.0)
    out = Path(a.evidence) if a.evidence else Path(a.dir) / f"{src.stem}-track.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out.with_suffix(".csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["frame", "time_s", *tr, "center_height_" + ("m" if scale else "px")])
        for i in range(len(files)):
            w.writerow([i, f"{t[i]:.5f}", *(f"{tr[k][i]:.3f}" for k in tr), f"{h[i]:.5f}"])
    lost = int(im.np.isnan(tr["cx"]).sum())
    m = {"frames": len(files), "fps": fps, "lost_frames": lost, "pixels_per_meter": scale}
    unit = "m" if scale else "px"
    print(f"{len(files)} frame dilacak pada {fps:g} fps, {lost} frame tanpa objek")
    if not a.no_bounce:
        b = motion.analyse_bounces(t, h)
        m.update(b)
        print(f"Gravitasi {b['gravity']:.2f} {unit}/s^2   Restitusi {', '.join(f'{e:.3f}' for e in b['restitution'])}")
        print(f"Tinggi puncak (kenaikan pusat objek): {', '.join(f'{x:.3f}' for x in b['apex_heights'])} {unit}")
        if not b["ballistic"]:
            print("Peringatan: lintasan di antara pantulan bukan parabola; gerakannya tidak mengikuti gravitasi.")
        if a.gravity:
            if not scale:
                raise UsageError("--gravity butuh --object-size (meter) agar piksel bisa diubah ke meter")
            m["gravity_relative_error"] = abs(b["gravity"] - a.gravity) / a.gravity
            print(f"Selisih gravitasi terhadap {a.gravity:g}: {m['gravity_relative_error']:.1%}")
        if a.rebound:
            lo, hi = a.rebound
            x = b["apex_heights"][0]
            m["target_relative_error"] = 0.0 if lo <= x <= hi else min(abs(x - lo), abs(x - hi)) / ((lo + hi) / 2)
            print(f"Pantulan pertama {x:.3f} {unit}, target {lo:g} sampai {hi:g}: " + ("masuk" if lo <= x <= hi else "DI LUAR RENTANG"))
    evidence.write(out, "reference-analysis track", "motion", m, inputs[:1] + inputs[-1:] if len(inputs) > 1 else inputs, {"source": str(src)})
    print(f"Data: {out} dan {out.with_suffix('.csv').name}")


def main():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--dir", default="research", help="folder riset (bawaan: research)")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def command(name, fn, text):
        s = sub.add_parser(name, parents=[common], help=text, description=text)
        s.set_defaults(fn=fn)
        return s

    s = command("init", init, "membuat struktur riset; file yang sudah ada tidak ditimpa")
    s.add_argument("--object", required=True)
    s.add_argument("--variant", help="model, versi, atau varian yang persis")
    s = command("search", search, "mencari foto berlisensi terbuka (Openverse dan Wikimedia Commons)")
    s.add_argument("query")
    s.add_argument("--provider", choices=["all", "openverse", "commons"], default="all")
    s.add_argument("--limit", type=int, default=20)
    s.add_argument("--commercial", action="store_true", help="hanya lisensi yang mengizinkan pemakaian komersial")
    s.add_argument("--no-sheet", action="store_true", help="jangan buat lembar thumbnail")
    s = command("fetch", fetch, "mengunduh hasil search menurut nomor, atau satu URL gambar")
    s.add_argument("numbers", nargs="*", type=int)
    for x in ("url", "page", "title", "author", "license"):
        s.add_argument(f"--{x}", default="")
    s = command("add", add, "memasukkan file lokal sebagai referensi")
    s.add_argument("file")
    s.add_argument("--source", required=True, help="asal file, misalnya 'foto dari pengguna'")
    for x in ("title", "author", "license", "page"):
        s.add_argument(f"--{x}", default="")
    s = command("pages", pages, "menggambar halaman PDF (katalog, gambar teknik) supaya bisa dilihat")
    s.add_argument("pdf")
    s.add_argument("--pages", nargs="+", default=[], metavar="N", help="nomor halaman, misalnya 2 5-8 (bawaan: semua, bila tidak lebih dari 20)")
    s.add_argument("--width", type=int, default=2000, help="lebar gambar dalam piksel; naikkan untuk tulisan yang sangat kecil")
    s.add_argument("--out", help="folder hasil (bawaan: documents/NAMA-PDF di folder riset)")
    s = command("tag", tag, "mencatat pengamatan setelah gambar benar-benar dilihat")
    s.add_argument("id")
    s.add_argument("--view", nargs="+", required=True, metavar="SUDUT", help=", ".join(research.VIEWS))
    s.add_argument("--note", required=True)
    s = command("dimension", dimension, "mencatat ukuran nyata beserta statusnya")
    s.add_argument("name")
    s.add_argument("value", type=float)
    s.add_argument("unit")
    s.add_argument("--status", choices=research.STATUSES, required=True)
    s.add_argument("--source", default="")
    s.add_argument("--note", default="")
    s = command("status", status, "gerbang sebelum modeling; keluar dengan kode 1 bila belum lulus")
    s.add_argument("--min", type=int, default=research.MINIMUM)
    s.add_argument("--reason", help="alasan memakai minimum di bawah bawaan")
    command("analyze", analyze, "mengukur mutu, warna, rasio siluet, dan duplikat semua referensi")
    s = command("measure", measure, "memperkirakan ukuran dari foto memakai panjang yang diketahui")
    s.add_argument("id")
    s.add_argument("--known", required=True, metavar="X1,Y1,X2,Y2=MM")
    s.add_argument("--target", required=True, metavar="X1,Y1,X2,Y2")
    s.add_argument("--name", required=True)
    s = command("frames", frames, "mengekstrak frame video referensi")
    s.add_argument("video")
    s.add_argument("--fps", type=float, help="bawaan: semua frame asli")
    s.add_argument("--start", type=float)
    s.add_argument("--duration", type=float)
    s.add_argument("--width", type=int)
    s.add_argument("--out")
    s = command("track", track, "melacak objek bergerak dan mengukur gravitasi serta pantulannya")
    s.add_argument("source", help="video atau folder frame")
    s.add_argument("--fps", type=float)
    s.add_argument("--masks", action="store_true", help="frame berupa mask objek (alpha atau putih)")
    s.add_argument("--background", help="foto latar tanpa objek")
    s.add_argument("--threshold", type=float)
    s.add_argument("--object-size", type=float, help="lebar asli objek dalam meter")
    s.add_argument("--gravity", type=float, help="gravitasi yang diharapkan, biasanya 9.81")
    s.add_argument("--rebound", type=float, nargs=2, metavar=("MIN", "MAX"), help="rentang tinggi pantulan pertama")
    s.add_argument("--no-bounce", action="store_true", help="hanya lacak lintasan")
    s.add_argument("--evidence", help="lokasi JSON hasil")
    a = p.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    cli.run(main)
