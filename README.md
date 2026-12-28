<p align="center">
  <img src="docs/banner.webp" width="100%" alt="Render botol parfum kaca berisi cairan kuning tua yang berputar pelan, dengan tulisan: Terlihat nyata. Bisa dibuktikan.">
</p>

<h1 align="center">realistic-3d-motion</h1>

<p align="center">
  Skill Claude Code untuk membuat gambar, video, dan website 3D yang meniru benda aslinya.
</p>

<p align="center">
  <b>Mulai</b> &nbsp;
  <a href="#hasilnya">Hasilnya</a> &nbsp;·&nbsp;
  <a href="#pasang">Pasang</a> &nbsp;·&nbsp;
  <a href="#cara-meminta">Cara meminta</a> &nbsp;·&nbsp;
  <a href="#yang-anda-terima">Yang Anda terima</a> &nbsp;·&nbsp;
  <a href="#cara-kerjanya">Cara kerjanya</a>
  <br>
  <b>Panduan</b> &nbsp;
  <a href="#alat">Alat</a> &nbsp;·&nbsp;
  <a href="#template-blender">Blender</a> &nbsp;·&nbsp;
  <a href="#template-website">Website</a> &nbsp;·&nbsp;
  <a href="#menjalankan-contoh">Contoh</a> &nbsp;·&nbsp;
  <a href="#kalau-ada-masalah">Kalau ada masalah</a> &nbsp;·&nbsp;
  <a href="#yang-belum-bisa-dijanjikan">Batasannya</a> &nbsp;·&nbsp;
  <a href="#lisensi">Lisensi</a>
</p>

---

Minta AI membuat botol kaca 3D, dan yang sering muncul adalah gelembung plastik yang melayang, karena bentuknya ditebak.

Skill ini membuat Claude bekerja seperti studio: cari foto benda aslinya, catat ukuran beserta sumbernya, baru memodelkan. Hasil rendernya dibandingkan dengan foto itu memakai angka, dan yang belum terbukti ditulis belum terbukti.

Skill adalah folder berisi panduan dan alat yang dibaca Claude saat bekerja. Anda cukup meminta dengan bahasa sehari-hari. Claude yang menjalankan Blender, mengukur hasilnya, dan menulis laporannya.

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

### Diukur, lalu diukur lagi

<img src="docs/pantulan.webp" width="100%" alt="Bola basket jatuh dan memantul di lapangan kayu, berdampingan dengan grafik tingginya. Titik hasil ukur dari gambar jatuh tepat di garis hitungan fisika, dan pantulan pertamanya 1,064 meter.">

