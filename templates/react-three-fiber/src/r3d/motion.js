/* Logika gerak tanpa dependensi: jalur kamera, peredam, dan pengatur kualitas. Bisa diuji langsung di Node. */

const lerp = (a, b, t) => a * (1 - t) + b * t; // tepat di kedua ujung, jadi "kamera diam" bisa dideteksi
const ease = (t) => t * t * t * (t * (t * 6 - 15) + 10); // kecepatan dan percepatan nol di kedua ujung

/**
 * Kamera sebagai fungsi posisi scroll. Interpolasi memakai sudut dan jarak, bukan koordinat, supaya kamera
 * mengitari produk dan tidak pernah memotong menembusnya.
 * shot = { target: [x, y, z], azimuth, elevation, distance, fov, shift: [x, y], tall? }; tall = shift untuk layar tegak, tempat teks
 * berada di bawah produk (bawaan: produk naik 16%). stops = posisi 0..1 yang urut naik.
 * hold = bagian dari jarak antar perhentian saat kamera diam, supaya teks sempat dibaca.
 */
export function cameraPath(shots, stops, hold = 0.25) {
  const tall = (s) => s.tall ?? [0, s.shift?.[0] ? 0.16 : 0];
  if (shots.length !== stops.length || !shots.length) throw new Error(`jumlah shot (${shots.length}) dan perhentian (${stops.length}) harus sama`);
  if (stops.some((s, i) => i && s <= stops[i - 1])) throw new Error('perhentian harus urut naik');
  const blend = (a, b, t) => ({
    target: a.target.map((v, k) => lerp(v, b.target[k], t)),
    azimuth: lerp(a.azimuth, b.azimuth, t),
    elevation: lerp(a.elevation, b.elevation, t),
    distance: lerp(a.distance, b.distance, t),
    fov: lerp(a.fov, b.fov, t),
    shift: [0, 1].map((k) => lerp(a.shift?.[k] ?? 0, b.shift?.[k] ?? 0, t)),
    tall: [0, 1].map((k) => lerp(tall(a)[k], tall(b)[k], t)),
  });
  return (p) => {
    let i = stops.findIndex((s) => s > p) - 1;
    if (p <= stops[0]) i = 0;
    else if (i < 0) return blend(shots.at(-1), shots.at(-1), 0);
    if (shots.length === 1) return blend(shots[0], shots[0], 0);
    const t = (p - stops[i]) / (stops[i + 1] - stops[i]);
    return blend(shots[i], shots[i + 1], ease(Math.min(Math.max((t - hold) / (1 - 2 * hold), 0), 1)));
  };
}

/** Mendekati target secara eksponensial; hasilnya sama di layar 30, 60, maupun 144 Hz. */
export const damp = (from, to, rate, seconds) => lerp(to, from, Math.exp(-rate * seconds));

/** Nilai yang mengejar target dengan peredam. step() menghasilkan true sampai target benar-benar tercapai. */
export class Follow {
  constructor(rate) { this.rate = rate; this.value = null; }

  step(goal, seconds, instant = false) {
    if (this.value === goal) return false;
    if (this.value === null || instant) { this.value = goal; return true; }
    this.value = damp(this.value, goal, this.rate, Math.max(seconds, 0));
    if (Math.abs(this.value - goal) < 1e-4) this.value = goal;
    return true;
  }
}

/** Posisi kamera dunia. Azimut 0 = depan (+Z), 90 = kanan (+X); Y ke atas. */
export function place({ target, azimuth, elevation, distance }) {
  const a = (azimuth * Math.PI) / 180, e = (elevation * Math.PI) / 180;
  return [target[0] + distance * Math.cos(e) * Math.sin(a), target[1] + distance * Math.sin(e), target[2] + distance * Math.cos(e) * Math.cos(a)];
}

/** FOV vertikal yang menjaga lebar bidang pandang saat layar lebih sempit dari rancangan (ponsel tegak). */
export const fitFov = (fov, aspect, designAspect) =>
  aspect >= designAspect ? fov : (2 * Math.atan((Math.tan((fov * Math.PI) / 360) * designAspect) / aspect) * 180) / Math.PI;

/**
 * Menurunkan kualitas satu tingkat setiap kali lebih dari seperempat frame melewati anggaran. Median tidak dipakai: di layar 60 Hz ia
 * tetap 16,7 ms walaupun sepertiga frame terlewat. Bila tingkat terendah sama lambatnya dengan yang tertinggi (layar dibatasi 30 Hz,
 * atau CPU yang lambat), GPU bukan penyebabnya, jadi kualitas dikembalikan penuh dan dikunci.
 */
export class Quality {
  constructor(levels, apply, { budget = 1000 / 50, window = 30, settle = 6 } = {}) {
    Object.assign(this, { levels, apply, budget, window, settle, level: 0, locked: false, first: null, skip: settle, samples: [] });
    apply(levels[0]);
  }

  frame(ms) {
    if (this.locked || ms > 250) return;
    if (this.skip > 0) { this.skip--; return; }
    this.samples.push(ms);
    if (this.samples.length < this.window) return;
    const slow = this.samples.sort((a, b) => a - b)[Math.floor(this.window * 0.75)];
    this.samples = [];
    if (slow <= this.budget) return;
    this.first ??= slow;
    if (this.level < this.levels.length - 1) this.set(this.level + 1);
    else if (slow > this.first * 0.95) { this.locked = true; this.set(0); }
  }

  set(level) {
    this.level = level;
    this.skip = this.settle;
    this.apply(this.levels[level]);
  }
}
