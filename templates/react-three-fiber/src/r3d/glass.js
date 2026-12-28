/* Kaca tebal dan isinya untuk web. Sinar dilacak di GPU melalui mesh yang sebenarnya: udara, kaca, cairan, lalu keluar lagi, dengan
   pembiasan, pantulan dalam total, dan warna yang memekat menurut panjang lintasan. Material kaca bawaan three.js hanya membiaskan
   benda buram di belakangnya, sehingga cairan bening dan dasar kaca tebal tidak terlihat. */
import * as THREE from 'three';
import { BVHShaderGLSL, FloatVertexAttributeTexture, MeshBVH, MeshBVHUniformStruct, SAH } from 'three-mesh-bvh';
import { STUDIO_GLSL } from './studio.js';

const TOUCH = 3e-4; // meter: jarak yang masih dianggap menempel, menutup selisih akibat penyederhanaan mesh

/** Posisi dan normal sebuah mesh sebagai float, dalam ruang `root`. Atribut GLB yang dikuantisasi ikut dibuka di sini. */
function bake(mesh, inverse) {
  const matrix = new THREE.Matrix4().multiplyMatrices(inverse, mesh.matrixWorld), turn = new THREE.Matrix3().getNormalMatrix(matrix);
  const { position, normal } = mesh.geometry.attributes, v = new THREE.Vector3();
  if (!normal) throw new Error(`mesh "${mesh.name}" tidak punya normal`);
  const p = new Float32Array(position.count * 3), n = new Float32Array(position.count * 3);
  for (let i = 0; i < position.count; i++) {
    v.fromBufferAttribute(position, i).applyMatrix4(matrix).toArray(p, i * 3);
    v.fromBufferAttribute(normal, i).applyMatrix3(turn).normalize().toArray(n, i * 3);
  }
  const index = mesh.geometry.index ? Uint32Array.from(mesh.geometry.index.array) : Uint32Array.from({ length: position.count }, (_, i) => i);
  if (matrix.determinant() < 0) for (let i = 0; i < index.length; i += 3) [index[i], index[i + 1]] = [index[i + 1], index[i]];
  return { p, n, index };
}

function merge(pieces) {
  const count = pieces.reduce((s, x) => s + x.p.length / 3, 0), index = new Uint32Array(pieces.reduce((s, x) => s + x.index.length, 0));
  const p = new Float32Array(count * 3), s = new Float32Array(count * 4);
  let v = 0, f = 0;
  for (const x of pieces) {
    p.set(x.p, v * 3);
    for (let i = 0; i < x.p.length / 3; i++) {
      s.set(x.n.subarray(i * 3, i * 3 + 3), (v + i) * 4);
      s[(v + i) * 4 + 3] = typeof x.kind === 'number' ? x.kind : x.kind[i];
    }
    for (const i of x.index) index[f++] = i + v;
    v += x.p.length / 3;
  }
  return new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(p, 3)).setAttribute('surface', new THREE.BufferAttribute(s, 4)).setIndex(new THREE.BufferAttribute(index, 1));
}

const tree = (x) => new MeshBVH(new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(x.p, 3)).setIndex(new THREE.BufferAttribute(x.index.slice(), 1)));

/**
 * Menyiapkan mesh untuk dilacak. `glass` dan `liquid` adalah nama material; keduanya badan tertutup yang boleh saling menempel.
 * Atribut surface = normal + jenis: 0 dinding luar, 1 dinding rongga, 2 permukaan atas cairan, 3 dan seterusnya benda padat.
 * Dinding cairan yang menempel di kaca dibuang, karena batas kaca-cairan hanya boleh dilewati sinar satu kali.
 */
