import assert from 'node:assert/strict';
import test from 'node:test';
import { cameraPath, damp, fitFov, Follow, place, Quality } from '../templates/threejs/src/r3d/motion.js';

const SHOTS = [
  { target: [0, 0.05, 0], azimuth: 0, elevation: 5, distance: 0.4, fov: 24, shift: [0, 0] },
  { target: [0, 0.09, 0], azimuth: 35, elevation: 20, distance: 0.15, fov: 24, shift: [0.2, 0] },
  { target: [0, 0.03, 0], azimuth: -40, elevation: 2, distance: 0.2, fov: 30, shift: [-0.2, 0] },
];
const STOPS = [0, 0.4, 1];
const flat = (s) => [...s.target, s.azimuth, s.elevation, s.distance, s.fov, ...s.shift];

test('kamera tepat di setiap shot pada perhentiannya', () => {
  const path = cameraPath(SHOTS, STOPS);
  STOPS.forEach((p, i) => flat(path(p)).forEach((v, k) => assert.ok(Math.abs(v - flat(SHOTS[i])[k]) < 1e-9)));
});

test('kamera diam di sekitar perhentian supaya teks bisa dibaca', () => {
  const path = cameraPath(SHOTS, STOPS, 0.25);
  assert.deepEqual(flat(path(0.4)), flat(path(0.33)));
  assert.deepEqual(flat(path(0.4)), flat(path(0.5)));
  assert.notDeepEqual(flat(path(0.4)), flat(path(0.7)));
});

test('nilai tidak pernah melampaui dua shot yang mengapitnya', () => {
  const path = cameraPath(SHOTS, STOPS);
  for (let p = 0; p <= 1.0001; p += 0.002) {
    const i = p < STOPS[1] ? 0 : 1;
    const a = flat(SHOTS[i]), b = flat(SHOTS[i + 1]);
    flat(path(p)).forEach((v, k) => assert.ok(v >= Math.min(a[k], b[k]) - 1e-9 && v <= Math.max(a[k], b[k]) + 1e-9, `p=${p} k=${k} v=${v}`));
  }
});

test('layar tegak punya geseran sendiri, dengan bawaan di atas teks', () => {
  const path = cameraPath([{ ...SHOTS[0], shift: [0, 0] }, { ...SHOTS[1], shift: [0.2, 0] }, { ...SHOTS[2], tall: [0, -0.2] }], STOPS);
  assert.deepEqual(path(0).tall, [0, 0]);
  assert.deepEqual(path(0.4).tall, [0, 0.16]);
  assert.deepEqual(path(1).tall, [0, -0.2]);
});

test('kecepatan kamera kontinu, tanpa sentakan', () => {
  const path = cameraPath(SHOTS, STOPS), h = 0.001;
  const speed = [];
  for (let p = h; p < 1 - h; p += h) speed.push((path(p + h).azimuth - path(p - h).azimuth) / (2 * h));
  const top = Math.max(...speed.map(Math.abs));
  for (let i = 1; i < speed.length; i++) assert.ok(Math.abs(speed[i] - speed[i - 1]) < top * 0.05, `sentakan di ${i * h}`);
});

test('nilai di luar rentang dijepit, satu shot tetap bekerja, urutan salah ditolak', () => {
  const path = cameraPath(SHOTS, STOPS);
  assert.deepEqual(flat(path(-1)), flat(path(0)));
  assert.deepEqual(flat(path(2)), flat(path(1)));
  assert.deepEqual(flat(cameraPath([SHOTS[1]], [0.5])(0.9)), flat(SHOTS[1]));
  assert.throws(() => cameraPath(SHOTS, [0, 0.5]), /jumlah/);
  assert.throws(() => cameraPath(SHOTS, [0, 0.8, 0.5]), /urut/);
});

test('peredam menghasilkan posisi sama pada 30, 60, dan 144 fps', () => {
  const run = (fps) => { let x = 0; for (let i = 0; i < fps; i++) x = damp(x, 1, 6, 1 / fps); return x; };
  assert.ok(Math.abs(run(60) - run(30)) < 1e-9);
  assert.ok(Math.abs(run(60) - run(144)) < 1e-9);
});

