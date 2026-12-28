/* Satu-satunya file yang wajib diubah per proyek. Satuan meter, Y ke atas, depan produk menghadap +Z. */
export const MODEL = `${import.meta.env.BASE_URL}model.glb`;
export const TONE = { exposure: 1 };
/* Rasio lebar:tinggi tempat FOV di bawah dirancang. Di layar yang lebih sempit, FOV melebar supaya produk tetap utuh. */
export const KEY_ASPECT = 0.78;

/* azimuth = sisi produk yang dihadapkan ke kamera: 0 = depan, 90 = kanan. Produknya yang berputar, cahayanya tetap.
   shift = geser lensa (pecahan layar): positif berarti produk bergeser ke kanan/atas. tall = penggantinya di layar tegak. */
export const SHOTS = {
  depan: { target: [0, 0.068, 0], azimuth: -26, elevation: 5, distance: 0.62, fov: 20, shift: [0.2, 0] },
  tutup: { target: [0, 0.116, 0], azimuth: 24, elevation: 13, distance: 0.36, fov: 20, shift: [-0.2, 0], tall: [0, -0.2] },
  kaca: { target: [0, 0.03, 0], azimuth: 38, elevation: 3, distance: 0.36, fov: 20, shift: [0.2, 0] },
  utuh: { target: [0, 0.066, 0], azimuth: 0, elevation: 4, distance: 0.66, fov: 20, shift: [-0.2, 0] },
};

/* Softbox: position dan size dalam meter, power = kecerahan relatif terhadap kertas latar, soft = lebar gradasi tepi (0..0.5). */
export const LIGHTS = [
  { position: [-0.52, 0.34, 0.1], size: [0.26, 0.85], power: 9, soft: 0.2, target: [0, 0.07, 0] }, // utama, dari kiri
  { position: [0.46, 0.3, -0.2], size: [0.09, 0.8], power: 14, soft: 0.3, target: [0, 0.07, 0] }, // garis tepi, dari kanan belakang
  { position: [0.02, 0.62, -0.05], size: [0.35, 0.35], power: 4, soft: 0.3 }, // atas
  { position: [-0.75, 0.42, 1.0], size: [0.8, 0.9], power: 1.6, soft: 0.45, target: [0, 0.1, 0] }, // kartu redup di sisi kamera: gradasi di logam
  { position: [0.95, 0.42, 0.55], size: [0.35, 0.9], power: 2.4, soft: 0.45, target: [0, 0.1, 0] },
];
/* Kertas latar melengkung di belakang produk; di luar tepinya gelap, dan itulah yang menggambar rusuk kaca. null = latar CSS. */
export const PAPER = { color: '#f1ece3', ambient: 0.025, distance: 1, width: 1.1, height: 0.8, soft: 0.55 };
export const SHADOW = { opacity: 0.5, blur: 1.1, color: '#3a2508' };

/* Koreksi material per nama untuk hal yang tidak terbawa GLB, misalnya { emas: { roughness: 0.06 } }. */
export const MATERIALS = {};

/* Kaca tebal dan isinya dilacak sinarnya (r3d/glass.js). null bila produknya tanpa kaca; kacanya lalu memakai material GLB biasa.
   glass dan liquid = nama material di GLB, tint = warna setelah cahaya menempuh `distance` meter, table = pantulan di meja. */
export const GLASS = {
  glass: 'kaca', liquid: 'parfum', ior: [1.52, 1.365],
  tint: { glass: { color: [0.976, 0.988, 0.984], distance: 0.02 }, liquid: { color: [0.97, 0.79, 0.35], distance: 0.022 } },
  table: { gloss: 1, reach: 0.12 },
};
