# Gerak dan fisika

Gerak yang salah terbaca palsu lebih cepat daripada bentuk yang salah. Setiap gerak punya penyebab, dan penyebab itu punya angka.

Isi: [urutan kerja](#urutan-kerja) · [membaca video](#membaca-gerak-dari-video) · [teknik](#memilih-teknik) · [rumus](#rumus-yang-cukup) · [pantulan](#angka-pantul-resmi) · [kontak](#kontak-dan-deformasi) · [benda kaku](#benda-kaku) · [kain dan benda lunak](#kain-dan-benda-lunak) · [cairan](#cairan) · [mekanisme](#mekanisme) · [karakter](#karakter-dan-ik) · [gerak sekunder](#gerak-sekunder-dan-mereda) · [scroll](#gerak-yang-mengikuti-scroll) · [membuktikan](#membuktikan-gerak) · [gejala](#gejala-dan-penyebab)

## Urutan kerja

1. **Tulis penyebabnya** di `motion-analysis.md`: gaya apa yang bekerja (gravitasi, sentuhan, gesekan, udara, motor, tangan), dan kapan.
2. **Kumpulkan angkanya**: massa, ukuran, tinggi jatuh, pantulan, waktu kontak. Tiap angka punya sumber dan status.
3. **Hitung hasilnya dengan rumus** sebelum menjalankan simulasi. Simulasi yang tidak punya jawaban pembanding tidak bisa diperiksa.
4. **Hitung atau simulasikan** dengan langkah waktu yang jauh lebih rapat daripada frame, lalu simpan sebagai keyframe.
5. **Playblast**: semua frame, seperempat ukuran, 12 sampel. Tonton. Pada contoh bola basket, empat menit playblast menunjukkan bola keluar bingkai sebelum render 45 menit dimulai.
6. **Ukur geraknya dari frame yang sudah dirender**, bukan dari data simulasinya.

## Membaca gerak dari video

```bash
python "SKILL/scripts/reference-analysis.py" frames video.mp4 --fps 60 --start 2 --duration 3 --width 960
python "SKILL/scripts/reference-analysis.py" track research/frames --fps 60 --object-size 0.2419 --no-bounce
```

Catat per frame: kapan mulai bergerak, kapan menyentuh dan lepas, titik tertinggi, sumbu putar, bagian mana yang menyusul, dan berapa lama sampai benar-benar diam. Kalau gravitasi yang terukur jauh dari 9,81, video itu dipercepat, diperlambat, atau ukuran bendanya salah.

## Memilih teknik

| Gerak | Teknik | Status di skill ini |
|---|---|---|
| Satu benda yang ditonton dari dekat (bola, koin) | Hitung sendiri dengan langkah kecil, tulis sebagai keyframe | Dirender dan diukur (`examples/bola-basket/`) |
| Banyak benda jatuh, bertumpuk, berserakan | `rigid()` lalu `bake_motion()` | Diuji terhadap rumus |
| Kain yang jatuh dan terlipat | `cloth()` lalu `freeze()` | Diuji: jarak, regangan |
| Mekanisme (jam, engsel, roda gigi) | Rumus sudut terhadap waktu, atau constraint | Rumus saja |
| Benda lunak | Soft Body, atau deformasi terhitung | Diuji, lambat |
| Cairan di wadah yang bergerak pelan | Tanpa simulasi, permukaan dihitung | Dirender (`examples/botol-parfum/`) |
| Tuang, percik | Mantaflow | Diuji, volumenya melenceng |
| Karakter | Tulang dan IK | Kunci telapak diuji; karakter lengkap belum |
| Partikel (debu, uap) | Hanya bila terlihat di referensi | Belum diuji |

Physically informed keyframing berarti posisinya datang dari rumus, bukan dari kurva yang "terasa pas". Kurva `BEZIER` hanya untuk gerak yang memang dikendalikan: tangan, motor, kamera.

## Rumus yang cukup

`g = 9,81 m/s2`, satuan meter, detik, kilogram.

| Yang dicari | Rumus | Contoh |
|---|---|---|
| Lama jatuh dari tinggi h | `akar(2h / g)` | 1 m: 0,45 detik |
| Laju saat menyentuh | `akar(2 g h)` | 1,8 m: 5,9 m/s |
| Tinggi pantulan | `e^2 x h` | e 0,77: naik ke 59% |
| Waktu sampai berhenti memantul | `akar(2h / g) x (1 + e) / (1 - e)` | 1,8 m, e 0,77: 4,7 detik |
| Ayunan bandul sepanjang L | `2 pi akar(L / g)` | 1 m: 2,0 detik; 25 cm: 1,0 detik |
| Menggelinding tanpa selip | `putaran = laju / radius` | Roda yang putarannya tidak cocok terlihat meluncur |
| Percepatan menggelinding di bidang miring | `g sin(sudut) / (1 + k)` | Bola pejal k 0,40; silinder pejal 0,50; bola berongga 0,67; cincin 1 |
| Percepatan putar karena torsi | `torsi / (k m r^2)` | Makin jauh massanya dari poros, makin lamban mulai dan berhenti |
| Jarak berhenti karena gesekan | `v^2 / (2 mu g)` | 2 m/s, mu 0,3: 68 cm |
| Kemiringan cairan saat dipercepat | `atan(a / g)` | 1 m/s2: 5,8 derajat |

**Lama jatuh memberi tahu ukuran benda.** Penonton membaca skala dari waktu:

| Tinggi | 0,1 m | 0,5 m | 1 m | 1,8 m | 5 m | 10 m |
|---|---|---|---|---|---|---|
| Detik | 0,14 | 0,32 | 0,45 | 0,61 | 1,01 | 1,43 |
| Frame pada 24 fps | 3,4 | 7,7 | 10,8 | 14,5 | 24,2 | 34,3 |
| Frame pada 60 fps | 8,6 | 19,2 | 27,1 | 36,3 | 60,6 | 85,7 |

Benda kecil yang jatuh pelan terbaca sebagai benda raksasa atau slow motion. Bila memang ingin slow motion, simpan geraknya benar lalu ubah kecepatan putarnya, dan tulis perbandingannya.

- Di udara, laju putar **tidak berubah**. Putaran yang melambat atau berganti arah tanpa sentuhan langsung terbaca salah.
- Hambatan udara mengurangi laju bola basket hanya 2% pada jatuh 1,8 m. Untuk daun, kertas, dan bulu, justru udaralah yang menentukan geraknya: ambil dari video.
- `k` adalah kelembaman putar dibagi `m r^2`. Karena itu kaleng kosong selalu kalah cepat dari bola pejal di bidang miring yang sama, berapa pun beratnya.
- Benda terguling bila titik beratnya melewati tepi tumpuan, dengan poros di tepi itu, bukan di tengah benda.

## Angka pantul resmi

`e = akar(tinggi pantul / tinggi jatuh)`. Semuanya diuji di atas baja, beton, atau permukaan keras. Lantai sungguhan memantulkan lebih rendah, dan rumput, tanah, atau karpet jauh lebih rendah: ukur dari video.

| Benda | Dijatuhkan dari | Naik ke | e | Massa dan ukuran | Sumber |
|---|---|---|---|---|---|
| Bola basket no. 7 | 1.800 mm | 1.035-1.085 mm | 0,76-0,78 | 580-620 g, keliling 750-770 mm | [FIBA 2026](https://assets.fiba.basketball/image/upload/documents-corporate-fiba-official-rules-2026-equipment-v1-0.pdf) |
| Bola sepak no. 5 | 2,00 m | 135-155 cm | 0,82-0,88 | 420-445 g, keliling 68,5-69,5 cm | [FIFA 2018](https://digitalhub.fifa.com/m/4e93a32cd03542cf/original/testing-manual-fifa-quality-programme-for-footballs-2018.pdf) |
| Bola tenis tipe 2 | 254 cm | 135-147 cm | 0,73-0,76 | 56,0-59,4 g, diameter 6,54-6,86 cm | [ITF 2026](https://www.world.tennis/media/14859/2026-itf-ball-approval-procedures.pdf), [cara uji](https://m.itftennis.com/media/2100/balls-ball-approval-tests.pdf) |
| Bola tenis meja | 305 mm | 240-265 mm | 0,89-0,93 | sekitar 2,7 g, diameter 40 mm | [ITTF B.7, kutipan](https://pingskills.com/table-tennis-forum/the-table-tennis-ball-bounce) |

## Kontak dan deformasi

- **Kontak biasanya lebih pendek daripada satu frame.** Bola basket menyentuh lantai 11 ms ([kamera 4.000 fps](https://arxiv.org/pdf/1708.01282)); satu frame 60 fps lamanya 16,7 ms. Jadi gepengnya memang hanya terlihat di satu frame, dan itu benar. Memperpanjangnya membuat bola terasa seperti balon air.
- **Bola berisi udara tidak melebar.** Makalah yang sama mengukur jari-jarinya tetap: bagian bawahnya menjadi bidang datar, sisanya tetap bulat. Gepeng 19 mm atau 7,9% diameter. Yang melebar adalah bahan yang tidak bisa memampat, seperti jeli, balon air, dan daging: volumenya tetap.
- **Benda tidak memanjang sebelum menyentuh lantai.** Itu gaya kartun, dan hanya dipakai bila diminta.
- Beban juga mengubah tumpuan: ban mendatar, sofa melesak, rumput rebah.

Karena kontaknya lebih pendek daripada frame, keyframe ditulis lebih rapat daripada frame. Cycles membacanya untuk motion blur:

```python
fps, rapat = 60, 16
t = np.arange(0, 1, 1 / (fps * rapat))
tinggi = np.maximum(1.0 - 9.81 * t ** 2 / 2, 0)             # hasil hitungan, 16 titik per frame
r3.keys(bola, "location", 1 + t * fps, tinggi, index=2, interpolation="LINEAR")
bola.cycles.use_motion_blur, bola.cycles.use_deform_motion, bola.cycles.motion_steps = True, True, 3
```

- Waktu mulai boleh digeser kurang dari satu frame, supaya puncak gepengnya jatuh di tengah bukaan rana. Geraknya sendiri tidak berubah.
- Tekstur pada benda yang berubah bentuk harus menempel pada posisi asalnya. Simpan dengan `attribute(ob, "asal", coords(ob))`, lalu baca dengan `read_attribute(mat, "asal", vector=True)`.
- Angka per frame untuk Geometry Nodes dikunci lewat `keys(ob, nodes_input(mod, "Tinggi"), ...)`.
- Rumus gesekan mengubah putaran pada sumbu mendatar menjadi laju ke samping saat menyentuh lantai. Bola yang harus tetap di bingkai diputar terutama pada sumbu tegak.

## Benda kaku

```python
r3.rigid(lantai)                                            # tanpa mass: diam
r3.rigid(bola, mass=0.2, bounce=0.7, shape="SPHERE")
r3.rigid(kotak, mass=0.5, bounce=0.3)
jejak_bola, jejak_kotak = r3.bake_motion([bola, kotak], 1, 180)   # keyframe biasa, dan posisinya untuk diperiksa
```

Hasil ukur di Blender 5.2.1: gravitasi 9,810 m/s2, menyentuh lantai di frame 27 (rumus 27,1), dan tidak menembus lantai.

- **Pantulan mesin fisika Blender acak.** Pada lebih dari 700 pantulan uji, koefisiennya bertambah 0 sampai 0,2 dari yang diminta, merata, dan tidak membaik dengan menambah substep. Pada nilai 0,9 ada bola yang memantul lebih tinggi daripada asalnya. `rigid()` mengurangi rata-ratanya, sehingga tumpukan dan serpihan terlihat benar, tetapi tiap pantulan masih bisa meleset 0,1. Untuk satu benda yang menjadi pusat perhatian, hitung sendiri.
- `bake_motion()` wajib sebelum render berkelompok dan ekspor GLB. Blender yang baru dibuka di frame 100 tidak menjalankan simulasinya dari awal. Panggang semua benda yang bertumbukan sekaligus.
- Mulai dari keadaan yang masuk akal. Benda yang saling tumpang tindih di frame 1 akan terlempar.
- Simulasi 180 frame selesai dalam sedetik, jadi coba beberapa keadaan awal dan pilih yang paling wajar, bukan yang pertama.

## Kain dan benda lunak

```python
r3.cloth(kain, [bola, lantai])
r3.freeze(kain, 45)                                         # jatuh 45 frame, lalu disimpan sebagai mesh biasa
```

| Setelan | Hasil ukur (kain 60 cm, petak 1,4 cm, jatuh di atas bola 24 cm) |
|---|---|
| Massa asli per titik (0,03 gram) | Kain nyaris tidak jatuh. `mass` di Blender berlaku per titik, bukan per lembar |
| Massa 0,3 dan kekakuan bawaan (15) | Jatuh wajar, tetapi meregang sampai 28 sampai 31% |
| Massa 0,3, kekakuan 80, mutu 12 (`cloth()`) | Regangan paling besar 3 sampai 4%, 21 sampai 33 detik untuk 60 frame |

- Kain berhenti sekitar 3,4 mm di atas permukaan. Untuk benda kecil, kecilkan `gap`; celahnya terlihat dari samping.
- Petak kain menentukan lipatan terkecil. Lipatan selebar 2 cm butuh petak 5 mm.
- Kain yang terlihat bergerak di video dirender dalam satu proses Blender dari frame 1, atau disimpan dulu sebagai Alembic. `freeze()` hanya untuk kain yang sudah diam.
- Benda lunak (Soft Body) menahan bentuknya dengan benar (bola jeli 100 mm gepeng ke 92 mm lalu pulih), tetapi butuh 122 detik untuk 90 frame. Untuk gepeng sederhana, hitung deformasinya sendiri.

## Cairan

Putuskan dulu apakah cairannya perlu disimulasikan. Biasanya tidak.

| Keadaan | Yang terjadi | Caranya |
|---|---|---|
| Botol berputar pelan | Permukaan tetap datar. Pada 10 putaran per menit dan jari-jari 3 cm, cekungnya hanya 0,05 mm (`w^2 r^2 / 2g`) | `vessel(..., level=...)`, cairan ikut wadahnya |
| Botol dimiringkan pelan | Permukaan tetap mendatar terhadap bumi, bukan terhadap botol | Bangun ulang isi per kemiringan, volumenya dijaga tetap |
| Wadah digeser lalu berhenti | Cairan miring `atan(a/g)`, lalu bergoyang dan mereda | Goyangan pertama dihitung, lihat di bawah |
| Dituang, memercik | Permukaan pecah | Mantaflow |

Frekuensi goyangan pertama pada wadah selebar L berisi setinggi h adalah `akar(g k tanh(k h)) / 2 pi`, dengan `k = pi / L` (gelombang air linear). Botol selebar 7 cm bergoyang 3,3 kali per detik, akuarium 50 cm 1,2 kali. Goyangan yang terlalu lambat membuat botol terbaca sebesar ember.

**Kekentalan** menentukan apakah cairan memercik atau merebah. Blender memakai kekentalan kinematik, yaitu kekentalan dibagi massa jenis:

| Cairan | mPa.s | m2/s |
|---|---|---|
| Air, 20 C | 1,0 | 1,0e-6 |
| Etanol | 1,07 | 1,4e-6 |
| Susu, 20 C | 2,1 | 2,1e-6 |
| Minyak zaitun, 29 C | 56 | 6,1e-5 |
| Madu, 20 C | 2.000 sampai 10.000 | 1,4e-3 sampai 7e-3 |

Sumber: [daftar kekentalan](https://en.wikipedia.org/wiki/List_of_viscosities). Saus tomat, sampo, dan cat makin encer saat bergerak, jadi satu angka tidak cukup untuk ketiganya: cocokkan dengan video.

```python
cair = kotak.modifiers.new("cairan", "FLUID")               # kotak: ruang tempat cairannya boleh mengalir
cair.fluid_type = "DOMAIN"
d = cair.domain_settings
d.domain_type = "LIQUID"
d.use_diffusion, d.viscosity_base, d.viscosity_exponent = True, 2.0, 3      # 2,0 x 10^-3 m2/s, madu menurut manual Blender
```

Tanpa `use_diffusion`, semua cairan berperilaku seperti air. Pada uji runtuhan 475 ml, setelan bawaan memercik sampai atap wadah setinggi 15 cm dalam 0,2 detik. Dengan setelan madu tidak ada percikan: tingginya turun dari 99 ke 55 mm dalam 1,3 detik, dengan lama bake yang sama. Untuk yang lebih kental lagi ada `use_viscosity`; kekuatannya tidak bersatuan, jadi cocokkan dengan video.

Mantaflow di Blender 5.2.1 diuji dengan runtuhan bendungan 475 ml:

| Resolusi | Volume mesh setelah tenang | Bake | Cache |
|---|---|---|---|
| 40 (petak 3,8 mm) | 585 ml, 23% terlalu banyak | 49 detik untuk 150 frame | 87 MB |
| 64 (petak 2,3 mm) | 530 ml, 12% terlalu banyak | 184 detik | 235 MB |

- Saat memercik, mesh-nya menggembung jauh lebih besar: 268 ml terlihat sebagai 840 sampai 1.500 ml. Kemungkinan besar karena percikan yang tipis dibulatkan menjadi setebal petaknya.
- Karena itu volume diperiksa pada frame yang sudah tenang, dan banyaknya cairan sumber dikurangi sampai cocok.
- Makin halus petaknya, makin kecil kelebihannya, tetapi bake-nya cepat membesar. Bake memakai CPU dan banyak RAM: resolusi 128 tidak selesai di laptop uji (RAM 15 GB, sebagian dipakai program lain).

## Mekanisme

- **Jarum detik jam mekanik melangkah, tidak menyapu.** Banyaknya langkah per detik adalah getaran per jam dibagi 3.600: 21.600 menjadi 6 langkah, 28.800 menjadi 8. Quartz biasa 1 langkah. Langkahnya jauh lebih singkat daripada jedanya, jadi jarumnya terlihat melompat kecil lalu diam.
- Roda gigi berputar berlawanan arah dengan perbandingan jumlah giginya. Rantai dan sabuk punya laju yang sama di semua titik.
- Letakkan titik asal objek di poros yang sebenarnya sebelum menganimasikan. Engsel yang berputar di tengah pintu adalah kesalahan yang paling mudah terlihat.
- Pegas dan peredam: `x(t) = x0 x exp(-t / tau) x cos(2 pi f t)`. Ambil `f` dan `tau` dari video.

## Karakter dan IK

```python
data = bpy.data.armatures.new("kaki")
rig = bpy.data.objects.new("kaki", data)
bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
paha, betis = data.edit_bones.new("paha"), data.edit_bones.new("betis")
paha.head, paha.tail = (0, 0, 0.92), (0, -0.03, 0.50)       # lutut sedikit ditekuk ke depan, supaya arah tekuknya jelas
betis.parent, betis.use_connect, betis.tail = paha, True, (0, 0, 0.08)
bpy.ops.object.mode_set(mode="OBJECT")
ik = rig.pose.bones["betis"].constraints.new("IK")
ik.target, ik.chain_count = telapak, 2                      # telapak: Empty yang diam selama kaki menapak
```

- **Telapak yang menapak tidak boleh bergeser.** Ukur letak ujung betis di setiap frame selama menapak; batasnya 2 mm.
- IK hanya mengunci selama kakinya cukup panjang. Pada uji ini pinggul maju 12 cm dan kaki terentang penuh, sehingga telapaknya terangkat 6,4 mm. Pinggul yang diturunkan 1 cm menghilangkannya. Orang berjalan juga menurunkan pinggulnya saat kedua kaki terentang.
- Berat badan pindah dulu, baru kaki diangkat. Titik berat selalu berada di atas tumpuan, kecuali saat berlari atau jatuh.
- Yang diuji baru satu kaki dua tulang. Katakan itu bila diminta animasi karakter lengkap.

## Gerak sekunder dan mereda

- Bagian yang ringan atau lentur menyusul bagian yang menggerakkannya, lalu melewati posisi akhirnya sedikit sebelum diam. Urutannya: bahu, siku, tangan, kain.
- Tidak ada benda yang berhenti di satu frame. Setelah benturan ada getaran kecil, gulingan, atau ayunan yang mengecil secara eksponensial. Sediakan waktu untuk itu di durasi.
- Benda-benda tidak mulai dan berhenti bersamaan, kecuali digerakkan satu mesin.
- Tubuh dan lengan bergerak dalam busur. Garis lurus hanya untuk rel dan benda yang dilempar tanpa gravitasi.

## Gerak yang mengikuti scroll

Template web sudah menerapkannya di `src/r3d/motion.js` dan `src/r3d/stage.js`.

- **Posisi kamera adalah fungsi dari posisi scroll**, bukan jumlah gerakan. Kembali ke tempat yang sama selalu memberi gambar yang sama.
- Yang diredam hanya satu angka, yaitu posisi scroll (`Follow(7)`, 95% tercapai dalam 0,43 detik). Meredam tiap koordinat sendiri-sendiri membuat kamera keluar dari jalurnya.
- Interpolasi memakai sudut dan jarak, supaya kamera mengitari produk dan tidak menembusnya.
- Kamera diam di sekitar tiap perhentian (`hold` 25% dari jaraknya), supaya teksnya sempat dibaca.
- `prefers-reduced-motion`: kamera langsung berada di perhentian terdekat, tanpa perjalanan.
- Jatuh, tuang, dan pantulan **tidak** dihubungkan ke scroll, karena gravitasinya akan mengikuti jari. Putar sebagai animasi saat bagiannya terlihat.

## Membuktikan gerak

| Diperiksa | Caranya | Lolos bila |
|---|---|---|
| Gravitasi dan pantulan | `track` pada frame hasil render | 9,81 dalam 3%, pantulan di rentang resminya |
| Menembus permukaan | Titik terendah mesh di tiap frame | Tidak lebih dari 0,1 mm |
| Putaran di udara | Selisih putaran antarframe | Tetap sampai ada sentuhan |
| Telapak menapak | Jarak pindah selama kontak | Di bawah 2 mm |
| Volume cairan dan benda lunak | `geometry-validation.py` pada beberapa frame | Sama dengan awalnya, atau selisihnya dilaporkan |
| Bingkai | Lembar 8 sampai 12 frame dari playblast | Benda tidak keluar, tidak tertutup |
| Mirip video acuan | `render-comparison.py sequence` | Selisih lintasan dilaporkan |

Perintah lengkapnya ada di [visual-validation](visual-validation.md#gerak). Hasil contoh bola basket, diukur dari 300 frame render: gravitasi 9,71 (meleset 1%), pantulan pertama 1,064 m, letak bola meleset paling banyak 13,5 mm dari simulasinya, dan lantai tidak pernah tertembus.

## Gejala dan penyebab

| Terlihat | Biasanya karena | Perbaikan |
|---|---|---|
| Melayang, seperti di bulan | Lama jatuh terlalu panjang, easing di puncak dan di bawah | Hitung dari tinggi jatuh, hapus easing sebelum benturan |
| Seperti robot | Kecepatan tetap, semua bagian mulai bersamaan | Percepatan dari gaya, bagian ringan menyusul |
| Ringan seperti plastik | Pantulan terlalu tinggi, tidak ada jeda setelah benturan | Koefisien pantul bersumber, getaran yang mereda |
| Bergetar di lantai | Simulasi belum tenang | Perpanjang simulasi, lalu kunci pose akhirnya |
| Tekstur meluncur di permukaan | Koordinat dihitung setelah benda berubah bentuk | `attribute()` berisi posisi asal |
| Putaran tiba-tiba terbalik | Tanda kuaternion berganti di antara dua keyframe | `bake_motion()`, atau samakan tandanya sebelum `keys()` |
| Benda diam saat dirender berkelompok | Simulasi belum menjadi keyframe | `bake_motion()` |
| Kaki meluncur | Pinggul bergerak tanpa mengunci telapak, atau kaki terentang penuh | IK, dan pinggul diturunkan |
| Kamera gelisah | Gerak tanpa tujuan | Diamkan kameranya ([gerak kamera](lighting-cinematography.md#gerak-kamera)) |
