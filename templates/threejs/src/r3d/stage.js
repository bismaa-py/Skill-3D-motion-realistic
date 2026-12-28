/* Panggung produk 3D untuk web: renderer, pemuat model, kualitas, dan kamera per bagian halaman.
   Tidak bergantung pada framework; dipakai oleh template Three.js maupun React Three Fiber. */
import * as THREE from 'three';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { traceGlass } from './glass.js';
import { cameraPath, damp, fitFov, Follow, place } from './motion.js';
import { backdrop, contactShadow, environment, studioUniforms } from './studio.js';

window.__R3D__ ??= { ready: false }; // dipasang sejak awal, supaya capture-web.mjs menunggu modelnya dan tidak memotret poster
export const REDUCED = matchMedia('(prefers-reduced-motion: reduce)');
const PHONE = matchMedia('(pointer: coarse)').matches || Math.min(screen.width, screen.height) < 500;
/* Tingkat kualitas selama bergerak. Begitu gerakan berhenti, gambar selalu digambar ulang pada kerapatan penuh.
   scale = kerapatan piksel relatif terhadap layar; transmission = resolusi material kaca bawaan three.js; events = batas kaca yang
   ditelusuri (glass.js); still = cuplikan per piksel untuk gambar diam. */
export const LEVELS = [
  { scale: 1, transmission: 1, events: 10, still: 16 },
  { scale: 0.85, transmission: 0.75, events: 9, still: 12 },
  { scale: 0.7, transmission: 0.6, events: 8, still: 8 },
  { scale: 0.55, transmission: 0.5, events: 7, still: 6 },
  { scale: 0.4, transmission: 0.35, events: 6, still: 4 },
].slice(PHONE ? 2 : 0);

/** Setelan warna yang sama untuk kedua framework. Neutral menjaga warna produk; AgX untuk adegan berkontras tinggi. */
export function tuneRenderer(renderer, { toneMapping = THREE.NeutralToneMapping, exposure = 1 } = {}) {
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = toneMapping;
  renderer.toneMappingExposure = exposure;
  return renderer;
}

/**
 * Memasang cahaya studio, latar, bayangan, dan kaca untuk `model`, yang induknya adalah meja putar. Semuanya dibangun ulang bila
 * konteks GPU sempat hilang. options = { lights, paper?, shadow?, glass? }; paper null berarti latar CSS halaman yang terlihat.
 */
export function lightProduct(renderer, scene, model, { lights, paper, shadow: shade, glass: options }, wake) {
  const uniforms = studioUniforms(lights, paper ?? undefined), room = paper ? backdrop(uniforms) : null, glass = options ? traceGlass(model, options) : null;
  let light, shadow, level = LEVELS[0];
  const clear = () => {
    light?.dispose();
    if (shadow) { shadow.removeFromParent(); shadow.userData.dispose(); }
  };
  const build = () => {
    clear();
    glass?.table.removeFromParent(); // meja bukan bagian dari produk, jadi tidak ikut dihitung sebagai bayangan
    light = environment(renderer, uniforms, new THREE.Box3().setFromObject(model).getCenter(new THREE.Vector3()).y);
    scene.environment = light.texture;
    shadow = contactShadow(renderer, model, shade);
    model.parent.add(shadow);
    if (glass) { model.add(glass.table); glass.setLight(uniforms, shadow); }
    wake();
  };
  const lost = (e) => e.preventDefault(), canvas = renderer.domElement;
  canvas.addEventListener('webglcontextlost', lost);
  canvas.addEventListener('webglcontextrestored', build);
  if (room) scene.add(room);
  build();
  return {
    setLevel(l) { level = l; },
    /** Dipanggil sebelum setiap render: ringan selama bergerak, lalu satu gambar penuh yang dihaluskan begitu diam. */
    refine(stopped) {
      const ratio = Math.min(devicePixelRatio, 2) * (stopped ? 1 : level.scale);
      if (renderer.getPixelRatio() !== ratio) renderer.setPixelRatio(ratio);
      renderer.transmissionResolutionScale = stopped ? 1 : level.transmission;
      glass?.setQuality(stopped ? { samples: level.still, events: LEVELS[0].events } : { samples: 1, events: level.events });
    },
    dispose() {
      canvas.removeEventListener('webglcontextlost', lost);
      canvas.removeEventListener('webglcontextrestored', build);
      clear();
      glass?.dispose();
      if (room) { room.removeFromParent(); room.geometry.dispose(); room.material.dispose(); }
      scene.environment = null;
    },
  };
}

