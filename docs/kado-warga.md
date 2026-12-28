# Kado dan kedekatan dengan warga

Setiap warga punya satu kado kesukaan sendiri yang menggambarkan pekerjaan atau masa lalunya. Pemain mencari kado di
seluruh lembah, lalu memberikannya untuk menambah kedekatan.

## Kesukaan setiap warga

| Warga | Kado kesukaan | Alasan | Tempat |
|---|---|---|---|
| Kakek Wira | Lonceng Kambing | Kambingnya suka hilang | Padang Rumput |
| Mira | Kail Perak | Memancing di telaga | Telaga |
| Pak Joko | Jaring Rajut | Nelayan tua, jaringnya penuh tambalan | Telaga |
| Pak Darto | Kopi Lembah | Pedagang yang membuka lapak sebelum subuh | Lahan Terbuka |
| Bu Sari | Padi Emas | Petani sawah yang mencari benih bagus | Lahan Terbuka |
| Pak Bara | Bijih Besi | Pandai besi | Bukit Batu |
| Pak Rentenir | Buku Kas | Mencatat utang, bunga, dan cicilan | Bukit Batu |
| Bayu | Madu Hutan | Anak kecil, neneknya memelihara lebah | Hutan Kecil |
| Bu Naya | Keranjang Bambu | Penjual ikan keliling | Air Terjun Lentera |
| Sekar | Lentera Kecil | Dulu memasang lentera di jalan ke kota | Air Terjun Lentera |
| Bu Lastri | Teh Melati | Selalu menyuguhkan teh untuk tamu | Desa Sekar |

## Cara bermain

1. **Cari.** Kado tergeletak di tanah dengan percikan cahaya kecil di sekelilingnya. Dekati, lalu tekan `E`.
2. **Cek pemiliknya.** Buka tas (`G`) dan arahkan mouse ke kado untuk melihat siapa yang menyukainya dan di mana
   tempatnya, termasuk kado yang belum kamu punya.
3. **Berikan.** Dekati warga, tekan `F`, lalu pilih kadonya. Pilihan ini hanya muncul kalau kamu punya kado dan hati warga
   itu belum penuh.

| Kado | Kedekatan |
|---|---|
| Kesukaan warga itu | +2 hati |
| Kado lain | +1 hati, dan ia memberi petunjuk tentang kado yang ia inginkan |

Hati tampil di sebelah nama warga saat berbicara. Pada 5 hati, warga itu menjadi sahabat: ia mengucapkan pesan pribadi
dan memberi 150 keping, satu kali saja.

## Di mana kado muncul

- Setiap potongan peta (16x16 petak) di luar desa berisi satu dari tiap kado wilayahnya. Desa Sekar punya dua tempat
  untuk Teh Melati.
- Kado yang sudah diambil muncul lagi di tempat yang sama setelah 5 hari.
- Tempatnya selalu bisa dicapai dengan berjalan kaki dan tidak tepat di belakang pohon atau batu.
- Semua kado sudah bisa ditemukan di sekitar desa, sebelum kabut dibuka lewat misi.
- Sekar baru ada di desa setelah utang lunas (Babak 5).

## Kado dari misi

| Misi | Kado |
|---|---|
| Tanah yang Gembur | 1 Lonceng Kambing |
| Benih Pertama | 1 Teh Melati |
| Air Kehidupan | 1 Kopi Lembah |
| Panen Pertama | 1 Kopi Lembah, 1 Padi Emas |
| Pedagang Muda | 1 Buku Kas, 1 Bijih Besi |
| Cicilan Pertama | 1 Buku Kas |
| Jelajah Desa | 1 Kail Perak, 1 Lonceng Kambing |
| Suara di Hutan | 2 Madu Hutan |
| Lahan Baru | 2 Padi Emas |
| Panen Berkualitas | 1 Kopi Lembah, 1 Bijih Besi |
| Tomat Tanpa Henti | 2 Teh Melati |
| Dari Atas Bukit | 1 Lonceng Kambing, 1 Bijih Besi |
| Jejak Sekar | 1 Lentera Kecil, 1 Teh Melati |
| Suara Air | 1 Kail Perak, 1 Keranjang Bambu, 1 Lentera Kecil |
| Bertahan di Musim Kering | 1 Padi Emas, 1 Jaring Rajut |
| Cahaya di Ujung Jalan | 2 Lentera Kecil |
| Separuh Jalan | 1 Buku Kas, 1 Bijih Besi |
| Bebas Utang | 1 Jaring Rajut, 1 Keranjang Bambu, 1 Madu Hutan |
| Koperasi Lentera | 1 Keranjang Bambu, 1 Lentera Kecil, 1 Jaring Rajut |

Save lama yang dibuat sebelum fitur ini ada langsung menerima kado dari misi yang sudah selesai.

## Untuk pengembang

| Bagian | Berkas |
|---|---|
| Nama, pemilik (`loved_by`), dan wilayah (`found_in`) kado | `assets/data/items.json` |
| Kado hadiah misi | `reward.items` di `assets/data/quests.json` |
| Dialog saat memberi kado | `assets/vn/scripts/gift.vn` |
| Jumlah hati, hadiah sahabat, dan lama tumbuh lagi | `HEARTS_MAX`, `BEST_FRIEND_GOLD`, `GIFT_REGROW_DAYS` di `config.py` |
| Penempatan kado di peta | `gift_spots()` di `world/chunks.py` |
| Mengambil dan memberi kado | `_place_gifts()`, `_pick_up_gift()`, `_on_give_gift()` di `scenes/play.py` |
| Gambar ikon | `tools/art/gifts.py`, lalu `python tools/gen_assets.py` |
| Tes | `tests/test_friendship.py` |

Untuk menambah warga baru beserta kadonya:

1. Tambah kado berjenis `gift` di `items.json` dengan `loved_by` berisi id warga dan `found_in` berisi salah satu wilayah:
   `home`, `meadow`, `forest`, `pond`, `rocky`, `fields`, `falls`.
2. Gambar ikonnya di `tools/art/gifts.py` dengan nama `icon_<id kado>`, lalu jalankan `python tools/gen_assets.py`.
3. Di `gift.vn`, tambah label warga itu, pilihan kadonya di menu, dan tiga jawabannya (`_thanks`, `_loved`, `_best`).
4. Jalankan `python -m pytest -q`. Tes gagal kalau ada warga tanpa kado sendiri, wilayah tanpa kado, atau kado yang tidak
   bisa dicapai.
