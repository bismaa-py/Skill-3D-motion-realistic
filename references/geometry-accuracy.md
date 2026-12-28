# Ketepatan bentuk

Mata mengenali benda dari siluet dan proporsinya, baru kemudian dari bahannya. Karena itu bentuk diselesaikan dan diukur dulu, sebelum material apa pun.

Isi: [urutan](#urutan-kerja) · [membaca bentuk](#membaca-bentuk-dari-referensi) · [metode](#memilih-metode) · [kamera](#cocokkan-kamera-dulu) · [siluet](#memperbaiki-siluet) · [dinding dan volume](#dinding-rongga-dan-volume) · [tepi](#tepi) · [topologi](#topologi) · [detail](#geometry-displacement-atau-bump) · [UV](#uv-dan-kerapatan-tekstur) · [asimetri](#asimetri-alami) · [web](#model-untuk-web) · [validasi](#validasi)

## Urutan kerja

1. **Blockout**: bentuk besar dengan ukuran asli dalam meter, tanpa detail.
2. **Siluet dan proporsi**: bandingkan dengan foto yang kameranya sudah dicocokkan. **G2 dinilai di sini.**
3. **Bentuk sekunder**: bahu, leher, lekuk, pemisahan komponen.
4. **Struktur**: tebal dinding, celah antar bagian, sambungan, poros.
5. **Bentuk tersier**: radius tepi, ulir, ukiran, jahitan.
6. **Mikro**: pori, serat, goresan, biasanya lewat displacement atau bump.
7. **Pemeriksaan permukaan**: normal, kelengkungan, pantulan yang menyambung.

Jangan maju sebelum tahap di atasnya cocok. Detail di atas proporsi yang salah harus dibuang.

## Membaca bentuk dari referensi

Tulis angkanya di `visual-breakdown.md`:

- **Geometry**: siluet tiap sudut, rasio antar bagian, penampang di beberapa ketinggian, kelengkungan (datar, busur tunggal, berubah halus), radius tepi, cekungan, celah, ruang kosong di antara bagian.
- **Volume**: berongga atau pejal, tebal dinding, struktur dalam yang terlihat lewat bahan bening, pusat massa untuk benda yang bergerak.
- **Asimetri**: seberapa jauh bentuknya menyimpang dari bentuk ideal, dalam mm atau persen.

Lebar garis pantulan memberi tahu radius tepi: makin lebar garis terang di rusuk, makin besar radiusnya. Bentuk pantulan garis lurus memberi tahu kelengkungan permukaan.

## Memilih metode

| Bentuk | Metode | Fungsi di `r3d_blender.py` |
|---|---|---|
| Benda putar (tutup, gelas, cincin) | Profil diputar | `fillet()` atau `curve()`, lalu `lathe()` |
| Badan bersudut bulat yang penampangnya berubah | Loft antar penampang | `ring()`, `loft()` |
| Wadah berisi cairan | Dinding luar dan dalam nyata | `vessel()` |
| Buah, batu, benda organik | Bola padat, digeser fungsi terukur | `sphere()`, `displace()`, `noise()` |
| Bola olahraga, pola berulang di permukaan bola | Bola, pola sebagai fungsi posisi | `sphere()`, `scatter_sphere()`, `attribute()` |
| Bodi mekanis dengan banyak potongan | Subdivision atau boolean dengan bevel | `mesh()`, `modifier()` |
| Pengulangan besar (papan, gerigi, jahitan) | Instancing atau Geometry Nodes | `modifier(ob, "NODES", ...)` |
| Bentuk bebas (tokoh, hewan) | Scan, model dasar berlisensi, atau sculpting manual | Lihat di bawah |
| Data ukur tersedia | Impor CAD atau hasil scan, lalu bersihkan | Operator impor Blender |

Bila ada banyak foto dari segala arah, photogrammetry memberi bentuk yang lebih tepat daripada menebak. Periksa dulu apakah alatnya terpasang (misalnya COLMAP atau Meshroom), dan tanyakan sebelum memasangnya.

Wajah manusia, hewan, dan kain berdraperi rumit sulit dibangun lewat kode sampai meyakinkan. Katakan sejak awal, lalu tawarkan scan atau model dasar berlisensi daripada menyerahkan bentuk yang kaku.

Primitive hanya untuk blockout, atau bila benda aslinya memang sesederhana itu. Bidang bergambar tidak boleh menggantikan volume, karena langsung ketahuan saat kamera bergerak.

## Cocokkan kamera dulu

Tanpa kamera yang sama, selisih bentuk dan selisih perspektif tercampur. Cari kameranya dari titik yang dikenali di foto:

```json
{"image_size": [1007, 1577], "lens_mm": null, "cropped": false,
 "points": [{"name": "atas depan", "xyz": [-0.03035, -0.016, 0.1089], "uv": [193, 495]},
            {"name": "bawah kanan", "xyz": [0.03035, -0.016, 0], "uv": [922, 1273]}],
 "outline": [[64, 1236], [2, 215]]}
```

`xyz` dalam meter pada model (Z ke atas, depan menghadap -Y), `uv` dalam piksel dari kiri atas.

```bash
python "SKILL/scripts/render-comparison.py" solve-camera titik.json --mesh model.glb --out kamera.json
```

Lalu di Blender `r3.apply_camera("kamera.json")`, yang juga memasang resolusi fotonya.

- Pilih 6 sampai 10 titik dengan kedalaman yang berbeda. Titik yang sebidang membuat jarak dan lensa tidak bisa dipisahkan.
- **Sudut yang membulat bukan titik yang tajam.** Klik di rusuk beradius 2 mm bisa meleset beberapa piksel dari sudut matematis model. Beri `outline` (minimal 8 titik tepi) atau `--mask`, supaya kamera dihaluskan dengan garis luar.
- Foto produk hampir selalu dipotong. Isi `"cropped": true` bila script menyarankannya, supaya titik tengah lensa ikut dicari.
- Lulus bila galat RMS di bawah 0,5% diagonal. Kalau lebih, periksa titik yang salah pasang dulu, baru ukuran model.
- **Bila kamera dihaluskan dengan garis luar, IoU siluet di sudut itu bukan lagi bukti yang berdiri sendiri**, karena kameranya sudah ikut menyesuaikan. Bukti yang kuat datang dari sudut held-out dan dari ukuran.

## Memperbaiki siluet

`compare` menulis zona yang kelebihan dan kekurangan, serta selisih rasio lebar dan tinggi. Perbaiki dengan urutan ini, satu per satu:

1. rasio lebar dan tinggi keseluruhan,
2. letak bagian utama (bahu, leher, sambungan),
3. kelengkungan sisi,
4. radius sudut,
5. asimetri.

`--align fit` menyamakan posisi dan skala seragam saja, sehingga proporsi yang salah tetap terlihat.

Foto held-out hanya untuk menguji. Bila bentuk dikoreksi memakai foto itu, sudut tersebut tidak lagi menguji apa pun. Laporkan selisihnya, atau pindahkan foto itu menjadi foto kerja dan cari foto held-out yang baru.

Kaca bening di latar putih tidak bisa dipisahkan lewat warna. Telusuri tepinya baris demi baris dari garis gelap di rusuk, atau buat mask dengan tangan lalu beri `--reference-mask`.

## Dinding, rongga, dan volume

Bahan bening memperlihatkan semuanya: tebal alas, bentuk rongga, permukaan cairan. Untuk wadah:

```python
MM = r3.MM
outer = [r3.ring(60.7 * MM, 32 * MM, 1.1 * MM, z * MM, 256) for z in (0, 55, 109)]                       # dari bawah ke atas
inner = [r3.ring(w * MM, d * MM, 3 * MM, z * MM, 256) for w, d, z in ((52.3, 25, 109), (52.6, 25, 70), (47.7, 22, 22), (36, 14, 17))]   # dari atas ke bawah
kaca, cairan = r3.vessel("kaca", outer, inner, level=98.2 * MM)
```

Tebal yang tidak terlihat dicari dari berat: volume bahan = berat / massa jenis. Cari kedalaman rongga yang memberi volume itu, lalu tinggi cairan yang memberi isi nominal. Contoh lengkapnya fungsi `design()` di `examples/botol-parfum/botol.py`.

Untuk benda yang bergerak, tentukan juga letak pusat massa. Tutup zamak di atas botol kosong menggeser titik putar dan kestabilannya.

## Tepi

Tidak ada rusuk yang benar-benar tajam pada benda buatan. Radius sekecil 0,1 mm pun menangkap satu garis cahaya, dan hilangnya garis itu membuat benda tampak seperti gambar komputer. Ukur radiusnya dari foto makro, lalu pasang sebagai geometry (`fillet()`, radius pada `ring()`, atau modifier bevel dengan `limit_method="ANGLE"`). Radius berbeda untuk tiap jenis tepi: rusuk alas, bahu, dan bibir hampir tidak pernah sama.

## Topologi

- Bahan bening harus kulit tertutup, normal keluar, tanpa wajah ganda. `geometry-validation.py` melaporkan tepi terbuka, tepi non-manifold, dan arah normal.
- Pantulan pada permukaan mengilap memperlihatkan jaring yang jarang atau tidak rata. Rapatkan mengikuti kelengkungan: `ring(..., corner=0.5)` memberi separuh titik ke belokan.
- Titik bernomor sama harus searah di semua penampang, supaya loft tidak terpuntir.
- Dua bagian yang bersentuhan diberi celah nyata sesuai referensi, misalnya 0,2 mm, atau dipisahkan jelas. Permukaan yang berimpit persis menimbulkan kedip dan pantulan ganda.

## Geometry, displacement, atau bump

Hitung ukuran detail di gambar akhir: `piksel = ukuran_detail_mm x lebar_gambar_px / lebar_bidang_pandang_mm`.

| Keadaan | Pakai |
|---|---|
| Terlihat di siluet, menutupi bagian lain, atau berbayangan sendiri | Geometry atau displacement |
| Hanya terbaca lewat gradasi cahaya, lebarnya di atas 2 piksel | Normal map atau bump |
| Lebarnya di bawah 1 piksel | Roughness atau anisotropy saja |

Pada jeruk close-up, pori selebar 0,9 mm dibuat sebagai displacement nyata (sekitar 1,3 juta segitiga), sedangkan kulit halus di antaranya cukup bump sedalam 0,006 mm.

Garis yang lebih tipis dari satu piksel akan berkedip di video. Lebarkan sampai sekitar 1,5 piksel dan turunkan kontrasnya.

## UV dan kerapatan tekstur

`piksel_tekstur = lebar_bagian_mm / lebar_bidang_pandang_mm x lebar_gambar_px x 1,5`. Bulatkan ke 1K, 2K, 4K, atau 8K. Contoh: label 40 mm pada bidang pandang 60 mm dan gambar 1920 px membutuhkan 1.920 px, jadi 2K cukup.

- Kerapatan texel antar bagian yang berdekatan sama, selisihnya di bawah kira-kira 20%.
- Jahitan UV diletakkan di belakang, di dalam celah, atau di garis cetakan asli.
- `geometry-validation.py` melaporkan regangan, variasi kerapatan, dan UV yang bertumpuk, dihitung per material. Regangan di atas sekitar 1,3 mulai terlihat pada pola teratur.
- Material prosedural memakai koordinat Object, jadi tidak butuh UV sampai saatnya dipanggang untuk GLB.

## Asimetri alami

Tambahkan penyimpangan yang terukur, bukan noise asal-asalan:

- Buah: ukur simpangan siluet foto terhadap elips, lalu terapkan sebagai beberapa harmonik (contoh `SILHOUETTE` di `examples/jeruk/jeruk.py`).
- Kaca tiup: gelombang sekitar 0,1 mm pada dinding dalam. Dinding luarnya, yang menempel di cetakan, tetap rata.
- Barang pabrikan: toleransi produksi, yaitu celah yang tidak persis sama, tutup yang terpasang miring sebagian kecil derajat, dan hanya bila terlihat di referensi.

## Model untuk web

Tentukan kerapatan saat membuat model, bukan dengan penyederhanaan otomatis. Penyederhana otomatis mengacak susunan jaring, dan pantulan di permukaan mengilap menjadi bergerigi.

- `thin_rings(rings, tolerance=0.03 * MM)` membuang penampang yang bisa diganti garis lurus.
- Turunkan `count` pada `ring()`, `segments` pada `lathe()`, dan `steps` pada `vessel()`.
- Kompres terakhir, setelah lolos validasi, karena alat ukur membaca GLB tanpa kompresi:

```bash
npx @gltf-transform/cli prune model.glb ringkas.glb --keep-attributes false
npx @gltf-transform/cli meshopt ringkas.glb model-web.glb --level medium --quantize-normal 12 --quantize-position 16
```

`prune` membuang UV yang tidak dipakai tekstur mana pun. Setelan bawaan `--level high` menggeser normal sampai 0,9 derajat; pada kaca dan logam itu terlihat sebagai pantulan yang patah. Botol contoh menjadi 228 KB dengan 43 ribu segitiga.

- Validasi juga versi yang sudah ditipiskan. Selang botol contoh yang dibuat segi-10 ternyata 4,9% lebih sempit dari ukurannya; segi-12 tepat, karena titiknya jatuh di kedua sumbu ukur.

## Validasi

```json
{"unit": "mm", "targets": [
  {"name": "tinggi", "measure": "size", "axis": "z", "part": "kaca", "value": 118.2, "status": "verified", "source": "katalog hal. 8"},
  {"name": "ring leher", "measure": "section", "axis": "z", "offset": 116.5, "extent": "x", "part": "kaca", "value": 15.3, "status": "verified", "source": "gambar FEA 15"},
  {"name": "volume cairan", "measure": "volume", "part": "cairan", "value": 100, "unit": "ml", "status": "verified", "source": "isi nominal"}]}
```

```bash
python "SKILL/scripts/geometry-validation.py" model.glb --targets research/targets.json --evidence qa/geometry.json
python "SKILL/scripts/geometry-validation.py" model.glb --reference scan.stl --align icp --evidence qa/permukaan.json
```

- Ukuran `verified` harus meleset di bawah 1%. Ukuran `estimated` diberi batas lebih longgar, dan lulusnya tidak membuktikan ketepatan, karena angka acuannya sendiri perkiraan.
- Kain, dekal, dan lantai memang terbuka: beri `--allow-open`.
- Render dari delapan sudut (`render_views`) lalu buka satu per satu. Model yang hanya benar dari depan belum selesai.
