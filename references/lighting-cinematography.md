# Cahaya dan kamera

Cahaya menentukan apakah bentuk dan bahan yang sudah benar juga terlihat benar. Cahayanya ditiru dari foto acuan, bukan dipilih dari preset.

Isi: [membaca cahaya](#membaca-cahaya-di-foto) · [urutan memasang](#urutan-memasang) · [kaca dan cairan](#kaca-dan-cairan) · [logam](#logam) · [bahan alami](#bahan-alami-dan-matte) · [ruang besar](#ruang-besar) · [kabut](#kabut-dan-berkas-cahaya) · [eksposur dan warna](#eksposur-dan-view-transform) · [kamera](#kamera-fisik) · [gerak kamera](#gerak-kamera) · [web](#cahaya-dan-kamera-di-web) · [uji tanah liat](#uji-tanah-liat) · [gejala](#gejala-dan-penyebab)

## Membaca cahaya di foto

Tulis hasilnya di `visual-breakdown.md` sebelum memasang satu lampu pun.

| Yang dilihat | Yang diketahui | Cara menghitung |
|---|---|---|
| Arah bayangan | Azimut lampu utama | Kebalikan arah bayangan |
| Panjang bayangan | Tinggi lampu | `tinggi sudut = atan(tinggi benda / panjang bayangan)` |
| Lebar tepi kabur bayangan | Besar lampu | `kabur = ukuran lampu x jarak benda ke bidang / jarak lampu ke benda` |
| Bentuk pantulan di permukaan mengilap | Jumlah, bentuk, dan letak softbox | Tiap bidang terang adalah satu sumber. Jendela tampak berpalang |
| Terang sisi teduh dibanding sisi terang | Perbandingan lampu utama dan pengisi | Bandingkan nilai **linear**, bukan nilai sRGB |
| Warna putih di sisi terang dan teduh | Suhu warna tiap sumber | Terang kekuningan dan teduh kebiruan berarti matahari dan langit |
| Bagian yang putih habis | Eksposur dan kurva kontras | Pakai kurva yang sama pada render |

## Urutan memasang

1. **Kamera dulu.** Pantulan dan bayangan bergantung pada sudut pandang, jadi cahaya yang dipasang sebelum kameranya cocok harus diulang ([caranya](geometry-accuracy.md#cocokkan-kamera-dulu)).
2. **Satu lampu utama**, sampai arah dan kelembutan bayangannya sama dengan foto.
3. **Pantulan**: kartu dan strip untuk bahan mengilap.
4. **Pengisi** seperlunya. Bayangan yang terlalu terang membuat benda kehilangan volume.
5. **Latar** sebagai sumber tersendiri, supaya terangnya bisa diatur tanpa mengubah benda.
6. **Eksposur dan kurva** paling akhir.

Nyalakan lampu satu per satu dan render kecil untuk masing-masing. Lampu yang tidak mengubah apa pun dihapus.

`softbox()` dan `sun()` memakai suhu warna dalam Kelvin. Lampu area tidak terlihat oleh kamera, tetapi tetap terpantul. Pakai `visible_camera = True` pada objek lampunya bila sumbernya memang masuk gambar.

## Kaca dan cairan

Kaca bening hanya terlihat lewat tepinya, dan tepi itu dibentuk oleh **apa yang dibiaskan**, bukan oleh lampu yang diarahkan ke sana.

| Cara | Susunan | Hasil |
|---|---|---|
| Latar terang | Dinding putih bercahaya di belakang, dua kartu hitam sempit di kiri dan kanan | Kaca cerah dengan garis gelap di rusuknya. Untuk katalog |
| Latar gelap | Latar redup bergradasi, strip terang di samping belakang | Rusuk menyala di atas gelap. Untuk suasana mewah |

Susunan botol parfum pada contoh (`examples/botol-parfum/`), semua ukuran dalam meter, botol setinggi 0,12 di titik nol:

```python
r3.softbox("sorot_latar", (0.55, 0.08), (0.03, 1.06, -0.11), (0.03, 1.3, 0.06), watts=11, kelvin=5600)
r3.softbox("kunci", (0.26, 0.85), (-0.52, -0.10, 0.34), (0, 0, 0.07), watts=9, kelvin=5400)
r3.softbox("tepi", (0.09, 0.80), (0.46, 0.20, 0.30), (0, 0, 0.07), watts=5, kelvin=5600)
r3.softbox("tembus", (0.05, 0.05), (0.30, 0.52, 0.36), (0, 0, 0.05), watts=7, kelvin=4800)
```

- **Cairan berwarna perlu cahaya dari belakang.** Kamera rendah (elevasi sekitar 3 derajat) membuat latar terang terlihat menembus cairan. Dari atas, yang terlihat menembus hanyalah meja, sehingga cairannya gelap.
- Lampu kecil `tembus` membentuk kaustik di meja. Itu petunjuk kuat bahwa kacanya nyata.
- Meja akrilik gelap (`Roughness` 0,03, IOR 1,49) memantul kuat hanya pada sudut landai. Kamera rendah memberi pantulan tanpa membuat mejanya menjadi cermin.

## Logam

Logam hanya memperlihatkan lingkungannya. Pantulan yang bagus dirancang seperti gambar: bidang terang lebar, gradasi, lalu pita gelap yang tegas.

```python
r3.softbox("kartu_kiri", (0.80, 0.90), (-0.75, -1.00, 0.42), (0, 0, 0.10), watts=4.5, kelvin=5200, spread=70)
r3.softbox("kartu_kanan", (0.35, 0.90), (0.95, -0.55, 0.42), (0, 0, 0.10), watts=3.0, kelvin=5200, spread=70)
```

- Kartu diletakkan juga **di sisi kamera**. Bidang yang menghadap kamera memantulkan apa yang ada di belakang kamera, dan ruang kosong di sana berarti logam hitam.
- Kartu besar dan redup lebih berguna daripada lampu kecil dan kuat. Lampu kecil hanya menjadi titik putih.
- Celah di antara dua kartu menjadi pita gelap yang menggambarkan lengkungannya.
- Logam sikat membutuhkan sumber yang panjang dan tegak lurus terhadap arah goresannya.
- HDRI bawaan Blender beresolusi rendah. Untuk logam poles, pakai softbox nyata atau HDRI 4K ke atas.

## Bahan alami dan matte

Relief kecil terlihat dari cahaya yang **menyapu**, bukan dari depan. Pada poster jeruk, matahari diletakkan rendah di samping sehingga pori-pori di dekat batas teduh ikut berbayang:

```python
r3.sun("matahari", 196, 36, strength=4.6, kelvin=4900, angle=1.6)
r3.world_hdri("courtyard", strength=0.42, rotation=180, background=(0.05, 0.06, 0.05))
```

- `angle=1.6` lebih besar dari matahari cerah (0,53) dan meniru langit berawan tipis, jadi tepi bayangannya lunak.
- `background` memisahkan yang dilihat kamera dari yang menerangi benda. HDRI bawaan cukup untuk menerangi, tetapi pecah bila terlihat langsung. Semuanya CC0 (Greg Zaal, Poly Haven), jadi boleh ikut diserahkan di dalam .blend.
- Meniru foto studio biasanya cukup dengan satu softbox tinggi. Pada pencocokan foto jeruk: satu lampu 0,40 x 1,30 m pada jarak 1,05 m, ditambah satu lampu untuk latar.

## Ruang besar

- Kamera yang tegak lurus dinding dan rendah membuat lantai mengilap hanya memantulkan dinding itu, sehingga ruangnya terasa datar. Miringkan ruangnya terhadap kamera, dan beri satu sumber terang di kejauhan (pintu atau jendela).
- Sumber cahaya nyata (lampu gantung, jendela) dimodelkan supaya pantulannya di lantai punya bentuk yang benar.
- Benda di latar cukup sederhana, tetapi skalanya harus benar. Ring basket setinggi 3,05 m memberi tahu penonton seberapa besar bolanya.

## Kabut dan berkas cahaya

Berkas cahaya hanya terlihat bila udaranya memang berisi sesuatu: debu gudang, uap, kabut pagi, asap panggung. Di studio produk tidak ada, jadi jangan ditambahkan demi suasana.

```python
r3.haze("kabut", (13, 13, 4.9), (0, 0, 2.46), visibility=60)
```

- `visibility` adalah jarak pandang dalam meter, dengan rumus [Koschmieder](https://en.wikipedia.org/wiki/Visibility): cahaya yang tersisa setelah jarak d adalah `exp(-3,912 d / jarak pandang)`. Udara disebut berkabut bila jarak pandangnya di bawah 1.000 m.
- Di ruangan 13 m, nilai 25 sampai 60 m memberi berkas panggung yang tegas. Mulai dari 100, lalu turunkan sampai sama dengan foto.
- Kabut mengurangi kontras dan mengisi bayangan. Pasang setelah lampunya benar, lalu periksa lagi eksposurnya.
- Waktu render naik sekitar 2,5 kali (3,2 menjadi 8,2 detik pada 1280x720, 96 sampel, RTX 3050), dan bagian yang gelap menyisakan bintik. Naikkan sampelnya.
- Kabut tidak ikut ke GLB.

## Eksposur dan view transform

| Keperluan | Setelan |
|---|---|
| Tampilan fotografis umum | `color("AgX", "AgX - Medium High Contrast")` |
| Dibandingkan langsung dengan foto | `color("Standard", curve=[...])`, kurvanya disesuaikan dengan foto |
| Warna sangat jenuh (jingga, merah merek) | `Standard` dengan kurva |
| Produk di web | `NeutralToneMapping`, sudah dipasang oleh template |

- AgX dan Khronos Neutral memucatkan warna yang terang sekaligus jenuh. Jeruk pada contoh berubah menjadi krem dengan AgX, sehingga dirender dengan `Standard` dan kurva kamera.
- Pilih dengan membandingkan render kecil yang bersebelahan, dan lakukan sebelum material disetel halus. Mengganti view transform di akhir berarti menyetel ulang semua warna.
- Sorotan logam dan matahari boleh putih habis, seperti di foto. Bidang produk yang lebar tidak boleh.

## Kamera fisik

| Subjek | Lensa (sensor 36 mm) | Alasan |
|---|---|---|
| Produk kecil, perhiasan | 85 sampai 120 mm | Proporsi tidak melebar, latar tenang |
| Buah, makanan, makro | 100 mm | Jarak kerja wajar untuk benda 5 sampai 10 cm |
| Orang, furnitur | 50 sampai 85 mm | Mendekati pandangan mata |
| Ruang, olahraga | 24 sampai 35 mm | Memuat lingkungan |

- **Depth of field dihitung, bukan ditebak.** Kedalaman tajam kira-kira `2 x N x c x (u / f)^2`, dengan N angka f, u jarak fokus, f panjang lensa, dan c lingkaran kabur yang masih diterima. Untuk satu piksel, `c = lebar sensor / lebar gambar`. Contoh botol: 100 mm, f/11, jarak 0,98 m, gambar 1920 px memberi `c` 0,019 mm dan kedalaman sekitar 40 mm, jadi seluruh sisi depan botol tajam.
- Benda kecil yang difoto dari dekat memang punya kedalaman tajam yang tipis. Bila semuanya tajam, benda itu terbaca lebih besar daripada aslinya, dan sebaliknya blur berlebihan membuat mobil tampak seperti mainan.
- Fokus diletakkan pada titik yang harus dilihat, misalnya rusuk depan atau logo, lewat `camera(..., focus=...)`.
- **Geser lensa** (`shift_y`) memindahkan bingkai tanpa memiringkan kamera, sehingga garis tegak tetap tegak.
- Motion blur memakai `shutter=0.5` (180 derajat), kebiasaan film. Lebar kaburnya dalam piksel: `kecepatan x shutter / fps x piksel per meter`.
- Distorsi lensa tidak ikut dihitung oleh `solve-camera`. Foto ponsel lebar atau fisheye harus diluruskan dulu, atau jangan dipakai untuk mengukur.

## Gerak kamera

Setiap gerak kamera menjawab satu pertanyaan: apa yang bisa dilihat penonton sekarang, yang tadi belum terlihat? Bila tidak ada jawabannya, kamera diam.

| Gerak | Dipakai untuk | Catatan |
|---|---|---|
| Meja putar | Bentuk keliling, pantulan yang berjalan | Benda berputar, lampu dan latar diam. 1 sampai 3 putaran per menit terasa tenang |
| Dolly masuk | Mengarahkan perhatian ke detail | 5 sampai 10% dari jarak sudah terasa |
| Orbit | Hubungan benda dengan tempatnya | Interpolasi sudut dan jarak, bukan koordinat, supaya kamera tidak memotong menembus benda |
| Kamera diam | Gerak benda yang harus dinilai (jatuh, memantul) | Gerak kamera menyembunyikan salah fisika sekaligus benar fisika |

- Mulai dan berhenti memakai kurva percepatan, dan bagian tengahnya berkecepatan tetap. Contoh botol: ramp seperenam durasi di tiap ujung, 64 derajat dalam 6 detik, sekitar 2,1 putaran per menit di tengah.
- Guncangan kamera genggam hanya bila acuannya memang begitu.
- Kunci tiap frame dengan interpolasi `LINEAR` bila kurvanya sudah dihitung sendiri. Bezier di atasnya membuat gerak berombak.

## Cahaya dan kamera di web

- **Produknya yang berputar, cahayanya tetap.** Pantulan yang dirancang untuk satu sudut tetap bagus di semua sudut, dan latarnya tidak perlu dibangun 360 derajat.
- Template memakai satu fungsi cahaya (`src/r3d/studio.js`) untuk environment map, latar, lantai, dan kaca. Dengan begitu yang terpantul di logam cocok dengan yang terlihat menembus kaca. Aturlah `LIGHTS` dan `PAPER` di `src/product.js`.
- Satuan `power` di sana relatif terhadap kertas latar, bukan watt. Susunannya boleh meniru adegan Blender, tetapi terangnya disetel ulang dengan mata.
- Layar tegak butuh bingkai tersendiri: `tall` pada tiap shot, dan `KEY_ASPECT` untuk melebarkan sudut pandang.
- Jangan memakai bloom untuk menutupi pantulan yang kurang. Tambahkan kartu.

## Uji tanah liat

Render tanpa material membuka kelemahan bentuk yang disembunyikan tekstur:

```python
clay = r3.principled("tanah_liat", **{"Base Color": (0.5, 0.5, 0.5, 1), "Roughness": 0.6})
bpy.context.view_layer.material_override = clay
r3.render("render/tanah-liat.png")
bpy.context.view_layer.material_override = None
```

Lakukan sebelum material dikerjakan, dan ulangi bila hasil akhir terasa salah tetapi sebabnya tidak jelas. Bila versi abu-abunya sudah tidak meyakinkan, masalahnya bentuk, dan tidak ada cahaya yang bisa memperbaikinya.

## Gejala dan penyebab

| Terlihat | Biasanya karena | Perbaikan |
|---|---|---|
| Benda melayang | Tidak ada bayangan sentuh, atau ada celah di bawahnya | Turunkan benda sampai menyentuh, kecilkan lampu pengisi |
| Datar | Lampu dari arah kamera, atau HDRI merata | Pindahkan lampu utama 30 sampai 60 derajat ke samping |
| Logam hitam | Tidak ada apa pun di sisi yang dipantulkan | Kartu besar di sisi kamera |
| Kaca hilang di latar putih | Tidak ada yang gelap untuk dibiaskan | Dua kartu hitam di samping |
| Cairan seperti sirup hitam | Yang terlihat di belakangnya gelap | Turunkan kamera, terangi latar |
| Terlihat seperti miniatur | Blur terlalu tebal, atau lampu terlalu kecil untuk ukuran benda | Naikkan angka f, perbesar dan jauhkan lampu |
| Warna pudar | View transform, bukan material | Bandingkan `AgX` dengan `Standard` |
| Pantulan kotak-kotak | HDRI beresolusi rendah | Softbox nyata, atau HDRI yang lebih besar |
