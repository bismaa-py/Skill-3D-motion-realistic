# Jeruk manis utuh

![Hasil render](pratinjau.jpg)

Bentuk besarnya dari simpangan siluet ref-01 terhadap elipsoid. Pori, gelembir di sekitar tangkai, dan kelopaknya geometry sungguhan, jadi ikut membentuk siluet dan bayangan.

```bash
python "SKILL/scripts/run-blender.py" jeruk.py -- --shot poster --scale 0.5 --samples 64
python "SKILL/scripts/run-blender.py" jeruk.py -- --shot glb
python "SKILL/scripts/geometry-validation.py" render/jeruk.glb --targets targets.json --allow-open
python "SKILL/scripts/run-blender.py" jeruk.py -- --shot web --texture 2048
```

`--shot` lain: `acuan` dan `tangkai` (meniru dua foto di ref-01), `makro`, `sudut` (delapan arah). `--detail 8` cukup untuk poster; hasil akhirnya memakai 9.

`--allow-open` dipakai karena kelopaknya kulit terbuka yang menempel di buah.

## Hasil

| Pemeriksaan | Hasil |
|---|---|
| Tiga ukuran utama | -0,37%, +0,45%, 0,00% terhadap target **perkiraan**; ukuran buah di foto tidak diketahui |
| Siluet terhadap ref-01, dipakai saat modeling | IoU 0,993, beda warna dE 3,2 |
| Ujung tangkai ref-01, tidak dipakai saat modeling | IoU 0,987, beda warna dE 4,8 |
| Versi web | 11 ribu segitiga, 77,3 x 78,0 x 81,8 mm (selisih paling besar 0,44%), 7,2 MB; 588 KB setelah WebP dan Meshopt |

Yang belum sama: letak tiap pori dan noda acak, jadi kemiripan per piksel (SSIM) hanya 0,44 sampai 0,47.

## Sumber ukuran

- Diameter 77 dan 78 mm: perkiraan dari jeruk Valencia terukur 74,66 sampai 79,54 mm ([USAMV](https://www.managementjournal.usamv.ro/pdf/vol14_4/art15.pdf)) dan [kode ukuran Codex](https://www.fao.org/4/j0695e/j0695e04.htm)
- Tinggi 82,1 mm, jarak pori 1,25 mm, kelopak 6,2 mm: perkiraan dari ref-01

Cahaya lingkungannya HDRI Courtyard karya Greg Zaal ([Poly Haven](https://polyhaven.com/a/courtyard), CC0), bawaan Blender.

## Foto acuan

Fotonya tidak disertakan di sini; hanya dilihat dan diukur.

| Acuan | Yang dipakai darinya | Lisensi |
|---|---|---|
| ref-01: [Orange and cross section](https://commons.wikimedia.org/wiki/File:Orange_and_cross_section.jpg) | Jeruk sama dari sudut tiga perempat, ujung tangkai, dan irisan | GFDL 1.2, fir0002 |
| ref-02: [Oranges - whole-halved-segment](https://commons.wikimedia.org/wiki/File:Oranges_-_whole-halved-segment.jpg) | Kelopak hijau bersudut lima di cekungan dangkal, kulit jingga lebih merah, kulit putih (albedo) tebal di irisan | CC BY-SA 4.0, Ivar Leidus |
| ref-03: [Ambersweet oranges](https://commons.wikimedia.org/wiki/File:Ambersweet_oranges.jpg) | Tumpukan jeruk Ambersweet, cahaya samping keras, pori jelas di batas terang-gelap | Public domain |
| ref-04: [Orange-Fruit-Pieces](https://commons.wikimedia.org/wiki/File:Orange-Fruit-Pieces.jpg) | Kelopak hijau kecil dengan sisa tangkai pucat, kilau lebar di kanan atas pecah oleh pori | CC BY-SA 3.0, Evan-Amos |
| ref-05: [A Navel Orange and a Pera Orange](https://commons.wikimedia.org/wiki/File:A_Navel_Orange_and_a_Pera_Orange.JPG) | Ujung pusar jeruk navel, kilau lampu kilat kecil per pori, ukuran relatif terhadap jeruk pera | CC BY-SA 3.0, Brandizzi |
| ref-06: [2019-10-13 21 22 12 An unpeeled navel orange from Chile in](https://commons.wikimedia.org/wiki/File:2019-10-13_21_22_12_An_unpeeled_navel_orange_from_Chile_in_the_Dulles_section_of_Sterling,_Loudoun_County,_Virginia.jpg) | Cahaya ruangan satu arah, bayangan lembut di meja, bekas goresan pucat pada kulit, lekukan lebar di sekitar tangkai | CC BY-SA 4.0, Famartin |
| ref-07: [Navel oranges on display in the produce section of Giant, ](https://commons.wikimedia.org/wiki/File:Navel_oranges_on_display_in_the_produce_section_of_Giant,_Kingstowne,_Virginia_-_2.jpg) | Kumpulan jeruk navel di toko, variasi bentuk tiap buah jelas: tidak ada yang simetris sempurna | CC BY-SA 4.0, Ser Amantio di Nicolao |
| ref-08: [orange](https://www.flickr.com/photos/57201140@N08/8735341475) | Makro kelopak hijau kering dengan sisa tangkai, kulit di sekitarnya bergelombang besar 2-4 mm selain pori | CC BY 2.0, Gwyrosydd |
| ref-09: [IMG_6888](https://www.flickr.com/photos/52231465@N06/11775307924) | Makro kelopak bersudut lima dengan lingkar bekas tangkai di tengah, kerutan kulit memancar dari kelopak | CC BY 2.0, brianfagan |
| ref-10: [Orange](https://www.flickr.com/photos/123528108@N02/14608961866) | Kulit dari jarak dekat dengan cahaya samping: cekungan pori rapat, jarak kira-kira 1-1,5 mm, tepi siluet ikut bergelombang halus | CC BY-SA 2.0, CharIieDelta |
| ref-11: [Day 29: In-Your-Face Orange!](https://www.flickr.com/photos/53326337@N00/2229281917) | Lampu kilat: kelenjar minyak terlihat sebagai kubah kecil berpinggir terang, tetes air di permukaan berlilin | CC BY-SA 2.0, quinn.anya |