Bola ini jatuh dari 1,8 m seperti pada uji resmi, dan pantulannya disetel mengikuti [aturan FIBA](https://assets.fiba.basketball/image/upload/documents-corporate-fiba-official-rules-2026-equipment-v1-0.pdf). Setelah menjadi video, tingginya dilacak lagi dari 300 frame. Hasilnya 1,064 m pada pantulan pertama, di dalam rentang aturan 1,035 sampai 1,085 m.

| Benda | Yang diukur | Hasil |
|---|---|---|
| Botol parfum | 7 ukuran dan 2 volume, dibandingkan dengan data resminya | Selisih di bawah 0,1% |
| Botol parfum | Siluet dari sudut yang tidak dipakai saat membuat model | 99,0% bertumpuk |
| Jeruk | Siluet dari sudut yang tidak dipakai saat membuat model | 98,7% bertumpuk |
| Bola basket | Gravitasi yang terbaca dari gerak bolanya | 9,71 m/s², aslinya 9,81 |
| Website | Kelancaran di laptop yang sama, layar 1440 x 900 | 59,9 FPS |

## Pasang

### 1. Siapkan programnya

Pasang yang sesuai dengan kebutuhan Anda. Untuk gambar saja, misalnya, cukup Claude Code, Python, dan Blender.

| Program | Dipakai untuk |
|---|---|
| [Claude Code](https://claude.com/claude-code) | Menjalankan skill ini |
| Python 3 dengan `numpy` dan `pillow` | Semua alat ukur |
| Blender 5.2 | Gambar, video, dan model 3D |
| FFmpeg | Video |
| Node 22 atau lebih baru, serta Chrome atau Edge | Website |

Kartu grafis tidak wajib, tetapi sangat membantu. Blender memakainya otomatis bila dikenali (NVIDIA, AMD, Intel, atau Apple). Tanpa itu, render berjalan di prosesor dan jauh lebih lama.

<details open>
<summary><b>Windows</b></summary>

```powershell
winget install Git.Git
winget install Python.Python.3.14
winget install BlenderFoundation.Blender --version 5.2.1
winget install Gyan.FFmpeg
winget install OpenJS.NodeJS.LTS
```

Tutup terminalnya, buka yang baru, lalu:

```powershell
python -m pip install numpy pillow
```

</details>

<details>
<summary><b>macOS</b> (belum diuji)</summary>

```bash
brew install git python numpy pillow ffmpeg node
brew install --cask blender
```

Di macOS dan Linux, ganti `python` dengan `python3` pada semua perintah di halaman ini.

</details>

<details>
<summary><b>Linux</b> (belum diuji, contoh untuk Ubuntu)</summary>

```bash
sudo apt install git ffmpeg python3-numpy python3-pil
sudo snap install blender --classic --channel=5.2lts/stable
```

Ambil Node 22 atau lebih baru dari [nodejs.org](https://nodejs.org), sebab versi bawaan Ubuntu sering lebih lama. Ganti `python` dengan `python3` pada semua perintah di halaman ini.

</details>

### 2. Pasang skill-nya

Perintah ini sama di PowerShell, macOS, dan Linux:

```bash
git clone https://github.com/bismaa-py/Skill-3D-motion-realistic "$HOME/.claude/skills/realistic-3d-motion"
```

Skill ini langsung tersedia di semua proyek Anda. Biarkan nama foldernya `realistic-3d-motion`.

<details>
<summary>Tanpa git, atau hanya untuk satu proyek</summary>

**Tanpa git.** Klik **Code**, lalu **Download ZIP**, dan ekstrak. Ganti nama foldernya menjadi `realistic-3d-motion`, lalu pindahkan ke `.claude/skills/` di folder pengguna Anda. Letaknya benar bila ada file `.claude/skills/realistic-3d-motion/SKILL.md`.

**Hanya untuk satu proyek.** Taruh folder yang sama di `.claude/skills/` milik proyek itu.

</details>

### 3. Periksa

Simpan dulu lokasi skill-nya, supaya perintah berikutnya pendek. Pilih baris sesuai terminal Anda:

```powershell
$SKILL = "$HOME/.claude/skills/realistic-3d-motion"     # PowerShell
```

```bash
SKILL="$HOME/.claude/skills/realistic-3d-motion"        # macOS, Linux, Git Bash
```

Lalu jalankan:

```bash
python "$SKILL/scripts/check-environment.py"
```

Hasilnya kira-kira seperti ini:

```text
Tool     Versi    Lokasi
-------  -------  ---------------------------------------------------------
blender  5.2.1    C:\Program Files\Blender Foundation\Blender 5.2\blender.exe
ffmpeg   8.1.2    C:\...\ffmpeg.exe
node     24.15.0  C:\Program Files\nodejs\node.EXE
browser  ada      C:\Program Files\Google\Chrome\Application\chrome.exe

GPU     NVIDIA GeForce RTX 3050 6GB Laptop GPU, VRAM 6.0 GB (bebas 5.9 GB)
Cycles  OPTIX: NVIDIA GeForce RTX 3050 6GB Laptop GPU
RAM     bebas 2.32 dari 15.2 GB   Disk bebas 11.2 GB

Perlu diperhatikan:
- VRAM 6 GB: tekstur 2K sebagai dasar, 4K hanya untuk objek utama
- RAM bebas 2.32 GB: jalankan satu proses Blender pada satu waktu.
```

Baris `Cycles` berarti Blender mengenali kartu grafis Anda. Program yang belum ada disebut di bagian "Perlu diperhatikan".

### 4. Coba permintaan pertama

Buat folder kosong, lalu buka sesi Claude Code yang baru di sana:

```bash
mkdir lemon-3d
cd lemon-3d
claude
```

Setelah itu, ketik:

```text
/realistic-3d-motion gambar lemon utuh di meja kayu, 1080 x 1080, satu sudut, cukup 3 foto acuan
```

Claude memeriksa komputer, mencari foto lemon, menulis rencana, membangun modelnya, membandingkannya dengan foto, lalu melapor. Mulailah dari satu gambar seperti ini, karena video dan website memakan waktu dan kuota Claude jauh lebih banyak.

## Cara meminta

Skill ini aktif sendiri bila permintaannya cocok. Untuk memastikan, awali dengan `/realistic-3d-motion`.

Permintaan yang baik menyebut empat hal: **bendanya**, **hasil yang diinginkan**, **ukuran atau durasinya**, dan **foto atau ukuran yang Anda punya**.

| Kurang jelas | Jelas |
|---|---|
| Buat botol 3D | Buat video 6 detik, 1080p, botol parfum ini berputar pelan di studio abu-abu. Fotonya di folder `foto/`, tingginya 118 mm. |

### Contoh menurut kebutuhan

| Anda ingin | Contoh permintaan | Yang diserahkan |
|---|---|---|
| **Gambar produk** | Render jam dinding ini di tembok beton, 4K, cahaya jendela dari kiri | Gambar PNG dan file Blender |
| **Video** | Video 6 detik 1080p, botol kaca berputar pelan, kamera mendekat | Video MP4 dan file Blender |
| **Gerak yang benar** | Bola basket jatuh dari 1,8 m dan memantul, fisikanya harus sesuai aslinya | Video MP4 dan angka geraknya |
| **Website** | Landing page React untuk sepatu ini, kamera mengikuti scroll | Proyek website dan hasil ukur FPS |
| **Model saja** | Buat GLB kursi ini untuk Three.js, di bawah 2 MB | File GLB yang sudah diukur |
| **Perbaikan** | Model di proyek ini terlihat seperti plastik. Perbaiki tanpa mengubah fiturnya | Perubahan di proyek, dengan gambar sebelum dan sesudah |

GLB adalah file model 3D yang bisa langsung dibuka di website, Blender, dan banyak aplikasi lain.

### Bila bendanya milik Anda

Foto dan ukuran adalah dua hal yang paling menentukan kemiripannya.

- **Foto dari banyak sisi:** depan, samping, belakang, atas, dan serong, ditambah foto dekat permukaannya.
- **Mundur, lalu zoom.** Foto dari jarak dekat mengubah proporsi benda.
- **Jangan dipotong (crop).** Posisi kamera dihitung dari foto utuhnya.
- **Ukur dalam milimeter:** tinggi, lebar, dan tebalnya.
- **Sebutkan bahannya** bila Anda tahu, misalnya "tutup logam berlapis emas".

Belum punya fotonya? Claude memakai benda sejenis yang ukurannya diterbitkan pabrik, dan menuliskan bahwa itu pengganti.

### Kapan Claude bertanya

Hal teknis dan gaya diputuskan sendiri lalu dicatat sebagai asumsi, supaya pekerjaannya tidak terhenti. Claude hanya bertanya bila:

- bendanya tidak jelas, dan salah tebak berarti mengulang dari nol;
- perlu biaya, akun, atau pemasangan program;
- pekerjaan Anda yang sudah ada akan tertimpa;
- Anda sendiri meminta berhenti di satu titik.

### Berapa lama

Waktu render ini diukur di RTX 3050 6 GB Laptop. Riset, uji kecil, dan perbaikan belum termasuk.

| Hasil | Ukuran | Waktu render |
|---|---|---|
| Jeruk, 1 gambar | 1440 x 1800 | 106 detik |
| Botol kaca berisi cairan, video 6 detik | 1920 x 1080, 144 frame | 39 menit |
| Bola basket, video 5 detik | 1080 x 1920, 300 frame | 48 menit |

> [!TIP]
> Minta versi kecil dulu: satu sudut, resolusi rendah, durasi pendek. Naikkan setelah bentuknya cocok. Yang dikecilkan sebaiknya hasilnya, bukan risetnya.

## Yang Anda terima

Selain hasil akhirnya, semua bukti ikut tersimpan di folder proyek:

```text
proyek-anda/
├── plan.md                    rencana: benda persisnya, alat, ukuran, dan cara membuktikannya
├── research/
│   ├── references/            foto acuan yang diunduh
│   ├── sources.md             asal dan lisensi tiap foto
│   ├── dimensions.md          ukuran, status, dan sumbernya
│   ├── visual-breakdown.md    bagian dan bentuk benda
│   ├── material-analysis.md   warna, kilap, dan sifat tiap permukaan
│   └── motion-analysis.md     massa, gaya, dan angka gerak
├── botol.py                   adegan Blender, bisa dijalankan ulang
├── render/                    gambar, video, .blend, dan .glb
└── qa/                        hasil ukur, lembar perbandingan, dan laporan.md
```

### Membaca laporannya

Setiap hal di laporan masuk ke salah satu dari tiga kelompok:

- **Terukur:** angkanya berasal dari alat, dan file buktinya ada di `qa/`.
- **Perkiraan:** dinilai dengan mata, disertai alasannya. Tidak dihitung ke skor.
- **Belum terbukti:** belum ada buktinya, jadi ditulis apa adanya.

Ini kartu skor botol parfum di atas:

| Kategori | Bobot | Skor |
|---|---:|---:|
| Geometry dan siluet | 20 | 96,1 |
| Dimensi dan proporsi | 15 | 100 |
| Volume dan kedalaman struktur | 15 | 99,4 |
| Material dan tekstur | 20 | belum terbukti |
| Cahaya dan respons optik | 10 | belum terbukti |
| Gerak dan fisika | 15 | belum terbukti |
| Mutu render | 5 | 99,5 |

Skor terukurnya 98,4, tetapi baru mencakup 55 dari 100 bobot. Artinya bentuknya terbukti mirip, sedangkan bahan dan cahayanya belum dibuktikan dengan angka.

<details>
<summary><b>Kapan hasil boleh disebut 99% mirip</b></summary>

Hanya bila semua syarat ini terpenuhi:

- setiap kategori sudah terukur, dan skornya minimal 99;
- minimal 3 sudut dibandingkan dengan foto, dan salah satunya tidak pernah dipakai saat membuat model;
- ada ukuran resmi, dan selisih terbesarnya tidak lebih dari 1%;
- kamera render sudah dicocokkan dengan kamera fotonya, dengan galat tidak lebih dari 0,5% diagonal gambar;
- tidak ada bukti yang kedaluwarsa, yaitu file yang berubah setelah diukur.

Belum satu pun hasil di halaman ini yang lolos.

</details>

## Cara kerjanya

<img src="docs/tahapan.jpg" width="100%" alt="Empat tahap pembuatan botol parfum: siluet dengan ukuran 60,7 dan 118,2 milimeter, bentuk polos abu-abu, kaca dan tutup emas yang masih kosong, lalu hasil akhir berisi parfum">

Setiap tahap punya syarat. Claude tidak lanjut sebelum syaratnya terpenuhi, karena salah bentuk yang baru ketahuan setelah bahannya jadi berarti mengulang semuanya.

| Tahap | Yang dikerjakan | Baru lanjut bila |
|---|---|---|
| **1. Acuan** | Memeriksa komputer, mencari foto dari beberapa sudut, lalu mencatat ukuran, sumber, dan lisensinya | Semua foto sudah dibuka dan dicatat cirinya, dan ukuran nyatanya ada |
| **2. Bentuk** | Membangun dari siluet besar ke detail kecil, termasuk tebal dinding dan rongganya | Ukuran resminya meleset di bawah 1%, dan siluetnya cocok dengan foto |
| **3. Bahan, cahaya, gerak** | Mencocokkan tiap permukaan dengan fotonya, dan menghitung gerak dari massa dan gaya | Tidak ada selisih besar yang tersisa, atau batasnya dijelaskan |
| **4. Hasil akhir** | Merender penuh atau meringankan website, lalu menulis laporan | Laporannya memisahkan yang terukur, perkiraan, dan yang belum terbukti |

Di tahap 2 dan 3, render kecil dibandingkan dengan foto berulang kali. Penyebab terbesar diperbaiki lebih dulu, lalu diukur lagi. Putaran ini berhenti bila hasilnya lolos, atau bila dua putaran berturut-turut tidak lagi memberi perbaikan.

## Alat

Claude menjalankan semua alat ini sendiri. Bagian ini untuk Anda yang ingin memeriksa ulang hasilnya, atau memakainya tanpa Claude. Semua perintah memakai `$SKILL` dari [langkah pemasangan](#3-periksa).

| Alat | Gunanya |
|---|---|
| `check-environment.py` | Memeriksa Blender, FFmpeg, Node, browser, kartu grafis, RAM, dan disk |
| `reference-analysis.py` | Mencari foto acuan, mencatat ukuran, dan melacak gerak di video |
| `run-blender.py` | Menjalankan Blender dengan aman, dan melanjutkan render yang terputus |
| `geometry-validation.py` | Mengukur model: ukuran, volume, lubang, dan UV |
| `texture-check.py` | Memeriksa tekstur, dan membersihkan bayangan dari foto permukaan |
| `render-comparison.py` | Mencocokkan kamera, lalu membandingkan render dengan foto |
| `capture-web.mjs` | Memotret website 3D di Chrome, mengukur FPS, dan mencatat error |
| `quality-check.py` | Menyusun kartu skor, dan menolak klaim 99% yang belum terbukti |

Tambahkan `--help` untuk melihat semua opsinya. Hasil setiap alat juga terbaca dari kode keluarnya: `0` lulus, `1` ada yang gagal, `2` perintahnya salah.

<details>
<summary><b>Mencari foto acuan dan mencatat ukuran</b></summary>

```bash
python "$SKILL/scripts/reference-analysis.py" init --object "botol parfum persegi 100 ml"
python "$SKILL/scripts/reference-analysis.py" search "square glass perfume bottle"
python "$SKILL/scripts/reference-analysis.py" fetch 1 3 4
python "$SKILL/scripts/reference-analysis.py" add foto-saya.jpg --source "foto sendiri"
```

`search` mencari foto berlisensi terbuka, lalu menyusunnya menjadi lembar bernomor di `research/candidates.png`. Buka lembar itu, pilih nomornya dengan `fetch`, dan masukkan foto Anda sendiri dengan `add`.

Setelah membuka tiap foto, catat yang terlihat dan ukurannya:

```bash
python "$SKILL/scripts/reference-analysis.py" tag ref-01 --view front macro --note "dasar kaca tebal, sekitar 1/6 tinggi"
python "$SKILL/scripts/reference-analysis.py" dimension "tinggi" 118.2 mm --status verified --source "katalog halaman 8"
python "$SKILL/scripts/reference-analysis.py" status
```

| Status ukuran | Artinya |
|---|---|
| `verified` | Dari katalog, gambar teknik, atau diukur langsung |
| `estimated` | Dihitung dari foto atau benda sejenis |
| `assumed` | Keputusan gaya, tanpa data |

`status` lulus bila minimal 8 foto sudah dilihat dan dicatat, ukuran nyatanya ada, dan semua catatan risetnya terisi. Untuk pekerjaan kecil: `status --min 3 --reason "poster satu sudut"`.

</details>

<details>
<summary><b>Merender dengan Blender</b></summary>

```bash
python "$SKILL/scripts/run-blender.py" adegan.py -- --shot hero
python "$SKILL/scripts/run-blender.py" adegan.py --frames 1 144 --batch 24 --folder render/frames -- --shot frames
```

- Semua yang ditulis setelah `--` diteruskan ke script adegan Anda.
- Blender dicari sendiri, jadi tidak perlu ada di PATH.
- Render yang terputus cukup dijalankan ulang. Frame yang sudah jadi dilewati, dan frame yang rusak dibuat lagi.
- Bila RAM kurang, alat ini menunggu. Kode keluar `3` berarti RAM tetap tidak cukup.

Menyusun frame menjadi video, dengan warna yang tetap sama di semua pemutar:

```bash
ffmpeg -framerate 24 -i render/frames/f_%04d.png -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709" -c:v libx264 -preset slow -crf 15 -movflags +faststart hasil.mp4
```

Bila `ffmpeg` tidak dikenali, pakai lokasi lengkapnya dari hasil `check-environment.py`.

</details>

<details>
<summary><b>Mengukur model</b></summary>

Tulis ukuran aslinya di `targets.json`. Sumbu Z mengarah ke atas, seperti di Blender.

```json
{"unit": "mm", "targets": [
  {"name": "tinggi", "measure": "size", "axis": "z", "value": 118.2, "status": "verified", "source": "katalog halaman 8"},
  {"name": "rasio tinggi/lebar", "measure": "ratio", "axes": ["z", "x"], "value": 1.95, "status": "estimated"},
  {"name": "volume cairan", "measure": "volume", "part": "cairan", "value": 100, "unit": "ml", "status": "verified", "source": "isi nominal"}
]}
```

```bash
python "$SKILL/scripts/geometry-validation.py" render/botol.glb --targets targets.json --evidence qa/ukuran.json
```

`part` membatasi pengukuran ke satu objek di dalam file. Alat ini juga melaporkan lubang, permukaan yang terbalik, dan UV yang bermasalah. Untuk kain atau benda yang memang terbuka, tambahkan `--allow-open`.

</details>

<details>
<summary><b>Membandingkan render dengan foto</b></summary>

**1. Tandai titik yang sama di foto dan di model.** Minimal 6 titik, di kedalaman yang berbeda. `xyz` dalam meter, `uv` dalam piksel dari kiri atas.

```json
{"image_size": [1600, 2000], "lens_mm": null, "cropped": false, "points": [
  {"name": "sudut kiri bawah", "xyz": [-0.0304, -0.016, 0.0], "uv": [412, 1820]}
]}
```

**2. Hitung kameranya**, lalu render dari kamera itu dengan `r3.apply_camera("camera.json")`.

```bash
python "$SKILL/scripts/render-comparison.py" solve-camera titik.json --out camera.json
```

**3. Bandingkan.**

```bash
python "$SKILL/scripts/render-comparison.py" compare --reference foto.jpg --render render/depan.png --camera camera.json --view depan --out qa/depan
```

Hasilnya angka di `qa/depan.json` dan lembar perbandingan di `qa/depan.png`. Selalu buka lembarnya, sebab angka tidak menggantikan mata.

Untuk satu sudut yang tidak pernah dipakai saat membuat model, tambahkan `--held-out`. Hasil di sudut itulah bukti yang paling jujur.

</details>

<details>
<summary><b>Memeriksa tekstur</b></summary>

```bash
python "$SKILL/scripts/texture-check.py" check model.glb
python "$SKILL/scripts/texture-check.py" flatten foto-kayu.jpg albedo.png
```

`check` memeriksa semua tekstur di dalam GLB. "Gagal" berarti pasti salah, dan "periksa" berarti perlu dilihat dengan mata. `flatten` membuang cahaya dan bayangan lebar dari foto permukaan, supaya cahayanya tidak tergambar dua kali.

</details>

<details>
<summary><b>Memeriksa website</b></summary>

```bash
npm run build
node "$SKILL/scripts/capture-web.mjs" dist --out qa/web --scroll stops --check-reduced-motion
```

Halaman dibuka di Chrome sungguhan, dalam ukuran desktop dan ponsel. Setiap perhentian kamera dipotret, FPS diukur, dan error dicatat. `--check-reduced-motion` memastikan animasinya berhenti bagi orang yang mematikan gerakan di perangkatnya.

Ukuran ponsel di sini adalah emulasi di komputer Anda. FPS-nya bukan FPS ponsel sungguhan.

</details>

<details>
<summary><b>Membuat kartu skor</b></summary>

```bash
python "$SKILL/scripts/quality-check.py" qa --static --report qa/laporan.md
python "$SKILL/scripts/quality-check.py" qa --require-claim-99
```

Skor dihitung dari semua bukti di `qa/`. Pakai `--static` untuk benda diam, supaya bobot geraknya dibagi ke kategori lain. Perintah kedua hanya lulus bila semua [syarat 99%](#membaca-laporannya) terpenuhi.

</details>

> [!NOTE]
> Alat Python dan Node ini hanya menghubungi Openverse dan Wikimedia Commons saat mencari foto, serta alamat gambar yang dipilih. Yang dikirim hanya kata pencariannya. Tidak perlu akun atau kunci API.

## Template Blender

Pustaka `r3d_blender.py` memperpendek hal yang biasanya panjang di Blender: dinding berketebalan, bahan yang benar secara fisika, lampu studio, dan kamera sungguhan. Contoh ini lengkap dan bisa langsung dijalankan.

**1. Salin pustakanya ke folder kosong:**

```bash
cp "$SKILL/templates/blender/r3d_blender.py" .
cp "$SKILL/templates/blender/material_recipes.py" .
```

**2. Simpan sebagai `vas.py`:**

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import material_recipes as bahan
import r3d_blender as r3

MM = r3.MM
r3.reset()
r3.use_cycles(samples=128)

# Bentuk: garis irisan vas dalam milimeter (jarak dari sumbu, tinggi), diputar mengelilingi sumbu tegak
luar = [(19, 0.5), (33, 13), (41, 32), (36, 52), (24, 64), (23, 70), (26.5, 76)]
dalam = [(25.5, 77), (24.5, 76), (21, 70), (22, 64), (33.5, 51), (38, 32), (30.5, 15), (17, 5)]
garis = [(0, 0), *r3.curve(luar + dalam, 8), (0, 5)]
vas = r3.lathe("vas", [(x * MM, z * MM) for x, z in garis], 256, smooth=180)

# Bahan: resep keramik siap pakai, warnanya diganti
r3.assign(vas, bahan.ceramic("glasir", color=(0.18, 0.36, 0.33), body=(0.26, 0.15, 0.085)))
r3.backdrop(1.6, 1.2, 0.9, 0.2, r3.principled("kertas", **{"Base Color": (0.42, 0.35, 0.28, 1), "Roughness": 0.8}))

# Cahaya: satu lampu lebar dari kiri depan, satu lampu tipis dari kanan
r3.softbox("utama", (0.30, 0.40), (-0.42, -0.28, 0.45), (0, 0, 0.04), watts=8)
r3.softbox("tepi", (0.06, 0.45), (0.42, 0.02, 0.32), (0, 0, 0.04), watts=4)
r3.world_color((1, 1, 1), 0.06)

# Kamera dan hasil
r3.camera("kamera", (0.0, -0.62, 0.21), (0, 0, 0.037), lens=100, fstop=16, focus=(0, -0.035, 0.045))
r3.resolution(1200, 720)
r3.color("AgX", "AgX - Medium High Contrast")
r3.render("render/vas.png")
```

**3. Render:**

```bash
python "$SKILL/scripts/run-blender.py" vas.py
```

Hasilnya tersimpan di `render/vas.png`. Di RTX 3050 6 GB, contoh ini selesai dalam 23 detik.

<img src="docs/vas.jpg" width="100%" alt="Hasil render contoh di atas: vas keramik kecil berglasir hijau kebiruan di atas kertas cokelat">

Ubah angka di `luar` dan `dalam` untuk mengganti bentuknya. Ganti `bahan.ceramic(...)` untuk mencoba bahan lain.

### Bahan siap pakai

<img src="docs/bahan.jpg" width="100%" alt="Empat belas contoh bahan: logam poles, logam sikat, logam bubut, plastik cetak, kain linen, kayu oak, kayu pernis, kulit manusia, kulit sapi, karet, keramik, marmer, beton, dan kertas">

Nama di bawah tiap contoh adalah fungsinya di `material_recipes.py`. Ukuran polanya memakai satuan nyata, jadi skalanya tetap benar di benda sebesar apa pun. Resep ini titik awal: warna dan kekasarannya tetap perlu dicocokkan dengan foto benda Anda.

Merender ulang contoh bahan pilihan, atau semuanya bila `--only` dihilangkan:

```bash
python "$SKILL/scripts/run-blender.py" "$SKILL/templates/blender/material_recipes.py" -- --out render/material --only marmer kayu_oak
```

### Fungsi yang tersedia

| Untuk | Fungsi |
|---|---|
| Bentuk | `lathe` benda putar, `loft` penampang bertingkat, `vessel` wadah berdinding dan isinya, `fillet` sudut membulat, `displace` detail permukaan |
| Bahan | `metal`, `glass`, `liquid`, `scatter` untuk kulit dan lilin, `textured` untuk foto tekstur, `principled` untuk yang lain |
| Cahaya | `softbox`, `sun`, `world_hdri`, `haze`, `backdrop` |
| Kamera | `camera`, `apply_camera` dari foto, `orbit` mengelilingi benda |
| Gerak | `keys`, `rigid` benda jatuh dan bertumbukan, `cloth` kain, `bake_motion` |
| Hasil | `render`, `render_frames`, `render_views` dari segala arah, `bake_pbr`, `export_glb`, `save` |

Penjelasan tiap fungsi ada di dalam [`r3d_blender.py`](templates/blender/r3d_blender.py).

## Template website

Tersedia dua versi dengan hasil yang sama: `threejs` tanpa framework, dan `react-three-fiber` untuk React. Keduanya sudah berisi website botol parfum yang jadi, tinggal diganti isinya.

**1. Salin dan jalankan:**

```bash
cp -r "$SKILL/templates/react-three-fiber" website-saya
cd website-saya
npm install
npm run dev
```

Buka alamat yang muncul di terminal.

**2. Ganti isinya:**

| Yang diganti | Di mana |
|---|---|
| Model 3D | `public/model.glb`, dengan ukuran asli dalam meter |
| Gambar sebelum model termuat | `public/poster.jpg` |
| Teks halaman | `src/App.jsx`, atau `index.html` di versi `threejs` |
| Kamera, cahaya, dan bahan | `src/product.js` |

**3. Atur kamera dan cahayanya di `src/product.js`:**

| Setelan | Gunanya |
|---|---|
| `SHOTS` | Daftar posisi kamera, masing-masing dengan nama |
| `LIGHTS` | Lampu studio: posisi, ukuran, terang, dan kelembutannya |
| `PAPER` | Kertas latar di belakang produk |
| `SHADOW` | Bayangan di bawah produk |
| `MATERIALS` | Perbaikan bahan menurut namanya, misalnya `{ emas: { roughness: 0.06 } }` |
| `GLASS` | Kaca dan cairan. Isi `null` bila produknya tanpa kaca |
| `TONE` | Terang gambar secara keseluruhan |

Setiap bagian halaman memilih kameranya lewat nama di `SHOTS`:

```html
<section data-shot="tutup">
  <h2>Tutup berlapis emas</h2>
</section>
```

Saat bagian itu berada di tengah layar, kamera bergerak ke posisi `tutup`.

**4. Ringankan modelnya sebelum diterbitkan:**

```bash
npx @gltf-transform/cli webp model.glb langkah1.glb --quality 90
npx @gltf-transform/cli meshopt langkah1.glb model-web.glb --level medium --quantize-normal 12 --quantize-position 16
```

Dengan cara ini, model jeruk mengecil dari 7,2 MB menjadi 588 KB.

**5. Terbitkan** isi folder `dist/` setelah `npm run build`. Untuk melihatnya di komputer sendiri, pakai `npm run preview`. Untuk mencobanya di ponsel, jalankan `npx vite preview --host`, lalu buka alamat yang muncul dari ponsel di Wi-Fi yang sama.

Template ini menurunkan mutunya sendiri bila perangkat tidak kuat, berhenti bergerak bagi orang yang mematikan animasi, dan menampilkan poster bila model gagal dimuat.

## Menjalankan contoh

Tiga contoh di halaman ini bisa dirender ulang. Jalankan dari folder kosong, dan hasilnya muncul di `render/`:

```bash
python "$SKILL/scripts/run-blender.py" "$SKILL/examples/jeruk/jeruk.py" -- --shot poster --scale 0.5 --samples 64
python "$SKILL/scripts/run-blender.py" "$SKILL/examples/botol-parfum/botol.py" -- --shot hero --scale 0.5 --samples 64
```

`--scale` mengecilkan gambar dan `--samples` mengatur kehalusannya. Hilangkan keduanya untuk hasil penuh.

| Contoh | Yang bisa dipelajari |
|---|---|
| [Botol parfum](examples/botol-parfum) | Kaca berdinding nyata, cairan, logam, dan meja putar |
| [Jeruk](examples/jeruk) | Bentuk organik dari siluet foto, pori sungguhan, dan versi ringan untuk web |
| [Bola basket](examples/bola-basket) | Pantulan dari hitungan fisika. Ada dua langkah persiapan, urutannya di README contohnya |

## Kalau ada masalah

| Yang terjadi | Yang dilakukan |
|---|---|
| Claude tidak memakai skill ini | Buka sesi baru, lalu awali permintaan dengan `/realistic-3d-motion`. Pastikan file `.claude/skills/realistic-3d-motion/SKILL.md` ada di folder pengguna Anda |
| "Blender tidak ditemukan", padahal sudah terpasang | Isi variabel `R3D_BLENDER` dengan lokasi programnya. Untuk FFmpeg dan browser: `R3D_FFMPEG` dan `R3D_BROWSER` |
| `No module named numpy` atau `PIL` | Jalankan `python -m pip install numpy pillow` |
| "Menunggu RAM" | Tutup program lain. Bila tetap kurang, kecilkan resolusi atau teksturnya |
| Render berhenti di tengah jalan | Jalankan perintah yang sama. Frame yang sudah jadi tidak dirender ulang |
| "Gerbang riset: BELUM LULUS" | Ini bukan error. Lengkapi yang disebut di bawahnya, lalu jalankan `status` lagi |
| Website kosong saat `dist/index.html` dibuka langsung | Browser melarangnya. Pakai `npm run preview` |
| Website patah-patah di ponsel | Bagian terberatnya adalah kaca. Isi `GLASS` dengan `null` di `src/product.js`, supaya kacanya digambar dengan cara biasa |
| Halaman PDF tidak bisa digambar di macOS atau Linux | Bagian itu khusus Windows. Pasang `poppler`, lalu minta Claude membuka PDF-nya langsung |

Contoh mengisi `R3D_BLENDER`:

```powershell
$env:R3D_BLENDER = "D:\Aplikasi\Blender\blender.exe"    # PowerShell
```

```bash
export R3D_BLENDER="/opt/blender/blender"                # macOS, Linux
```

## Memperbarui dan menghapus

```bash
git -C "$HOME/.claude/skills/realistic-3d-motion" pull
```

Bila dulu dipasang lewat ZIP, unduh ulang lalu timpa foldernya.

Untuk menghapusnya, hapus folder `realistic-3d-motion` di `.claude/skills/`. Tidak ada file lain yang dipasang di komputer Anda.

## Isi repo

| Folder | Isinya |
|---|---|
| [`SKILL.md`](SKILL.md) | Alur kerja dan aturan klaim yang dibaca Claude |
| [`references/`](references) | 8 panduan: riset, bentuk, bahan, PBR, cahaya, gerak, render, dan validasi |
| [`scripts/`](scripts) | 8 alat di atas |
| [`templates/`](templates) | Titik awal untuk Blender, Three.js, dan React Three Fiber |
| [`examples/`](examples) | Kode botol, jeruk, dan bola basket, beserta sumber ukurannya |
| [`evals/`](evals) | 5 skenario untuk menguji apakah skill ini benar-benar membantu |
| [`tests/`](tests) | 223 uji otomatis untuk alat, template, dan contohnya |

Mengubah sesuatu? Jalankan ujinya dari folder skill:

```bash
python tests/run.py                 # semua, sekitar 5 menit
python tests/run.py camera meshes   # hanya bagian tertentu
```

Uji yang butuh program yang tidak ada di komputer Anda dilewati otomatis.

## Yang belum bisa dijanjikan

- **Baru diuji di satu komputer:** Windows 11, Blender 5.2.1, RTX 3050 6 GB. macOS, Linux, dan versi Blender lain belum dicoba.
- **Ponsel asli belum diukur.** Kaca yang serealistis ini mungkin terlalu berat untuk sebagian ponsel.
- **Jam tangan mekanik baru berupa skenario uji.** Modelnya belum pernah dirender.
- **Manfaatnya baru dibandingkan sekali.** Rencana landing page buatan Claude memenuhi 10 dari 10 kriteria dengan skill ini, dan 6 dari 10 tanpanya. Satu percobaan belum membuktikan banyak, jadi skenarionya disertakan supaya bisa Anda ulangi.

## Sumber

Ukuran dan angka fisikanya berasal dari data terbuka, antara lain [katalog botol Stoelzle](https://www.stoelzle.com/wp-content/uploads/2021/04/catalogue-perfumery-EN.pdf), [aturan FIBA](https://assets.fiba.basketball/image/upload/documents-corporate-fiba-official-rules-2026-equipment-v1-0.pdf), [penelitian pantulan bola](https://arxiv.org/pdf/1708.01282), dan [pengukuran jeruk Valencia](https://www.managementjournal.usamv.ro/pdf/vol14_4/art15.pdf). Daftar lengkapnya ada di README tiap contoh.

Foto acuannya tidak disertakan karena sebagian berhak cipta. Proyek ini tidak berafiliasi dengan merek yang disebut.

## Lisensi

[MIT](LICENSE). Anda bebas memakai, mengubah, dan menjualnya, termasuk untuk pekerjaan komersial. Syaratnya, pemberitahuan hak cipta dan isi lisensinya tetap disertakan di salinannya.

Lisensi ini berlaku untuk kode, panduan, dan gambar di repo ini. Program yang dipakainya, seperti Blender dan Three.js, punya lisensi masing-masing.

---

<p align="center">Dibuat oleh <a href="https://github.com/bismaa-py">@bismaa-py</a> bersama Claude Code.</p>
