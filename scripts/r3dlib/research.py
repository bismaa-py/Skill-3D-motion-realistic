"""Catatan riset: referensi, ukuran, dan gerbang yang menahan modeling sampai referensi benar-benar dilihat."""
from __future__ import annotations

import concurrent.futures
import hashlib
import io
import json
import re
import shutil
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

from . import documents
from . import imaging as im
from .cli import UsageError

SCHEMA = "r3d-research/1"
VIEWS = ("front", "back", "left", "right", "top", "bottom", "three-quarter", "macro", "material", "lighting", "motion", "scale")
STATUSES = ("verified", "estimated", "assumed")
MINIMUM = 8
MARK = "<!-- BELUM DIISI: hapus baris ini setelah bagian di bawah berisi hasil pengamatan -->"
AGENT = "realistic-3d-motion-skill/1.0"
LIMIT = 40 * 2 ** 20

TEMPLATES = {
    "material-analysis.md": f"""# Analisis material

{MARK}

Satu bagian per permukaan yang berbeda. Tulis yang terlihat di referensi, beserta ID referensinya.

## (nama permukaan)

- Jenis bahan dan hasil akhir permukaan:
- Warna dasar tanpa bayangan (hex), dari referensi:
- Roughness (cermin 0 sampai doff 1) dan variasinya:
- Metalik, tembus cahaya, atau subsurface; IOR bila relevan:
- Anisotropi, coating, sheen:
- Detail mikro: jenis, ukuran nyata dalam mm, arah, kerapatan:
- Ketidaksempurnaan yang terlihat:
- Status tiap nilai: verified / estimated / assumed
""",
    "motion-analysis.md": f"""# Analisis gerak

{MARK}

Untuk objek statis, ganti isi file ini dengan satu kalimat alasan mengapa gerak tidak relevan.

- Gerakan yang dibutuhkan dan penyebab fisiknya:
- Massa, pusat massa, poros putar:
- Kecepatan, percepatan, durasi (angka dan sumbernya):
- Kontak, gesekan, pantulan, redaman:
- Deformasi: di mana, seberapa besar, berapa lama:
- Gerakan ikutan dan cara gerakan berhenti:
- Gerakan kamera dan tujuannya:
""",
    "visual-breakdown.md": f"""# Bedah visual

{MARK}

- Siluet utama dari tiap sudut:
- Proporsi kunci (rasio antar bagian):
- Penampang dan kelengkungan:
- Radius tepi dan bevel (mm):
- Ketebalan dinding dan struktur dalam:
- Pemisahan komponen dan celah antar bagian (mm):
- Asimetri alami atau toleransi produksi:
- Cahaya di referensi: arah, ukuran sumber, kelembutan bayangan, suhu warna:
- Kamera di referensi: perkiraan focal length, tinggi, jarak:
- Tiga ciri yang membuat objek ini langsung dikenali:
""",
}


