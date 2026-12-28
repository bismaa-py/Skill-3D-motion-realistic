/* Cahaya studio untuk web: kertas latar melengkung ditambah softbox. Satu fungsi GLSL dipakai bersama oleh environment map,
   latar, lantai, dan kaca, jadi yang terpantul di logam cocok dengan yang terlihat menembus kaca. */
import * as THREE from 'three';
import { HorizontalBlurShader } from 'three/addons/shaders/HorizontalBlurShader.js';
import { VerticalBlurShader } from 'three/addons/shaders/VerticalBlurShader.js';

export const STUDIO_GLSL = /* glsl */`
struct Panel { vec3 at; vec3 u; vec3 v; vec3 light; float soft; };
uniform Panel panels[PANELS];
uniform vec3 paper;
uniform vec4 sweep; // jarak dinding di belakang produk, setengah lebar terang, tinggi terang, lebar gradasi
uniform float ambient;

vec3 paperLight(vec3 o, vec3 d) {
  float t = d.z < -1e-5 ? (-sweep.x - o.z) / d.z : -1.0;
  vec3 q = o + d * t;
  if (t < 0.0 || q.y < 0.0) { // mengenai lantai, bukan dinding
    if (d.y > -1e-5) return vec3(ambient);
    q = o - d * (o.y / d.y);
    q.y = 0.0;
  }
  // Lebar diukur dari sudut pandang kamera, supaya pertemuan lantai dan dinding tidak terbaca sebagai garis.
  float x = q.x * 1.6 * sweep.x / max(0.6 * sweep.x - q.z, 0.2 * sweep.x);
  float seen = (1.0 - smoothstep(sweep.y - sweep.w, sweep.y + sweep.w, abs(x)))
             * (1.0 - smoothstep(sweep.z - sweep.w, sweep.z + sweep.w, q.y))
             * (1.0 - smoothstep(0.2 * sweep.w, 1.6 * sweep.w, q.z));
  vec2 glow = vec2(x, q.y - 0.1 * sweep.x) / (0.62 * sweep.y);
  return ambient + paper * seen * mix(0.62, 1.0, exp(-dot(glow, glow)));
}

vec3 panelLight(vec3 o, vec3 d) {
  vec3 sum = vec3(0.0);
  for (int i = 0; i < PANELS; i++) {
    vec3 u = panels[i].u, v = panels[i].v, n = cross(u, v);
    float t = dot(panels[i].at - o, n) / dot(d, n);
    if (!(t > 0.0)) continue;
    vec3 q = o + d * t - panels[i].at;
    vec2 edge = 1.0 - abs(vec2(dot(q, u) / dot(u, u), dot(q, v) / dot(v, v)));
    edge = smoothstep(vec2(0.0), vec2(2.0 * panels[i].soft), edge);
    sum += panels[i].light * edge.x * edge.y;
  }
  return sum;
}

vec3 studioLight(vec3 o, vec3 d) { return paperLight(o, d) + panelLight(o, d); }
`;

/** lights: softbox { position, size: [lebar, tinggi], power, color?, soft? 0..0.5, target? }; paper: kertas latar. Satuan meter. */
export function studioUniforms(lights, { color = '#d8d4cd', ambient = 0.03, distance = 1, width = 0.8, height = 0.8, soft = 0.55 } = {}) {
  const up = new THREE.Vector3(0, 1, 0);
  return {
    panels: { value: lights.map(({ position, size: [w, h], power, color: tint = [1, 1, 1], soft: edge = 0.2, target = [0, 0, 0] }) => {
      const at = new THREE.Vector3(...position), n = new THREE.Vector3(...target).sub(at).normalize(), u = new THREE.Vector3().crossVectors(up, n);
      if (u.lengthSq() < 1e-8) u.set(1, 0, 0);
      const v = new THREE.Vector3().crossVectors(n, u.normalize());
      return { at, u: u.multiplyScalar(w / 2), v: v.multiplyScalar(h / 2), light: new THREE.Vector3(...tint).multiplyScalar(power), soft: Math.max(edge, 1e-3) };
    }) },
    paper: { value: new THREE.Color(color) },
    sweep: { value: new THREE.Vector4(distance, width, height, soft) },
    ambient: { value: ambient },
  };
}

const defines = (uniforms) => ({ PANELS: uniforms.panels.value.length });

/** Environment map dari studio, untuk material PBR biasa. `height`: tinggi tengah produk. */
export function environment(renderer, uniforms, height, size = 512) {
  const material = new THREE.ShaderMaterial({
    defines: defines(uniforms), uniforms: { ...uniforms, centre: { value: new THREE.Vector3(0, height, 0) } }, side: THREE.BackSide, depthWrite: false, toneMapped: false,
    vertexShader: 'varying vec3 ray; void main() { ray = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: `varying vec3 ray; uniform vec3 centre; ${STUDIO_GLSL} void main() { gl_FragColor = vec4(studioLight(centre, normalize(ray)), 1.0); }`,
  });
  const box = new THREE.Mesh(new THREE.BoxGeometry(20, 20, 20), material), pmrem = new THREE.PMREMGenerator(renderer);
  const target = pmrem.fromScene(new THREE.Scene().add(box), 0, 0.01, 100, { size });
  for (const x of [pmrem, box.geometry, material]) x.dispose();
  return target;
}

