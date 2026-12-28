<p align="center">
  <img src="docs/banner.webp" width="100%" alt="Render botol parfum kaca berisi cairan kuning tua yang berputar pelan, dengan tulisan: Terlihat nyata. Bisa dibuktikan.">
</p>

<h1 align="center">realistic-3d-motion</h1>

<p align="center">
  Skill Claude Code untuk membuat gambar, video, dan website 3D yang meniru benda aslinya.
</p>

<p align="center">
  <a href="#hasilnya">Hasilnya</a> &nbsp;·&nbsp;
  <a href="#diukur-lalu-diukur-lagi">Buktinya</a> &nbsp;·&nbsp;
  <a href="#pasang">Pasang</a> &nbsp;·&nbsp;
  <a href="#cara-pakai">Cara pakai</a> &nbsp;·&nbsp;
  <a href="#cara-kerjanya">Cara kerjanya</a> &nbsp;·&nbsp;
  <a href="#yang-belum-bisa-dijanjikan">Batasannya</a>
</p>

---

Minta AI membuat botol kaca 3D, dan yang sering muncul adalah gelembung plastik yang melayang, karena bentuknya ditebak.

Skill ini membuat Claude bekerja seperti studio: cari foto benda aslinya, catat ukuran beserta sumbernya, baru memodelkan. Hasil rendernya dibandingkan dengan foto itu memakai angka, dan yang belum terbukti ditulis belum terbukti.

## Hasilnya

Tidak ada satu pun foto di halaman ini. Semuanya dibuat dengan skill ini di laptop RTX 3050 6 GB.

<table>
  <tr>
    <td width="50%"><img src="docs/jeruk.jpg" alt="Render makro kulit jeruk dengan pori-pori yang basah oleh cahaya"></td>
    <td width="50%"><img src="docs/website.webp" alt="Website botol parfum 3D, kameranya mendekat ke tutup emas lalu turun ke dasar kaca saat halaman digulir"></td>
  </tr>
  <tr>
    <td valign="top"><b>Jeruk close-up</b><br>Sekitar 11.000 porinya bentuk sungguhan, jadi menangkap cahaya seperti kulit jeruk asli.</td>
    <td valign="top"><b>Website produk</b><br>Kameranya mengikuti scroll. Cairannya tetap terlihat di balik kaca, langsung di browser.</td>
  </tr>
</table>

Botol di bagian atas mengikuti ukuran dari katalog pabriknya. Dinding kaca, rongga, cairan, selang, dan tutupnya dimodelkan satu per satu, sebab dari situlah kaca terlihat seperti kaca.

## Diukur, lalu diukur lagi

<img src="docs/pantulan.webp" width="100%" alt="Bola basket jatuh dan memantul di lapangan kayu, berdampingan dengan grafik tingginya. Titik hasil ukur dari gambar jatuh tepat di garis hitungan fisika, dan pantulan pertamanya 1,064 meter.">