class Research:
    def __init__(self, folder):
        self.dir = Path(folder)
        self.path = self.dir / "manifest.json"
        self.data = None

    @classmethod
    def open(cls, folder):
        r = cls(folder)
        if not r.path.is_file():
            raise UsageError(f"belum ada riset di {r.dir}. Jalankan dulu: reference-analysis.py init --object \"nama objek\"")
        try:
            r.data = json.loads(r.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise UsageError(f"{r.path} rusak: {exc}") from exc
        return r

    def init(self, name, variant):
        (self.dir / "references").mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.data = {"schema": SCHEMA, "object": name, "variant": variant or "", "references": [], "dimensions": []}
            self.save()
        else:
            self.data = Research.open(self.dir).data
        for f, text in TEMPLATES.items():
            if not (self.dir / f).exists():
                (self.dir / f).write_text(text, encoding="utf-8")

    def save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.path)
        self._write_sources()
        self._write_dimensions()

    def _write_sources(self):
        d = self.data
        title = d["object"] + (f" ({d['variant']})" if d["variant"] else "")
        out = [f"# Sumber referensi: {title}", "", "Dibuat otomatis dari manifest.json. Ubah lewat reference-analysis.py, bukan di sini.", ""]
        for r in d["references"]:
            out += [f"## {r['id']}: {r['title']}", "", f"- File: `{r['file']}` ({r['width']} x {r['height']})", f"- Sumber: {r['page'] or r['url'] or r['source']}"]
            if r["url"] and r["url"] != r["page"]:
                out.append(f"- File asli: {r['url']}")
            out += [f"- Pembuat: {r['author'] or 'tidak tercantum'}", f"- Lisensi: {r['license'] or 'tidak diketahui, pakai hanya untuk pengamatan'}",
                    f"- Sudut: {', '.join(r['views']) or 'belum ditandai'}", f"- Pengamatan: {r['note'] or 'BELUM DILIHAT'}", ""]
        (self.dir / "sources.md").write_text("\n".join(out), encoding="utf-8")

    def _write_dimensions(self):
        out = [f"# Dimensi: {self.data['object']}", "", "Dibuat otomatis dari manifest.json. Ubah lewat reference-analysis.py dimension.", "",
               "- verified: dari spesifikasi resmi, gambar teknik, atau pengukuran langsung", "- estimated: dihitung dari foto atau objek sejenis",
               "- assumed: keputusan artistik tanpa data", "", "| Ukuran | Nilai | Status | Sumber | Catatan |", "|---|---|---|---|---|"]
        for x in self.data["dimensions"]:
            out.append(f"| {x['name']} | {x['value']:g} {x['unit']} | {x['status']} | {x['source'] or '-'} | {x['note'] or '-'} |")
        (self.dir / "dimensions.md").write_text("\n".join(out) + "\n", encoding="utf-8")

    def find(self, ref_id):
        for r in self.data["references"]:
            if r["id"] == ref_id:
                return r
        raise UsageError(f"{ref_id} tidak ada. Yang tersedia: {', '.join(r['id'] for r in self.data['references']) or '-'}")

    def register(self, blob, title, ext=None, **meta):
        if documents.is_pdf(blob):
            raise UsageError("ini PDF, bukan gambar. Simpan filenya, lalu gambar halamannya dengan: reference-analysis.py pages FILE.pdf --pages N")
        try:
            with Image.open(io.BytesIO(blob)) as img:
                img.verify()
            with Image.open(io.BytesIO(blob)) as img:
                w, h = img.size
                ext = ext or {"JPEG": "jpg"}.get(img.format, (img.format or "png").lower())
        except Exception as exc:
            raise UsageError(f"isi file bukan gambar yang valid ({type(exc).__name__}). Situs mungkin menolak pengunduhan otomatis") from exc
        digest = hashlib.sha256(blob).hexdigest()
        for r in self.data["references"]:
            if r["sha256"] == digest:
                raise UsageError(f"gambar ini sudah ada sebagai {r['id']}")
        n = 1 + max((int(r["id"][4:]) for r in self.data["references"]), default=0)
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40] or "referensi"
        file = f"references/ref-{n:02d}-{slug}.{ext}"
        (self.dir / file).write_bytes(blob)
        ref = {"id": f"ref-{n:02d}", "title": title, "file": file, "width": w, "height": h, "sha256": digest, "url": "", "page": "",
               "source": "", "author": "", "license": "", "views": [], "note": "", "inspected": False,
               "added": time.strftime("%Y-%m-%d"), **{k: v or "" for k, v in meta.items()}}
        self.data["references"].append(ref)
        self.save()
        return ref

    def tag(self, ref_id, views, note):
        ref = self.find(ref_id)
        bad = [v for v in views if v not in VIEWS]
        if bad:
            raise UsageError(f"sudut tidak dikenal: {', '.join(bad)}. Pilihan: {', '.join(VIEWS)}")
        if len(note.strip()) < 20:
            raise UsageError("tulis pengamatan nyata dari gambar (minimal 20 karakter): apa yang terlihat soal bentuk, bahan, atau cahaya")
        ref.update(views=sorted(set(ref["views"]) | set(views), key=VIEWS.index), note=note.strip(), inspected=True)
        self.save()
        return ref

    def dimension(self, name, value, unit, status, source, note):
        if status == "verified" and not source:
            raise UsageError("ukuran verified harus punya sumber (--source URL atau ref-NN)")
        entry = {"name": name, "value": float(value), "unit": unit, "status": status, "source": source or "", "note": note or ""}
        self.data["dimensions"] = [d for d in self.data["dimensions"] if d["name"] != name] + [entry]
        self.save()
        return entry

    def gate(self, minimum):
        """Daftar syarat yang belum terpenuhi. Kosong berarti modeling boleh dimulai."""
        refs = self.data["references"]
        seen = [r for r in refs if r["inspected"]]
        problems = []
        if len(seen) < minimum:
            problems.append(f"{len(seen)} dari {minimum} referensi sudah dilihat dan dicatat (tag)")
        unseen = [r["id"] for r in refs if not r["inspected"]]
        if unseen:
            problems.append("belum dilihat: " + ", ".join(unseen))
        if not self.data["dimensions"]:
            problems.append("belum ada satu pun ukuran nyata (dimension)")
        for f in TEMPLATES:
            p = self.dir / f
            if not p.exists() or MARK in p.read_text(encoding="utf-8"):
                problems.append(f"{f} belum diisi")
        covered = {v for r in seen for v in r["views"]}
        return problems, [v for v in VIEWS if v not in covered]