export const extendLoader = (loader) => loader.setMeshoptDecoder(MeshoptDecoder);

/** Memuat GLB (boleh terkompresi Meshopt). ktx2: folder berisi basis_transcoder, hanya bila teksturnya KTX2. */
export async function loadModel(url, { renderer, ktx2, onProgress } = {}) {
  const loader = extendLoader(new GLTFLoader());
  if (ktx2) {
    const { KTX2Loader } = await import('three/addons/loaders/KTX2Loader.js');
    loader.setKTX2Loader(new KTX2Loader().setTranscoderPath(ktx2).detectSupport(renderer));
  }
  return (await loader.loadAsync(url, onProgress)).scene;
}

/** Menimpa properti material berdasarkan namanya, untuk hal yang tidak ikut terbawa GLB. Nama yang meleset dilaporkan. */
export function tuneMaterials(root, overrides = {}) {
  const missing = new Set(Object.keys(overrides));
  root.traverse((o) => {
    for (const m of [o.material ?? []].flat()) {
      if (!overrides[m.name]) continue;
      missing.delete(m.name);
      for (const [k, v] of Object.entries(overrides[m.name])) m[k]?.isColor ? m[k].set(...[v].flat()) : (m[k] = v);
      m.needsUpdate = true;
    }
  });
  if (missing.size) console.error(`Material tidak ada di model: ${[...missing].join(', ')}`);
  return root;
}

/** Membebaskan geometri, material, dan tekstur dari memori GPU. */
export function disposeAll(root) {
  root.traverse((o) => {
    o.geometry?.dispose();
    for (const m of [o.material ?? []].flat()) {
      for (const v of Object.values(m)) if (v?.isTexture) v.dispose();
      m.dispose();
    }
    o.userData.dispose?.();
  });
}

const clamp = (x) => Math.min(Math.max(x, 0), 1), UP = new THREE.Vector3(0, 1, 0);

/**
 * Menghubungkan kamera ke bagian halaman: setiap elemen [data-shot] menahan satu shot saat berada di tengah layar.
 * `turn` adalah putaran meja putar: produk yang berputar menurut azimut shot, sedangkan cahaya dan latar tetap di tempatnya.
 * Yang diredam hanya posisi scroll, sehingga kamera selalu berada di jalurnya. Dengan prefers-reduced-motion, kamera
 * langsung berpindah ke shot terdekat tanpa perjalanan.
 */
export class Director {
  constructor(camera, shots, sections, { designAspect = 1.2, wake = () => {} } = {}) {
    Object.assign(this, { camera, shots, sections, designAspect, wake, scroll: new Follow(7), moving: false, steady: false, yaw: 0, turn: 0, spin: 0, dragAt: 0, view: null, last: '', cleanup: [] });
    this.listen(window, 'scroll', () => wake(), { passive: true });
    this.listen(REDUCED, 'change', () => wake());
    this.measure();
  }

  listen(target, type, fn, options) {
    target.addEventListener(type, fn, options);
    this.cleanup.push(() => target.removeEventListener(type, fn, options));
  }

  /** Dipanggil saat ukuran halaman berubah. */
  measure() {
    this.range = Math.max(document.documentElement.scrollHeight - innerHeight, 1);
    this.stops = [];
    for (const s of this.sections) {
      const r = s.getBoundingClientRect();
      this.stops.push(Math.max(clamp((r.top + scrollY + r.height / 2 - innerHeight / 2) / this.range), (this.stops.at(-1) ?? -1) + 1e-4));
    }
    this.path = cameraPath(this.sections.map((s) => {
      if (!this.shots[s.dataset.shot]) throw new Error(`shot "${s.dataset.shot}" tidak ada di daftar SHOTS`);
      return this.shots[s.dataset.shot];
    }), this.stops);
    this.last = '';
    this.wake();
  }