Bola ini jatuh dari 1,8 m seperti pada uji resmi, dan pantulannya disetel mengikuti [aturan FIBA](https://assets.fiba.basketball/image/upload/documents-corporate-fiba-official-rules-2026-equipment-v1-0.pdf). Setelah menjadi video, tingginya dilacak lagi dari 300 frame. Hasilnya 1,064 m pada pantulan pertama, di dalam rentang aturan 1,035 sampai 1,085 m.

| Benda | Yang diukur | Hasil |
|---|---|---|
| Botol parfum | 7 ukuran dan 2 volume, dibandingkan dengan data resminya | Selisih di bawah 0,1% |
| Botol parfum | Siluet dari sudut yang tidak dipakai saat membuat model | 99,0% bertumpuk |
| Jeruk | Siluet dari sudut yang tidak dipakai saat membuat model | 98,7% bertumpuk |
| Bola basket | Gravitasi yang terbaca dari gerak bolanya | 9,71 m/s², aslinya 9,81 |
| Website | Kelancaran di laptop yang sama, layar 1440 x 900 | 59,9 FPS |

Skill ini menolak klaim "99% mirip" selama buktinya belum lengkap. Belum satu pun hasil di atas yang lolos syarat itu.

## Pasang

```bash
git clone https://github.com/bismaa-py/Skill-3D-motion-bismaws "$HOME/.claude/skills/realistic-3d-motion"
```

Perintahnya sama di PowerShell, macOS, dan Linux. Setelah itu, buka sesi Claude Code yang baru.

| Untuk membuat | Yang perlu terpasang |
|---|---|
| Apa pun | Python 3 dengan `numpy` dan `pillow` |
| Gambar dan video | Blender 5.x dan FFmpeg |
| Website | Node 22 atau lebih baru, serta Chrome atau Edge |

Untuk memeriksa apa saja yang sudah ada di komputer Anda:

```bash
python "$HOME/.claude/skills/realistic-3d-motion/scripts/check-environment.py"
```

## Cara pakai

Minta seperti biasa, misalnya "buatkan video 3D sepatu ini yang realistis", dan skill ini aktif sendiri. Bisa juga dipanggil langsung:

```text
/realistic-3d-motion video botol parfum kaca berputar, 6 detik, 1080p
/realistic-3d-motion gambar jeruk close-up untuk poster, pori kulitnya kelihatan
/realistic-3d-motion landing page React untuk sepatu ini, kamera mengikuti scroll
/realistic-3d-motion perbaiki model di proyek ini, masih terlihat seperti plastik
```

> [!TIP]
> Untuk produk Anda sendiri, sertakan foto dari beberapa sudut dan ukurannya dalam milimeter. Dua hal itu paling menentukan kemiripannya.

## Cara kerjanya

Setiap langkah punya syarat. Claude tidak lanjut sebelum syaratnya terpenuhi, karena salah bentuk yang baru ketahuan setelah bahannya jadi berarti mengulang semuanya.

| Langkah | Yang dikerjakan | Syarat lolos |
|---|---|---|
| **1. Acuan** | Mencari foto benda aslinya dari beberapa sudut, lalu mencatat ukuran, sumber, dan lisensinya | Fotonya sudah dibuka dan dicatat cirinya, bukan hanya ditemukan |
| **2. Bentuk** | Membangun dari siluet besar ke detail kecil | Ukuran resminya meleset di bawah 1%, dan siluetnya cocok dengan foto |
| **3. Bahan, cahaya, gerak** | Mencocokkan tiap permukaan dengan fotonya, dan menghitung gerak dari massa dan gaya | Tidak ada selisih besar yang tersisa, atau batasnya dijelaskan |
| **4. Hasil akhir** | Merender penuh atau meringankan website, lalu menulis laporan | Laporannya memisahkan yang terukur, yang baru perkiraan, dan yang belum terbukti |

## Isi repo

| Folder | Isinya |
|---|---|
| [`SKILL.md`](SKILL.md) | Alur kerja dan aturan klaim yang dibaca Claude |
| [`references/`](references) | 8 panduan: riset, bentuk, bahan, PBR, cahaya, gerak, render, dan validasi |
| [`scripts/`](scripts) | 8 alat untuk mencari acuan, mengukur, membandingkan, dan merender |
| [`templates/`](templates) | Titik awal untuk Blender, Three.js, dan React Three Fiber |
| [`examples/`](examples) | Kode botol, jeruk, dan bola basket di halaman ini, beserta sumber ukurannya |
| [`evals/`](evals) | 5 skenario untuk menguji apakah skill ini benar-benar membantu |
| [`tests/`](tests) | 223 uji otomatis, dijalankan dengan `python tests/run.py` |

## Yang belum bisa dijanjikan

- **Baru diuji di satu komputer:** Windows 11, Blender 5.2.1, RTX 3050 6 GB. macOS dan Linux belum dicoba, dan pembaca halaman PDF-nya khusus Windows.
- **Ponsel asli belum diukur.** Kaca yang serealistis ini mungkin terlalu berat untuk sebagian ponsel.
- **Jam tangan mekanik baru berupa skenario uji.** Modelnya belum pernah dirender.
- **Manfaatnya baru dibandingkan sekali.** Rencana landing page buatan Claude memenuhi 10 dari 10 kriteria dengan skill ini, dan 6 dari 10 tanpanya. Satu percobaan belum membuktikan banyak, jadi skenarionya disertakan supaya bisa Anda ulangi.

## Sumber

Ukuran dan angka fisikanya berasal dari data terbuka, antara lain [katalog botol Stoelzle](https://www.stoelzle.com/wp-content/uploads/2021/04/catalogue-perfumery-EN.pdf), [aturan FIBA](https://assets.fiba.basketball/image/upload/documents-corporate-fiba-official-rules-2026-equipment-v1-0.pdf), [penelitian pantulan bola](https://arxiv.org/pdf/1708.01282), dan [pengukuran jeruk Valencia](https://www.managementjournal.usamv.ro/pdf/vol14_4/art15.pdf). Daftar lengkapnya ada di README tiap contoh.

Foto acuannya tidak disertakan karena sebagian berhak cipta. Proyek ini tidak berafiliasi dengan merek yang disebut.

---

<p align="center">Dibuat oleh <a href="https://github.com/bismaa-py">@bismaa-py</a> bersama Claude Code.</p>
