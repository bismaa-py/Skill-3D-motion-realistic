import { Canvas, useFrame, useLoader, useThree } from '@react-three/fiber';
import { Component, Suspense, useEffect, useLayoutEffect, useRef } from 'react';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { GLASS, KEY_ASPECT, LIGHTS, MATERIALS, MODEL, PAPER, SHADOW, SHOTS, TONE } from './product.js';
import { Quality } from './r3d/motion.js';
import { Director, extendLoader, installQA, LEVELS, lightProduct, status, tuneMaterials, tuneRenderer } from './r3d/stage.js';

function Product({ label }) {
  const { gl, scene, camera, invalidate } = useThree();
  const model = useLoader(GLTFLoader, MODEL, extendLoader).scene;
  const turntable = useRef(null), director = useRef(null), quality = useRef(null), stage = useRef(null);

  useLayoutEffect(() => {
    const canvas = gl.domElement, wake = () => invalidate();
    Object.entries({ tabindex: 0, role: 'img', 'aria-label': label }).forEach(([k, v]) => canvas.setAttribute(k, v));
    tuneRenderer(gl, TONE);
    tuneMaterials(model, MATERIALS);
    const d = (director.current = new Director(camera, SHOTS, [...document.querySelectorAll('[data-shot]')], { designAspect: KEY_ASPECT, wake }));
    d.enableDrag(canvas);
    const s = (stage.current = lightProduct(gl, scene, model, { lights: LIGHTS, paper: PAPER, shadow: SHADOW, glass: GLASS }, wake));
    quality.current = new Quality(LEVELS, (l) => s.setLevel(l));
    const observer = new ResizeObserver(() => d.measure());
    observer.observe(document.body);
    return () => { observer.disconnect(); s.dispose(); d.dispose(); };
  }, [gl, scene, camera, invalidate, model, label]);

  useEffect(() => {
    let active = true;
    gl.compileAsync(scene, camera).then(() => {
      if (!active) return;
      invalidate();
      requestAnimationFrame(() => {
        status('siap');
        installQA(gl, director.current, { stats: () => ({ quality_level: quality.current.level }) });
      });
    });
    return () => { active = false; };
  }, [gl, scene, camera, invalidate, model]);

  // Prioritas 1 mengambil alih render dari R3F. Dengan frameloop="demand", frame berikutnya hanya diminta selama ada gerakan.
  useFrame((state, dt) => {
    const d = director.current;
    if (!d) return;
    const moving = d.update(dt, state.size.width, state.size.height);
    turntable.current.rotation.y = d.turn;
    stage.current.refine(!moving);
    gl.render(scene, camera);
    if (moving) { if (d.steady) quality.current.frame(dt * 1000); invalidate(); }
  }, 1);

  return <group ref={turntable}><primitive object={model} dispose={null} /></group>;
}

/** Bila WebGL atau model gagal dimuat, halaman tetap terbaca dan CSS menampilkan poster diam. */
class Guard extends Component {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch(error) { status('gagal'); console.error(error); }
  render() { return this.state.failed ? null : this.props.children; }
}

export default function Stage({ label }) {
  return (
    <div id="panggung">
      <Guard>
        <Canvas frameloop="demand" gl={{ antialias: true, alpha: true, powerPreference: 'high-performance' }} camera={{ near: 0.005, far: 20 }}>
          <Suspense fallback={null}><Guard><Product label={label} /></Guard></Suspense>
        </Canvas>
      </Guard>
    </div>
  );
}
