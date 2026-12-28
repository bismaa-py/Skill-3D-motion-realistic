# Bola basket jatuh ke lantai kayu

![Hasil render](pratinjau.jpg)

Bola ukuran 7 dilepas dari 1,8 m. Kontaknya mengikuti pegas udara `k = 2 pi R P` dari jurnal, dan peredamnya dicari sampai pantulan pertamanya sesuai aturan FIBA. Tidak ada keyframe yang ditebak.

```bash
python simulasi.py
python tekstur.py
python "SKILL/scripts/run-blender.py" bola.py -- --shot cek
python "SKILL/scripts/run-blender.py" bola.py --frames 1 300 --batch 24 --folder render/frames -- --shot frames --samples 48
python "SKILL/scripts/run-blender.py" bola.py -- --shot latar --samples 48
python "SKILL/scripts/reference-analysis.py" track render/frames --fps 60 --background render/latar.png --object-size 0.2419 --rebound 1.035 1.085
python "SKILL/scripts/run-blender.py" bola.py -- --shot glb
python "SKILL/scripts/geometry-validation.py" render/bola.glb --targets targets.json
```

`--shot cek` mengukur mesh yang akan dirender: titik terendah, gepeng, dan volume. `kontak` adalah potret saat bola paling gepeng.

## Hasil

| Pemeriksaan | Hasil |
|---|---|
| Diameter di tiga sumbu | 241,9 mm, tepat di tengah rentang aturan (keliling 750-770 mm) |
| Gravitasi, dilacak dari 300 frame hasil render | 9,71 m/s2 (selisih 1,0%) |
| Pantulan pertama, dilacak dari hasil render | 1.064 mm; simulasinya 1.060 |
| Pantulan berikutnya | 640, 392, 242, 150, 93, 57, 35 mm |
| Waktu kontak dan gepeng | 11,6 ms dan 19,2 mm; jurnal mengukur sekitar 11 ms |
| Bola menembus lantai | 0,000 mm |

Kartu skornya baru mencakup 35 dari 100 bobot: ukuran, gerak, dan mutu render. Bentuk, bahan, dan cahayanya hanya dibandingkan dengan mata, karena belum ada foto dengan kamera dan cahaya yang ditiru.

Yang belum sama: ruangannya susunan sendiri dari beberapa foto, bukan salinan satu tempat.

## Sumber ukuran

- Bola, tinggi jatuh, dan pantulan: [aturan FIBA 2026](https://assets.fiba.basketball/image/upload/documents-corporate-fiba-official-rules-2026-equipment-v1-0.pdf)
- Tekanan, waktu kontak, dan bentuk saat gepeng: [arXiv 1708.01282](https://arxiv.org/pdf/1708.01282)
- Papan maple 57,15 mm: [spesifikasi Ohio](https://dam.assets.ohio.gov/image/upload/ofcc.ohio.gov/OSDM/Files/09_64_66-wood_athletic_flooring.pdf) dan [brosur MFMA](https://www.aacerflooring.com/wp-content/uploads/2025/11/1-MFMA-Maple-Grade-Brochure_105.pdf)

## Foto acuan

Fotonya tidak disertakan di sini; hanya dilihat dan diukur.

| Acuan | Yang dipakai darinya | Lisensi |
|---|---|---|
| ref-01: [Basketball (Ball)](https://commons.wikimedia.org/w/index.php?curid=653468) | Bola karet ukuran 7: butir rapat, alur hitam sedikit lebih rendah dari panel, cetakan pudar | CC BY-SA 3.0 |
| ref-02: [Basketball Ball](https://stocksnap.io/photo/basketball-ball-XREEJO0CPH) | Kulit sintetis jingga kecokelatan di matahari: sorot lebar dan kusam, alur hitam bertepi membulat, bayangan tegas | CC0 1.0, Matt Moloney |
| ref-03: [Basketball #basquetebol #basketball #ball #bola #pool #pis](https://www.flickr.com/photos/56087830@N00/9035557932) | Dua alur melengkung, butir tampak merata sampai tepi alur | CC BY 2.0, markhillary |
| ref-04: [Basketball Leather Texture](https://www.flickr.com/photos/35244081@N04/5572020196) | Kulit: butir cembung rapat tidak beraturan, lembah lebih terang, tanpa pengulangan | CC BY 2.0, robertglynnlane |
| ref-05: [Gators are in the Final Four](https://www.flickr.com/photos/69151643@N00/439015785) | Bola di atas papan kayu: serat papan memanjang, pantulan bola gelap di lapisan pernis | CC BY-NC-ND 2.0, iDream_in_Infrared |
| ref-06: [Basketball Jones](https://www.flickr.com/photos/39694101@N03/4176896483) | Alur sekitar 2 kali jarak butir, tepi panel membulat, butir mengecil ke arah alur, lembah lebih gelap karena kotoran | CC BY 2.0, BozDoz |
| ref-07: [Basketball Texture](https://www.flickr.com/photos/55497864@N00/8368971473) | Butir bulat seragam dengan jarak acak tapi rapat, puncak lebih gelap dan rata | CC BY 2.0, Brett Jordan |
| ref-08: [Bouncing ball strobe edit](https://commons.wikimedia.org/wiki/File:Bouncing_ball_strobe_edit.jpg) | Stroboskop 25 kilat per detik: busur parabola, puncak makin rendah, putaran berubah setelah menyentuh lantai, bola tetap bulat di udara | CC BY-SA 3.0, MichaelMaggs Edit by Richard Bartz |
| ref-09: [Basketball camp](https://www.flickr.com/photos/26254305@N08/6001746697) | Lampu sorot bundar berjajar di langit-langit memantul memanjang di lantai pernis | CC BY 2.0, roanokecollege |
| ref-10: [CCDHS Gymnasium, Miles City](https://www.flickr.com/photos/30512529@N00/186673711) | Lantai maple pucat, garis putih dan biru tua, tribun kayu cokelat di belakang | CC BY-NC-ND 2.0, dave_mcmt |
| ref-11: [Basketball camp](https://www.flickr.com/photos/26254305@N08/6001747099) | Pantulan lampu pecah mengikuti papan karena tiap papan sedikit miring | CC BY 2.0, roanokecollege |
| ref-12: [new court](https://www.flickr.com/photos/27124254@N00/3399496761) | Papan sempit dengan panjang acak, warna tiap papan sedikit berbeda, garis cat di bawah pernis | CC BY-NC 2.0, glenn~ |
