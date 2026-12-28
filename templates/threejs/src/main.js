import * as THREE from 'three';
import { Quality } from './r3d/motion.js';
import { Director, disposeAll, installQA, LEVELS, lightProduct, loadModel, status, tuneMaterials, tuneRenderer } from './r3d/stage.js';
import { GLASS, KEY_ASPECT, LIGHTS, MATERIALS, MODEL, PAPER, SHADOW, SHOTS, TONE } from './product.js';

const canvas = document.querySelector('#panggung');

async function start() {
  const renderer = tuneRenderer(new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'high-performance' }), TONE);
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(30, 1, 0.005, 20), turntable = new THREE.Group();
  scene.add(turntable);
  let running = false, last = 0, dirty = true, refined = false, level, stage;

  const director = new Director(camera, SHOTS, [...document.querySelectorAll('[data-shot]')], { designAspect: KEY_ASPECT, wake });
  director.enableDrag(canvas);

  // Render hanya saat ada yang berubah, lalu sekali lagi dengan mutu penuh. Halaman yang diam tidak memakan baterai.
  function wake() {
    if (running) return;
    running = true;
    last = performance.now();
    requestAnimationFrame(tick);
  }
  function tick(now) {
    const ms = now - last, moving = director.update(ms / 1000, canvas.clientWidth, canvas.clientHeight);
    last = now;
    if (moving || dirty) {
      turntable.rotation.y = director.turn;
      stage?.refine(false);
      renderer.render(scene, camera);
      if (moving && director.steady) quality.frame(ms);
      dirty = refined = false;
      requestAnimationFrame(tick);
    } else {
      running = false;
      if (stage && !refined) { stage.refine(true); renderer.render(scene, camera); refined = true; }
    }
  }
  function resize() {
    renderer.setSize(canvas.clientWidth, canvas.clientHeight, false);
    dirty = true;
    wake();
  }
  const quality = new Quality(LEVELS, (l) => { level = l; stage?.setLevel(l); });

  const model = tuneMaterials(await loadModel(MODEL, { renderer }), MATERIALS);
  turntable.add(model);
  stage = lightProduct(renderer, scene, model, { lights: LIGHTS, paper: PAPER, shadow: SHADOW, glass: GLASS }, () => { dirty = true; wake(); });
  stage.setLevel(level);
  await renderer.compileAsync(scene, camera);
  resize();
  renderer.render(scene, camera);
  status('siap');
  installQA(renderer, director, { stats: () => ({ quality_level: quality.level }) });

  const observer = new ResizeObserver(() => { director.measure(); resize(); });
  observer.observe(document.body);
  observer.observe(canvas);

  import.meta.hot?.dispose(() => {
    observer.disconnect();
    director.dispose();
    stage.dispose();
    disposeAll(scene);
    renderer.dispose();
  });
}

start().catch((e) => {
  status('gagal');
  console.error(e);
});
