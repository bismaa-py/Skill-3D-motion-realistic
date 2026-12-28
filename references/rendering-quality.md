# Mutu render dan performa

Mutu akhir ditentukan oleh tiga hal yang bisa diukur: noise, kestabilan antarframe, dan waktu. Angka waktu dan FPS hanya sah bila diukur di mesin yang disebutkan.

Isi: [anggaran waktu](#anggaran-waktu) · [sampel dan noise](#sampel-dan-noise) · [denoise](#denoise) · [firefly](#firefly-dan-kaustik) · [kedip](#kedip-pada-video) · [playblast](#playblast) · [render panjang](#render-panjang) · [warna dan video](#warna-dan-video) · [web](#web-anggaran-frame) · [kualitas adaptif](#kualitas-adaptif) · [pustaka web](#pustaka-tambahan-di-web) · [memuat](#memuat-dan-ukuran) · [mengukur FPS](#mengukur-fps) · [laporan performa](#laporan-performa) · [gejala](#gejala-dan-penyebab)

## Anggaran waktu

Hitung dulu, baru render: `detik per frame x jumlah frame / 3600`. Detik per frame diukur dari satu frame berukuran dan bersampel penuh, bukan ditebak.

Hasil ukur di RTX 3050 6 GB Laptop, Cycles OptiX, Blender 5.2.1:

| Adegan | Ukuran dan sampel | Per frame | Seluruhnya |
|---|---|---|---|
| Botol kaca berisi cairan, kaustik | 1920x1080, 96 | 16,3 detik | 144 frame: 39 menit, 264 MB PNG |
| Bola di ruang olahraga, motion blur | 1080x1920, 48 | 9,5 detik | 300 frame: 48 menit, 557 MB PNG |
| Jeruk dengan pori nyata, poster | 1440x1800, 192 | 106 detik | 1 gambar |
| Pratinjau material | 520x520, 96 | 4 detik | 14 material: 53 detik |

Bila hasilnya melebihi waktu yang tersedia, urutan penghematannya: sampel, lalu fps, lalu resolusi, lalu durasi. Jangan menghemat referensi, bentuk, atau pemeriksaan.

## Sampel dan noise

- `use_cycles(samples, noise=0.01)` memakai sampling adaptif: `noise` adalah batas berhentinya, `samples` batas atasnya.
- **Uji pada satu frame yang paling sulit** dengan beberapa jumlah sampel, lalu pakai yang terkecil yang tidak bisa dibedakan. Pada bola basket, 32, 64, dan 400 sampel tampak sama (selisih rata-rata 0,002), jadi 48 sudah cukup.
- Tempat yang paling sulit: kaca, kaustik, ruang tertutup, motion blur, dan bayangan dari lampu kecil. Lihat bagian itu pada ukuran 100%.
- `bounces` 8 cukup untuk benda buram. Kaca berisi cairan memakai 28.

```bash
python "SKILL/scripts/render-comparison.py" inspect render/hero.png --repeat render/seed1/hero.png --evidence qa/inspeksi.json
```

`noise` di hasilnya adalah butiran yang tersisa. Render contoh berada di sekitar 0,0015.

## Denoise

`use_cycles()` memakai OpenImageDenoise dengan bantuan peta warna dan arah permukaan. Denoise menebak detail, jadi hasilnya harus diperiksa:

- Bandingkan dengan render tanpa denoise yang sampelnya empat kali lipat, pada potongan 100% di pori, anyaman, dan tulisan kecil.
- Detail yang berubah menjadi sapuan halus berarti sampelnya kurang. Naikkan sampel, bukan kekuatan denoise.
- Pada video, denoise bekerja per frame dan bisa berkedip di bagian yang masih berisik.

## Firefly dan kaustik

- Titik terang terisolasi biasanya cahaya yang sangat kuat tetapi jarang tertangkap. `clamp=10` membatasinya, dengan harga sorotan yang sedikit lebih redup.
- `caustics=True` hanya untuk kaca dan cairan yang kaustiknya terlihat di meja. Biayanya besar.
- Kilau asli dan firefly dibedakan dengan render kedua yang hanya berbeda seed ([caranya](visual-validation.md#mutu-teknis)).

## Kedip pada video

| Penyebab | Perbaikan |
|---|---|
| Noise yang berganti tiap frame | Kamera diam: seed tetap. Kamera bergerak: naikkan sampel |
| Garis lebih tipis dari satu piksel | Lebarkan sampai 1,5 piksel, turunkan kontrasnya |
| Anyaman atau pori yang terlalu halus dari jauh | Ganti dengan roughness, atau tekstur yang mengecil dengan mipmap |
| Frame yang dirender dengan setelan berbeda | Hapus, lalu render ulang semua dengan satu setelan |
| Lampu atau pantulan yang masuk-keluar bingkai | Perbesar lampunya, atau hilangkan |

```bash
python "SKILL/scripts/render-comparison.py" inspect render/frames --sequence --evidence qa/video.json
```

Kedua video contoh berada di 0,0003 (perubahan terang antarframe yang tidak berasal dari gerak), tanpa frame yang hilang atau rusak.

## Playblast

Render **semua** frame pada seperempat ukuran dan 12 sampel sebelum render akhir. Biayanya beberapa menit, dan yang ditemukannya mahal: benda keluar bingkai, tembus lantai, kamera tersentak, tekstur meluncur. Susun 8 sampai 12 frame dalam satu lembar, lihat satu per satu, lalu tonton videonya.

## Render panjang

```bash
python "SKILL/scripts/run-blender.py" adegan.py --frames 1 144 --batch 24 --folder render/frames --need-gb 1.6 --wait 15 -- --shot frames --samples 96
```

- Render dibagi per kelompok, sehingga memori dilepas di antaranya. Render bola basket pernah dihentikan sistem di frame 61 dari 300 karena RAM habis, dan diselesaikan dengan cara ini.
- Script adegan menerima `--start` dan `--end`, lalu memanggil `render_frames()`. Frame yang sudah ada dilewati, dan yang terpotong dibuat ulang. Karena itu perintah yang sama bisa dijalankan lagi setelah terputus.
- Kode keluar 3 berarti RAM bebas tidak cukup. Tutup program lain atau tambah `--wait`; jangan menyaring keluarannya, karena pesan itulah penjelasannya.
- Simulasi harus sudah menjadi keyframe ([alasannya](motion-physics.md#benda-kaku)).
- Sediakan ruang disk dua kali perkiraan ukuran frame. Folder yang disinkronkan ke cloud bukan tempat frame mentah.

## Warna dan video

- Simpan frame sebagai PNG, jangan langsung sebagai video. Satu frame yang rusak tidak merusak semuanya, dan kompresinya bisa diulang.
- View transform sudah menyatu di PNG. Jangan menambah kurva warna lagi di FFmpeg.
- Tanda warna harus ditulis. Tanpa itu, pemutar yang berbeda menampilkan kontras yang berbeda.

```bash
ffmpeg -framerate 24 -i render/frames/f_%04d.png -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709" -c:v libx264 -preset slow -crf 15 -movflags +faststart hasil.mp4
```

Lokasi FFmpeg ada di keluaran `check-environment.py`. Perintah ini diuji: tanda warnanya terbaca benar, dan setelah dikodekan gambarnya berubah rata-rata 1,5 dari 255. Ambil beberapa frame dari MP4-nya dan lihat, karena kompresi paling merusak gradasi gelap.

## Web: anggaran frame

Pada layar 60 Hz satu frame punya waktu 16,7 ms, dan sebagian dipakai browser. Yang paling memakan waktu di adegan produk biasanya jumlah piksel, bukan jumlah segitiga.

| Bagian | Anggaran awal | Yang dilakukan template |
|---|---|---|
| Kerapatan piksel | DPR paling tinggi 2 | Diturunkan saat bergerak, penuh saat diam |
| Draw call | Di bawah 100, di ponsel di bawah 50 | 16 pada botol parfum, 4 pada jeruk |
| Segitiga | Di bawah 100 ribu untuk satu produk | 68 ribu dan 11 ribu |
| Memori tekstur | Di bawah 100 MB di ponsel | 68 MB pada jeruk (tiga peta 2K) |
| Render | Hanya bila ada yang berubah | Berhenti total saat halaman diam |

- **Render on demand** menghemat paling banyak: halaman yang diam tidak memakai GPU dan baterai.
- Gabungkan mesh yang materialnya sama. Benda yang sama dan banyak memakai `InstancedMesh`.
- Benda di luar layar sudah dilewati otomatis oleh three.js (frustum culling). Benda yang bentuknya diubah di shader bisa ikut hilang; untuk itu saja pasang `frustumCulled = false`.
- LOD dan occlusion culling berguna untuk adegan besar dengan banyak benda. Untuk satu produk, keduanya hanya menambah kerumitan. Skill ini belum mengujinya.
- Yang dibuat harus dibuang. `disposeAll(model)` melepas geometry, material, dan tekstur; panggil saat komponennya dilepas.
- Tangani `webglcontextlost`. Template membangun ulang cahaya dan bayangannya saat konteks kembali, tetapi jalur itu belum diuji di perangkat sungguhan.

## Kualitas adaptif

Kelas `Quality` di `src/r3d/motion.js` menurunkan satu tingkat bila lebih dari seperempat frame melewati 20 ms.

- Memakai **persentil ke-75**, bukan rata-rata atau median. Di layar 60 Hz, median tetap 16,7 ms walaupun sepertiga frame terlewat.
- Lima tingkat di `LEVELS`: kerapatan piksel saat bergerak 100% sampai 40%, dan jumlah pantulan kaca yang dilacak 10 sampai 6. Ponsel mulai dari tingkat ketiga.
- Kaca yang sinarnya dilacak adalah bagian terberat, dan bebannya naik menurut luas kaca di layar. Di layar tegak, benda kaca bisa memenuhi hampir seluruh gambar. Bila ponsel menjadi sasaran utama, ukur di ponsel asli sebelum mengerjakan detail, dan siapkan satu gambar diam per perhentian sebagai cadangan.
- Begitu gerakan berhenti, gambar digambar ulang pada kerapatan penuh. Mata tidak menangkap penurunannya saat bergerak, tetapi langsung melihatnya saat diam.
- Bila tingkat terendah tidak lebih cepat, penyebabnya bukan GPU (layar 30 Hz, mode hemat baterai, atau CPU). Kualitasnya dikembalikan penuh.
- `prefers-reduced-motion` diperlakukan sebagai kebutuhan, bukan sebagai kualitas rendah: gambarnya tetap penuh, perjalanannya yang ditiadakan.

## Pustaka tambahan di web

Kedua template hanya memakai three.js, ditambah React Three Fiber di salah satunya. Pustaka lain dipasang bila ada kebutuhan yang tidak terpenuhi, karena semuanya menambah unduhan. Yang ada di tabel ini belum diuji di skill ini.

| Pustaka | Pasang bila | Tidak perlu bila |
|---|---|---|
| [Drei](https://github.com/pmndrs/drei) | Proyek React Three Fiber itu sudah memakainya, atau butuh komponen siap pakainya | Hanya satu produk; modul `src/r3d/` sudah cukup |
| [GSAP](https://gsap.com/community/standard-license/) dan ScrollTrigger | Banyak elemen halaman yang geraknya disusun bersama kamera. Gratis juga untuk proyek komersial | Hanya kamera yang mengikuti scroll |
| [Rapier](https://rapier.rs) | Pengguna sendiri yang mendorong atau menjatuhkan benda di halaman | Geraknya selalu sama: panggang di Blender dengan `bake_motion()`, ekspor sebagai animasi GLB |
| [WebGPURenderer](https://threejs.org/manual/pages/webgpurenderer.html) | Butuh compute shader, misalnya partikel dalam jumlah sangat besar | Memakai template ini: shader di `glass.js` dan `studio.js` ditulis untuk WebGLRenderer dan tidak didukung di sana |

## Memuat dan ukuran

- Poster diam tampil lebih dulu dan diganti setelah frame 3D pertama siap. Poster diambil dari halaman itu sendiri: `capture-web.mjs dist --scroll 0 --fps 0 --hide main`.
- Muat bagian 3D dengan dynamic import bila tidak berada di layar pertama.
- Ukuran contoh: botol parfum 228 KB; jeruk 7,2 MB menjadi 754 KB dengan WebP dan 588 KB setelah Meshopt; JavaScript 194 KB (Three.js) dan 362 KB (React Three Fiber) setelah gzip.
- Kompresi dan akibatnya ada di [alur PBR](pbr-workflow.md#kompresi-untuk-web).

## Mengukur FPS

```bash
npm run build
node "SKILL/scripts/capture-web.mjs" dist --out qa/web --scroll stops --fps 4 --check-reduced-motion
```

- `--scroll stops` memotret tepat di tiap perhentian kamera, yaitu saat judul dan produknya memang tampil bersama. Halaman yang bukan dari template diberi angka: `--scroll 0,0.25,0.5,0.75,1`.
- Ukur hasil **build**, bukan server pengembangan, dan ukur **saat bergerak**. Halaman yang diam selalu terlihat cepat.
- FPS dibatasi layar. Angka 60 di layar 60 Hz berarti "minimal 60", jadi laporkan juga persentil ke-95 waktu frame dan tingkat kualitas yang sedang dipakai.
- Tutup program lain yang memakai GPU. Render Blender yang sedang berjalan membuat hasilnya tidak sah.
- Tampilan mobile di sini adalah emulasi layar pada GPU komputer. Untuk ponsel sungguhan, jalankan `npx vite preview --host`, buka alamatnya di ponsel, lalu baca `window.__R3D__.stats()` lewat inspeksi jarak jauh.

## Laporan performa

```markdown
| | Desktop | Ponsel |
|---|---|---|
| Perangkat, GPU, browser | RTX 3050 6 GB Laptop, Chrome | Emulasi 390x844, bukan ponsel |
| Ukuran layar, DPR | 1440x900, 1 | 390x844, 3 (dibatasi 2) |
| FPS saat bergerak, p95 waktu frame | 59,9 FPS, 17,0 ms | 58,9 FPS, 17,2 ms |
| Tingkat kualitas saat itu | 2 dari 0-4 | 0 dari 0-2 |
| Draw call, segitiga | 16, 67.786 | sama |
| Unduhan: model, JavaScript (gzip) | 228 KB, 194 KB | sama |
| Belum diuji | ponsel sungguhan, konteks WebGL yang hilang | |
```

Angka di atas adalah hasil ukur website parfum pada contoh, versi Three.js. Ganti dengan pengukuran proyek ini; baris yang tidak diukur ditulis "belum diuji", bukan dikosongkan.

## Gejala dan penyebab

| Terlihat | Biasanya karena | Perbaikan |
|---|---|---|
| Bercak seperti cat air | Denoise pada sampel yang terlalu sedikit | Naikkan sampel |
| Bercak hitam di kaca | Bounce habis | Naikkan `bounces` |
| Render berhenti tanpa pesan | RAM habis | `run-blender.py`, kecilkan `--batch` |
| Video lebih pucat daripada PNG | Tanda warna hilang | Perintah FFmpeg di atas |
| Halaman panas dan boros baterai saat diam | Render terus-menerus | Render on demand |
| Tersentak saat pertama digulir | Shader dan tekstur baru disiapkan | Siapkan semuanya sebelum poster diganti |
| Garis gelap di sambungan saat benda mengecil | Area kosong peta merembes | `bake_pbr()`, atau isi area kosongnya |
| Memori naik tiap pindah halaman | Tekstur tidak dibuang | `disposeAll()` |