export function prepare(root, { glass, liquid }) {
  root.updateMatrixWorld(true);
  const inverse = root.matrixWorld.clone().invert(), parts = { glass: [], liquid: [], solid: [] }, solids = [], names = new Set();
  root.traverse((o) => {
    if (!o.isMesh) return;
    const name = o.material.name, piece = bake(o, inverse);
    names.add(name);
    if (name === glass) parts.glass.push(piece);
    else if (liquid && name === liquid) parts.liquid.push(piece);
    else {
      if (!solids.includes(o.material)) solids.push(o.material);
      parts.solid.push(Object.assign(piece, { kind: 3 + solids.indexOf(o.material) }));
    }
  });
  for (const [wanted, found] of [[glass, parts.glass], [liquid, parts.liquid]]) {
    if (wanted && !found.length) throw new Error(`material "${wanted}" tidak ada di model; yang tersedia: ${[...names].join(', ')}`);
  }
  const wall = merge(parts.glass.map((x) => ({ ...x, kind: 0 }))), body = { p: wall.attributes.position.array, index: wall.index.array };
  const kind = new Float32Array(body.p.length / 3), pieces = [];
  let level = -Infinity;
  if (parts.liquid.length) {
    const g = merge(parts.liquid.map((x) => ({ ...x, kind: 2 }))), drink = { p: g.attributes.position.array, index: g.index.array };
    const glassTree = tree(body), liquidTree = tree(drink), q = new THREE.Vector3(), hit = {}, ray = new THREE.Ray(q, new THREE.Vector3(0.0123, 1, 0.0071).normalize());
    const touches = Array.from({ length: drink.p.length / 3 }, (_, i) => Boolean(glassTree.closestPointToPoint(q.fromArray(drink.p, i * 3), hit, 0, TOUCH)));
    touches.forEach((t, i) => { if (t) level = Math.max(level, drink.p[i * 3 + 1]); });
    if (level === -Infinity) throw new Error(`"${liquid}" tidak menyentuh "${glass}"; keduanya harus berbagi dinding`);
    const normals = g.attributes.surface.array, seen = new Map(), p = [], n = [], index = [];
    for (let f = 0; f < drink.index.length; f += 3) {
      const t = [...drink.index.subarray(f, f + 3)], up = t.reduce((s, i) => s + normals[i * 4 + 1], 0);
      const flat = up > 1.5 && t.every((i) => drink.p[i * 3 + 1] > level - 4 * TOUCH); // permukaan atas yang tepinya menempel di kaca
      if (!flat && t.every((i) => touches[i])) continue;
      for (const i of t) {
        if (!seen.has(i)) {
          seen.set(i, seen.size);
          p.push(...drink.p.subarray(i * 3, i * 3 + 3));
          n.push(...normals.subarray(i * 4, i * 4 + 3));
        }
        index.push(seen.get(i));
      }
    }
    pieces.push({ p: Float32Array.from(p), n: Float32Array.from(n), index: Uint32Array.from(index), kind: 2 });
    for (let i = 0; i < kind.length; i++) { // titik dinding rongga berada di, atau tepat di atas, badan cairan
      q.fromArray(body.p, i * 3);
      q.y = Math.min(q.y, level - 2 * TOUCH);
      kind[i] = liquidTree.closestPointToPoint(q, hit, 0, TOUCH) || liquidTree.raycast(ray, THREE.DoubleSide).length % 2 ? 1 : 0;
    }
  }
  const n = new Float32Array(body.p.length);
  for (let i = 0; i < kind.length; i++) n.set(wall.attributes.surface.array.subarray(i * 4, i * 4 + 3), i * 3);
  const shell = { ...body, n, kind };
  return { geometry: merge([shell, ...pieces, ...parts.solid]), shell: merge([shell]), solids, level };
}

