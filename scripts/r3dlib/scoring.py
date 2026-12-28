"""Kartu skor berbobot. Hanya angka hasil pengukuran yang masuk skor; perkiraan visual selalu dipisah."""
from __future__ import annotations

import numpy as np

from . import evidence as ev

WEIGHTS = {"geometry_silhouette": 20, "dimensions_proportions": 15, "volume_depth": 15, "materials_textures": 20,
           "lighting_optical": 10, "motion_physics": 15, "rendering_quality": 5}
LABELS = {"geometry_silhouette": "Geometry dan siluet", "dimensions_proportions": "Dimensi dan proporsi",
          "volume_depth": "Volume dan kedalaman struktur", "materials_textures": "Material dan tekstur",
          "lighting_optical": "Cahaya dan respons optik", "motion_physics": "Gerak dan fisika",
          "rendering_quality": "Mutu render"}

# Titik kalibrasi (nilai ukur -> skor), di antaranya diinterpolasi lurus. Dijelaskan di references/visual-validation.md.
RUBRIC = {
    "silhouette_iou": [(0.60, 0), (0.80, 40), (0.90, 70), (0.95, 85), (0.98, 95), (0.99, 99), (1.0, 100)],
    "boundary_p95_relative": [(0, 100), (0.0025, 99), (0.005, 95), (0.01, 88), (0.02, 72), (0.05, 35), (0.10, 0)],
    "dimension_error": [(0, 100), (0.01, 99), (0.02, 93), (0.05, 80), (0.10, 60), (0.25, 0)],
    "volume_relative_error": [(0, 100), (0.01, 99), (0.03, 92), (0.08, 78), (0.15, 55), (0.40, 0)],
    "surface_mean_relative": [(0, 100), (0.002, 99), (0.005, 93), (0.01, 85), (0.03, 55), (0.08, 0)],
    "delta_e_mean": [(0, 100), (1, 99), (2, 94), (4, 84), (8, 62), (15, 30), (25, 0)],
    "texture_distance": [(0, 100), (0.03, 99), (0.10, 90), (0.25, 68), (0.5, 30), (0.8, 0)],
    "ssim": [(0.2, 0), (0.5, 40), (0.75, 70), (0.9, 88), (0.97, 97), (0.99, 99), (1.0, 100)],
    "lpips": [(0, 100), (0.02, 99), (0.08, 90), (0.2, 70), (0.4, 35), (0.7, 0)],
    "luma_correlation": [(0, 0), (0.5, 40), (0.8, 72), (0.92, 88), (0.98, 97), (0.995, 99), (1.0, 100)],
    "exposure_difference": [(0, 100), (0.01, 99), (0.03, 93), (0.08, 78), (0.2, 40), (0.4, 0)],
    "trajectory_rms_relative": [(0, 100), (0.01, 99), (0.03, 92), (0.08, 75), (0.2, 35), (0.4, 0)],
    "gravity_relative_error": [(0, 100), (0.02, 99), (0.05, 90), (0.15, 60), (0.4, 0)],
    "target_relative_error": [(0, 100), (0.02, 99), (0.05, 90), (0.15, 60), (0.4, 0)],
    "penetration_relative": [(0, 100), (0.002, 99), (0.01, 85), (0.05, 30), (0.1, 0)],
    "noise_sigma": [(0, 100), (0.002, 99), (0.005, 92), (0.012, 75), (0.03, 30), (0.06, 0)],
    "flicker": [(0, 100), (0.0015, 99), (0.004, 90), (0.012, 60), (0.04, 0)],
    "fireflies": [(0, 100), (3, 90), (20, 60), (100, 0)],
    "clipped_fraction": [(0, 100), (0.005, 99), (0.02, 90), (0.08, 60), (0.3, 0)],
}
MATERIAL = ("delta_e_mean", "texture_distance", "ssim", "lpips")
LIGHT = ("luma_correlation", "exposure_difference")
MOTION = ("trajectory_rms_relative", "gravity_relative_error", "target_relative_error", "penetration_relative")
QUALITY = ("noise_sigma", "flicker", "fireflies", "clipped_fraction")


def grade(metric, value):
    xs, ys = zip(*RUBRIC[metric])
    return float(np.interp(float(value), xs, ys))


