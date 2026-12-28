/* Dijalankan dari salinan template yang punya node_modules (lihat test_templates.py). */
import assert from 'node:assert/strict';
import test from 'node:test';
import * as THREE from 'three';
import { prepare } from './src/r3d/glass.js';

/* Gelas kotak 40 x 60 x 40 mm: dinding 3 mm, dasar 10 mm, terbuka di atas, berisi cairan setinggi 40 mm dari lantai meja. */
function box(w, h, d, y, flip = false, open = false) {
  const g = new THREE.BoxGeometry(w, h, d, 1, 6, 1).translate(0, y + h / 2, 0).toNonIndexed();
  const keep = [], p = g.attributes.position, n = g.attributes.normal;
  for (let i = 0; i < p.count; i += 3) {
    if (open && n.getY(i) > 0.5) continue;
    keep.push(...(flip ? [i, i + 2, i + 1] : [i, i + 1, i + 2]));
  }
  const pick = (a, s) => new THREE.Float32BufferAttribute(keep.flatMap((i) => [a.getX(i) * s, a.getY(i) * s, a.getZ(i) * s]), 3);
  return new THREE.BufferGeometry().setAttribute('position', pick(p, 1)).setAttribute('normal', pick(n, flip ? -1 : 1));
}
const mesh = (geometry, name, extra) => new THREE.Mesh(geometry, new THREE.MeshPhysicalMaterial({ name, ...extra }));
function cup() {
  const root = new THREE.Group();
  root.add(mesh(box(0.04, 0.06, 0.04, 0, false, true), 'kaca'), mesh(box(0.034, 0.05, 0.034, 0.01, true, true), 'kaca'),
    mesh(box(0.034, 0.03, 0.034, 0.01), 'cairan'), mesh(new THREE.SphereGeometry(0.004, 12, 8).translate(0, 0.02, 0), 'bola', { color: 0xff0000, metalness: 1, roughness: 0.2 }));
  return root;
}
const kinds = (g) => Array.from({ length: g.attributes.surface.count }, (_, i) => ({ y: g.attributes.position.getY(i), x: g.attributes.position.getX(i), z: g.attributes.position.getZ(i), kind: g.attributes.surface.getW(i), ny: g.attributes.surface.getY(i) }));

test('tinggi cairan dibaca dari garis sentuhnya di kaca', () => {
  assert.ok(Math.abs(prepare(cup(), { glass: 'kaca', liquid: 'cairan' }).level - 0.04) < 1e-6);
});

test('dari cairan hanya permukaan atas yang dilacak; dinding basahnya sudah diwakili kaca', () => {
  const top = kinds(prepare(cup(), { glass: 'kaca', liquid: 'cairan' }).geometry).filter((v) => v.kind === 2);
  assert.ok(top.length >= 3);
  assert.ok(top.every((v) => Math.abs(v.y - 0.04) < 1e-6 && v.ny > 0.99));
});

test('dinding rongga dibedakan dari dinding luar', () => {
  const glass = kinds(prepare(cup(), { glass: 'kaca', liquid: 'cairan' }).geometry).filter((v) => v.kind < 1.5);
  const inside = (v) => Math.abs(v.x) < 0.0171 && Math.abs(v.z) < 0.0171 && v.y > 0.009;
  for (const v of glass.filter((v) => v.y < 0.0395)) assert.equal(v.kind, inside(v) ? 1 : 0, JSON.stringify(v));
  assert.ok(glass.some((v) => v.kind === 1) && glass.some((v) => v.kind === 0));
});

test('benda di dalam membawa warna dan sifat logamnya', () => {
  const p = prepare(cup(), { glass: 'kaca', liquid: 'cairan' });
  assert.deepEqual(p.solids.map((m) => m.name), ['bola']);
  assert.ok(kinds(p.geometry).some((v) => v.kind === 3));
});

test('posisi ikut transformasi node, termasuk skala kuantisasi', () => {
  const root = cup();
  for (const m of [...root.children]) { m.geometry.scale(100, 100, 100); m.scale.setScalar(0.01); m.position.y = 0.5; }
  const p = prepare(root, { glass: 'kaca', liquid: 'cairan' });
  assert.ok(Math.abs(p.level - 0.54) < 1e-6);
});

test('kaca tanpa cairan tidak punya bagian basah', () => {
  const root = cup();
  root.remove(root.children[2]);
  const p = prepare(root, { glass: 'kaca' });
  assert.ok(kinds(p.geometry).every((v) => v.kind === 0 || v.kind >= 3));
});

test('nama material yang salah dilaporkan, bukan didiamkan', () => {
  assert.throws(() => prepare(cup(), { glass: 'gelas' }), /gelas.*kaca/s);
});
