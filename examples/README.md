# Contoh yang sudah dirender

Empat hasil ini dibuat dengan skill ini dari riset sampai pemeriksaan, di Blender 5.2.1 dan RTX 3050 6 GB Laptop. Pakai kodenya sebagai titik awal. Ukuran, warna, dan cahayanya milik objek ini, jadi objek lain tetap perlu risetnya sendiri.

| Contoh | Memperlihatkan | Hasil ukur utama |
|---|---|---|
| [`botol-parfum/`](botol-parfum/README.md) | Kaca berdinding nyata, cairan dengan batas basah, tutup emas, meja putar | 7 ukuran dan 2 volume resmi dalam 0,1% |
| [`jeruk/`](jeruk/README.md) | Bentuk organik dari siluet foto, 11.000 pori sebagai geometry, bake untuk web | IoU siluet 0,993; sudut yang tidak dipakai saat modeling 0,987 |
| [`bola-basket/`](bola-basket/README.md) | Simulasi kontak dari jurnal, gepeng, putaran, pantulan yang meluruh | Pantulan pertama 1.064 mm (aturan FIBA 1.035-1.085), dilacak dari hasil render |
| Website produk | `templates/threejs/` dan `templates/react-three-fiber/` berisi website untuk botol parfum di atas | 58,9 sampai 59,9 FPS di laptop ini; ponsel sungguhan belum diuji |

Skenario jam tangan mekanik di `evals/` hanya dirancang. Belum pernah dirender, jadi tidak ada contohnya di sini.

## Menjalankan

Salin folder contohnya bersama `templates/blender/r3d_blender.py` ke proyek, lalu dari folder itu:

```bash
python "SKILL/scripts/run-blender.py" botol.py -- --shot hero --scale 0.5 --samples 64
```

`--scale 0.5` dan sampel rendah untuk mencoba. Tanpa keduanya, hasilnya berukuran penuh.