def evaluate(folder, static=False):
    """Menilai semua bukti di folder. static=True untuk objek tanpa gerak: bobot gerak dibagi ke kategori lain."""
    everything = ev.load_all(folder)
    stale = [f"{e.path.name}: {e.stale}" for e in everything if e.stale]
    items = [e for e in everything if not e.stale]
    found = {k: [] for k in WEIGHTS}       # (metrik, nilai, skor, sumber)
    estimates = {}

    def add(cat, metric, value, source):
        if value is not None:
            found[cat].append({"metric": metric, "value": float(value), "score": round(grade(metric, value), 1), "source": source})

    views, dims_verified, dims_loose = [], [], []
    for e in items:
        m, name = e.metrics, e.path.name
        if e.kind == "comparison":
            views.append(e)
            add("geometry_silhouette", "silhouette_iou", m.get("silhouette_iou"), name)
            add("geometry_silhouette", "boundary_p95_relative", m.get("boundary_p95_relative"), name)
            if e.context.get("held_out"):
                add("volume_depth", "silhouette_iou", m.get("silhouette_iou"), f"{name} (sudut held-out)")
            if e.context.get("lighting_matched"):
                for k in MATERIAL:
                    add("materials_textures", k, m.get(k), name)
                for k in LIGHT:
                    add("lighting_optical", k, m.get(k), name)
        elif e.kind == "geometry":
            for d in m.get("dimensions", []):
                (dims_verified if d.get("status") == "verified" else dims_loose).append((d, name))
            add("volume_depth", "volume_relative_error", m.get("volume_relative_error"), name)
            add("volume_depth", "surface_mean_relative", m.get("surface_mean_relative"), name)
        elif e.kind == "motion":
            for k in MOTION:
                add("motion_physics", k, m.get(k), name)
            add("rendering_quality", "flicker", m.get("flicker"), name)
        elif e.kind == "inspection":
            for k in QUALITY:
                add("rendering_quality", k, m.get(k), name)
        elif e.kind == "estimate":
            for cat, v in m.items():
                if cat not in WEIGHTS:
                    raise ev.EvidenceError(f"{name}: kategori tidak dikenal '{cat}'")
                if not str(v.get("reason", "")).strip():
                    raise ev.EvidenceError(f"{name}: perkiraan untuk {cat} harus disertai alasan (reason)")
                if not 0 <= float(v.get("score", -1)) <= 100:
                    raise ev.EvidenceError(f"{name}: skor {cat} harus 0 sampai 100")
                estimates[cat] = {"score": float(v["score"]), "reason": v["reason"], "source": name}
    for d, name in dims_verified:
        add("dimensions_proportions", "dimension_error", abs(d["relative_error"]), f"{name}: {d['name']}")

    motion_na = static and not found["motion_physics"]
    active = {k: w for k, w in WEIGHTS.items() if not (motion_na and k == "motion_physics")}
    factor = 100.0 / sum(active.values())
    categories = {}
    for k, w in WEIGHTS.items():
        c = {"label": LABELS[k], "weight": round(w * factor, 2) if k in active else 0.0, "score": None, "details": found[k]}
        if k not in active:
            c.update(status="not_applicable", note="objek statis; bobot dibagi ke kategori lain")
        elif found[k]:
            c.update(status="measured", score=round(float(np.mean([d["score"] for d in found[k]])), 1))
        elif k == "dimensions_proportions" and dims_loose:
            err = [abs(d["relative_error"]) for d, _ in dims_loose]
            c.update(status="estimated", score=round(float(np.mean([grade("dimension_error", x) for x in err])), 1),
                     note="ukuran acuannya sendiri belum terverifikasi")
        elif k in estimates:
            c.update(status="estimated", score=estimates[k]["score"], note=estimates[k]["reason"])
        else:
            unlit = k in ("materials_textures", "lighting_optical") and views
            c.update(status="unverified", note="ada perbandingan foto, tetapi cahaya rendernya belum dicocokkan, jadi warnanya tidak dinilai" if unlit else "belum ada bukti")
        categories[k] = c

    measured = [c for c in categories.values() if c["status"] == "measured"]
    estimated = [c for c in categories.values() if c["status"] == "estimated"]
    weigh = lambda cs: round(sum(c["score"] * c["weight"] for c in cs) / sum(c["weight"] for c in cs), 1) if cs else None
    weight = round(sum(c["weight"] for c in measured), 1)
    score = weigh(measured)

    reasons = []
    missing = [c["label"] for c in categories.values() if c["status"] in ("estimated", "unverified")]
    if missing:
        reasons.append("belum terukur: " + ", ".join(missing))
    if score is None or score < 99:
        reasons.append(f"skor terukur {score if score is not None else '-'} di bawah 99")
    if len(views) < 3:
        reasons.append(f"baru {len(views)} sudut dibandingkan, minimal 3")
    if not any(v.context.get("held_out") for v in views):
        reasons.append("tidak ada sudut held-out (sudut yang tidak dipakai saat modeling)")
    worst = max((abs(d["relative_error"]) for d, _ in dims_verified), default=None)
    if worst is None:
        reasons.append("tidak ada dimensi acuan berstatus verified")
    elif worst > 0.01:
        reasons.append(f"error dimensi terbesar {worst:.1%}, batasnya 1%")
    if any((v.metrics.get("camera_rms_relative") is None or v.metrics["camera_rms_relative"] > 0.005) for v in views):
        reasons.append("ada perbandingan tanpa camera matching yang memadai (galat proyeksi maksimal 0,5% diagonal)")
    if stale:
        reasons.append("ada bukti kedaluwarsa")
    return {"categories": categories, "measured_score": score, "measured_weight": weight, "estimated_score": weigh(estimated),
            "stale": stale, "claim_99": {"allowed": not reasons, "reasons": reasons}, "evidence_files": len(items)}
