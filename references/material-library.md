# Pustaka material

Bahan dikenali dari cara cahaya berperilaku, bukan dari warnanya. Halaman ini berisi angka bersumber, ciri yang harus terlihat, resep yang sudah diuji di Blender 5.2, dan kesalahan yang paling sering.

Isi: [urutan kerja](#urutan-kerja) · [angka bersumber](#angka-bersumber) · [logam](#logam) · [kaca](#kaca) · [cairan](#cairan) · [plastik](#plastik) · [kain](#kain) · [kayu](#kayu) · [kulit dan organik](#kulit-manusia-dan-bahan-organik) · [bahan lain](#karet-kulit-samak-keramik-batu-kertas) · [cahaya di bawah permukaan](#cahaya-di-bawah-permukaan) · [ketidaksempurnaan](#ketidaksempurnaan-yang-terkendali) · [resep baru](#menulis-resep-baru) · [memeriksa](#memeriksa-material)

## Urutan kerja

1. **Daftar semua permukaan** benda itu, satu baris per permukaan: bahan dasar, pengerjaan akhirnya (dipoles, disikat, dipernis, dicetak), ciri mikro, bekas pakai, dan ID foto makronya. Tutup botol dan badan botol adalah dua baris, sisi dalam dan luar juga.
2. **Ambil angkanya dari tabel atau sumber**, bukan dari ingatan. Saat skill ini dibuat, 3 dari 11 warna logam yang ditulis dari ingatan ternyata salah.
3. **Ukur ciri mikronya dalam milimeter** di foto makro: jarak benang, lebar goresan, jarak pori. Ukuran ciri yang salah membuat benda terbaca seperti miniatur atau raksasa.
4. **Pasang resep terdekat**, ganti ukuran ciri dan warnanya, lalu render dari dekat dan letakkan di sebelah potongan foto makro.

```bash
python "SKILL/scripts/reference-analysis.py" analyze --help      # warna dan kontras dari foto
python "SKILL/scripts/reference-analysis.py" measure --help      # jarak ciri dari foto berskala
python "SKILL/scripts/run-blender.py" material_recipes.py -- --out render/material             # semua resep
python "SKILL/scripts/run-blender.py" material_recipes.py -- --out render/dekat --zoom 4 --only kayu_oak
```

Resepnya ada di `templates/blender/material_recipes.py`. Salin ke sebelah script adegan bersama `r3d_blender.py`. Semua ukuran cirinya dalam meter, jadi skala objek harus 1.

## Angka bersumber

Sumber: [physicallybased.info](https://physicallybased.info) (lisensi CC0). Semua warna linear, bukan sRGB. Situs itu memuat 86 bahan; yang tidak ada di bawah dicari di sana.

**Logam** (Base Color, Metallic 1). Sudah tersedia di `r3.METALS`, dipakai lewat `metal()`:

| Logam | Linear R, G, B | Logam | Linear R, G, B |
|---|---|---|---|
| aluminium | 0,916 0,923 0,924 | nickel | 0,697 0,641 0,563 |
| brass | 0,910 0,778 0,423 | platinum | 0,765 0,730 0,676 |
| chromium | 0,654 0,685 0,701 | silver | 0,991 0,985 0,974 |
| copper | 0,932 0,623 0,522 | steel (stainless) | 0,669 0,639 0,598 |
| gold | 1,000 0,773 0,307 | titanium | 0,441 0,400 0,361 |
| iron | 0,530 0,513 0,494 | zinc | 0,808 0,844 0,865 |

**Bahan bening** (IOR; massa jenis dalam kg/m3 untuk memeriksa berat dan isi):

| Bahan | IOR | kg/m3 | Bahan | IOR | kg/m3 |
|---|---|---|---|---|---|
| kaca soda-lime | 1,52 | 2500 | air | 1,333 | 1000 |
| akrilik | 1,49 | 1180 | es | 1,31 | 917 |
| PET | 1,575 | 1380 | minyak goreng | 1,47 | 920 |
| polikarbonat | 1,585 | 1200 | madu cair | 1,504 | 1400 |
| PP | 1,492 | 900 | susu | 1,348 | 1030 |
| kristal safir | 1,768 | 3980 | berlian | 2,417 | 3500 |

**Bahan buram** (warna linear, roughness menurut sumber yang sama):

| Bahan | Linear R, G, B | Rough | Bahan | Linear R, G, B | Rough |
|---|---|---|---|---|---|
| kertas kantor | 0,794 0,834 0,884 | 0,8 | bata | 0,262 0,095 0,061 | 0,9 |
| porselen | 0,745 0,745 0,723 | 0 | beton | 0,51 0,51 0,51 | 0,5 |
| marmer | 0,830 0,791 0,753 | 0 | pasir | 0,440 0,386 0,231 | 0,9 |
| karet ban | 0,023 0,023 0,023 | 0,7 | arang | 0,02 0,02 0,02 | 0,9 |
| cangkang telur | 0,610 0,624 0,631 | 0,9 | salju | 0,85 0,85 0,85 | 0,5 |

Hampir semua bahan bukan logam memantulkan sekitar 4% cahaya bila dilihat tegak lurus (IOR 1,5), dan mendekati 100% bila dilihat menyerempet. Karena itu Specular jarang perlu diubah; yang membedakan bahan adalah roughness, warna, dan relief mikronya.

## Logam

**Harus terlihat:** lingkungan yang dipantulkan. Logam tidak punya warna difus, jadi logam tanpa sesuatu untuk dipantulkan selalu tampak abu-abu mati.

| Pengerjaan | Resep | Ciri di foto acuan |
|---|---|---|
| Poles | `polished_metal(name, kind)` | Pantulan tajam. Goresan rambut dan bekas usap hanya muncul di sekitar sorotan |
| Sikat | `brushed_metal(name, kind, lines="X")` | Garis panjang terang dan gelap searah sikat. Sorotan melebar **tegak lurus** garis itu |
| Bubut | `brushed_metal(name, kind, lines="RADIAL")` | Garis melingkar, sorotan berbentuk pita menyebar dari pusat |
| Satin, sandblast | `metal(name, kind, roughness=0.4)` lalu `bump()` halus | Sorotan lebar tanpa arah |
| Dicat, powder coat | `principled()` tanpa Metallic | Cat adalah lapisan bukan logam. Yang memantul adalah catnya |

- Metallic 0 atau 1. Nilai di antaranya hanya untuk tekstur yang mencampur karat, debu, atau cat terkelupas.
- Logam gelap dibuat dengan lingkungan gelap atau bahan yang memang gelap, bukan dengan menggelapkan Base Color baja.
- Rusuk logam asli selalu dipinggul. Garis sorotan tipis di rusuk itulah yang membuatnya terbaca sebagai logam, jadi radiusnya dibuat di geometry.
- Arah anisotropi mudah terbalik. Uji dengan satu lampu: pita terangnya harus memotong goresan, bukan sejajar.
- Cahaya untuk logam: [kartu besar bergradasi](lighting-cinematography.md#logam).

## Kaca

**Harus terlihat:** latar yang terbalik atau tergeser di bagian tebal, tepi yang lebih gelap atau lebih terang daripada tengahnya, pantulan di permukaan luar **dan** dalam, warna tipis di tepi yang tebal, dan bayangan yang berisi cahaya.

```python
outer = [r3.ring(60e-3, 30e-3, 4e-3, z) for z in (0, 5e-3, 80e-3)]
inner = [r3.ring(52e-3, 22e-3, 2e-3, z) for z in (80e-3, 12e-3)]
botol, cairan = r3.vessel("botol", outer, inner, level=60e-3)
r3.assign(botol, r3.glass("kaca", ior=1.52, tint=(0.976, 0.988, 0.984), attenuation_distance=0.02))
r3.assign(cairan, r3.liquid("parfum", ior=1.361, wall_ior=1.52, tint=(0.965, 0.80, 0.33), attenuation_distance=0.022))
```

- **Dinding punya tebal nyata.** Kulit tunggal tanpa tebal terlihat seperti gelembung sabun.
- **Tiap batas ada tepat satu kali.** Pada dinding basah, cahaya pindah dari kaca ke cairan dan memantul hanya sekitar 0,3%. Celah udara tipis atau kulit ganda di sana memantulkan sekitar 6,5% dan membuat cairan tampak seperti benda terpisah di dalam botol. `vessel()` sudah mengaturnya.
- **Warna kaca berasal dari tebalnya.** `tint` adalah warna setelah cahaya menembus `attenuation_distance`. Baca dari foto tepi yang paling tebal, bukan dari bagian tengah.
- Kaca buram: roughness hanya di sisi yang memang digosok.
- `use_cycles(bounces=28, caustics=True)` dipakai pada adegan botol parfum. Bounce yang terlalu sedikit menghasilkan bercak hitam di sudut kaca.
- Transparansi lewat alpha bukan kaca: tidak ada pembiasan.

## Cairan

**Harus terlihat:** meniskus (cairan naik sedikit di dinding), warna yang makin pekat pada bagian tebal, permukaan datar sempurna saat diam, dan benda di belakangnya yang terdistorsi.

- Pada kaca bersih, cairan naik di dinding setinggi akar dua kali panjang kapilernya: air 3,9 mm dan etanol 2,4 mm, dengan panjang kapiler 2,7 dan 1,7 mm. Argumen `meniscus` dan `capillary` di `vessel()` mengaturnya, dan bawaannya untuk etanol. Kaca berminyak atau plastik menaikkan cairan jauh lebih sedikit, jadi cocokkan dengan foto.
- Larutan tidak punya satu IOR. Parfum terutama etanol (1,361) dan air, jadi nilainya di antara 1,33 dan 1,37.
- Isi wadah diperiksa dengan volume: hitung dari penampang dalam, lalu bandingkan dengan isi di label.
- Cairan keruh (susu, jus) memakai `scatter()`, bukan `Transmission`.
- Cairan yang bergerak: [motion-physics](motion-physics.md#cairan).

## Plastik

**Harus terlihat:** tekstur cetakan, garis pertemuan cetakan, rusuk yang selalu membulat, dan kilap yang lebih lebar daripada kaca. Foto makro plastik cetak menunjukkan tonjolan berkelok seperti cacing yang terputus-putus di atas dasar yang halus, bukan noise merata.

- `plastic(name, color, roughness, texture=0.9e-3, depth=0.03e-3, seam="X")`. `texture=0` untuk permukaan mengilap.
- Garis cetakan (`seam`) mengikuti sisi yang paling lebar, karena di situlah cetakan dibelah.
- Dinding tipis meneruskan sedikit cahaya. Subsurface kecil membuat tepinya tidak mati.
- Kesan "seperti plastik" pada benda yang bukan plastik hampir selalu berarti satu nilai roughness rata di seluruh permukaan.

## Kain

**Harus terlihat:** tiap persilangan benang yang menonjol, celah gelap di antaranya, tebal benang yang tidak seragam, serat halus di siluet, dan lipatan yang mengikuti gravitasi.

- `fabric(name, color, thread=0.5e-3, uv_size=(lebar, tinggi))`. `thread` adalah jarak antar benang dari foto makro. Kain berlipat memerlukan UV yang tidak meregang.
- Anyaman yang lebih halus daripada satu piksel berkedip pada video. Dari jauh, ganti dengan warna dan sheen saja.
- Lipatan besar dibuat dengan simulasi atau sculpt, bukan normal map, karena lipatan mengubah siluet.
- Tebal kain terlihat di kelim. Lembaran setebal nol selalu terbaca palsu di tepinya.

## Kayu

**Harus terlihat:** serat yang memanjang ke satu arah, pori yang berkumpul di awal tiap cincin tahun (oak) atau tersebar rata (mahoni), jari-jari pucat, dan **serat ujung** yang berbeda di sisi potongan.

- `wood(name, light, dark, lines="X", ring=3.4e-3, rings=1.0, varnish=0.0)`. Polanya dihitung tiga dimensi, sehingga sisi panjang dan sisi ujung cocok dengan sendirinya. `rings=0.25` untuk kayu berpori menyebar.
- Papan yang berbeda berasal dari bagian pohon yang berbeda. Beri tiap papan `pith` atau posisi asal yang berlainan; papan yang identik langsung terlihat sebagai pengulangan.
- Cincin yang terlalu tegas dan terlalu rapi terbaca sebagai kayu lapis atau mainan. Turunkan `rings`.
- Pernis adalah lapisan bening tersendiri (`Coat`), sehingga pantulannya tajam walau kayu di bawahnya kasar.

## Kulit manusia dan bahan organik

**Harus terlihat pada kulit:** jaring alur berbentuk poligon, alur yang lebih **merah** (bukan lebih hitam), kilap yang hanya muncul di puncak alur, bercak warna, asimetri, dan tepi bayangan yang kemerahan karena cahaya merembes.

- `skin(name, tone=1..6, cell=0.75e-3)` memakai warna tipe Fitzpatrick dan panjang difusi terbitan. Arah dan besar alurnya berbeda di tiap bagian tubuh, jadi `cell` diambil dari foto bagian yang sama.
- Resep ini diuji pada balok contoh, bukan pada wajah atau tangan. Wajah manusia yang meyakinkan membutuhkan scan atau peta pori khusus. Katakan keterbatasan ini bila diminta.

**Buah dan sayur:** pori, lekukan, dan bekas luka dibuat sebagai geometry bila terlihat di siluet. Warna berubah pelan di seluruh buah, dan tidak ada buah yang bulat sempurna. Contoh lengkap ada di `examples/jeruk/`.

## Karet, kulit samak, keramik, batu, kertas

| Bahan | Resep | Yang membuatnya dikenali |
|---|---|---|
| Karet | `rubber()` | Sangat gelap, kasar, debu tipis yang memucatkan sebagian permukaan |
| Kulit samak | `leather(grain=1.1e-3)` | Butir tidak seragam dengan sorotan di puncaknya, lipatan menjadi garis terang |
| Keramik berglasir | `ceramic(color, body)` | Badan buram di bawah lapisan kaca. Glasir menipis di rusuk sehingga warna tanah liatnya tembus |
| Marmer poles | `marble(color, vein)` | Urat bercabang dengan tebal berubah, tepi sedikit tembus cahaya |
| Beton cor | `concrete()` | Awan warna besar, butir pasir, lubang udara dengan ukuran beragam |
| Kertas | `paper()` | Hampir tanpa kilap, serat pendek acak, tepi yang tipis dan nyata |

## Cahaya di bawah permukaan

Kulit, lilin, marmer, susu, keju, dan daging buah meneruskan cahaya beberapa milimeter ke dalam. Tanpa itu, bahan-bahan ini terlihat seperti plastik dicat.

```python
kulit = r3.principled("kulit", **{"Base Color": (0.799, 0.485, 0.347, 1), "IOR": 1.4})
r3.scatter(kulit, (4.82e-3, 1.69e-3, 1.09e-3), weight=0.55)
```

| Bahan | Panjang difusi R, G, B (mm) |
|---|---|
| kulit tipe I sampai III | 4,82 1,69 1,09 |
| kulit tipe IV sampai VI | 3,67 1,37 0,68 |
| marmer | 8,51 5,57 3,95 |
| susu | 18,42 10,44 3,50 |
| saus tomat | 4,76 0,58 0,39 |

- `subsurfaceRadius` di physicallybased.info bersatuan **sentimeter**. Nilainya sama dengan panjang difusi dari Jensen dkk. 2001, dan tabel di atas sudah dalam milimeter.
- Di Cycles, jarak rembesan bergantung pada `Subsurface Radius` **dan** pada warna dasarnya: 0,74 kali radius pada albedo 0,2, tetapi 2,6 kali pada albedo 0,8. `scatter()` menghitung radius yang tepat dari tabel hasil pengukuran, dan hasilnya 0,97 sampai 1,01 kali panjang yang diminta.
- Bobot penuh menghapus relief halus. Mulai dari 0,5 lalu bandingkan dengan foto.
- Skala benda menentukan segalanya. Rembesan 4 mm nyaris tidak terlihat pada patung 1 m, tetapi mengubah penampilan anggur 15 mm.
- Subsurface **tidak ikut** ke GLB, dan three.js tidak punya padanannya. Untuk web, pakai rangkaian frame dari Blender atau pendekatan shader, lalu sebutkan bahwa itu pendekatan.

## Ketidaksempurnaan yang terkendali

Cacat ditambahkan karena terlihat di foto, dengan letak yang punya sebab. Cacat yang tersebar merata justru terbaca sebagai noise.

| Cacat | Tempatnya | Saluran yang diubah |
|---|---|---|
| Aus dan mengilap | Rusuk dan tempat dipegang | Roughness turun |
| Debu | Bidang menghadap ke atas, celah | Warna memucat, roughness naik |
| Sidik jari, bekas usap | Tempat tangan memegang | Roughness saja, terlihat hanya di sorotan |
| Goresan | Bidang yang bergesekan, satu arah dominan | Roughness, dan bump bila dalam |
| Perubahan warna | Pertemuan bahan, bekas air | Base Color, sangat halus |

Foto produk baru biasanya nyaris tanpa cacat. Dalam keadaan itu, realisme datang dari variasi roughness yang halus dan rusuk yang benar, bukan dari kotoran.

## Menulis resep baru

Rumus pola ditulis seperti Python biasa, dalam meter. Contoh cat bertekstur kulit jeruk:

```python
def powder_coat(name, color, grain=0.6 * r3.MM):
    m = r3.principled(name, **{"IOR": 1.5})
    x, y, z = recipes.position(m)
    peel = recipes.noise(m, x / grain, y / grain, z / grain, detail=1)
    recipes.tint(m, peel, recipes.shade(color, 0.92), color)
    peel.remap(0.3, 0.7, 0.38, 0.48).into("Roughness")
    r3.bump(m, peel.out, 0.02 * r3.MM)
    return m
```

- `noise()` untuk variasi tak beraturan, `cells()` untuk pola berpetak (alur kulit, retakan, butir).
- Untuk goresan atau serat, bagi satu sumbu dengan panjangnya dan sumbu lain dengan lebarnya.
- Satu ciri menggerakkan beberapa saluran sekaligus. Pori yang gelap juga cekung dan lebih kasar. Saluran yang berubah sendiri-sendiri tidak pernah terlihat seperti satu bahan.
- Benda yang berubah bentuk memakai posisi asal yang disimpan `attribute()`, supaya teksturnya tidak meluncur di permukaan.

## Memeriksa material

1. Render dari dekat (`--zoom 4`) dan letakkan di sebelah potongan foto makro pada skala milimeter yang sama.
2. Lihat dari jauh. Pola yang berulang, garis sambungan, dan noise yang terlalu seragam baru terlihat pada ukuran kecil.
3. Putar cahayanya. Material yang benar tetap terbaca benar dari arah lampu lain; yang salah hanya terlihat bagus pada satu arah.
4. Bandingkan warna hanya setelah cahaya render meniru cahaya foto ([caranya](visual-validation.md#membandingkan-dengan-foto)).
