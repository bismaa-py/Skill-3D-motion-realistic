#!/usr/bin/env python3
"""Kartu skor akhir dari bukti pengukuran di satu folder.

  python quality-check.py qa --static --report qa/laporan.md
  python quality-check.py qa --estimate materials_textures=80 --reason "pori terlihat, kilap sedikit terlalu rata" --image qa/macro.png

Skor hanya dihitung dari bukti yang terukur dan masih cocok dengan file yang diukur. Perkiraan visual ditampilkan
terpisah dan tidak pernah dicampur ke skor. Klaim 99% ditolak kecuali semua syarat bukti terpenuhi.
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from r3dlib import cli, evidence, scoring
from r3dlib.cli import UsageError


def add_estimate(a):
    if not a.reason or not a.image:
        raise UsageError("perkiraan visual butuh --reason dan --image (render yang dinilai)")
    if not Path(a.image).is_file():
        raise UsageError(f"gambar tidak ditemukan: {a.image}")
    name, _, value = a.estimate.partition("=")
    if name not in scoring.WEIGHTS:
        raise UsageError(f"kategori harus salah satu dari: {', '.join(scoring.WEIGHTS)}")
    try:
        value = float(value)
    except ValueError:
        raise UsageError("tulis --estimate kategori=angka, misalnya materials_textures=80") from None
    if not 0 <= value <= 100:
        raise UsageError("skor harus 0 sampai 100")
    p = evidence.write(Path(a.folder) / f"estimate-{name}.json", "quality-check", "estimate",
                       {name: {"score": value, "reason": a.reason}}, [a.image])
    print(f"Perkiraan dicatat: {p}")


def report(r, title):
    out = [f"# {title}", "", f"Dibuat {time.strftime('%Y-%m-%d %H:%M')} dari {r['evidence_files']} file bukti.", "",
           "| Kategori | Bobot | Status | Skor |", "|---|---|---|---|"]
    for c in r["categories"].values():
        out.append(f"| {c['label']} | {c['weight']:g} | {c['status']} | {c['score'] if c['score'] is not None else '-'} |")
    out += ["", f"**Skor terukur: {r['measured_score'] if r['measured_score'] is not None else 'tidak ada'}**, mencakup {r['measured_weight']:g} dari 100 bobot.", ""]
    if r["estimated_score"] is not None:
        out += [f"Perkiraan visual (tidak ikut dihitung): {r['estimated_score']}.", ""]
    for status, head in (("measured", "Terukur"), ("estimated", "Perkiraan"), ("unverified", "Belum diverifikasi")):
        group = [c for c in r["categories"].values() if c["status"] == status]
        if not group:
            continue
        out += [f"## {head}", ""]
        for c in group:
            out.append(f"- **{c['label']}**" + (f": {c['note']}" if c.get("note") else ""))
            out += [f"  - {d['metric']} = {d['value']:.4g}, skor {d['score']:g} ({d['source']})" for d in c["details"]]
        out.append("")
    if r["stale"]:
        out += ["## Bukti kedaluwarsa (diabaikan)", "", *[f"- {s}" for s in r["stale"]], ""]
    c = r["claim_99"]
    out += ["## Klaim kemiripan 99%", "", "Diizinkan: semua syarat bukti terpenuhi." if c["allowed"] else "Tidak boleh diklaim, karena:", ""]
    out += [f"- {x}" for x in c["reasons"]]
    return "\n".join(out) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", help="folder berisi bukti JSON")
    p.add_argument("--static", action="store_true", help="objek tanpa gerak: bobot gerak dibagi ke kategori lain")
    p.add_argument("--report", help="simpan laporan Markdown (dan JSON di sebelahnya)")
    p.add_argument("--title", default="Penilaian mutu")
    p.add_argument("--require", type=float, help="keluar dengan kode 1 bila skor terukur di bawah angka ini")
    p.add_argument("--require-claim-99", action="store_true", help="keluar dengan kode 1 bila klaim 99%% tidak diizinkan")
    p.add_argument("--estimate", metavar="KATEGORI=SKOR", help="catat perkiraan visual")
    p.add_argument("--reason")
    p.add_argument("--image")
    a = p.parse_args()
    if a.estimate:
        return add_estimate(a)
    r = scoring.evaluate(a.folder, a.static)
    print(cli.table([[c["label"], f"{c['weight']:g}", c["status"], c["score"] if c["score"] is not None else "-"] for c in r["categories"].values()],
                    ["Kategori", "Bobot", "Status", "Skor"]))
    print(f"\nSkor terukur: {r['measured_score'] if r['measured_score'] is not None else 'tidak ada'} (mencakup {r['measured_weight']:g} dari 100 bobot)")
    if r["estimated_score"] is not None:
        print(f"Perkiraan visual, tidak ikut dihitung: {r['estimated_score']}")
    for s in r["stale"]:
        print(f"Kedaluwarsa: {s}")
    print("Klaim 99%: " + ("diizinkan" if r["claim_99"]["allowed"] else "TIDAK diizinkan"))
    for x in r["claim_99"]["reasons"]:
        print(f"- {x}")
    if a.report:
        Path(a.report).parent.mkdir(parents=True, exist_ok=True)
        Path(a.report).write_text(report(r, a.title), encoding="utf-8")
        Path(a.report).with_suffix(".summary.json").write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Laporan: {a.report}")
    if a.require is not None and (r["measured_score"] or 0) < a.require:
        return 1
    return 1 if a.require_claim_99 and not r["claim_99"]["allowed"] else 0


if __name__ == "__main__":
    cli.run(main)
