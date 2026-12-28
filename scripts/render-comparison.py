#!/usr/bin/env python3
"""Membandingkan render dengan foto referensi, dan memeriksa mutu render.

  python render-comparison.py solve-camera titik.json --out camera.json
  python render-comparison.py compare --reference foto.jpg --render r.png --camera camera.json --view depan --out qa/depan
  python render-comparison.py inspect render.png --evidence qa/inspeksi.json
  python render-comparison.py sequence --reference frame_asli --render frame_render --fps 30 --out qa/gerak
  python render-comparison.py sheet qa/*.png --out qa/semua-sudut.png

  python render-comparison.py solve-camera titik.json --mesh model.glb --mask foto-mask.png --out camera.json

titik.json: {"image_size": [lebar, tinggi], "lens_mm": null, "cropped": false, "points": [{"name": "sudut kiri atas", "xyz": [m, m, m], "uv": [px, px]}, ...]}
Tambahkan "outline": [[px, px], ...] (titik di tepi benda) sebagai ganti --mask bila bendanya sulit dipisahkan dari latar.
Selalu buka lembar PNG yang dihasilkan. Angka tidak menggantikan pemeriksaan mata.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from r3dlib import camera, cli, evidence, meshes, motion, video
from r3dlib import imaging as im
from r3dlib.cli import UsageError


def fit_outline(a, d, pts, c):
    if not a.mesh:
        raise UsageError("--mask butuh --mesh: garis luar foto dicocokkan dengan garis luar model")
    m = meshes.z_up(meshes.load(a.mesh))
    if a.part:
        m = m.part(a.part)
    if a.mask:
        k = im.load(a.mask)
        k = (k[..., 3] if k.ndim == 3 and k.shape[2] == 4 else im.luma(k)) > 0.5
        if k.shape != (c.size[1], c.size[0]) or not k.any():
            raise UsageError(f"mask {Path(a.mask).name} harus berisi benda dan berukuran {c.size[0]} x {c.size[1]}")
        rows = np.flatnonzero(k.any(1))
        rim = np.concatenate([np.stack([k[rows].argmax(1) + 0.5, rows + 0.5], 1), np.stack([k.shape[1] - k[rows][:, ::-1].argmax(1) - 0.5, rows + 0.5], 1)])
    elif len(d.get("outline", [])) >= 8:
        rim = np.asarray(d["outline"], float)
    else:
        raise UsageError('--mesh butuh garis luar benda di foto: beri --mask, atau minimal 8 titik tepi di "outline"')
    return camera.refine(c, m.vertices[np.unique(m.faces)], rim, [p["xyz"] for p in pts], [p["uv"] for p in pts], not d.get("lens_mm"), bool(d.get("cropped")))


def solve_camera(a):
    try:
        d = json.loads(Path(a.points).read_text(encoding="utf-8"))
        pts = d["points"]
        c = camera.solve([p["xyz"] for p in pts], [p["uv"] for p in pts], tuple(d["image_size"]), d.get("lens_mm"), bool(d.get("cropped")))
        if a.mesh or a.mask:
            c = fit_outline(a, d, pts, c)
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise UsageError(f"{Path(a.points).name}: isi titik tidak valid ({type(exc).__name__}: {exc})") from exc
    out = {**c.to_blender(), "warnings": c.warnings, "points": len(pts)}
    cli.save_json(a.out, out)
    print(cli.table([[p.get("name", i), f"{e:.2f}"] for i, (p, e) in enumerate(zip(pts, c.errors_px))], ["Titik", "Galat (px)"]))
    kind = "titik" if c.outline_rms_px is None else "garis luar"
    print(f"\nLensa {c.lens_mm:.1f} mm (sensor 36 mm), galat RMS {kind} {c.rms_px:.2f} px ({c.rms_relative:.2%} diagonal)")
    print(f"Lokasi kamera {np.round(c.location, 4).tolist()} m")
    if d.get("cropped"):
        print(f"Titik tengah lensa di piksel {np.round(c.centre, 1).tolist()} (tengah gambar {[n / 2 for n in c.size]})")
    for w in c.warnings:
        print(f"Peringatan: {w}")
    print(f"Tersimpan: {a.out}. Di Blender: r3d_blender.apply_camera(\"{Path(a.out).name}\")")


def silhouette(img, mask_file, flag, side):
    if mask_file:
        m = im.load(mask_file, max_side=side)
        m = (m[..., 3] if m.ndim == 3 and m.shape[2] == 4 else im.luma(m)) > 0.5
        if m.shape != img.shape[:2]:
            m = im.resize(m.astype(np.float32), (img.shape[1], img.shape[0])) > 0.5
        if not m.any():
            raise UsageError(f"mask {mask_file} kosong")
        return m, "file"
    r = im.extract_mask(img)
    if r.confidence < 0.5:
        raise UsageError(f"latar terlalu ramai untuk memisahkan objek secara otomatis (keyakinan {r.confidence:.2f}). Buat mask lalu beri {flag}")
    return r.mask, r.method


def zones(ref, ren):
    """Bagian mana dari objek yang kelebihan atau kekurangan, dalam kisi 3x3."""
    y, x = np.nonzero(ref | ren)
    ys, xs = np.linspace(y.min(), y.max() + 1, 4).astype(int), np.linspace(x.min(), x.max() + 1, 4).astype(int)
    total, out = ref.sum(), []
    for i, v in enumerate(("atas", "tengah", "bawah")):
        for j, h in enumerate(("kiri", "tengah", "kanan")):
            a, b = ref[ys[i]:ys[i + 1], xs[j]:xs[j + 1]], ren[ys[i]:ys[i + 1], xs[j]:xs[j + 1]]
            for d, word in (((b & ~a).sum(), "kelebihan"), ((a & ~b).sum(), "kekurangan")):
                out.append((d / total, f"{v} {h}", word))
    return [z for z in sorted(out, reverse=True) if z[0] > 0.002][:3]


def annotate(img, text):
    p = im.to_pil(img)
    d = ImageDraw.Draw(p)
    f = im.font(max(13, p.width // 32))
    box = d.textbbox((0, 0), text, font=f)
    d.rectangle((0, 0, box[2] + 12, box[3] + 10), fill=(20, 20, 20))
    d.text((6, 4), text, fill=(240, 240, 240), font=f)
    return p


def comparison_sheet(ref, ren, mr, mn, de, out):
    er, en = im.boundary(mr), im.boundary(mn)
    thick = lambda e: im.gaussian(e.astype(float), 1.0) > 0.15
    edges = np.repeat(im.luma(ref)[..., None], 3, 2) * 0.5
    edges[thick(er)] = [0.2, 0.9, 0.35]
    edges[thick(en)] = [1.0, 0.25, 0.75]
    sil = np.full(ref.shape, 0.12)
    sil[mr & mn] = 0.55
    sil[mr & ~mn] = [0.2, 0.55, 1.0]
    sil[mn & ~mr] = [1.0, 0.45, 0.1]
    t = np.clip(de / 20.0, 0, 1)[..., None]
    heat = np.where((mr & mn)[..., None], (1 - t) * [0.05, 0.10, 0.25] + t * [1.0, 0.85, 0.2], 0.12)
    tiles = [annotate(ref, "Referensi"), annotate(ren, "Render"), annotate(ref * 0.5 + ren * 0.5, "Tumpuk 50%"),
             annotate(sil, "Siluet: biru kurang, oranye lebih"), annotate(edges, "Tepi: hijau referensi, merah muda render"),
             annotate(heat, "Selisih warna (kuning = dE 20)")]
    w, h = tiles[0].size
    sheet = Image.new("RGB", (w * 3 + 8, h * 2 + 4), (32, 32, 32))
    for i, p in enumerate(tiles):
        sheet.paste(p, ((i % 3) * (w + 4), (i // 3) * (h + 4)))
    sheet.save(out)


def perceptual(ref, ren):
    try:
        import lpips
        import torch
    except ImportError:
        return None
    t = lambda x: torch.from_numpy(np.ascontiguousarray(x.transpose(2, 0, 1)[None] * 2 - 1)).float()
    with torch.no_grad():
        return float(lpips.LPIPS(net="alex", verbose=False)(t(ref), t(ren)))


def compare(a):
    ref, ren = im.load(a.reference, a.max_side), im.load(a.render, a.max_side)
    mr, how_r = silhouette(ref, a.reference_mask, "--reference-mask", a.max_side)
    mn, how_n = silhouette(ren, a.render_mask, "--render-mask", a.max_side)
    ref, ren = im.rgb(ref).astype(np.float64), im.rgb(ren).astype(np.float64)
    ratio = lambda m: np.ptp(np.nonzero(m)[1]) / max(np.ptp(np.nonzero(m)[0]), 1)
    width_error = float(ratio(mn) / ratio(mr) - 1)
    if a.align == "fit":
        sim = im.fit_similarity(mn, mr)
        ren, mn = im.warp(ren, sim, ref.shape, fill=0.5), im.warp_mask(mn, sim, mr.shape)
        applied = {"scale": sim.scale, "tx": sim.tx, "ty": sim.ty}
    else:
        if abs(ref.shape[1] / ref.shape[0] / (ren.shape[1] / ren.shape[0]) - 1) > 0.01:
            raise UsageError(f"rasio gambar berbeda ({ref.shape[1]}x{ref.shape[0]} dan {ren.shape[1]}x{ren.shape[0]}). "
                             "Render dengan resolusi dari camera.json, atau pakai --align fit")
        if ren.shape != ref.shape:
            size = (ref.shape[1], ref.shape[0])
            ren, mn = im.resize(ren, size).astype(np.float64), im.resize(mn.astype(np.float32), size) > 0.5
        applied = None
    both = mr & mn
    if both.sum() < 50:
        raise UsageError("siluet referensi dan render hampir tidak bertemu; periksa kamera atau pakai --align fit")
    edge = im.boundary_distance(mn, mr)
    # Warna dibandingkan pada skala besar; detail halus dinilai terpisah oleh texture_distance.
    soft = max(1.0, 0.01 * edge["object_diagonal_px"])
    de = im.delta_e2000(im.srgb_to_lab(np.clip(im.masked_blur(ref, mr[..., None], soft), 0, 1)),
                        im.srgb_to_lab(np.clip(im.masked_blur(ren, mn[..., None], soft), 0, 1)))
    cam = None
    if a.camera:
        cam = json.loads(Path(a.camera).read_text(encoding="utf-8")).get("rms_relative")
    m = {"silhouette_iou": round(im.iou(mr, mn), 5), "boundary_p95_relative": edge["p95_relative"], "boundary_px": edge,
         "width_height_error": width_error, "ssim": im.ssim(ref, ren, both), "delta_e_mean": float(de[both].mean()),
         "delta_e_p95": float(np.percentile(de[both], 95)), "texture_distance": im.texture_distance(ref, ren, mr, mn),
         "luma_correlation": im.luma_correlation(ref, ren, both), "exposure_difference": abs(float(im.luma(ren)[both].mean() - im.luma(ref)[both].mean())),
         "exposure_signed": float(im.luma(ren)[both].mean() - im.luma(ref)[both].mean()), "lpips": perceptual(ref, ren), "camera_rms_relative": cam}
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    comparison_sheet(ref, ren, mr, mn, np.where(both, de, 0), out.with_suffix(".png"))
    ctx = {"view": a.view, "held_out": a.held_out, "lighting_matched": a.lighting_matched, "align": a.align, "alignment": applied,
           "reference_mask": how_r, "render_mask": how_n}
    files = [a.reference, a.render] + [x for x in (a.reference_mask, a.render_mask, a.camera) if x]
    evidence.write(out.with_suffix(".json"), "render-comparison compare", "comparison", m, files, ctx)
    print(cli.table([["IoU siluet", f"{m['silhouette_iou']:.4f}"], ["Jarak tepi p95", f"{edge['p95_px']:.1f} px ({edge['p95_relative']:.2%} diagonal)"],
                     ["SSIM", f"{m['ssim']:.3f}"], ["Selisih warna dE2000", f"{m['delta_e_mean']:.2f} (p95 {m['delta_e_p95']:.2f})"],
                     ["Jarak karakter tekstur", f"{m['texture_distance']:.3f}"], ["Korelasi pola cahaya", f"{m['luma_correlation']:.3f}"],
                     ["Selisih kecerahan", f"{m['exposure_signed']:+.3f}"], ["LPIPS", f"{m['lpips']:.3f}" if m["lpips"] is not None else "unverified (modul tidak terpasang)"]],
                    ["Ukuran", "Nilai"]))
    print("\nYang perlu diperbaiki lebih dulu:")
    notes = []
    if abs(width_error) > 0.01:
        notes.append(f"render {abs(width_error):.1%} terlalu {'lebar' if width_error > 0 else 'sempit'} dibanding tingginya (rasio lebar/tinggi)")
    notes += [f"siluet {zone}: {word} {share:.1%} dari luas objek" for share, zone, word in zones(mr, mn)]
    if a.lighting_matched:
        if m["delta_e_mean"] > 4:
            notes.append(f"warna berbeda jelas (dE {m['delta_e_mean']:.1f})")
        if m["texture_distance"] > 0.25:
            ea, eb = im.texture_energy(im.luma(ref), mr).sum(), im.texture_energy(im.luma(ren), mn).sum()
            notes.append(f"permukaan render terlalu {'halus' if eb < ea else 'kasar'} dibanding referensi")
        if m["luma_correlation"] < 0.8:
            notes.append("arah atau bentuk cahaya belum cocok")
    print("\n".join(f"- {n}" for n in notes) or "- tidak ada selisih di atas ambang pada sudut ini")
    if not a.lighting_matched:
        print("Warna dan cahaya tidak dinilai: tambahkan --lighting-matched setelah pencahayaan render menyamai foto.")
    if a.align == "fit":
        print("Catatan: posisi dan skala disamakan otomatis, jadi perspektif belum teruji. Pakai solve-camera untuk bukti yang lebih kuat.")
    print(f"\nLihat {out.with_suffix('.png')}")


def inspect(a):
    files = [Path(f) for f in a.images]
    if len(files) == 1 and files[0].is_dir():
        files = video.frame_files(files[0])
    if a.repeat and len(a.repeat) != len(files):
        raise UsageError(f"--repeat berisi {len(a.repeat)} gambar untuk {len(files)} gambar; jumlahnya harus sama dan urutannya searah")
    pick = files if len(files) <= 12 else [files[round(i * (len(files) - 1) / 11)] for i in range(12)]
    region = None
    if a.mask:
        region = im.load(a.mask)
        region = (region[..., 3] if region.ndim == 3 and region.shape[2] == 4 else im.luma(region)) > 0.5
    rows, vals = [], []
    for f in pick:
        img = im.load(f)
        g = im.luma(img).astype(np.float64)
        px = img[region][None] if region is not None and region.shape == g.shape else img
        hi, lo = im.clipped(px)
        twin = im.luma(im.load(a.repeat[files.index(f)])) if a.repeat else None
        if twin is not None and twin.shape != g.shape:
            raise UsageError(f"{a.repeat[files.index(f)]}: ukurannya berbeda dari {f.name}")
        v = {"noise_sigma": im.noise_sigma(g), "fireflies": im.count_fireflies(g, repeat=twin), "clipped_fraction": hi, "crushed_fraction": lo, "sharpness": im.sharpness(g)}
        vals.append(v)
        rows.append([f.name, f"{v['noise_sigma']:.4f}", v["fireflies"], f"{hi:.1%}", f"{lo:.1%}", f"{v['sharpness'] * 1000:.2f}"])
    m = {k: float(np.mean([v[k] for v in vals])) for k in vals[0]}
    m["images"] = len(files)
    if a.sequence:
        run = files if len(files) <= 48 else files[: 48]
        m["flicker"] = motion.flicker(video.load_frames(run))
    print(cli.table(rows, ["Gambar", "Noise", "Firefly", "Terbakar", "Hitam pekat", "Tajam"]))
    notes = []
    if m["clipped_fraction"] > 0.02:
        notes.append(f"{m['clipped_fraction']:.1%} piksel terbakar (putih tanpa detail). Kalau itu latar putih yang disengaja, ukur ulang dengan --mask objek")
    if m["noise_sigma"] > 0.005:
        notes.append("noise masih terlihat: naikkan sampel atau turunkan ambang adaptive sampling")
    if m["fireflies"] > 3:
        notes.append(f"rata-rata {m['fireflies']:.0f} titik terang terisolasi per gambar. " + ("Titiknya berpindah saat seed diganti, jadi ini noise: periksa caustics dan clamp indirect"
                     if a.repeat else "Bisa firefly, bisa kilau asli (pori, butir). Render ulang dengan seed lain, lalu beri --repeat untuk memastikan"))
    if m.get("flicker", 0) > 0.004:
        notes.append("kedipan antar frame terlihat: periksa denoiser temporal atau seed noise")
    if "flicker" in m:
        print(f"Kedipan antar frame: {m['flicker']:.4f}")
        bad = video.check_frames(files)
        m["broken_frames"] = len(bad)
        notes += [f"{n}: {why}" for n, why in bad]
    print("\n" + ("\n".join(f"- {n}" for n in notes) or "Tidak ada masalah teknis di atas ambang."))
    if a.evidence:
        evidence.write(a.evidence, "render-comparison inspect", "inspection", m, pick + (a.repeat or []), {"mask": a.mask})
        print(f"Bukti: {a.evidence}")


def sequence(a):
    fa, fb = video.frame_files(a.reference), video.frame_files(a.render)
    ra, rb = video.load_frames(fa, 480), video.load_frames(fb, 480)
    ta, tb = motion.track(ra), motion.track(rb)
    fps_b = a.render_fps or a.fps
    path = lambda tr: np.stack([tr["cx"], tr["cy"]], axis=1)
    m = motion.trajectory_deviation(np.arange(len(ra)) / a.fps, path(ta), np.arange(len(rb)) / fps_b, path(tb))
    m = {"trajectory_rms_relative": m["rms_relative"], "trajectory_max_relative": m["max_relative"], "trajectory_scale": m["scale"]}
    if fps_b == a.fps and ra[0].shape == rb[0].shape:
        n = min(len(ra), len(rb)) - 1
        va, vb = [], []
        for i in np.unique(np.linspace(0, n - 1, min(8, n)).astype(int)):
            for frames, tr, out in ((ra, ta, va), (rb, tb, vb)):
                flow, ok = motion.optical_flow(frames[i], frames[i + 1])
                if np.isfinite(tr["cx"][i]):
                    yy, xx = np.mgrid[0:ok.shape[0], 0:ok.shape[1]]
                    ok &= (np.abs(xx - tr["cx"][i]) <= tr["width"][i] / 2 + 2) & (np.abs(yy - tr["cy"][i]) <= tr["height"][i] / 2 + 2)
                out.append(np.median(flow[ok], axis=0) if ok.any() else [np.nan, np.nan])
        va, vb = np.array(va), np.array(vb)
        good = np.isfinite(va).all(1) & np.isfinite(vb).all(1)
        if good.any():
            m["flow_error_relative"] = float(np.linalg.norm(va[good] - vb[good], axis=1).mean() / max(np.linalg.norm(va[good], axis=1).mean(), 1e-6))
    try:
        m["flicker"] = motion.flicker(rb)
    except motion.MotionError as exc:
        print(f"Kedipan tidak diukur: {exc}")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    k = [round(i * (min(len(fa), len(fb)) - 1) / 5) for i in range(6)]
    im.contact_sheet([fa[i] for i in k] + [fb[i] for i in k], [f"referensi {i}" for i in k] + [f"render {i}" for i in k], out.with_suffix(".png"), columns=6, cell=300)
    evidence.write(out.with_suffix(".json"), "render-comparison sequence", "motion", m, [fa[0], fa[-1], fb[0], fb[-1]], {"fps": a.fps})
    print(cli.table([[k_, f"{v:.4f}"] for k_, v in m.items()], ["Ukuran", "Nilai"]))
    print(f"\nLihat {out.with_suffix('.png')}")


def sheet(a):
    files = [Path(f) for f in a.images]
    if len(files) == 1 and files[0].is_dir():
        files = video.frame_files(files[0])
    print(f"Lihat {im.contact_sheet(files, a.labels or [f.stem for f in files], a.out, a.columns, a.cell)}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def command(name, fn, text):
        s = sub.add_parser(name, help=text, description=text)
        s.set_defaults(fn=fn)
        return s

    s = command("solve-camera", solve_camera, "menghitung kamera foto dari pasangan titik 3D dan 2D")
    s.add_argument("points")
    s.add_argument("--mesh", help="model berukuran asli; kamera dihaluskan sampai garis luarnya menempel pada foto")
    s.add_argument("--part", help="hanya bagian ini dari model")
    s.add_argument("--mask", help="mask benda di foto (atau isi \"outline\" di titik.json)")
    s.add_argument("--out", default="camera.json")
    s = command("compare", compare, "membandingkan satu render dengan satu foto")
    s.add_argument("--reference", required=True)
    s.add_argument("--render", required=True)
    s.add_argument("--reference-mask")
    s.add_argument("--render-mask")
    s.add_argument("--camera", help="camera.json dari solve-camera yang dipakai untuk render ini")
    s.add_argument("--align", choices=["none", "fit"], default="none", help="fit = samakan skala seragam dan posisi (bukan proporsi)")
    s.add_argument("--view", default="", help="nama sudut")
    s.add_argument("--held-out", action="store_true", help="sudut ini tidak dipakai saat modeling")
    s.add_argument("--lighting-matched", action="store_true", help="cahaya render sudah disamakan dengan foto")
    s.add_argument("--max-side", type=int, default=1200)
    s.add_argument("--out", required=True, help="awalan nama hasil (.json dan .png)")
    s = command("inspect", inspect, "memeriksa noise, firefly, highlight terbakar, dan kedipan")
    s.add_argument("images", nargs="+", help="gambar, atau satu folder frame")
    s.add_argument("--sequence", action="store_true", help="gambar adalah frame berurutan dengan kamera diam")
    s.add_argument("--mask", help="hanya hitung piksel terbakar di dalam mask ini")
    s.add_argument("--repeat", nargs="+", metavar="GAMBAR", help="render yang sama dengan seed lain: kilau asli yang tidak berpindah tidak dihitung sebagai firefly")
    s.add_argument("--evidence")
    s = command("sequence", sequence, "membandingkan gerak dua urutan frame")
    s.add_argument("--reference", required=True)
    s.add_argument("--render", required=True)
    s.add_argument("--fps", type=float, required=True)
    s.add_argument("--render-fps", type=float)
    s.add_argument("--out", required=True)
    s = command("sheet", sheet, "menyusun banyak gambar dalam satu lembar")
    s.add_argument("images", nargs="+")
    s.add_argument("--labels", nargs="+")
    s.add_argument("--columns", type=int, default=4)
    s.add_argument("--cell", type=int, default=420)
    s.add_argument("--out", required=True)
    a = p.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    cli.run(main)