const TRACE = /* glsl */`
${BVHShaderGLSL.common_functions}
${BVHShaderGLSL.bvh_struct_definitions}
${BVHShaderGLSL.bvh_ray_functions}
${STUDIO_GLSL}
const float STEP = 2e-5; // meter; harus melebihi toleransi perpotongan pustaka (1e-5) supaya sinar tidak menabrak permukaan yang baru dilewati
uniform BVH bvh;
uniform sampler2D surface, shadowMap;
uniform mat4 world;
uniform vec4 shadowBox;     // pusat x dan z, sisi, kepekatan
uniform vec3 shadowColor, ior;
uniform vec3 fade[3];       // penyerapan per meter: udara, kaca, cairan
uniform vec4 solidColor[SOLIDS];
uniform vec2 solidGloss[SOLIDS];
uniform float level;
uniform int events, samples;

/* Titik cuplik tersebar di dalam piksel. Rata-ratanya diambil setelah kecerahan dimampatkan: tanpa itu satu cuplikan pantulan
   lampu mengalahkan semua cuplikan gelap, dan garis pembiasan yang tipis tetap bergerigi. */
vec2 jitter(int i) { return samples == 1 ? vec2(0.0) : fract(vec2(0.5) + float(i) * vec2(0.7548777, 0.5698403)) - 0.5; }
vec3 dim(vec3 c) { return c / (1.0 + max(c.r, max(c.g, c.b))); }
vec3 undim(vec3 c) { return c / max(1.0 - max(c.r, max(c.g, c.b)), 0.02); }

float dielectric(float c, float eta) {
  float s2 = eta * eta * (1.0 - c * c);
  if (s2 >= 1.0) return 1.0;
  float k = sqrt(1.0 - s2), rs = (eta * c - k) / (eta * c + k), rp = (c - eta * k) / (c + eta * k);
  return 0.5 * (rs * rs + rp * rp);
}

/* Yang terlihat di luar produk, termasuk bayangannya di lantai. */
vec3 outside(vec3 o, vec3 d) {
  o = (world * vec4(o, 1.0)).xyz;
  vec3 r = mat3(world) * d, c = studioLight(o, r);
  if (d.y < 0.0 && o.y > 0.0) {
    vec3 q = (o - r * (o.y / r.y)) * mat3(world);
    vec2 uv = (q.xz - shadowBox.xy) / shadowBox.z + 0.5;
    if (all(greaterThan(uv, vec2(0.0))) && all(lessThan(uv, vec2(1.0)))) c = mix(c, shadowColor, shadowBox.w * texture2D(shadowMap, uv).a);
  }
  return c;
}

vec3 solid(vec3 o, vec3 n, vec3 d, int id) {
  vec3 p = (world * vec4(o, 1.0)).xyz, m = mat3(world) * n, base = solidColor[id].rgb, soft = vec3(ambient) + paper * 0.55 * (0.5 - 0.5 * m.z);
  for (int i = 0; i < PANELS; i++) {
    vec3 l = panels[i].at - p, face = cross(panels[i].u, panels[i].v);
    float r2 = dot(l, l), area = 4.0 * length(face);
    l /= sqrt(r2);
    soft += panels[i].light * area * max(dot(m, l), 0.0) * abs(dot(l, normalize(face))) / (3.14159 * r2 + area);
  }
  vec3 shine = outside(o, reflect(d, n));
  float c = clamp(-dot(d, n), 0.0, 1.0), metal = solidGloss[id].x, edge = pow(1.0 - c, 5.0) * (1.0 - solidGloss[id].y);
  return mix(base * soft + (0.04 + 0.96 * edge) * shine * (1.0 - 0.7 * solidGloss[id].y), mix(base, vec3(1.0), edge) * shine, metal);
}

bool nearest(vec3 o, vec3 d, out float t, out vec3 n, out float kind, out bool front) {
  uvec4 face = uvec4(0u);
  vec3 flatNormal = vec3(0.0), b = vec3(0.0);
  float side = 1.0;
  t = 0.0;
  if (!bvhIntersectFirstHit(bvh, o, d, face, flatNormal, b, side, t)) return false;
  vec4 s = textureSampleBarycoord(surface, b, face.xyz);
  front = side > 0.0;
  kind = s.w;
  n = normalize(front ? s.xyz : -s.xyz); // selalu menghadap datangnya sinar
  float c = dot(n, d);
  if (c > -0.01) n = normalize(n - d * (c + 0.02));
  return true;
}

/* medium: 0 udara, 1 kaca, 2 cairan. limit = jumlah batas yang ditelusuri. */
vec3 follow(vec3 o, vec3 d, int medium, vec3 weight, int limit) {
  vec3 light = vec3(0.0);
  for (int i = 0; i < limit; i++) {
    float t, kind;
    vec3 n;
    bool front;
    if (!nearest(o, d, t, n, kind, front)) break;
    weight *= exp(-fade[medium] * t);
    o += d * t;
    if (kind > 2.5) {
      int id = int(kind + 0.5) - 3;
      if (front) {
        light += weight * solidColor[id].a * solid(o, n, d, id);
        weight *= 1.0 - solidColor[id].a;
        if (solidColor[id].a > 0.99) return light;
      }
      o += d * STEP;
      continue;
    }
    int inner = kind > 0.5 && o.y < level ? 2 : 0, from, next;
    if (kind > 1.5) { from = front ? 0 : 2; next = 2 - from; }
    else { from = front ? inner : 1; next = front ? 1 : inner; }
    float eta = ior[from] / ior[next], f = dielectric(clamp(-dot(d, n), 0.0, 1.0), eta);
    vec3 back = reflect(d, n), through = refract(d, n, eta);
    if (f > 0.5) { // pantulan dalam total, atau hampir
      if (f < 1.0) light += weight * (1.0 - f) * outside(o, through);
      weight *= f; d = back; medium = from;
    } else { // pantulan samar tidak ditelusuri lagi, hanya dilihat arah cahayanya
      vec3 r = mat3(world) * back;
      light += weight * f * panelLight((world * vec4(o, 1.0)).xyz, r);
      weight *= 1.0 - f; d = through; medium = next;
    }
    o += d * STEP;
    if (max(weight.r, max(weight.g, weight.b)) < 0.004) return light;
  }
  return light + weight * outside(o, d);
}
`;

