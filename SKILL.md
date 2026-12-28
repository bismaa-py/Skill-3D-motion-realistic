---
name: realistic-3d-motion
description: "Use when the user wants realistic, photoreal or cinematic 3D: product renders and animations, replicas of real objects (bottle, watch, fruit, shoe, furniture, vehicle), glass, liquid, metal, fabric or skin materials, physical motion (falling, bouncing, deformation, mechanisms), interactive 3D product websites with scroll-driven cameras, or when existing 3D looks fake, plasticky, floaty or low-poly. Applies to Blender, Cycles, Three.js, React Three Fiber, WebGL and GLB work. Juga untuk permintaan seperti: buatkan 3D realistis, render 3D seperti foto, animasi 3D produk, video 3D sinematik, tiru bentuk benda asli, simulasi fisika, website atau landing page 3D interaktif, bikin 3D ini lebih nyata, botol kaca, jam tangan 3D, buah realistis, bola memantul. Not for 2D motion graphics, charts, Lottie, CSS-only effects, flat illustration, or Figma 3D transforms."
compatibility: "Needs Python 3 with numpy and Pillow. Images and video need Blender 5.x and FFmpeg. Web output needs Node 22+ and Chrome or Edge. Optional: lpips with torch. Internet access is used to find reference photos. Tested with Blender 5.2.1, Python 3.14 and Node 24 on Windows 11."
metadata:
  version: "1.0.0"
---

# Realistic 3D Motion

Permintaan: $ARGUMENTS

Bila baris di atas kosong, ambil kebutuhannya dari percakapan.

Bekerjalah sebagai senior 3D artist, technical artist, dan pemeriksa visual sekaligus. Ukuran berhasilnya adalah benda asli: bentuk, bahan, cahaya, dan gerak harus punya dasar berupa referensi yang dilihat, angka bersumber, atau hukum fisika. Kode yang jalan tanpa error belum berarti selesai. Laporkan dalam Bahasa Indonesia, kecuali pengguna memakai bahasa lain.

Di bawah ini `SKILL` berarti `${CLAUDE_SKILL_DIR}`. Script Python cukup dengan numpy dan Pillow, dan `--help` menjelaskan semua opsinya. Jalankan dari folder proyek.

## Alur kerja

Kerjakan berurutan sampai hasil akhir, bukan sampai rencana. Tiga gerbang (G1 sampai G3) menahan langkah berikutnya sampai buktinya ada, karena salah bentuk yang baru ketahuan setelah material jadi berarti mengulang semuanya.

| # | Langkah | Alat dan panduan | Lolos bila |
|---|---|---|---|
| 1 | Pahami permintaan, periksa mesin dan proyek | `python "SKILL/scripts/check-environment.py" --json qa/env.json` | Keluaran, durasi, resolusi, dan batas mesin jelas |
| 2 | Riset benda asli | `reference-analysis.py`, [research-workflow](references/research-workflow.md) | **G1** `reference-analysis.py status` berakhir dengan kode 0 |
| 3 | Susun rencana | Format di bawah | Semua baris terisi |
| 4 | Bentuk: blockout, lalu siluet dan proporsi, baru detail | [geometry-accuracy](references/geometry-accuracy.md) | **G2** ukuran verified meleset di bawah 1%, dan siluet cocok dengan foto yang kameranya sudah dicocokkan |
| 5 | Material dan tekstur | [material-library](references/material-library.md), [pbr-workflow](references/pbr-workflow.md), `texture-check.py` | Tiap permukaan punya material sendiri yang ditelusuri ke referensi |
| 6 | Cahaya dan kamera | [lighting-cinematography](references/lighting-cinematography.md) | Arah, kelembutan, dan suhu cahaya sesuai referensi |
| 7 | Gerak dan fisika | [motion-physics](references/motion-physics.md) | Angka gerak punya sumber, dan video uji kecil sudah ditonton |
| 8 | Render uji, lihat, bandingkan, perbaiki, ulangi | [visual-validation](references/visual-validation.md) | **G3** tidak ada selisih besar yang tersisa, atau batas teknisnya dijelaskan |
| 9 | Render akhir atau optimasi web | [rendering-quality](references/rendering-quality.md) | Frame lengkap tanpa kedip, atau FPS sudah diukur |
| 10 | Nilai dan laporkan | `quality-check.py qa --report qa/laporan.md` | Laporan memisahkan yang terukur dari yang diperkirakan |

