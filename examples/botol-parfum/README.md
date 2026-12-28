# Botol parfum kaca 100 ml

![Hasil render](pratinjau.jpg)

Badan Stoelzle "Paris" ref. 535713, tutup zamak Touche 30 x 28,2 mm, pompa dan selang FEA 15. Tebal dinding depannya tidak terlihat di foto mana pun, jadi dihitung: kedalaman rongga dicari sampai volume kacanya setara dengan berat resminya, 250 g.

```bash
python "SKILL/scripts/run-blender.py" botol.py -- --shot hero --scale 0.5 --samples 64
python "SKILL/scripts/run-blender.py" botol.py --frames 1 144 --batch 24 --folder render/frames -- --shot frames --samples 96
python "SKILL/scripts/run-blender.py" botol.py -- --shot ukur
python "SKILL/scripts/geometry-validation.py" render/botol-ukur.glb --targets targets.json
```

`--shot` lain: `kosong-depan` dan `kosong-34` (botol kosong seperti ref-01 dan ref-02, untuk dibandingkan dengan fotonya; yang kedua memakai `--camera kamera-34.json`), `sudut` (delapan arah), `glb` (versi ringan untuk web).

## Hasil

| Pemeriksaan | Hasil |
|---|---|
| 7 ukuran dan 2 volume resmi (`targets.json`) | Semua dalam 0,1% |
| Siluet terhadap ref-01, dipakai saat modeling | IoU 0,983, beda warna dE 2,8 |
| Siluet terhadap ref-02, tidak dipakai saat modeling | IoU 0,990, beda warna dE 6,6 |
| Video 1920x1080, 6 detik | 144 frame, 16,3 detik per frame, tanpa firefly atau kedip |

Yang belum sama: sudut atas rongga berbeda 2 sampai 3 mm dari ref-02, dan cahayanya disusun sendiri, tidak dicocokkan dengan foto mana pun. Di penampil GLB biasa cairannya tidak terlihat dari balik kaca, karena penampil itu hanya membiaskan satu lapis; template web melacak sinarnya sendiri.

## Sumber ukuran

- Botol: [katalog Stoelzle](https://www.stoelzle.com/wp-content/uploads/2021/04/catalogue-perfumery-EN.pdf) halaman 8: 118,2 x 60,7 x 32 mm, 250 g, 100 ml
- Tutup: [katalog Touche](https://a.storyblok.com/f/275161/x/2b8c7f330a/bp_cliche-touche-accessories-collection.pdf)
- Leher, pompa, selang: [gambar teknis FEA 15](https://cdn.shopify.com/s/files/1/0010/1502/1627/files/KIT100KULTDW.pdf)
- Kaca: [soda-lime](https://www.pgo-online.com/intl/soda-lime-glass.html), 2,5 g/cm3, indeks bias 1,52
- Cairan: indeks bias 1,365, perkiraan dari [etanol murni](https://en.wikipedia.org/wiki/Ethanol_(data_page)) 1,361

## Foto acuan

Fotonya tidak disertakan di sini; hanya dilihat dan diukur.

| Acuan | Yang dipakai darinya | Lisensi |
|---|---|---|
| ref-01: [Stoelzle Paris 100 ml 535713_paris_100ml_2.jpg](https://www.stoelzle.com/beauty/product/paris-100ml-535713/) | Foto resmi tampak depan, kosong tanpa tutup | Hak cipta Stoelzle, hanya acuan, Stoelzle Glass Group |
| ref-02: [Stoelzle Paris 100 ml 535713_paris_100ml_2_2.jpg](https://www.stoelzle.com/beauty/product/paris-100ml-535713/) | Foto resmi tiga perempat dari atas | Hak cipta Stoelzle, hanya acuan, Stoelzle Glass Group |
| ref-03: [Perfume Bottles](https://www.flickr.com/photos/64483003@N02/6782333397) | Tutup logam emas mengilap dilihat dari atas: rusuk atas membulat sekitar 0,5 mm, pita pantulan vertikal gelap-terang bergradasi, celah tipis di atas bahu kaca | CC BY-SA 2.0, Vetiver Aromatics |
| ref-04: [Perfume Bottles](https://www.flickr.com/photos/64483003@N02/6782330983) | Tutup logam emas silinder dari depan: pita gelap dan terang tegas, bukan warna rata | CC BY-SA 2.0, Vetiver Aromatics |
| ref-05: [Zoologist Perfumes' Rhinoceros Eau de Parfum (60ml)](https://www.flickr.com/photos/72693550@N00/15917042371) | Botol persegi 60 ml berisi parfum kuning zaitun di atas akrilik mengilap | CC BY-NC-SA 2.0, Magic Ketchup |
| ref-06: [Zoologist Perfumes' Beaver Eau de Parfum (60ml)](https://www.flickr.com/photos/72693550@N00/15299339903) | Botol sama berisi cairan nyaris bening: rongga hampir tidak terlihat di bawah permukaan cairan, jelas di atasnya | CC BY-NC-SA 2.0, Magic Ketchup |
| ref-07: [Zoologist Perfumes' Panda Eau de Parfum (60ml)](https://www.flickr.com/photos/72693550@N00/15731549908) | Cairan kuning muda: warna mengumpul di rusuk dan garis dasar karena pantulan dalam total | CC BY-NC-SA 2.0, Magic Ketchup |
| ref-08: [Chanel No.5 Eau De Parfum Spray](https://www.flickr.com/photos/10388742@N00/2652551094) | Makro botol 100 ml berisi cairan amber: dasar cekung, rusuk membiaskan garis terang, warna cairan dari emas ke cokelat menurut tebal jalur cahaya | CC BY-NC-ND 2.0, LiuTao |
| ref-09: [Believe fragrance by Britney Spears - box and bottle](https://commons.wikimedia.org/wiki/File:Believe_fragrance_by_Britney_Spears_-_box_and_bottle.jpg) | Botol parfum kaca bersudut dengan cairan hijau kekuningan, ruang udara tipis di bawah leher, pantulan ruangan pada tutup bening | CC BY-SA 4.0, Ryan Visima – Your Favourite Photographer |
| ref-10: [Brown glass fragrance bottle beside white pearl bracelets ](https://www.flickr.com/photos/141436406@N04/49425894246) | Cahaya hangat dari belakang menembus cairan amber, dasar kaca lebih gelap, ukuran relatif terhadap sepatu dan mutiara | CC BY 2.0, homegets.com |
| ref-11: [Perfume](https://www.flickr.com/photos/54286552@N03/6163179313) | Botol persegi kecil terisi seperempat: batas cairan tegas, dinding kaca kosong tampak terang karena latar | CC BY 2.0, snailsareslimy |
