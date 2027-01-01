# TANDUR - Where the Seasons Begin

Game farming isometrik bergaya pixel art untuk anak usia 11-14 tahun, ditulis dengan **Python 3.11 + GLFW + PyOpenGL
(OpenGL 3.3 core) + NumPy + Pillow**. Pemain mewarisi ladang dan utang 6.000 keping, lalu bertani, menjelajah lembah yang
terus meluas, mengungkap kisah bibinya, dan bertahan melewati kemarau sampai Festival Panen.

Semua grafis digambar sendiri lewat OpenGL: tanpa engine game, tanpa library sprite. Bahkan seluruh sprite dibangkitkan
dari kode (`tools/art/`).

## Menjalankan

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py            # main
python -m pytest -q       # tes
```

## Paket untuk pemain

Di macOS, unduh `Tandur-macOS-arm64.dmg` (Apple Silicon, M1/M2/M3/...) atau `Tandur-macOS-x86_64.dmg` (Mac Intel)
dari [GitHub Releases](https://github.com/dwifauzan/Tandur-Grafika-Computer-/releases/latest), buka DMG, lalu tarik
`Tandur.app` ke Applications. Pemain tidak perlu memasang Python. Karena aplikasi ini belum ditandatangani dengan
Developer ID dan dinotarisasi Apple, macOS mungkin meminta pembuka pertama memilih
**System Settings → Privacy & Security → Open Anyway**. Untuk membuat DMG sendiri, jalankan `python tools/build.py`
di Mac setelah memasang `requirements-build.txt`; hasilnya ada di `dist/`.

Di Windows, unduh `Tandur-Setup-Windows-x64.exe` dari [GitHub Releases](https://github.com/dwifauzan/Tandur-Grafika-Computer-/releases/latest), lalu jalankan installer. Installer membuat shortcut Start Menu dan menyediakan uninstaller. Tidak perlu memasang Python atau mengekstrak ZIP.

**Kalau Windows menampilkan "Windows protected your PC"**: itu SmartScreen, bukan tanda virus. Peringatan ini muncul untuk
aplikasi baru yang belum punya reputasi di Microsoft. Pastikan berkasnya berasal dari halaman Releases di atas, cocokkan
checksum-nya bila perlu (`Get-FileHash Tandur-Setup-Windows-x64.exe` di PowerShell, bandingkan dengan `sha256` di
halaman Releases), lalu pilih **More info → Run anyway**. Jangan mematikan Windows Security.

Pengaturan installer tidak bisa menghilangkan peringatan itu. Yang sudah dilakukan: identitas penerbit, versi, dan ikon di
`Tandur.exe` serta installer, tanpa pemadatan executable (UPX) yang sering memicu alarm palsu, dan tanpa hak
administrator. Langkah berikutnya butuh keputusan pemilik proyek: menerbitkan di Microsoft Store (tanpa peringatan) atau
menandatangani dengan sertifikat code signing (nama penerbit terverifikasi, peringatan hilang setelah reputasi terkumpul).
Lihat [penjelasan Microsoft](https://learn.microsoft.com/windows/apps/package-and-deploy/smartscreen-reputation).

**Memperbarui game**: cukup pasang sekali. Mulai versi yang memuat fitur ini, layar judul mengecek GitHub Releases saat
dibuka dan menampilkan tombol **Perbarui ke vX.Y.Z** bila ada versi baru. Di Windows satu klik mengunduh installer,
mencocokkan checksum SHA-256-nya, memasangnya di tempat yang sama, lalu membuka game lagi. Di macOS sama: `Tandur.app`
diganti di tempatnya. Kalau macOS tidak mengizinkan (misalnya game dibuka langsung dari DMG), dan di Linux, tombol itu
membuka halaman unduhan. Pemain boleh menunda dan tetap memakai versi lamanya. Save tidak tersentuh. Game yang dijalankan dari source tidak pernah mengecek pembaruan
(`core/update.py`).

Untuk membuat paket portable di Windows atau Linux, jalankan perintah yang sama pada komputer dengan sistem operasi tersebut.
Hasilnya ZIP Windows atau TAR.GZ Linux di `dist/`; ekstrak lalu jalankan `Tandur.exe` atau `Tandur`.
PyInstaller membuat executable untuk sistem operasi tempat build dijalankan.

```text
python -m pip install -r requirements-build.txt
python tools/build.py
```

Untuk merilis versi baru ke GitHub Releases, commit semua perubahan lalu jalankan (ganti nomor versinya):

```text
python tools/release.py 0.3.0
```

Skrip ini mendorong `main`, membuat tag `v0.3.0`, lalu GitHub Actions membuat installer Windows dan macOS
(sekitar 10 menit) dan menaruhnya di halaman Releases. Rilis terbit asalkan build Windows berhasil. Kalau build Mac
gagal atau tidak kebagian mesin, buka run-nya di tab Actions lalu pilih **Re-run failed jobs**: installer yang kurang
ditambahkan ke rilis yang sama. Tambahkan `--dry-run` untuk mengecek tanpa mendorong apa pun.

## Kontrol

| Tombol | Fungsi |
|---|---|
| `WASD` / panah, `Shift` | Jalan, lari. Tangga batu dinaiki secara diagonal (misal `W`+`D`). |
| Klik / `Spasi` | Pakai alat pada petak (cangkul, siram, tanam, panen, pancing) |
| `1`-`6`, klik slot | Ganti alat |
| Roda mouse, `+` / `-` | Perbesar / perkecil tampilan (tersimpan di save) |
| `E` | Bicara, periksa, duduk di bangku atau dekat api unggun, elus kucing dan anjing, tangkap ayam lepas |
| `F` | Beri kado ke warga di dekatmu |
| `G` (atau `Tab` / `I`) | Tas |
| `Q` | Misi & Utang |
| `C` | Catatan Tani |
| `F5` | Simpan |
| `Esc` | Jeda (Lanjutkan, volume musik dan efek suara, mode minigame, Simpan & ke judul) |
| `A` / `D` saat Musik / Efek suara dipilih di menu jeda | Atur volume 0-100%; klik / Enter menambah 10% |
| `Ctrl` | Percepat dialog; tahan saat panen untuk tetap main minigame |

Untuk memancing, pilih pancing (`6`), klik air dalam jangkauan atau arahkan badan ke air dan tekan `Spasi`. Tunggu tanda ikan menggigit, lalu tekan `Spasi` atau klik lagi dalam 2,5 detik. Tokohmu akan mengangkat hasil tangkapannya tinggi-tinggi. Ikan nila, mas, dan lele masuk ke tas dan bisa dijual ke Bu Naya di tepi sungai dekat jembatan.

---

## Grafika komputer: bagaimana OpenGL dipakai

Bagian ini menjelaskan konsep grafika komputer yang diterapkan dan di file mana.

### 1. Konteks dan pipeline

- `core/game.py` membuat jendela GLFW dengan **OpenGL 3.3 Core Profile** (`CONTEXT_VERSION 3.3`, `OPENGL_CORE_PROFILE`).
  Core profile berarti tidak ada fixed-function pipeline: semua transformasi, pewarnaan, dan pencahayaan dikerjakan oleh
  shader yang kita tulis sendiri.
- `engine/renderer.py` mengatur `glViewport` saat jendela berubah ukuran, mengaktifkan **alpha blending**
  (`glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)`), membersihkan framebuffer dengan `glClear`, dan mengirim uniform.
- Alur satu frame:

```text
CPU (Python)                                  GPU
-----------------------------------------    -----------------------------------------------
logika game (60 Hz fixed timestep)
susun quad sprite -> array NumPy float32  ->  VBO (glBufferSubData)
set uniform: kamera, zoom, tint, lampu    ->  vertex shader: world -> NDC
glDrawArrays(GL_TRIANGLES)                ->  rasterisasi -> fragment shader: tekstur x cahaya
                                              blending ke framebuffer -> glfwSwapBuffers