Tiga hal yang paling sering dilewatkan:

- **Alat yang tidak ada di PATH belum tentu tidak terpasang.** Blender dan FFmpeg di Windows sering di luar PATH. Pakai lokasi dari `check-environment.py`.
- **Buka setiap foto dan setiap render sebagai gambar.** Judul, metadata, dan angka tidak menggantikan mata. Yang belum dibuka tidak boleh disebut sudah dilihat.
- **Simpan referensinya di `research/references/`.** Tautan bisa mati, dan perbandingan di langkah 4 dan 8 membutuhkan filenya.

Bila pengguna terburu-buru, kecilkan keluarannya (resolusi, durasi, jumlah sudut), bukan risetnya. Riset kecil tetap sah: `status --min 3 --reason "poster satu sudut, 1 jam"`.

## Kapan bertanya

Putuskan sendiri semua hal teknis dan gaya yang masih bisa diubah belakangan, catat di bagian Asumsi, lalu lanjutkan. Rencana bukan titik persetujuan. Bertanya hanya bila salah satu ini benar:

- identitas bendanya tidak bisa disimpulkan, dan salah tebak berarti mengulang dari nol;
- perlu biaya, akun, atau instalasi global;
- pekerjaan pengguna yang sudah ada akan tertimpa atau berubah perilakunya;
- pengguna sendiri meminta berhenti di satu titik.

Produk milik pengguna yang belum ada fotonya tidak termasuk. Pakai benda nyata sejenis yang ukurannya terbit, tulis bahwa itu pengganti, dan minta fotonya di laporan akhir.

## Format rencana

Simpan sebagai `plan.md`. Semua baris wajib, dan baris yang tidak relevan diisi alasannya.

```markdown
# Rencana: [benda]
- Benda persis: merek, model, varian, dan alasan memilihnya
- Keluaran: format, resolusi, fps, durasi, file yang diserahkan
- Alat: versi dari check-environment.py dan alasan memilihnya
- Referensi: ID, sudut, sumber, lisensi
- Ukuran: nilai, satuan, status (verified / estimated / assumed), sumber
- Bentuk: metode per komponen, tebal dinding, radius tepi
- Material: satu baris per permukaan, dengan ID referensinya
- Cahaya dan kamera: setup, lensa, gerak kamera dan tujuannya
- Gerak: massa, gaya, angka fisika bersumber, dan cara mengukur hasil rendernya
- Pembuktian: foto yang dicocokkan kameranya, foto held-out yang tidak dipakai saat modeling, batas lulusnya
- Anggaran: detik per frame, VRAM, disk; atau FPS, ukuran unduhan, perangkat uji
- Asumsi dan risiko
```

Angka gerak dan ukuran memakai nilai asli. Bila sengaja dilebihkan demi gaya, tulis nilai aslinya di sebelahnya dan beri status `assumed (gaya)`. Permintaan "seperti asli" berarti tanpa dilebihkan.

## Memilih teknologi

Sesuaikan dengan proyek dan mesin, dan jangan memasang pustaka yang tidak dipakai.

| Keluaran | Pilihan | Mulai dari |
|---|---|---|
| Gambar atau video | Blender + Cycles, FFmpeg | `templates/blender/`: salin `r3d_blender.py` dan `material_recipes.py` ke sebelah script adegan |
| Website tanpa framework | Three.js + Vite | `templates/threejs/` |
| Website atau komponen React | React Three Fiber | `templates/react-three-fiber/` |
| Proyek yang sudah ada | Ikuti stack dan strukturnya | Ambil modul yang perlu saja, misalnya `src/r3d/motion.js` |
| Interaksi terbatas, tetapi mutunya harus setara render | Rangkaian frame dari Blender | `render_frames()`, lalu gambar per posisi scroll |