/** Latar yang terlihat di belakang produk. Butiran satu tingkat 8 bit mencegah gradasi tampak bergaris. */
export function backdrop(uniforms) {
  const geometry = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
  const mesh = new THREE.Mesh(geometry, new THREE.ShaderMaterial({
    defines: defines(uniforms), uniforms, depthTest: false, depthWrite: false,
    vertexShader: `varying vec3 ray;
      void main() { gl_Position = vec4(position.xy, 1.0, 1.0); ray = (vec4((inverse(projectionMatrix) * gl_Position).xyz, 0.0) * viewMatrix).xyz; }`,
    fragmentShader: `#include <common>
      varying vec3 ray; ${STUDIO_GLSL}
      void main() {
        gl_FragColor = vec4(paperLight(cameraPosition, normalize(ray)), 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
        gl_FragColor.rgb += (rand(gl_FragCoord.xy) + rand(gl_FragCoord.yx + 7.0) - 1.0) / 255.0;
      }`,
  }));
  mesh.frustumCulled = false;
  mesh.renderOrder = -10;
  return mesh;
}

/** Bayangan kontak lembut, dirender sekali dari bawah objek. Pasang di meja putar supaya ikut berputar. color memberi warna pada bayangan benda tembus cahaya. */
export function contactShadow(renderer, object, { opacity = 0.55, blur = 1, spread = 2.2, reach = 0.35, resolution = 512, color = '#000000' } = {}) {
  const parent = object.parent;
  const scene = new THREE.Scene().add(object);
  const box = new THREE.Box3().setFromObject(object), size = box.getSize(new THREE.Vector3()), centre = box.getCenter(new THREE.Vector3());
  const side = Math.max(size.x, size.z) * spread, depth = Math.max(size.y * reach, 1e-3);
  const targets = [0, 1].map(() => new THREE.WebGLRenderTarget(resolution, resolution));

  const camera = new THREE.OrthographicCamera(-side / 2, side / 2, side / 2, -side / 2, 0, depth);
  camera.position.set(centre.x, box.min.y - depth * 1e-3, centre.z);
  camera.rotation.x = Math.PI / 2;
  camera.updateMatrixWorld();
  const near = new THREE.MeshDepthMaterial({ side: THREE.DoubleSide, depthTest: false, depthWrite: false, blending: THREE.CustomBlending, blendEquation: THREE.MaxEquation });
  near.onBeforeCompile = (s) => {
    s.fragmentShader = s.fragmentShader.replace('gl_FragColor = vec4( vec3( 1.0 - fragCoordZ ), opacity );', 'gl_FragColor = vec4( vec3( 0.0 ), pow( 1.0 - fragCoordZ, 2.0 ) );');
  };
  const old = { target: renderer.getRenderTarget(), alpha: renderer.getClearAlpha(), color: renderer.getClearColor(new THREE.Color()) };
  scene.overrideMaterial = near;
  renderer.setClearColor(0, 0);
  renderer.setRenderTarget(targets[0]);
  renderer.clear();
  renderer.render(scene, camera);
  parent ? parent.add(object) : scene.remove(object);

  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)), flat = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), pass = new THREE.Scene().add(quad);
  const passes = [HorizontalBlurShader, VerticalBlurShader].map((s) => new THREE.ShaderMaterial({ ...s, uniforms: THREE.UniformsUtils.clone(s.uniforms), depthTest: false, blending: THREE.NoBlending }));
  for (const amount of [blur, blur * 0.4]) {
    passes.forEach((m, i) => {
      m.uniforms.tDiffuse.value = targets[i].texture;
      m.uniforms[i ? 'v' : 'h'].value = amount / 128;
      quad.material = m;
      renderer.setRenderTarget(targets[1 - i]);
      renderer.clear();
      renderer.render(pass, flat);
    });
  }
  renderer.setRenderTarget(old.target);
  renderer.setClearColor(old.color, old.alpha);
  for (const x of [near, quad.geometry, targets[1], ...passes]) x.dispose();

  const plane = new THREE.PlaneGeometry(side, side).rotateX(Math.PI / 2), tint = new THREE.Color(color);
  const material = new THREE.MeshBasicMaterial({ map: targets[0].texture, opacity, transparent: true, depthWrite: false, toneMapped: false });
  material.onBeforeCompile = (s) => { // peta hanya menyimpan kegelapan di alpha; warnanya ditentukan di sini
    s.fragmentShader = s.fragmentShader.replace('#include <map_fragment>', `diffuseColor = vec4(vec3(${tint.toArray().map((c) => c.toFixed(5)).join(', ')}), opacity * texture2D(map, vMapUv).a);`);
  };
  const mesh = new THREE.Mesh(plane, material);
  mesh.scale.y = -1;
  mesh.position.set(centre.x, box.min.y + size.y * 1e-4, centre.z);
  mesh.renderOrder = -1;
  mesh.userData = { color: tint, dispose: () => { targets[0].dispose(); plane.dispose(); material.dispose(); } };
  return mesh;
}