```

### 2. Geometri: VAO, VBO, dan sprite batching (`engine/batch.py`)

- Setiap sprite adalah **quad = 2 segitiga = 6 vertex**. Format vertex: `x, y, u, v, r, g, b, a` (8 float, stride 32 byte),
  dideskripsikan dengan `glVertexAttribPointer` pada atribut 0 (posisi), 1 (koordinat tekstur), dan 2 (warna).
- **SpriteBatch** menulis ribuan quad ke satu array NumPy, lalu mengunggahnya sekaligus dengan `glBufferSubData` ke VBO
  `GL_DYNAMIC_DRAW` dan menggambar dengan **satu** `glDrawArrays`. Sedikit draw call berarti cepat, karena overhead
  Python per panggilan GL itu mahal.
- **StaticMesh**: tanah setiap chunk 16x16 di-*bake* sekali menjadi VBO `GL_STATIC_DRAW` (`batch.freeze()`). Tiap frame
  cukup `glBindVertexArray` lalu `glDrawArrays`, tanpa mengirim ulang ratusan petak.

### 3. Texture mapping dan atlas (`engine/atlas.py`, `engine/font.py`)

- Semua sprite (lebih dari 400) dan semua glyph font di-*pack* ke **satu texture atlas** (`glTexImage2D`, `GL_RGBA`).
  Setiap sprite tahu koordinat UV-nya (`u0, v0, u1, v1`). Satu texture berarti tidak ada pergantian texture di tengah frame.
- Filter **`GL_NEAREST`** (bukan linear) agar pixel art tetap tajam saat diperbesar; `GL_CLAMP_TO_EDGE` mencegah
  bocoran warna dari sprite tetangga.
- Font Pixelify Sans dirasterisasi oleh Pillow tanpa anti-aliasing ke atlas yang sama. Glyph angka 5 digambar ulang
  agar tidak tertukar dengan huruf S.
- **Flip horizontal** karakter (menghadap kiri) dilakukan dengan menukar `u0` dan `u1`, tanpa sprite tambahan.

### 4. Transformasi dan proyeksi

- **Proyeksi isometrik 2:1** (`engine/iso.py`). Petak grid `(gx, gy)` dipetakan ke koordinat dunia:

```text
wx = (gx - gy) * TILE_W / 2        TILE_W = 32
wy = (gx + gy) * TILE_H / 2        TILE_H = 16
```

  Inversnya (`world_to_grid`) dipakai untuk mengubah posisi mouse menjadi petak yang diklik (*picking*).
- **Ketinggian**: tanah di bukit dinaikkan sebesar `level x 16` piksel pada sumbu layar (`LEVEL_PX`), lalu
  dinding tebing digambar di sisi depan. Ini proyeksi isometrik untuk koordinat z.
- **Vertex shader** (`engine/shader.py`) mentransformasi dunia ke *Normalized Device Coordinates*:

```glsl
vec2 p = (a_position - u_camera) * u_zoom / (u_screen * 0.5);   // translasi kamera, skala zoom
gl_Position = vec4(p.x, -p.y, 0.0, 1.0);                          // sumbu y dibalik (layar ke OpenGL)
```

- Dua "view" memakai shader yang sama dengan uniform berbeda: **world view** (zoom bilangan bulat = tinggi framebuffer
  // 360, ditambah langkah zoom pemain, agar setiap piksel art menjadi kotak piksel layar yang sama besar) dan **UI view** (ruang virtual setinggi 720
  yang diskalakan).
- **Shear per-vertex (goyangan angin)**: `SpriteBatch.quad(..., shear=dx)` menggeser hanya dua vertex atas sebuah quad,
  sehingga pangkal pohon tetap menancap dan pucuknya condong. Besarnya adalah gelombang berjalan
  `0.7 sin(1.3t + fase) + 0.3 sin(2.9t + 1.7 fase)` dengan fase dari posisi petak, jadi hembusan terlihat menyapu
  ladang. Pohon, bambu, rumput, bunga, dan tanaman ikut bergoyang; hari berangin memperbesar amplitudonya.
- **Kamera** (`engine/camera.py`) mengikuti pemain dengan *exponential smoothing* yang tidak bergantung frame rate:
  `t = 1 - e^(-k*dt)`. Posisinya dibulatkan ke piksel art agar gambar tidak bergetar (*shimmering*).

### 5. Visibilitas: painter's algorithm dan culling

- OpenGL dipakai tanpa depth buffer; urutan gambar menentukan siapa di depan (**painter's algorithm**).
  Objek, karakter, tanaman, dan blok bukit diurutkan per frame dengan kunci `gx + gy` (posisi kaki), sehingga pohon di
  depan menutupi pemain dan pemain di atas bukit menutupi tebing di belakangnya (`world/world_renderer.py`).
- **Frustum culling 2D**: chunk dan sprite di luar layar tidak dimasukkan ke batch sama sekali.

### 6. Pencahayaan (lighting)

Pencahayaan dihitung **per piksel di fragment shader** dengan model *ambient + point light*:

```glsl
vec3 light = u_tint.rgb;                              // cahaya ambient (langit)
for (int i = 0; i < u_light_count; ++i) {
    vec2  d = (p - u_lights[i].xy) * vec2(1.0, 2.0);  // jarak "isometrik": genangan cahaya berbentuk elips datar
    float f = clamp(1.0 - length(d) / radius, 0.0, 1.0);
    f = f * f;                                        // falloff kuadratik
    f = floor(f * 6.0 + 0.5) / 6.0;                   // dikuantisasi jadi 6 pita: shading bergaya pixel art
    light += color_i * intensity_i * f;               // cahaya aditif, bisa berwarna
}
FragColor = vec4(texel.rgb * min(light, vec3(1.35)), texel.a);
```

- **Ambient** (`u_tint`): warna langit dari keyframe jam yang diinterpolasi linear (fajar merah muda, siang putih, golden
  hour jingga, senja ungu, malam biru) dikalikan dengan warna musim dan cuaca (`core/clock.py`, `world/atmosphere.py`).
  Hujan membuat dunia lebih kelabu, kemarau lebih kuning.
- **Point light**: hingga 24 lampu dikirim sebagai **array uniform** (`glUniform4fv` untuk posisi/radius/intensitas,
  `glUniform3fv` untuk warna). Sumbernya jendela rumah, lapak, kincir, sumur (biru dingin), lentera Sekar, dan lentera
  yang dibawa pemain. CPU hanya mengirim lampu yang terdekat dengan kamera.
- Intensitas lampu naik saat malam dan sedikit berkedip (`sin`) seperti api. Lentera Sekar baru menyala di Babak 4.
- Posisi fragmen di-*snap* ke grid piksel art (`floor(v_world)`) sehingga lingkaran cahaya juga berpiksel.
- Di atasnya digambar **halo** (sprite lingkaran ber-*dither*) yang tidak terkena gelapnya malam, memberi kesan *glow*.
- Tanah di bukit sedikit lebih terang per level ("lebih dekat ke matahari"); sisi tebing kiri lebih terang dari kanan
  karena arah cahaya (shading dipanggang di sprite).

### 7. Warna, transparansi, dan efek layar

- **Alpha blending** untuk fade, bayangan awan, kabut, dan partikel; fragmen dengan alpha nyaris 0 di-`discard`.
- **Bayangan awan**: sprite gumpalan gelap semi-transparan yang bergerak di atas dunia dan berulang (*wrap*) di sekitar
  kamera.
- Partikel (`engine/particles.py`) dengan integrasi Euler sederhana (kecepatan, gravitasi, redaman): debu cangkul,
  percikan air, cipratan air terjun, kilau panen. Partikel musiman: kelopak (Semi), serbuk sari (Panas), daun (Gugur),
  salju (Dingin), hujan, debu kemarau, konfeti festival.
- **Ordered dithering** (matriks Bayer 4x4) di generator art untuk gradien langit, latar sepia kenangan, dan halo,
  sehingga gradien tetap terlihat pixel art.

### 8. Animasi

- *Fixed timestep* 60 Hz: logika maju dengan `dt` tetap, render secepat mungkin (`core/game.py`).
- Animasi sprite berbasis frame (jalan 9 fps, idle, air 4 frame, air terjun 7 fps). Objek peta juga bisa beranimasi
  lewat `frames` dan `fps` di `objects.json`: baling-baling kincir (4 frame, lebih cepat saat berangin), api unggun,
  umbul-umbul. Lampu jalan berganti sprite menyala (`lit`) saat malam dan menjadi *point light* di shader.
- **Gerak prosedural**: kupu-kupu mengikuti kurva Lissajous, burung terbang dengan lintasan parabola
  (`sin(pi p)` untuk tinggi, *smoothstep* untuk posisi) sementara bayangannya tetap di tanah, bebek dan teratai
  mengapung naik turun, asap cerobong adalah partikel tanpa gravitasi yang membesar sambil memudar.
- **Kemunculan wilayah**: setiap petak chunk baru naik dari bawah layar dengan *easing* (`ease_out_cubic`) dan
  penundaan berdasarkan `lx + ly`, sehingga sapuan bergerak dari bawah ke atas. Objek menyusul dengan `ease_out_back`
  (sedikit memantul).
- UI memakai *spring* dan *easing* (`ui/anim.py`).

### 9. Readback framebuffer

`Game.screenshot()` membaca framebuffer dengan `glReadPixels`, membalik baris (OpenGL menyimpan dari bawah ke atas),
lalu menyimpannya sebagai PNG. Ini dipakai oleh skrip uji visual tanpa jendela (`Game(visible=False)`).

### Peta konsep ke kode

| Konsep grafika komputer | Implementasi |
|---|---|
| Pipeline terprogram, shader GLSL | `engine/shader.py` (vertex + fragment 330 core) |
| Buffer object (VAO/VBO) | `engine/batch.py` (`SpriteBatch`, `StaticMesh`) |
| Transformasi 2D (translasi, skala) | vertex shader, `engine/camera.py` |
| Proyeksi (isometrik) dan picking | `engine/iso.py`, `PlayScene._mouse_to_tile` |
| Texture mapping, atlas, filtering | `engine/atlas.py`, `engine/font.py` |
| Visibilitas (painter's algorithm), culling | `world/world_renderer.py` |
| Pencahayaan ambient + point light | fragment shader, `engine/renderer.py`, `PlayScene._lights` |
| Interpolasi warna (siang-malam) | `core/clock.py` (`tint`) |
| Blending dan transparansi | `engine/renderer.py`, `world/atmosphere.py` |
| Animasi, easing, partikel | `world/world_renderer.py`, `ui/anim.py`, `engine/particles.py` |
| Transformasi shear per-vertex (angin) | `engine/batch.py` (`shear`), `WorldRenderer._sway` |
| Gerak prosedural (kurva, lintasan) | `entities/critter.py` |
| Pencarian jalur di grid (BFS) | `world/pathfind.py`, `entities/npc.py` |
| Rasterisasi font | `engine/font.py` |
| Grafika prosedural (pixel art dari kode) | `tools/art/*.py` |

---

## Alur permainan

Cerita dibagi menjadi enam babak (`core/story.py`). Setiap babak mengubah dunia secara terlihat, tidak hanya membuka
misi.

| Babak | Kapan | Dunia | Pelajaran |
|---|---|---|---|
| Prolog: Kedatangan | hari 1 | kabut, ladang terbengkalai | mengenal tanah |
| 1. Bertahan | setelah mencangkul | kabut menipis | menanam, menjual, untung = harga - modal |
| 2. Akar | cicilan pertama | bukit dan air terjun terbuka, benda tua menyimpan kenangan | bunga, utang produktif |
| 3. Kemarau | awal musim setelah 1.500 terbayar (paling lambat 3 musim) | tanpa hujan, sungai dan air terjun kering, langit menguning | menabung, kelangkaan menaikkan harga |
| 4. Lentera | setelah satu musim kemarau | hujan kembali, lentera Sekar menyala | menjual langsung tanpa perantara |
| Epilog: Festival Panen | utang lunas | lentera di seluruh lembah | kebebasan finansial |

### Kisah utama: selalu ada satu tujuan

Babak mengatur suasana dunia; **kisah utama** (`core/storyline.py`, `assets/data/story.json`) mengatur apa yang harus
dikerjakan. Kisah adalah rantai 29 *beat*. Hanya satu beat aktif pada satu waktu, teksnya tampil di kiri atas dengan
bintang, dan **kompas cerita** menunjuk sasarannya: tanda seru emas di atas orang atau tempat tujuan, atau panah di
tepi layar beserta jaraknya bila sasaran di luar layar. Di luar itu pemain tetap bebas bertani dan menjelajah.

| Babak | Beat penting |
|---|---|
| Prolog | Bertemu Kakek Wira (dapat benih), mencangkul, mengambil benih di lapak, panen pertama |
| 1. Bertahan | **Hari peristiwa**: ayam Kakek Wira lepas, kejar dan tangkap tiga ekor. Menjual, menghadapi Pak Rentenir, cicilan pertama |
| 2. Akar | Mira menemukan sobekan buku Sekar yang menyebut "H.". Mencari tiga jejak Sekar. **Hari peristiwa**: mimpi tentang sumur, lalu pengakuan Kakek Wira. Naik ke bukit dan melihat sungai menyusut |
| 3. Kemarau | **Rapat desa**: berbagi sumur atau menyimpannya (pilihan permanen). Dapur umum Bu Lastri. Bertahan sampai hujan |
| 4. Lentera | Surat Sekar di lentera air terjun. Rahasia Pak Rentenir dan Mira terbuka. Melunasi utang |
| Epilog | Festival Panen dan kepulangan Sekar |
| Buku kedua: Koperasi Lentera (setelah festival) | Sekar mengajak mendirikan koperasi. Harun menebus kegagalan koperasi lama, Pak Darto menjadi pengangkut (pilihan permanen: bagi hasil +10% atau 500 keping tunai), pesanan pertama kota, Kakek Wira dan Sekar berdamai, patungan embung Bu Sari, **hari peristiwa** keberangkatan gerobak, dan lima benih untuk Bayu |

- Jenis beat: `talk` (dialog khusus menggantikan obrolan biasa), `at` (adegan mulai saat tiba di suatu tempat),
  menunggu misi, bendera, atau babak; `morning` menjadikannya hari peristiwa yang dimulai saat bangun tidur.
- **Pilihan berakibat**: berbagi sumur saat kemarau membuat menyiram makin berat (+1 energi) tetapi Pak Darto memberi
  harga sahabat (+10%) untuk seterusnya, dan disebut di epilog.

- **Sekar pulang**: warga dengan `min_act` di `tools/gen_map.py` baru muncul saat babak itu tiba.
- **Empat akhir** bergantung pada cara bermain: *Penjaga Kenangan* (menemukan kelima kenangan Sekar), *Petani yang Gigih*
  (dua kali atau lebih menunggak), *Si Teliti* (lunas dalam 6 musim), atau *Tangan yang Tekun*.
- **Kenangan Sekar**: sejak Babak 2, memeriksa sumur, kincir, orang-orangan sawah, pohon raksasa di hutan, dan lentera
  di air terjun memutar kilas balik berlatar sepia.
- **Duduk sejenak**: bangku di alun-alun, tepi kolam teratai, api unggun, puncak bukit, dan air terjun. HUD menghilang, muncul bilah hitam sinematik, waktu
  berjalan 8x lebih cepat (cocok menonton matahari terbenam), dan muncul satu pikiran tokoh sesuai babak.
- **Cuaca** (`world/atmosphere.py`), ditentukan dari seed dan hari sehingga tidak perlu disimpan: cerah, hujan (menyiram
  semua petak otomatis), berangin, berkabut, salju. Saat kemarau tidak pernah hujan, menyiram butuh energi +1, dan hasil
  panen terjual 25% lebih mahal.

## Dunia

- **Desa Sekar yang hidup** (`tools/gen_map.py`): mata air di utara mengalir menjadi sungai kecil ke kolam teratai
  (ada jembatan papan), alun-alun berbatu dengan lampu jalan dan umbul-umbul, lumbung merah, kandang ayam dan kambing,
  kebun buah dengan kotak lebah, sawah berpematang, gubuk, kolam besar dengan perahu, dan api unggun di tepi hutan.
- **Warga punya jadwal** (`entities/npc.py`): para warga berjalan ke tempat berbeda sepanjang hari (Kakek Wira
  menengok kebunmu siang hari, Bu Lastri mengambil air ke sumur, Bayu berlarian ke mana-mana). Jalurnya dicari dengan
  BFS di grid (`world/pathfind.py`); mereka berhenti kalau kamu mendekat untuk bicara.
- **Hewan** (`entities/critter.py`): ayam yang menyingkir kalau kamu berlari, burung yang terbang saat didekati, bebek
  di air, kambing, kupu-kupu di siang hari, kucing Jahe, dan anjing Si Belang yang mengikutimu setelah dielus.
- **Detail kecil**: asap cerobong saat jam masak, percikan api unggun, pohon dan rumput bergoyang, lampu menyala malam.
- **Dunia chunk tanpa batas** (`world/chunks.py`): peta desa adalah jangkar. Di luarnya dunia dibangkitkan per chunk 16x16
  dari seed, dengan koordinat negatif pun didukung. Chunk muncul naik dari bawah ke atas saat pemain mendekat.
  Wilayah dikunci per cincin jarak dan dibuka oleh misi.
- **Biome**: padang (lingkaran batu kalender, kemah pengembara, sakura dan maple), hutan (pohon raksasa berongga,
  jamur, pakis, batang tumbang), telaga (alang-alang, teratai, bebek, kelapa), **bukit batu**
  (dua tingkat, dinding tebing, tangga zig-zag, bangku di puncak), **air terjun lentera** (aliran di teras, jatuh dua
  tingkat ke kolam, jembatan papan), dan lahan terbuka untuk kebun tambahan.
- **Ketinggian**: setiap petak punya level 0-2. Naik dan turun hanya lewat tangga (`ChunkWorld.passable`); karakter
  digambar terangkat sesuai level; tidak bisa berbicara atau memeriksa sesuatu menembus tebing.

## Ekonomi dan misi

- **Utang** (`core/debt.py`): 6.000 keping, cicilan minimal 300 per musim (1 musim = 10 hari, 1 hari = 4 menit nyata).
  Musim pertama adalah masa tenggang (tanpa bunga). Setelah itu bunga 5% per musim atas sisa utang; menunggak berarti
  denda 10% dan bunga naik 1% (maksimal 9%). Tidak ada game over. Keseimbangan diuji dengan simulasi pemain.
- **Kedekatan dengan warga**: tiap warga punya satu kado kesukaan sendiri yang menggambarkan pekerjaan atau masa lalunya
  (`loved_by` di `items.json`), misalnya bijih besi untuk Pak Bara. Kado tergeletak di wilayah yang cocok (`found_in`),
  tumbuh lagi setelah 5 hari, dan sebagian didapat dari misi. Arahkan mouse ke kado di tas untuk melihat pemilik dan
  tempatnya. Dekati warga lalu tekan `F` untuk memberi: kado kesukaannya bernilai 2 hati, kado lain 1 hati.
  Daftar lengkapnya ada di [docs/kado-warga.md](docs/kado-warga.md). Hati tampil di sebelah nama
  saat berbicara; pada 5 hati warga itu menjadi sahabat dan memberi hadiah balasan. Dialognya ada di `gift.vn`.
- **Misi** (`assets/data/quests.json`, `core/quests.py`): data murni, tambah misi = tambah entri. Tipe tujuan:
  `action`, `harvest`, `earn`, `discover`, `memory`, `sit`, `paid_total`. Field `min_act` menunda misi sampai babak
  tertentu. Setiap misi selesai membuka satu pelajaran bertani atau keuangan.
- **Minigame panen**: lobak (tarik dan jaga tegangan), wortel (ritme), tomat (petik yang merah). Hasil 1-3 bintang
  menentukan harga. Blok 2x2 dipanen sekaligus dengan bonus; tiga kali bintang 3 berturut-turut membuat panen otomatis.
- **Tingkatkan alat** (Pak Bara, pandai besi di antara alun-alun dan lumbung): cangkul, penyiram, dan pancing naik ke
  Baja (350 keping) lalu Emas (900 keping). Cangkul dan penyiram mengerjakan 2x2 lalu 3x3 petak dengan energi yang sama;
  pancing membuat ikan lebih cepat menggigit dan waktu menariknya lebih lama. Harga ada di `TOOL_UPGRADE_COST` (`config.py`).
- **Panen raksasa**: setiap benih punya peluang 10% tumbuh dua kali lebih besar. Hasilnya dijual dengan harga 2×
  pada kualitas bintang yang sama. Energi maksimum 200, pulih saat tidur.
- **Save** (`core/save.py`): satu slot JSON di `%APPDATA%/TANDUR/slot1.json`, ditulis atomik dengan cadangan `.bak`.
  Autosave saat tidur dan keluar, manual dengan `F5`. `TANDUR_SAVE_DIR` memindahkan lokasinya.
- **Musik** (`core/audio.py`): instrumental orisinal 40 detik diputar berulang selama bermain. Volume di menu jeda
  tersimpan bersama progres permainan. `python tools/gen_music.py` membuat ulang `assets/audio/valley.wav`.
- **Efek suara** (`core/audio.py`, kelas `Sfx`): mencangkul, menyiram, menanam, panen, memancing, menjual, menempa alat,
  misi selesai, tidur, tombol, langkah kaki pemain dan warga (tanah, batu, kayu; jalan dan lari; pas saat kaki menapak), dan lainnya. Semua dibuat dari kode oleh `python tools/gen_sfx.py` ke `assets/audio/sfx/`.
  Menambah suara = satu entri di `effects()` lalu panggil `game.sfx.play("nama")`.

## Struktur

```text
main.py            entry point
config.py          konstanta (ukuran tile, kecepatan, energi, durasi hari)
core/              Game (loop), SceneStack, GameState, EventBus, audio, clock, debt, quests, story (babak),
                   storyline (kisah utama), save, update (pembaruan dalam game)
engine/            renderer, shader, batch (VAO/VBO), atlas, font, kamera, input, partikel, iso
world/             chunks (dunia + ketinggian), world_renderer, atmosphere (cuaca, awan, lampu), farm, tilemap,
                   pathfind
entities/          character, player, npc (jadwal), critter (ayam, burung, bebek, kupu-kupu, kambing, kucing, anjing)
minigames/         logika minigame (murni, teruji)
vn/                visual novel: parser, runtime, scene
scenes/            title, play, pause, quests, journal, minigame, sit
ui/                theme, hud, toast, tracker, widgets, anim
assets/            sprites (hasil generate), audio (musik, efek suara), maps, data (crops, items, quests, facts), vn (script + karakter)
tools/             gen_assets.py, gen_map.py, gen_music.py, gen_sfx.py, snap.py, art/ (generator pixel art)
tests/             pytest
```

## Membuat konten

| Ingin... | Lakukan |
|---|---|
| Ubah art | Edit `tools/art/*.py` lalu `python tools/gen_assets.py --preview sheet.png`, atau timpa PNG di `assets/sprites/` (nama sama; anchor di `meta.json`). |
| Ubah ikon game | `app_icon()` di `tools/art/backgrounds.py`, lalu `python tools/gen_assets.py`. Ikon `.exe`, `.app`, dan installer ikut berubah saat `tools/build.py` dijalankan; ukuran 16 px memakai `icon_turnip`. |
| Ubah peta desa | `python tools/gen_map.py`, atau edit `assets/maps/farm.json`. |
| Tambah objek | Sprite di `tools/art/` (properti desa ada di `village.py`), daftar di `assets/data/objects.json` (`frames`/`fps` untuk animasi, `sway` untuk goyangan angin, `lit` untuk sprite malam). Tambah sumber cahaya di `LIGHT_SOURCES` (`scenes/play.py`). |
| Tambah misi | Satu entri di `assets/data/quests.json`. |
| Tambah langkah cerita | Satu beat di `assets/data/story.json` (format di `core/storyline.py`) dan script `.vn`-nya. |
| Tambah warga | Palet di `tools/art/characters.py`, entri di `assets/vn/characters.json`, lalu NPC dengan `schedule` (dan `min_act` bila baru muncul di babak tertentu) di `tools/gen_map.py`. |
| Tambah hewan | Kelas di `entities/critter.py`, lalu entri `{"type": "critter", "kind": ...}` di peta. |
| Tambah dialog | `assets/vn/scripts/<nama>.vn`. |
| Screenshot tanpa main | `python tools/snap.py OUT_DIR` |

### Format script visual novel (`.vn`)

```text
label start
bg dawn                          # backdrop "bg_dawn"; "bg none" menghapus
show wira at=center expr=happy   # slot: left | center | right
wira: Halo, {player_name}!       # {var} diambil dari GameState
wira(worried): Hmm...            # ekspresi inline
: Narasi tanpa pembicara.
set met_wira = true              # =, +=, -=
if act >= 2 and not mem_well goto memory    # flag | not | == != >= <= > < | and | or
menu
* Tanya ladang -> farm
* Hadiah? -> gift if not wira_gift
emit give_item turnip_seed 5     # diteruskan ke EventBus
end
```

## Catatan desain

- Logika murni (bertani, utang, misi, cerita, cuaca, generator dunia, minigame, parser VN) tidak menyentuh OpenGL,
  sehingga semuanya diuji dengan pytest tanpa jendela.
- Dunia yang dibangkitkan bersifat deterministik dari seed; yang disimpan hanya perubahan pemain.
- Objek dekoratif dibatasi per kategori dan per chunk agar dunia tetap terkurasi, bukan penuh.