test('pengejar tetap bergerak sampai target tercapai, juga bila frame pertama berdurasi nol', () => {
  const f = new Follow(7);
  assert.equal(f.step(0, 0.016), true); // nilai awal langsung dipasang
  assert.equal(f.step(0, 0.016), false);
  assert.equal(f.step(0.5, -0.002), true);
  assert.equal(f.value, 0);
  let n = 0;
  while (f.step(0.5, 1 / 60)) assert.ok(++n < 200);
  assert.equal(f.value, 0.5);
  assert.ok(n > 20);
});

test('pengejar langsung sampai bila gerakan dimatikan', () => {
  const f = new Follow(7);
  f.step(0, 0);
  f.step(0.8, 0.016, true);
  assert.equal(f.value, 0.8);
});

test('azimut 0 berarti depan (+Z), 90 berarti kanan (+X), elevasi ke atas (+Y)', () => {
  const near = (a, b) => a.forEach((v, i) => assert.ok(Math.abs(v - b[i]) < 1e-9, `${a} vs ${b}`));
  near(place({ target: [0, 1, 0], azimuth: 0, elevation: 0, distance: 2 }), [0, 1, 2]);
  near(place({ target: [0, 1, 0], azimuth: 90, elevation: 0, distance: 2 }), [2, 1, 0]);
  near(place({ target: [0, 1, 0], azimuth: 0, elevation: 90, distance: 2 }), [0, 3, 0]);
});

test('di layar sempit lebar bidang pandang dipertahankan', () => {
  const half = (fov, aspect) => Math.tan((fov * Math.PI) / 360) * aspect;
  assert.equal(fitFov(24, 1.6, 1.2), 24);
  assert.ok(Math.abs(half(fitFov(24, 0.5, 1.2), 0.5) - half(24, 1.2)) < 1e-12);
});

const feed = (q, ms, n) => { for (let i = 0; i < n; i++) q.frame(typeof ms === 'function' ? ms() : ms); };

test('kualitas turun bila frame terus lambat, lalu berhenti begitu lancar', () => {
  const seen = [];
  const q = new Quality(['a', 'b', 'c'], (l) => seen.push(l));
  feed(q, () => (q.level === 0 ? 30 : 15), 400);
  assert.deepEqual(seen, ['a', 'b']);
});

test('sepertiga frame yang terlewat sudah cukup untuk menurunkan kualitas', () => { // mediannya masih 16,7 ms, padahal hanya 45 fps
  let i = 0;
  const seen = [], q = new Quality(['a', 'b', 'c'], (l) => seen.push(l));
  feed(q, () => (q.level === 0 && i++ % 3 === 0 ? 33.4 : 16.7), 400);
  assert.deepEqual(seen, ['a', 'b']);
});

test('satu frame tersendat tidak menurunkan kualitas', () => {
  const q = new Quality(['a', 'b'], () => {});
  for (let i = 0; i < 300; i++) q.frame(i % 40 === 0 ? 120 : 14);
  assert.equal(q.level, 0);
});

test('bila menurunkan kualitas tidak membantu, kualitas dikembalikan dan dikunci', () => {
  const seen = [];
  const q = new Quality(['a', 'b', 'c'], (l) => seen.push(l));
  feed(q, 33.3, 1000);
  assert.deepEqual(seen, ['a', 'b', 'c', 'a']);
});

test('bagian halaman yang lebih berat tidak dikira sebagai penurunan yang gagal', () => {
  let i = 0;
  const q = new Quality(['a', 'b', 'c', 'd'], () => {}), load = [22, 40, 60, 40, 22]; // makin dekat ke kaca, makin berat
  feed(q, () => Math.max(load[Math.floor(i++ / 60) % 5] * [1, 0.7, 0.45, 0.25][q.level], 16.7), 900);
  assert.equal(q.level, 3);
});