# ---------------------------------------------------------------- jaringan

def http(url, limit=LIMIT, tries=3, timeout=30):
    if not re.match(r"https?://", url):
        raise UsageError(f"hanya URL http(s) yang didukung: {url}")
    last, wait = "", 0
    for i in range(tries):
        if i:
            time.sleep(wait)
        wait = 2 * (i + 1)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=timeout) as res:
                blob = res.read(limit + 1)
            if len(blob) > limit:
                raise UsageError(f"file lebih besar dari {limit // 2 ** 20} MB: {url}")
            return blob
        except urllib.error.HTTPError as exc:
            last = f"HTTP {exc.code}"
            asked = exc.headers.get("Retry-After", "")
            exc.close()
            if exc.code not in (429, 500, 502, 503, 504):
                break
            if asked.isdigit():
                wait = min(int(asked), 20)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            last = str(getattr(exc, "reason", exc))
    raise UsageError(f"gagal mengunduh ({last}): {url}")


def _openverse(query, limit, commercial):
    q = {"q": query, "page_size": min(limit, 20), "mature": "false"}
    if commercial:
        q["license_type"] = "commercial"
    data = json.loads(http("https://api.openverse.org/v1/images/?" + urllib.parse.urlencode(q), tries=2, timeout=20))
    return [{"provider": x.get("source") or "openverse", "title": x.get("title") or query, "url": x["url"], "page": x.get("foreign_landing_url") or "",
             "author": x.get("creator") or "", "license": f"CC {x['license'].upper()} {x.get('license_version') or ''}".strip().replace("CC CC0", "CC0").replace("CC PDM", "Public Domain Mark"),
             "width": x.get("width"), "height": x.get("height"), "thumb": x.get("thumbnail") or x["url"]} for x in data.get("results", [])]


