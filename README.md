# TANDUR - Where the Seasons Begin

Game farming isometrik (Python 3.11, GLFW, PyOpenGL, NumPy, Pillow).
Status: fondasi grafis, map tetap, karakter berdetail, dan sistem visual novel sudah jalan. Mekanik bertani mulai M5.

## Menjalankan

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

Kontrol: `WASD`/panah jalan, `Shift` lari, `E` bicara/periksa, `Spasi`/`Enter`/klik lanjut dialog, `Ctrl` percepat dialog, `Esc` keluar.

## Struktur

```text
main.py            entry point
config.py          semua konstanta (ukuran tile, kecepatan, batas objek)
core/              Game (loop fixed-step), SceneStack, GameState, EventBus
engine/            atlas, sprite batch, font, renderer, kamera, input (tidak tahu soal bertani)
world/             tilemap (data + validasi), world_renderer (gambar + depth sorting)
entities/          character (animasi), player, npc
vn/                sistem visual novel: script (parser), runtime (logika), scene (tampilan), library
scenes/            title, play
ui/                toast
assets/            sprites (hasil generate), maps, data, vn (script + karakter)
tools/             gen_assets.py, gen_map.py, snap.py
tests/             pytest
```

## Alur pembuatan konten

| Ingin... | Lakukan |
|---|---|
| Ubah/ganti art | Edit `tools/art/*.py` lalu `python tools/gen_assets.py --preview sheet.png`, atau timpa PNG di `assets/sprites/` dengan art buatan tangan (nama file sama; anchor ada di `meta.json`). |
| Ubah map | `python tools/gen_map.py` (layout + sebaran ber-seed), atau edit `assets/maps/farm.json` langsung. Dimuat dengan validasi: batas objek (`OBJECT_LIMITS` di `config.py`), tabrakan antar objek, spawn. |
| Tambah jenis objek | Tambah sprite di `tools/art/objects.py`, daftarkan di `assets/data/objects.json` (kategori, footprint, blocking). |
| Tambah NPC | Tambah palet di `tools/art/characters.py`, entry `npc` di map, dan script `.vn`. |
| Tambah dialog | Buat `assets/vn/scripts/<nama>.vn`, lalu `game.scenes.push(VNScene("<nama>"))`. |
| Lihat hasil tanpa main | `python tools/snap.py OUT_DIR` (screenshot title, farm, dialog). |

## Format script visual novel (`.vn`)

```text
label start
bg dawn                          # backdrop "bg_dawn" ; "bg none" menghapus
show wira at=center expr=happy   # slot: left | center | right
wira: Halo, {player_name}!       # {var} diambil dari GameState
wira(worried): Hmm...            # ekspresi inline
: Narasi tanpa pembicara.
set met_wira = true              # =, +=, -=
if met_wira goto again           # flag | not flag | n >= 3 | a and b | a or b
menu
* Tanya ladang -> farm
* Hadiah? -> gift if not wira_gift
emit give_item turnip_seed 5     # diteruskan ke EventBus
run skrip_lain [label]
end
```

`vn/runtime.py` murni logika (tanpa grafis/input) sehingga bisa dites dan dipakai presenter lain. Tes memvalidasi semua script: pembicara, potret, dan background harus ada.

## Bertani & siklus hari

- **Kontrol**: WASD jalan, Shift lari, klik / Spasi pakai alat, `1`-`5` atau roda mouse ganti alat, `E` bicara / interaksi, `Tab`/`I` tas, `Esc` jeda. Klik slot hotbar untuk memilih; arahkan mouse ke slot atau bar energi untuk tooltip.
- **Energi**: cangkul/siram/tanam menguras energi (`config.ENERGY_COST`); tidur memulihkan, pingsan tengah malam hanya memulihkan sebagian.
- **UI**: panel 9-slice bertekstur (kayu untuk HUD, kertas untuk dialog) digambar dari sprite `ui_*` (`tools/art/ui.py`, bisa diganti PNG). Animasi memakai `ui/anim.py` (spring, easing, counter).
- **Siklus tanam**: cangkul tanah di dalam kebun berpagar -> tanam benih -> siram -> tidur. Tanaman hanya tumbuh pada malam hari setelah disiram (tomat bisa dipanen berulang). Data tanaman: `assets/data/crops.json`, harga/item: `assets/data/items.json`.
- **Waktu**: 1 hari = 5 menit nyata (`config.DAY_REAL_SECONDS`), 06:00-24:00, langit berubah warna. Lewat tengah malam pemain pingsan dan hari berganti. Tidur lewat pintu rumah (`E`).
- **Toko**: Pak Darto (lapak di alun-alun) menjual benih dan membeli hasil panen lewat event VN `give_item` / `sell_all`.
- **Tema UI**: satu font (Pixelify Sans) dan satu palet di `ui/theme.py`; semua layar memakainya.
- Logika murni ada di `world/farm.py`, `core/clock.py`, `core/items.py` (teruji di `tests/`).