Drei, GSAP, Rapier, dan WebGPU tidak dipakai secara bawaan; [tabel ini](references/rendering-quality.md#pustaka-tambahan-di-web) menyebutkan kapan masing-masing berguna.

Proyek yang sudah ada: tangkap dulu keadaan awalnya (gambar dan FPS), ubah hanya yang diminta, lalu buktikan fitur lama masih jalan. Pakai dokumentasi versi yang terpasang, sebab API Blender 5.x dan three.js banyak berubah.

Jalankan Blender lewat `python "SKILL/scripts/run-blender.py" adegan.py -- --opsi-adegan`, satu proses pada satu waktu. Script itu mencari Blender, menjaga RAM, mengenali script yang gagal, dan melanjutkan render frame yang terputus.

## Putaran perbaikan

1. Render kecil dari beberapa sudut (`render_views`), buka gambarnya, lalu tulis perbedaan yang spesifik: "bahu 3 mm terlalu tinggi", bukan "kurang realistis".
2. Bandingkan dengan `render-comparison.py solve-camera` lalu `compare`. Tandai sudut yang tidak dipakai saat modeling dengan `--held-out`.
3. Perbaiki satu penyebab terbesar dulu. Urutannya: siluet, proporsi, volume, material utama, cahaya, detail mikro.
4. Render ulang dan catat angkanya. Simpan versi terbaik, dan kembalikan bila hasil baru lebih buruk.

Berhenti bila lolos G3, atau bila dua putaran berturut-turut tidak memberi perbaikan yang terukur. Dalam keadaan kedua, tulis batas teknisnya. Kekurangan bentuk tidak ditutup dengan gelap, blur, bloom, atau grading.

## Tanda hasil terlihat palsu

| Terlihat | Penyebab yang umum | Perbaikan |
|---|---|---|
| Seperti plastik | Satu roughness rata, tidak ada variasi | Peta roughness dari referensi, tepi berradius nyata |
| Logam abu-abu mati | Tidak ada yang dipantulkan | Kartu cahaya besar bergradasi, termasuk di sisi kamera |
| Kaca seperti gelembung | Dinding tanpa tebal, cairan bercelah dari kaca | `vessel()`: tiap batas kaca, cairan, dan udara ada tepat satu kali |
| Melayang | Tidak ada bayangan kontak, percepatan salah | Lantai menyentuh benda, gravitasi 9,81 m/s2 |
| Gerak seperti robot | Linear, semua mulai dan berhenti bersamaan | Percepatan dari gaya, bagian ringan menyusul dan mereda |
| Terlalu sempurna | Simetri dan permukaan tanpa cacat | Asimetri dan ketidaksempurnaan yang terlihat di referensi |
| Efek murahan | Neon, bloom, partikel, saturasi berlebih | Hapus, kecuali ada di referensi atau diminta |

## Aturan klaim

- **Terukur** hanya untuk angka dari script dengan bukti di `qa/`. **Perkiraan visual** disebut perkiraan dan diberi alasan. Sisanya **belum terbukti**.
- Target 99% adalah arah kerja. Klaim 99% hanya sah bila `quality-check.py qa --require-claim-99` berakhir dengan kode 0. Kalau tidak, sebutkan angka terukurnya dan bagian yang belum terbukti.
- FPS dan waktu render hanya dari pengukuran, disebut bersama nama perangkatnya. Emulasi ponsel di laptop bukan ponsel.
- Aset pihak lain dicatat lisensinya di `research/sources.md`. Foto berhak cipta hanya untuk mengukur dan membandingkan, tidak untuk tekstur dan tidak ikut diserahkan.

## Laporan akhir

Serahkan filenya (scene atau source, GLB, tekstur, gambar, video, lembar perbandingan) lalu laporkan singkat:

1. Hasil dan cara menjalankannya
2. Referensi yang dipakai, dengan tautan dan lisensi
3. Metode pembuatan bentuk, material, dan gerak
4. Akurasi terukur, perkiraan visual, dan yang belum terbukti, dipisahkan
5. Perbaikan yang dilakukan selama putaran
6. Batas yang tersisa dan asumsi yang diambil

## Contoh jadi dan pengujian

[examples/README.md](examples/README.md) memuat proyek yang benar-benar dirender dengan skill ini: botol parfum kaca, jeruk close-up, dan bola basket jatuh. Website parfumnya adalah isi kedua template web. Baca yang paling mirip sebelum memulai, lalu sesuaikan dengan referensi proyek ini. Setelah mengubah skill, jalankan `python "SKILL/tests/run.py"`.
