"""Simulasi bola basket jatuh ke lantai kayu. Hasilnya gerak.json, dibaca bola.py.

python simulasi.py --fps 60 --seconds 5

Model kontak mengikuti Tadrist & Darbois Texier (arXiv 1708.01282): bola berisi udara bertekanan P bertumpu pada bidang datar
seluas 2 pi R d, jadi gayanya seperti pegas k = 2 pi R P. Bola tetap berbentuk tudung bola selama kontak, tidak menggembung.
Peredamnya dicari sampai pantulan pertama 1.060 mm dari jatuh 1.800 mm (aturan FIBA: 1.035-1.085 mm).
"""
import argparse
import json
import math
from pathlib import Path

G, AIR, CD = 9.81, 1.20, 0.50
R, M, P = 0.760 / (2 * math.pi), 0.600, 58500.0
K = 2 * math.pi * R * P
INERTIA = 0.62 * M * R * R  # bola berongga berdinding tebal; kulit tipis 0,667, bola pejal 0,4
MU = 0.65                   # karet dan kulit di atas pernis kering


def step(s, c, dt):
    """s = [x, y, z, vx, vy, vz, wx, wy, wz, qw, qx, qy, qz]; z = tinggi pusat bola di atas lantai."""
    x, y, z, vx, vy, vz, wx, wy, wz, qw, qx, qy, qz = s
    speed = math.sqrt(vx * vx + vy * vy + vz * vz)
    drag = 0.5 * AIR * CD * math.pi * R * R * speed / M
    ax, ay, az = -drag * vx, -drag * vy, -G - drag * vz
    d = R - z
    if d > 0:
        n = max(K * d - c * vz, 0.0)
        az += n / M
        arm = z  # jarak pusat bola ke lantai
        ux, uy = vx - wy * arm, vy + wx * arm  # kecepatan geser titik kontak
        slip = math.hypot(ux, uy)
        f = MU * n * min(1.0, slip / 0.02) / max(slip, 1e-9)
        fx, fy = -f * ux, -f * uy
        ax, ay = ax + fx / M, ay + fy / M
        wx, wy = wx + arm * fy / INERTIA * dt, wy - arm * fx / INERTIA * dt
        roll = 0.004 * n * R / INERTIA * dt  # hambatan guling
        w = math.sqrt(wx * wx + wy * wy)
        if w > 0:
            k = max(0.0, 1 - roll / w)
            wx, wy = wx * k, wy * k
        wz *= max(0.0, 1 - 0.6 * dt)
    vx, vy, vz = vx + ax * dt, vy + ay * dt, vz + az * dt
    x, y, z = x + vx * dt, y + vy * dt, z + vz * dt
    h = dt / 2
    dq = (-(wx * qx + wy * qy + wz * qz), wx * qw + wy * qz - wz * qy, wy * qw + wz * qx - wx * qz, wz * qw + wx * qy - wy * qx)
    qw, qx, qy, qz = qw + h * dq[0], qx + h * dq[1], qy + h * dq[2], qz + h * dq[3]
    m = math.sqrt(qw * qw + qx * qx + qy * qy + qz * qz)
    return [x, y, z, vx, vy, vz, wx, wy, wz, qw / m, qx / m, qy / m, qz / m]


def run(c, seconds, start, dt=2e-5, every=0):
    s, out, hits, peak, inside, t0, deep = list(start), [], [], [], False, 0.0, 0.0
    for i in range(int(round(seconds / dt)) + 1):
        if every and i % every == 0:
            out.append([i * dt, *s[:3], *s[9:13], max(R - s[2], 0.0)])
        was = s[5]
        s = step(s, c, dt)
        if s[2] < R and not inside:
            inside, t0, deep = True, i * dt, 0.0
        if inside:
            deep = max(deep, R - s[2])
            if s[2] >= R:
                inside = False
                hits.append({"time": t0, "contact_ms": (i * dt - t0) * 1000, "squash_mm": deep * 1000})
        if was > 0 >= s[5] and s[2] > R:
            peak.append({"time": i * dt, "height_mm": (s[2] - R) * 1000})
    return s, out, hits, peak


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--fps", type=int, default=60)
    a.add_argument("--seconds", type=float, default=5.0)
    a.add_argument("--sub", type=int, default=16, help="sampel per frame; kontak hanya 11 ms, jadi harus jauh lebih rapat dari frame")
    a.add_argument("--out", type=Path, default=Path("gerak.json"))
    a = a.parse_args()
    # Dilepas dari 1.800 mm dengan dorongan kecil ke samping. Gesekan mengubah putaran pada sumbu mendatar menjadi laju ke samping, jadi
    # sebagian besar putarannya diletakkan pada sumbu tegak: tetap terlihat berputar, dan bola tetap di dalam bingkai selama 5 detik.
    spin = 1.1 * 2 * math.pi
    start = [-0.30, 0.0, 1.8 + R, 0.08, 0.0, 0.0, 0.08 * spin, 0.56 * spin, 0.80 * spin, 0.86, 0.32, 0.28, 0.28]
    lo, hi = 0.0, 200.0
    for _ in range(22):  # makin besar redaman, makin rendah pantulannya
        c = (lo + hi) / 2
        lo, hi = (c, hi) if run(c, 1.6, start, 1e-4 / 4)[3][0]["height_mm"] > 1060 else (lo, c)
    dt = 1 / (a.fps * a.sub * 40)
    _, probe, hits, _ = run(c, 0.7, start, dt, 40)
    # Kontak pertama (11 ms) lebih singkat dari satu frame. Mulainya digeser kurang dari satu frame supaya puncak gepengnya
    # jatuh tepat di tengah bukaan rana; geraknya sendiri tidak diubah.
    peak = max(probe, key=lambda r: r[8])[0]
    shift = (-peak * a.fps) % 1 / a.fps
    _, out, hits, peaks = run(c, a.seconds, start, dt, 40)
    hold = [[0.0, *out[0][1:]]] if shift > 0 else []
    rows = hold + [[r[0] + shift, *r[1:]] for r in out]
    e = math.sqrt(peaks[0]["height_mm"] / 1800)
    print(f"k = {K / 1000:.1f} kN/m, redaman {c:.2f} N s/m, koefisien pantul efektif {e:.3f}, mulai jatuh pada {shift * 1000:.1f} ms")
    for i, h in enumerate(hits[:8]):
        print(f"pantulan {i + 1}: t = {h['time'] + shift:.3f} dtk, kontak {h['contact_ms']:.1f} ms, gepeng {h['squash_mm']:.1f} mm ({h['squash_mm'] / (2 * R * 1000):.1%} diameter)"
              + (f", naik ke {peaks[i]['height_mm']:.0f} mm" if i < len(peaks) else ""))
    ok = 1035 <= peaks[0]["height_mm"] <= 1085 and 9 <= hits[0]["contact_ms"] <= 13 and all(p["height_mm"] > q["height_mm"] for p, q in zip(peaks, peaks[1:]))
    a.out.write_text(json.dumps({"fps": a.fps, "radius_m": R, "shift_s": shift, "hits": hits, "peaks": peaks, "columns": "t x y z qw qx qy qz squash",
                                 "samples": [[round(v, 7) for v in r] for r in rows]}))
    print("SESUAI aturan dan data ukur" if ok else "MELESET dari aturan atau data ukur", "->", a.out)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
