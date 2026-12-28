# Validasi visual

Render yang selesai tanpa error baru berarti ada gambar untuk diperiksa. Halaman ini menjelaskan cara melihatnya, mengukurnya, memperbaikinya, dan kapan boleh berhenti.

Isi: [putaran](#putaran) · [melihat](#melihat-dulu-baru-mengukur) · [membandingkan](#membandingkan-dengan-foto) · [membaca lembar](#membaca-lembar-perbandingan) · [mencari penyebab](#dari-selisih-ke-penyebab) · [held-out](#sudut-held-out) · [gerak](#gerak) · [mutu teknis](#mutu-teknis) · [memeriksa alat ukur](#bila-angka-dan-mata-tidak-sepakat) · [kartu skor](#kartu-skor) · [klaim 99%](#kapan-klaim-99-sah) · [berhenti](#kapan-berhenti)

## Putaran

1. Render kecil dari beberapa sudut, lalu **buka gambarnya**.
2. Bandingkan dengan foto lewat `compare`, lalu buka lembar hasilnya.
3. Tulis selisihnya sebagai kalimat yang bisa dikerjakan: apa, di mana, berapa, ke arah mana. "Bahu kiri 3 mm terlalu tinggi" bisa dikerjakan. "Kurang realistis" tidak.
4. Perbaiki satu penyebab terbesar, render ulang dengan setelan yang sama, bandingkan angkanya.
5. Lebih baik: simpan sebagai versi terbaik. Lebih buruk: kembalikan.

Simpan tiap putaran terpisah (`render/v03/`, `qa/v03/`) dan catat satu baris per putaran di `qa/catatan.md`: versi, yang diubah, angka sebelum dan sesudah. Tanpa catatan ini, perbaikan ketiga sering membatalkan perbaikan pertama tanpa disadari.

Mengubah dua hal sekaligus membuat keduanya tidak bisa dinilai. Pengecualiannya: perbaikan yang tidak saling memengaruhi, misalnya bentuk tutup dan warna latar.

## Melihat dulu, baru mengukur

| Cara melihat | Yang diperiksa |
|---|---|
| Kecil, sekitar 300 px | Siluet, proporsi, arah cahaya. Apakah bendanya langsung dikenali? |
| Penuh | Bahannya terbaca benar, bayangan kontak, latar masuk akal, tidak ada yang melayang |
| Potongan 100% atau 200% | Tepi, sambungan, titik sentuh, noise, pantulan yang patah, garis tekstur |
| Semua sudut dalam satu lembar | Bagian belakang, bawah, dan dalam yang terlupa |

```bash
python "SKILL/scripts/render-comparison.py" sheet render/sudut --columns 4 --cell 400 --out qa/sudut.png
python -c "from PIL import Image; Image.open('render/hero.png').crop((800,400,1400,900)).resize((1200,1000)).save('qa/potong.png')"
```

Letakkan foto asli dan render bersebelahan pada ukuran yang sama, lalu tanyakan mana yang foto dan apa yang membocorkannya. Jawaban pertama biasanya selisih terbesarnya.

## Membandingkan dengan foto

Urutannya penting, karena tiap langkah menghilangkan satu penyebab palsu:

1. **Kamera** disamakan dengan `solve-camera` ([caranya](geometry-accuracy.md#cocokkan-kamera-dulu)).
2. **Resolusi dan potongan** mengikuti foto. `apply_camera()` sudah memasangnya.
3. **Mask** objek di kedua gambar. Render: `render_mask()`. Foto: otomatis bila latarnya polos, selain itu buat sendiri.
4. **Cahaya** ditiru dari foto. Sebelum ini dilakukan, warna dan bahan belum boleh dinilai.

```bash
python "SKILL/scripts/render-comparison.py" compare --reference research/references/ref-02.jpg --render render/34.png \
  --render-mask render/34-mask.png --camera kamera-34.json --view three-quarter --held-out --lighting-matched --out qa/34
```

- `--lighting-matched` hanya dipasang bila cahaya render memang sudah meniru foto itu. Tanpa opsi ini, warna, bahan, dan cahaya tidak masuk skor.
- `--held-out` hanya untuk foto yang tidak pernah dipakai saat modeling.
- `--align fit` menyamakan posisi dan skala, bukan proporsi. Pakai bila kamera foto tidak bisa dihitung, dan ketahui akibatnya: perspektif belum teruji.
- Foto acuan yang sudah diedit berat (saturasi, latar diganti, bayangan dilukis) hanya dipakai untuk bentuk.

## Membaca lembar perbandingan

| Petak | Dibaca untuk |
|---|---|
| Referensi dan Render | Kesan bahan dan cahaya, dilihat bolak-balik |
| Tumpuk 50% | Bagian yang tampak ganda berarti bergeser |
| Siluet | Biru: render kurang. Oranye: render lebih |
| Tepi | Hijau: referensi. Merah muda: render |
| Selisih warna | Gelap: sama. Kuning: berbeda jauh (dE 20). Bentuk bercaknya menunjukkan penyebabnya |

## Dari selisih ke penyebab

| Yang terlihat | Penyebab yang paling mungkin | Tindakan |
|---|---|---|
| Tepi bergeser seragam ke satu arah | Titik tengah lensa, foto dipotong | `"cropped": true`, periksa titik yang salah pasang |
| Bagian dekat kebesaran, bagian jauh kekecilan | Jarak dan lensa salah | Tambah titik dengan kedalaman berbeda |
| Meleset di satu sisi saja | Bentuknya asimetris | Perbaiki profil sisi itu |
| Siluet cocok, garis dalam bergeser | Kedalaman, rongga, atau lekuk salah | Periksa penampang |
| Warna berbeda merata | Suhu cahaya, eksposur, view transform | Samakan cahaya dan warna latar dulu |
| Warna berbeda hanya di sorotan | Roughness, atau ukuran lampu | Bandingkan lebar dan kelembutan tepi sorotan |
| Warna berbeda hanya di sisi gelap | Cahaya isi dan pantulan lingkungan | Kartu pantul, warna lantai |
| Permukaan terlalu halus | Detail mikro atau variasi roughness belum ada | [material-library](material-library.md) |
| Bayangan lebih tajam atau lebih lembut | Ukuran dan jarak sumber cahaya | [lighting-cinematography](lighting-cinematography.md) |

Urutan memperbaiki: siluet, proporsi, volume, material utama, cahaya, detail mikro. Selisih yang lebih tinggi di daftar ini mengacaukan semua yang di bawahnya.

## Sudut held-out

Model bisa cocok dengan satu foto secara kebetulan. Foto dari sudut lain, yang tidak dipakai selama modeling, menguji apakah volumenya memang benar. Render dari sudut itu, cocokkan kameranya, lalu ukur.

Bila hasilnya kurang baik, laporkan angkanya. Begitu bentuk dikoreksi memakai foto itu, ia menjadi foto kerja dan harus digantikan oleh foto held-out yang baru.

## Gerak

```bash
python "SKILL/scripts/reference-analysis.py" track render/frames --fps 60 --background render/latar.png \
  --object-size 0.2419 --gravity 9.81 --rebound 1.035 1.085 --evidence qa/gerak.json
python "SKILL/scripts/render-comparison.py" sequence --reference research/frames --render render/frames --fps 60 --out qa/urutan
```

- `track` mengukur gravitasi, tinggi pantulan, dan lintasan **dari gambar hasil render**, bukan dari angka simulasinya. Kesalahan kamera, skala, atau fps ikut ketahuan.
- `sequence` membandingkan render dengan video acuannya: simpangan lintasan, arah dan laju gerak di permukaan benda (optical flow), dan kedipan. Yang kedua hanya dihitung bila fps dan ukuran frame keduanya sama.
- Untuk latar, render satu frame tanpa objeknya. Tanpa itu, latar diperkirakan dari median beberapa frame.
- Susun 8 sampai 12 frame penting dalam satu lembar: awal, percepatan, tepat sebelum sentuh, sentuh, lepas, puncak, diam. Lihat satu per satu, lalu tonton videonya pada kecepatan normal dan seperempatnya.
- Yang dicari: objek keluar bingkai, menembus permukaan, berhenti mendadak, berputar pada poros yang salah, bayangan tidak ikut menyentuh.

## Mutu teknis

```bash
python "SKILL/scripts/render-comparison.py" inspect render/hero.png --repeat render/seed1/hero.png --evidence qa/inspeksi.json
python "SKILL/scripts/render-comparison.py" inspect render/frames --sequence --evidence qa/video.json
```

- `--sequence` memeriksa semua frame: hilang, terpotong, berbeda ukuran, atau berkedip terang. Kedipan halusnya hanya bisa diukur bila kameranya diam.
- Titik terang terisolasi bisa firefly, bisa kilau asli. Render ulang dengan **semua setelan sama dan hanya seed yang berbeda**, lalu beri `--repeat`. Kilau asli tetap di tempatnya, noise berpindah.
- Latar putih yang disengaja terhitung "terbakar". Ukur ulang dengan `--mask` objeknya.

## Bila angka dan mata tidak sepakat

Alat ukur juga bisa salah. Sebelum mengubah render karena sebuah angka, buka gambarnya dan periksa apakah alatnya mengukur hal yang benar:

- Bandingkan dengan jawaban yang sudah diketahui, misalnya angka simulasi, ukuran model, atau dua render yang identik.
- `track` bisa keliru bila warna objek mirip latar atau lantainya memantul. Bandingkan lebar objek yang terlacak dengan lebar yang seharusnya.
- SSIM menuntut detail berada di letak yang sama persis. Dua benda alami sejenis tidak pernah begitu, jadi nilai SSIM rendah pada pori, serat, atau butir belum tentu berarti bahannya salah. Lihat `texture_distance` dan selisih warna.
- Dua angka yang bertentangan berarti salah satunya mengukur hal lain. Cari tahu yang mana sebelum memilih yang lebih enak dibaca.

## Kartu skor

Semua bukti disimpan sebagai JSON di satu folder, lalu:

```bash
python "SKILL/scripts/quality-check.py" qa --title "Botol parfum" --report qa/laporan.md     # tambah --static untuk benda diam
```

| Kategori | Bobot | Diisi oleh |
|---|---|---|
| Geometry dan siluet | 20 | `compare`: IoU siluet, jarak tepi |
| Dimensi dan proporsi | 15 | `geometry-validation --targets`, hanya ukuran `verified` |
| Volume dan kedalaman struktur | 15 | IoU di sudut held-out, volume, jarak ke hasil scan |
| Material dan tekstur | 20 | `compare --lighting-matched`: dE2000, karakter tekstur, SSIM, LPIPS |
| Cahaya dan respons optik | 10 | `compare --lighting-matched`: pola terang, kecerahan |
| Gerak dan fisika | 15 | `track`, `sequence`: gravitasi, target, lintasan |
| Mutu render | 5 | `inspect`: noise, firefly, highlight terbakar, kedipan |

Nilai ukur diterjemahkan ke skor dengan titik kalibrasi tetap di `scripts/r3dlib/scoring.py`. Gambaran kasarnya:

| Ukuran | Skor 99 | Skor 90 | Skor 70 |
|---|---|---|---|
| IoU siluet | 0,990 | 0,965 | 0,900 |
| Jarak tepi p95, terhadap diagonal objek | 0,25% | 0,86% | 2,2% |
| Error dimensi | 1% | 2,7% | 7,5% |
| Error volume | 1% | 3,7% | 10% |
| Selisih warna dE2000 rata-rata | 1,0 | 2,8 | 6,5 |
| SSIM | 0,99 | 0,92 | 0,75 |
| LPIPS | 0,02 | 0,08 | 0,20 |
| Korelasi pola cahaya | 0,99 | 0,93 | 0,78 |
| Simpangan lintasan | 1% | 3,6% | 9,5% |
| Selisih gravitasi atau target fisika | 2% | 5% | 12% |

Titik-titik itu patokan kerja skill ini, bukan standar industri. Gunanya membuat skor konsisten antar putaran dan antar proyek. Jangan digeser untuk menaikkan nilai.

Tiga status selalu dipisahkan:

- **Terukur**: ada bukti, dan file yang diukur belum berubah sejak itu. Bukti yang filenya sudah berubah ditandai kedaluwarsa dan tidak dihitung.
- **Perkiraan visual**: `--estimate materials_textures=80 --reason "..." --image qa/makro.png`. Alasan wajib diisi, dan angkanya tidak masuk skor terukur.
- **Belum terbukti**: tidak ada bukti. Tulis apa adanya. Skor terukur 97 yang mencakup 20 dari 100 bobot bukan nilai 97.

LPIPS butuh paket `lpips` dan `torch`, unduhannya beberapa GB. Tanya sebelum memasangnya. Tanpa itu nilainya dilaporkan belum terbukti, dan skor tetap bisa dihitung dari ukuran lain.

## Kapan klaim 99% sah

`quality-check.py qa --require-claim-99` berakhir dengan kode 0 hanya bila semua ini terpenuhi:

- semua kategori yang berlaku berstatus terukur, dan skornya minimal 99;
- minimal tiga sudut dibandingkan, dan minimal satu di antaranya held-out;
- semua ukuran `verified` meleset paling banyak 1%;
- semua kamera dicocokkan dengan galat paling banyak 0,5% diagonal;
- tidak ada bukti kedaluwarsa.

Model yang dibangun lewat kode dari foto biasanya belum sampai ke sana. Botol contoh, misalnya, tepat pada ukuran dan siluetnya, tetapi cahayanya tidak meniru foto resmi, jadi bahannya tidak bisa disebut terukur. Sebutkan angka yang ada dan bagian yang belum terbukti.

## Kapan berhenti

Berhenti bila G3 lolos: tidak ada selisih besar yang tersisa saat dilihat, dan angka di sudut held-out sejalan dengan sudut kerja. Berhenti juga bila dua putaran berturut-turut tidak memberi perbaikan yang terukur. Dalam keadaan itu, tulis penyebabnya: referensi kurang, metode modeling, atau batas mesin.

Sebelum menyerahkan, periksa file akhirnya, bukan pratinjaunya: resolusi, durasi, fps, warna, dan semua sudut sekali lagi.