## Roadmap

| Milestone | Isi |
|---|---|
| M5 | Pilih tile dengan mouse, cangkul & siram |
| M6 | Waktu (jam & hari), pertumbuhan tanaman, siang-malam (`u_tint` di shader sudah siap) |
| M7 | Inventory, item, HUD (event `give_item` sudah menyimpan ke `GameState`) |
| M8 | Save/load (`GameState.to_dict/from_dict` sudah ada) |

## Catatan desain

- Dunia digambar pada resolusi art 32x16 per tile dengan zoom integer (tinggi layar // 360), sehingga pixel art tetap tajam. UI memakai ruang virtual setinggi 720 yang diskalakan.
- Satu atlas texture untuk semua sprite dan glyph font: satu draw call per pass.
- Ground di-bake sekali menjadi mesh statis; objek dan karakter diurutkan per frame berdasarkan `gx + gy` posisi kaki.
- Objek dekoratif dibatasi per kategori agar map tetap terkurasi, bukan penuh.

## Minigame panen & Catatan Tani

- Panen tanaman matang membuka minigame (Spasi/klik atau Shift untuk satu tanaman saja):
  - **Lobak**: tahan Spasi/klik untuk menarik, jaga jarum di zona hijau dengan A/D atau mouse.
  - **Wortel**: tekan tepat saat penanda melewati zona tengah (3 tarikan).
  - **Tomat**: petik hanya yang sudah merah.
- **Blok 2x2** dari tanaman matang yang sama dipanen sekaligus dengan satu minigame (lebih sulit); 3 bintang memberi bonus +1 hasil.
- Hasil 1-3 bintang (tidak ada gagal). Bintang menentukan harga jual (x1, x1.25, x1.5) dan pesan sebab-akibat edukatif.
- **Ahli**: 3 kali bintang 3 beruntun per tanaman membuat panen otomatis. Tahan Ctrl untuk tetap bermain, atau ubah di menu Jeda ("Minigame: selalu main").
- **Catatan Tani** (menu Jeda): fakta bertani terbuka saat bermain. Data di `assets/data/facts.json`; logika minigame murni di `minigames/logic.py`.

## Dunia tanpa batas, misi, utang, dan save

- **Dunia chunk** (`world/chunks.py`): peta awal adalah "jangkar". Di luarnya dunia dibangkitkan per chunk 16x16 dari seed
  (`generate_chunk`), jadi dunia yang sama selalu identik dan tidak punya tepi. Biome: padang, hutan, telaga, bukit berbatu,
  dan lahan terbuka (petak kebun tambahan). Setiap chunk punya batas objek sendiri dan jalur tengah yang selalu bisa dilalui.
- **Kemunculan wilayah**: chunk tersembunyi muncul saat pemain mendekat; petak naik dari bawah layar ke atas
  (`WorldRenderer._draw_revealing`). Wilayah dikunci per "cincin" jarak dari desa; misi membukanya (`reward.rings`).
- **Misi** (`assets/data/quests.json`, `core/quests.py`): data murni. Tambah misi = tambah satu entri. Tipe tujuan:
  `action`, `harvest`, `earn`, `discover`, `paid_total`. Papan desa dan tombol **Q** membuka layar Misi & Utang.
- **Utang** (`core/debt.py`): 6.000 keping ke Pak Rentenir, bunga per musim, cicilan minimal 500 per musim. Telat membayar
  berarti denda dan bunga naik (ada batas atas, tidak ada game over). Penagih datang di awal musim (`penagih.vn`).
- **Save** (`core/save.py`): satu slot JSON di `%APPDATA%/TANDUR/slot1.json`, ditulis atomik dengan cadangan `.bak`.
  Autosave saat tidur dan saat keluar; menu Jeda punya "Simpan permainan". Yang disimpan: state, jam, ladang, chunk yang
  sudah ditemukan, posisi pemain. Dunia lainnya dibangkitkan ulang dari seed. Set `TANDUR_SAVE_DIR` untuk memindahkan lokasi.
