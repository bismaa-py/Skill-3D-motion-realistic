# Alur PBR dan tekstur

PBR memisahkan bahan dari cahayanya, sehingga benda yang sama terlihat benar di cahaya apa pun. Itu hanya berlaku bila tiap peta berisi satu hal saja.

Isi: [prosedural atau peta](#prosedural-atau-peta-gambar) · [saluran](#saluran-dan-artinya) · [rentang yang wajar](#rentang-yang-wajar) · [cahaya terekam](#cahaya-yang-ikut-terekam) · [peta normal](#peta-normal) · [resolusi dan memori](#resolusi-dan-memori) · [pengulangan](#pengulangan-dan-sambungan) · [memanggang](#memanggang-untuk-glb) · [yang hilang di GLB](#yang-ikut-dan-yang-hilang-di-glb) · [kompresi](#kompresi-untuk-web) · [sumber dan lisensi](#sumber-tekstur) · [memeriksa](#memeriksa)

## Prosedural atau peta gambar

| | Prosedural (node) | Peta gambar |
|---|---|---|
| Unggul pada | Pola yang punya aturan: goresan, anyaman, serat kayu, pori | Hal yang unik: label, noda tertentu, permukaan hasil foto |
| Resolusi | Tidak terbatas, jadi aman untuk makro | Terbatas ukuran peta |
| Pengulangan | Tidak ada | Harus diatur |
| Ikut ke GLB | Tidak, harus dipanggang | Ya |

Untuk video dan gambar, mulai dari resep prosedural di [material-library](material-library.md). Untuk web, buat dulu secara prosedural, lalu panggang.

## Saluran dan artinya

Pakai saluran yang memang ada di bahan itu saja. Satu material biasanya cukup dengan tiga sampai lima.

| Saluran | Isinya | Ruang warna | Kesalahan yang paling sering |
|---|---|---|---|
| Base Color | Warna pantulan merata; pada logam, warna pantulannya | sRGB | Bayangan dan sorotan ikut terekam |
| Roughness | Kekasaran mikro, 0 cermin sampai 1 matte | Non-Color | Satu nilai rata, atau peta glossiness yang belum dibalik |
| Metallic | Logam atau bukan | Non-Color | Nilai setengah untuk "agak mengilap" |
| Normal | Arah permukaan untuk detail kecil | Non-Color | Dibaca sebagai sRGB, atau saluran hijaunya terbalik |
| Height, displacement | Tinggi dalam milimeter | Non-Color, 16 bit | Peta 8 bit, hasilnya bertangga |
| AO | Celah yang jarang terkena cahaya sekitar | Non-Color | Dikalikan ke Base Color. Path tracing sudah menghitungnya sendiri; hanya web yang membutuhkannya |
| Specular, IOR | Pantulan tegak lurus | Angka | Dipakai mengatur kilap, padahal itu tugas Roughness |
| Transmission, thickness | Cahaya yang menembus, dan tebalnya | Angka | Alpha dipakai sebagai kaca |
| Coat | Lapisan bening di atas bahan: pernis, cat mobil | Angka | Bahan dasarnya ikut dibuat licin |
| Sheen | Serat halus yang menangkap cahaya menyerempet | Angka, warna | Dipasang di semua kain, termasuk yang licin |
| Anisotropic | Goresan searah | Angka | Arahnya terbalik |
| Subsurface | Cahaya yang merembes | Panjang per warna | Salah satuan, lihat [rembesan](material-library.md#cahaya-di-bawah-permukaan) |
| Emission | Cahaya yang dipancarkan: layar, lampu | sRGB, angka | Terang tanpa menerangi sekitarnya |
| Opacity | Lubang nyata: daun, renda, jaring | Non-Color | Dipakai untuk kaca dan cairan |

Peta selain warna yang dibaca sebagai sRGB berubah nilainya: roughness 0,5 menjadi 0,21. `textured()` sudah memasang ruang warna yang benar.

## Rentang yang wajar

- **Base Color bahan bukan logam** berada di antara arang (linear 0,02) dan salju (0,85). Karet dan plastik hitam sekitar 0,02 sampai 0,04, bukan 0. Kertas putih sekitar 0,8, bukan 1.
- **Base Color logam** terang, 0,4 sampai 1,0. Logam yang tampak gelap memantulkan lingkungan yang gelap.
- **Metallic** 0 atau 1. Nilai di antaranya hanya di piksel perbatasan karat, debu, atau cat terkelupas.
- **Roughness** hampir tidak pernah rata. Variasi 0,05 sampai 0,1 di sekitar nilai utamanya sudah mematahkan kesan plastik.

## Cahaya yang ikut terekam

Foto permukaan selalu memuat cahaya saat pemotretannya. Bila dipakai langsung sebagai Base Color, benda itu punya dua cahaya yang saling bertentangan.

```bash
python "SKILL/scripts/texture-check.py" check kayu_albedo.png
python "SKILL/scripts/texture-check.py" flatten foto-kayu.jpg kayu_albedo.png
```

- `check` memberi tanda `cahaya_terekam` bila terangnya berubah lebih dari setengah stop dari sisi ke sisi.
- `flatten` membagi foto dengan versi kaburnya, sehingga perubahan terang yang lebar hilang dan warna rata-ratanya tetap. Ia tidak bisa menghapus bayangan kecil di dalam celah, dan perbedaan warna asli yang lebar ikut diratakan. Bandingkan hasilnya dengan foto aslinya.
- Foto sumber yang baik diambil saat mendung atau di tempat teduh, tegak lurus, tanpa kilat.

## Peta normal

- Blender, three.js, dan glTF memakai arah **OpenGL** (hijau ke atas). Peta dari Unreal atau berlabel DirectX harus dibalik saluran hijaunya: `hijau = 1 - hijau`.
- Cara memeriksa: beri cahaya dari atas. Tonjolan harus terang di sisi atasnya. Bila terbalik, tonjolan terbaca sebagai lekukan.
- Peta normal tidak mengubah siluet dan tidak punya paralaks. Detail yang terlihat di tepi benda harus menjadi geometry ([batasnya](geometry-accuracy.md#geometry-displacement-atau-bump)).
- Kompresi JPEG merusak arah normal. Pakai PNG, WebP mutu tinggi, atau KTX2 mode UASTC.

## Resolusi dan memori

Hitung kebutuhannya dari ukuran di layar ([rumus](geometry-accuracy.md#uv-dan-kerapatan-tekstur)), bukan dari kebiasaan memakai 4K.

| Sisi | Memori GPU per peta RGBA 8 bit dengan mipmap | Cocok untuk |
|---|---|---|
| 1K | 5,6 MB | Bagian kecil, layar ponsel |
| 2K | 22 MB | Satu produk di web, bagian sedang pada render |
| 4K | 89 MB | Bagian utama pada gambar 4K atau makro |
| 8K | 358 MB | Makro ekstrem. Satu set tiga peta memenuhi 1 GB |

- Blender memuat PNG 16 bit sebagai angka pecahan 32 bit, empat kali tabel di atas. Peta tinggi 8K 16 bit memakan sekitar 1 GB, jadi simpan peta warna dalam 8 bit.
- Ukuran unduhan tidak sama dengan memori GPU. WebP 300 KB tetap menjadi 22 MB di GPU bila sisinya 2K. Hanya KTX2 yang tetap terkompresi di GPU.
- **UDIM** (beberapa petak peta untuk satu benda) hanya untuk render offline, dan belum diuji di skill ini. glTF tidak mengenalnya: pisahkan menjadi beberapa material.

## Pengulangan dan sambungan

- Peta yang diulang diperiksa dengan `--tile`. Tepi yang tidak menyambung menghasilkan garis lurus yang langsung terlihat.
- Mata mengenali satu noda yang muncul berkali-kali. Peta yang diulang sebaiknya tanpa ciri menonjol; nodanya ditambahkan terpisah.
- Pecah pengulangannya dengan variasi berskala lain: noise lebar yang mengubah warna 3 sampai 5% dan roughness 0,05, atau pergeseran acak per papan, per ubin, per jahitan.
- Periksa dari jauh. Pola yang tidak terlihat dari dekat justru muncul sebagai kisi saat bendanya kecil di gambar.
- Peregangan diperiksa dengan `geometry-validation.py`. Jahitan UV diletakkan di belakang atau di celah asli.

## Memanggang untuk GLB

Bentuk detail dan material prosedural dipindahkan ke jaring yang ringan:

```python
ringan = r3.sphere("jeruk_web", 36.5 * r3.MM, 5)
r3.unwrap(ringan)
peta = r3.bake_pbr(ringan, "render/tekstur", 2048, high=benda, extrusion=0.8 * r3.MM)
r3.assign(ringan, r3.textured("kulit", peta))
r3.export_glb("render/jeruk-web.glb", [ringan])
```

- `extrusion` sedikit lebih besar daripada selisih terbesar antara kedua permukaan. Terlalu kecil menyisakan area yang hanya mendapat warna sekitarnya, dan `bake_pbr()` menyebut berapa persen. Terlalu besar menangkap bagian lain di dekatnya.
- Peta warna dipanggang tanpa cahaya, jadi tidak ada bayangan di dalamnya. `bake_pbr()` menghasilkan warna, roughness, dan normal; nilai yang seragam (Metallic, atau roughness satu angka) cukup ditulis sebagai angka, tanpa peta.
- Area kosong di antara potongan UV diisi warna tepinya. Bila dibiarkan hitam, warnanya merembes ke tepi potongan saat teksturnya mengecil dan terlihat sebagai garis gelap.
- Buka petanya sebagai gambar, lalu jalankan `texture-check.py check`. Peta hitam tanpa pesan galat pernah terjadi saat memanggang setelah render di Blender 5.2.1; `bake_pbr()` sudah menghindarinya.
- Bandingkan render versi ringan dengan versi detail dari sudut dan cahaya yang sama. Yang hilang hanya boleh siluet halusnya.

## Yang ikut dan yang hilang di GLB

Pengekspor Blender membuang yang tidak dikenalnya **tanpa pesan**, lalu memakai nilai bawaan. Jeruk pada contoh sempat terekspor sebagai bola putih polos karena warnanya prosedural. `export_glb()` memanggil `lost_in_glb()` dan mencetak peringatannya.

| Di Blender | Di GLB | Di three.js 0.188 |
|---|---|---|
| Base Color, Metallic, Roughness, Normal dari gambar | Inti glTF | Ya |
| IOR, Specular, Coat, Sheen, Anisotropic, Thin Film | Ekstensi `KHR_materials_*` | Ya |
| Transmission | `KHR_materials_transmission` | Ya, tetapi benda bening di belakangnya tidak ikut terlihat |
| Warna kaca dan cairan (Volume Absorption) | `KHR_materials_volume`; `export_glb()` mengukur tebalnya dari bentuk, karena tanpa tebal warnanya dibuang | Ya, tetapi satu lapis: cairan di balik kaca perlu `r3d/glass.js` |
| Emission Strength | `KHR_materials_emissive_strength` | Ya |
| Bump, noise, campuran node | Hilang | Panggang dulu |
| Subsurface | Hilang | Tidak ada padanannya |
| Modifier | Diterapkan ke mesh | Ya |
| Keyframe letak, putaran, skala | Animasi | Ya, dengan `AnimationMixer` |

Setelan yang tidak ikut terbawa dipulihkan di web lewat `tuneMaterials(model, MATERIALS)`, menurut nama materialnya. Nama yang meleset dilaporkan di console.

## Kompresi untuk web

Kompresi dilakukan terakhir, setelah modelnya lolos validasi:

```bash
npx @gltf-transform/cli webp model.glb langkah1.glb --quality 90
npx @gltf-transform/cli meshopt langkah1.glb model-web.glb --level medium --quantize-normal 12 --quantize-position 16
```

- Jeruk contoh: 7,2 MB dengan PNG, 754 KB setelah WebP, 588 KB setelah Meshopt, dengan 11 ribu segitiga. Memori GPU-nya tetap 68 MB.
- Periksa lagi setelah kompresi. Bandingkan tangkapan layarnya dengan versi tanpa kompresi, terutama di sorotan, karena di sanalah normal yang bergeser terlihat.
- **KTX2** menghemat memori GPU empat sampai delapan kali, dan penting bila teksturnya banyak. Perlu program KTX-Software yang dipasang terpisah. Template sudah menerimanya lewat `loadModel(url, { renderer, ktx2 })`, tetapi jalur itu belum diuji di skill ini.

## Sumber tekstur

| Sumber | Lisensi | Catatan |
|---|---|---|
| Resep prosedural di skill ini | Bebas dipakai | Ukuran cirinya diatur dari foto |
| [Poly Haven](https://polyhaven.com/license), [ambientCG](https://docs.ambientcg.com/license/) | CC0 | Tetap catat halaman asalnya |
| Foto sendiri atau dari pengguna | Milik pengguna | Bersihkan cahayanya dulu |
| Foto CC BY, CC BY-SA | Dengan atribusi | Lihat [tabel lisensi](research-workflow.md#9-lisensi) |
| Foto produk dan toko | Hak cipta | Hanya untuk mengukur dan membandingkan |

## Memeriksa

```bash
python "SKILL/scripts/texture-check.py" check model.glb --json qa/tekstur.json
python "SKILL/scripts/texture-check.py" check lantai_albedo.png lantai_roughness.png --tile
```

`gagal` berarti pasti salah: tepi tidak menyambung, atau peta normal yang rusak. `periksa` berarti ada petunjuk yang harus dilihat mata, karena sebagian memang disengaja, misalnya label hitam putih atau papan yang berbeda warna. Catat alasannya bila dibiarkan.