  /** Geser mendatar (atau panah kiri/kanan) untuk memutar produk; gerakan tegak tetap menggulir halaman. */
  enableDrag(element) {
    let x = null;
    element.style.touchAction = 'pan-y';
    this.listen(element, 'pointerdown', (e) => { if (e.button === 0) { x = e.clientX; this.spin = 0; element.setPointerCapture(e.pointerId); } });
    this.listen(element, 'pointermove', (e) => {
      if (x === null) return;
      const turn = ((e.clientX - x) / Math.max(innerWidth, 600)) * Math.PI * 2;
      x = e.clientX;
      this.yaw += turn;
      this.spin = REDUCED.matches ? 0 : turn * 40;
      this.dragAt = this.goal();
      this.wake();
    });
    for (const type of ['pointerup', 'pointercancel']) this.listen(element, type, () => { x = null; this.wake(); });
    this.listen(element, 'keydown', (e) => {
      const turn = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
      if (!turn) return;
      e.preventDefault();
      this.yaw += (turn * Math.PI) / 12;
      this.dragAt = this.goal();
      this.wake();
    });
    this.dragging = () => x !== null;
  }

  goal() { return clamp(scrollY / this.range); }

  /**
   * Memperbarui kamera. Hasilnya true selama masih ada gerakan, termasuk saat kamera sedang ditahan di sebuah shot
   * tetapi posisi scroll belum tercapai. `steady` berarti frame sebelumnya juga bergerak, jadi durasinya layak diukur.
   */
  update(dt, width, height) {
    const goal = this.goal(), still = REDUCED.matches || this.view !== null;
    this.steady = this.moving;
    dt = Math.min(Math.max(dt, 0), this.steady ? 0.1 : 1 / 60); // jeda diam bukan bagian dari gerakan
    let moving = this.scroll.step(goal, dt, still);
    if (!this.dragging?.()) {
      const before = this.yaw;
      this.yaw += this.spin * dt;
      this.spin = Math.abs(this.spin) < 1e-3 ? 0 : damp(this.spin, 0, 3.5, dt);
      if (this.yaw && Math.abs(goal - this.dragAt) > 0.03) { // pindah bagian: produk kembali menghadap depan
        this.yaw = Math.atan2(Math.sin(this.yaw), Math.cos(this.yaw));
        this.yaw = still || Math.abs(this.yaw) < 1e-4 ? 0 : damp(this.yaw, 0, 5, dt);
      }
      moving ||= this.yaw !== before;
    }
    const nearest = () => this.stops.reduce((a, b) => (Math.abs(b - goal) < Math.abs(a - goal) ? b : a));
    const base = this.path(REDUCED.matches ? nearest() : this.scroll.value);
    const shot = this.view ? { ...this.path(this.stops[0]), shift: [0, 0], tall: [0, 0], azimuth: this.view[0], elevation: Math.min(Math.max(this.view[1], -89), 89) } : base;
    const state = JSON.stringify([shot, this.yaw, width, height]);
    this.moving = moving || state !== this.last;
    if (state === this.last) return this.moving;
    this.last = state;
    const c = this.camera, aspect = width / height;
    const table = (-shot.azimuth * Math.PI) / 180;
    this.turn = table + this.yaw;
    c.position.set(...place(shot)).applyAxisAngle(UP, table);
    c.up.copy(UP);
    c.lookAt(new THREE.Vector3(...shot.target).applyAxisAngle(UP, table));
    c.fov = fitFov(shot.fov, aspect, this.designAspect);
    // Pergeseran lensa, seperti kamera arsitektur: produk memberi ruang untuk teks tanpa mengubah perspektifnya.
    const [dx, dy] = aspect < 1 ? shot.tall : shot.shift;
    c.setViewOffset(width, height, -dx * width, dy * height, width, height);
    return this.moving;
  }

  dispose() { for (const f of this.cleanup) f(); }
}

/** 'siap' menampilkan kanvas; 'gagal' membiarkan poster diam tetap tampil (style.css) dan tidak lagi ditunggu capture-web.mjs. */
export function status(value) {
  document.documentElement.dataset.gl = value;
  if (value === 'gagal') window.__R3D__ = { ready: true };
}

/** Pintu untuk scripts/capture-web.mjs: kesiapan, statistik renderer, perhentian kamera, dan sudut uji. */
export function installQA(renderer, director, extra = {}) {
  window.__R3D__ = {
    ready: true,
    stats: () => ({ draw_calls: renderer.info.render.calls, triangles: renderer.info.render.triangles, geometries: renderer.info.memory.geometries,
      textures: renderer.info.memory.textures, programs: renderer.info.programs?.length, pixel_ratio: renderer.getPixelRatio(), ...extra.stats?.() }),
    stops: () => [...director.stops],
    setView: (azimuth, elevation = 0) => { director.view = azimuth === null ? null : [azimuth, elevation]; director.wake(); },
  };
}