def _commons(query, limit, commercial):
    q = {"action": "query", "format": "json", "generator": "search", "gsrsearch": f"{query} filetype:bitmap", "gsrnamespace": 6,
         "gsrlimit": min(limit, 30), "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": 1920,
         "iiextmetadatafilter": "LicenseShortName|Artist"}
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(q)
    data = json.loads(http(url, tries=2, timeout=15))
    if "error" in data:  # biasanya sibuk sesaat; sekali ulang cukup, sumber lain tetap memberi hasil
        time.sleep(3)
        data = json.loads(http(url, tries=1, timeout=15))
    if "error" in data:
        raise UsageError(f"Wikimedia Commons: {data['error'].get('info', 'gagal')}")
    out = []
    for p in sorted(data.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0)):
        i = p["imageinfo"][0]
        meta = {k: re.sub(r"<[^>]+>", "", v.get("value", "")).strip() for k, v in i.get("extmetadata", {}).items()}
        out.append({"provider": "wikimedia", "title": re.sub(r"^File:|\.\w+$", "", p["title"]), "url": i.get("thumburl") or i["url"],
                    "page": i["descriptionurl"], "author": meta.get("Artist", ""), "license": meta.get("LicenseShortName", ""),
                    "width": i["width"], "height": i["height"], "thumb": i.get("thumburl", i["url"]).replace("1920px", "330px")})
    return out


def search(query, provider, limit, commercial):
    jobs = {"openverse": _openverse, "commons": _commons}
    names = list(jobs) if provider == "all" else [provider]
    found, notes = [], []
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        for name, job in [(n, pool.submit(jobs[n], query, limit, commercial)) for n in names]:
            try:
                found.append(job.result())
            except (UsageError, json.JSONDecodeError, KeyError) as exc:
                notes.append(f"{name}: {exc}")
    merged = [x for group in zip(*[g + [None] * (max(map(len, found)) - len(g)) for g in found]) for x in group if x] if found else []
    return merged[:limit], notes


def thumbnails(items, folder):
    folder.mkdir(parents=True, exist_ok=True)

    def one(pair):
        i, x = pair
        try:
            with Image.open(io.BytesIO(http(x["thumb"], tries=1, timeout=12))) as img:
                p = folder / f"{i:02d}.png"
                img.convert("RGB").save(p)
                return p
        except (UsageError, OSError, ValueError):
            return None
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        return list(pool.map(one, enumerate(items, 1)))


def copy_local(path):
    p = Path(path)
    if not p.is_file():
        raise UsageError(f"file tidak ditemukan: {p}")
    if p.stat().st_size > LIMIT:
        raise UsageError(f"{p.name} lebih besar dari {LIMIT // 2 ** 20} MB")
    return p.read_bytes()


def analyse(research):
    """Ukuran objektif tiap foto: ketajaman, eksposur, warna dominan, rasio siluet, dan foto yang nyaris sama."""
    rows, hashes, paths, labels = [], [], [], []
    for r in research.data["references"]:
        p = research.dir / r["file"]
        img = im.load(p, max_side=1024)
        gray = im.luma(img)
        m = im.extract_mask(img)
        hi, lo = im.clipped(img)
        row = {"id": r["id"], "width": r["width"], "height": r["height"], "sharpness": round(im.sharpness(gray), 6),
               "burned_fraction": round(hi, 4), "black_fraction": round(lo, 4), "silhouette": None, "duplicate_of": None}
        if m.mask.any():
            ys, xs = m.mask.nonzero()
            row["silhouette"] = {"aspect_ratio": round(float((xs.max() - xs.min() + 1) / (ys.max() - ys.min() + 1)), 4),
                                 "confidence": round(m.confidence, 2)}
        row["palette"] = im.palette(img, m.mask if m.confidence > 0.4 else None)
        h = im.dhash(gray)
        for other, oh in hashes:
            if im.hash_distance(h, oh) <= 5:
                row["duplicate_of"] = other
                break
        hashes.append((r["id"], h))
        rows.append(row)
        paths.append(p)
        labels.append(f"{r['id']} {'/'.join(r['views']) or 'belum dilihat'}")
    if not rows:
        raise UsageError("belum ada referensi untuk dianalisis")
    im.contact_sheet(paths, labels, research.dir / "references-sheet.png", columns=4, cell=380)
    (research.dir / "analysis.json").write_text(json.dumps({"references": rows}, indent=2), encoding="utf-8")
    return rows


def clear(folder):
    if folder.is_dir():
        shutil.rmtree(folder)