const VERTEX = /* glsl */`
attribute vec4 surface;
varying vec3 at, facing;
void main() { at = position; facing = surface.xyz; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;

const GLASS = /* glsl */`
precision highp isampler2D; precision highp usampler2D;
${TRACE}
varying vec3 at, facing;
uniform vec3 eye;
void main() {
  vec3 ax = dFdx(at), ay = dFdy(at), nx = dFdx(facing), ny = dFdy(facing), sum = vec3(0.0);
  for (int s = 0; s < samples; s++) {
    vec2 j = jitter(s);
    vec3 o = at + ax * j.x + ay * j.y, n = normalize(facing + nx * j.x + ny * j.y), d = normalize(o - eye);
    float c = -dot(d, n);
    if (c < 0.01) { n = normalize(n - d * (0.02 - c)); c = -dot(d, n); }
    float f = dielectric(c, 1.0 / ior.y), t, kind;
    vec3 r = reflect(d, n), m, through = refract(d, n, 1.0 / ior.y), mirror;
    bool front;
    if (f > 0.05 && nearest(o + r * STEP, r, t, m, kind, front) && kind > 2.5) mirror = solid(o + r * t, m, r, int(kind + 0.5) - 3);
    else mirror = outside(o, r);
    sum += dim(f * mirror + follow(o + through * STEP, through, 1, vec3(1.0 - f), events));
  }
  gl_FragColor = vec4(undim(sum / float(samples)), 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

/* Meja mengilap: hanya digambar di tempat pantulan produk terlihat, di atas kertas latar. */
const TABLE = /* glsl */`
precision highp isampler2D; precision highp usampler2D;
${TRACE}
varying vec3 at;
uniform vec3 eye;
uniform vec2 gloss; // kekuatan, jarak pudar
void main() {
  vec3 ax = dFdx(at), ay = dFdy(at), sum = vec3(0.0);
  float cover = 0.0;
  for (int s = 0; s < samples; s++) {
    vec2 j = jitter(s);
    vec3 o = at + ax * j.x + ay * j.y, d = normalize(o - eye), r = vec3(d.x, -d.y, d.z), n;
    float t, kind;
    bool front;
    if (!nearest(o, r, t, n, kind, front)) continue;
    float f = dielectric(-d.y, 1.0 / 1.49) * gloss.x * exp(-t * r.y / gloss.y);
    sum += f * dim(follow(o, r, 0, vec3(1.0), max(events - 3, 4))); // pantulan yang samar cukup dengan lintasan lebih pendek
    cover += f;
  }
  if (cover == 0.0) discard;
  gl_FragColor = vec4(undim(sum / cover), cover / float(samples));
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

const absorption = ({ color, distance }) => new THREE.Vector3(...color.map((c) => -Math.log(Math.max(c, 1e-4)) / distance));

/**
 * Mengganti mesh kaca dan cairan di dalam `root` dengan kaca yang dilacak sinarnya.
 * options = { glass, liquid?, ior: [kaca, cairan], tint: { glass, liquid } berisi { color, distance }, table?: { gloss, reach } }.
 * Panggil setLight() setelah studio atau bayangan dibuat ulang, dan setQuality() saat tingkat kualitas berubah.
 */
export function traceGlass(root, options) {
  const { geometry, shell, solids, level } = prepare(root, options), clear = { color: [1, 1, 1], distance: 1 };
  const bvh = new MeshBVH(geometry, { strategy: SAH, targetLeafSize: 4 }), struct = new MeshBVHUniformStruct(), surface = new FloatVertexAttributeTexture();
  struct.updateFrom(bvh);
  surface.updateFrom(geometry.attributes.surface);
  const list = solids.length ? solids : [new THREE.MeshStandardMaterial()];
  const uniforms = {
    bvh: { value: struct }, surface: { value: surface }, world: { value: new THREE.Matrix4() }, eye: { value: new THREE.Vector3() },
    shadowMap: { value: null }, shadowBox: { value: new THREE.Vector4(0, 0, 1, 0) }, shadowColor: { value: new THREE.Color(0) },
    ior: { value: new THREE.Vector3(1, options.ior?.[0] ?? 1.52, options.ior?.[1] ?? 1.33) },
    fade: { value: [new THREE.Vector3(), absorption(options.tint?.glass ?? clear), absorption(options.tint?.liquid ?? clear)] },
    solidColor: { value: list.map((m) => new THREE.Vector4(...m.color.toArray(), m.transmission ? Math.max(1 - m.transmission, 0.15) : m.opacity)) },
    solidGloss: { value: list.map((m) => new THREE.Vector2(m.metalness, m.roughness)) },
    level: { value: level }, events: { value: 10 }, samples: { value: 1 }, gloss: { value: new THREE.Vector2(options.table?.gloss ?? 0, options.table?.reach ?? 0.1) },
  };
  const base = { defines: { SOLIDS: list.length, PANELS: 1, BVH_STACK_DEPTH: 32 }, uniforms, vertexShader: VERTEX };
  const glass = new THREE.Mesh(shell, new THREE.ShaderMaterial({ ...base, defines: { ...base.defines }, fragmentShader: GLASS }));
  const reach = new THREE.Box3().setFromBufferAttribute(geometry.attributes.position), size = Math.max(reach.max.x - reach.min.x, reach.max.z - reach.min.z);
  const table = new THREE.Mesh(new THREE.PlaneGeometry(size * 9, size * 9).rotateX(-Math.PI / 2), new THREE.ShaderMaterial({
    ...base, defines: { ...base.defines }, fragmentShader: TABLE, transparent: true, depthWrite: false,
    vertexShader: 'varying vec3 at; void main() { at = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
  }));
  table.geometry.translate(0, reach.min.y - 4e-5, 0);
  table.visible = Boolean(options.table);
  const removed = [];
  root.traverse((o) => { if (o.isMesh && [options.glass, options.liquid].includes(o.material.name)) removed.push([o, o.parent]); });
  for (const [o] of removed) o.removeFromParent();
  for (const mesh of [glass, table]) {
    mesh.onBeforeRender = (_, __, camera) => {
      uniforms.world.value.copy(root.matrixWorld);
      uniforms.eye.value.setFromMatrixPosition(camera.matrixWorld).applyMatrix4(root.matrixWorld.clone().invert());
      mesh.material.uniformsNeedUpdate = true;
    };
    root.add(mesh);
  }
  return {
    glass, table,
    setLight(studio, shadow) {
      for (const { material } of [glass, table]) {
        Object.assign(material.uniforms, studio);
        material.defines.PANELS = studio.panels.value.length;
        material.needsUpdate = true;
      }
      if (!shadow) return;
      uniforms.shadowMap.value = shadow.material.map;
      uniforms.shadowBox.value.set(shadow.position.x, shadow.position.z, shadow.geometry.parameters.width, shadow.material.opacity);
      uniforms.shadowColor.value.copy(shadow.userData.color);
    },
    /** samples = cuplikan per piksel, events = jumlah batas yang ditelusuri. */
    setQuality({ samples, events }) {
      uniforms.samples.value = samples;
      uniforms.events.value = events;
    },
    dispose() {
      for (const mesh of [glass, table]) { mesh.removeFromParent(); mesh.geometry.dispose(); mesh.material.dispose(); }
      for (const [o, parent] of removed) parent.add(o);
      for (const x of [struct, surface, geometry]) x.dispose();
    },
  };
}
