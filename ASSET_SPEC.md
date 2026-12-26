# Spesifikasi Aset & Metrik Dunia — GAME 2 (*HD-2D Forest Prototype*)

Dokumen ini mencatat metrik aktual dunia 3D, dimensi visual `Sprite3D`, ukuran *collider*, spesifikasi audio aktif, serta panduan penggantian (*hot-swap*) aset agar aset pixel-art atau audio kustom dapat langsung dipasang tanpa *clipping*, tenggelam, atau merusak *hurtbox*.

---

## 1. Standar Rendering & Import HD-2D (Wajib Dipertahankan)

| Parameter | Nilai Standar | Catatan |
|---|---|---|
| Filter Tekstur Canvas/Material | `TEXTURE_FILTER_NEAREST` (`0`) | Tajam tanpa blur linear |
| Alpha Transparency (`Sprite3D`) | `ALPHA_CUT_DISCARD` (`1`) | Tepi piksel bersih untuk bayangan |
| Billboard (`Player`, `Enemy`, `Pickup`) | `BILLBOARD_FIXED_Y` (`2`) | Tetap tegak lurus kamera 360° |
| Rumput `MultiMeshInstance3D` | `cast_shadow = OFF` (`0`) | Mencegah garis bayangan belang saat `Malam` |
| PNG Import Preset | `compress/mode = 0` (Lossless), `mipmaps/generate = false` | Mencegah artefak kompresi VRAM & *bleeding* tepi |
| Kaki Karakter & Musuh | Garis bawah kanvas tepat di `y = 0` dunia (`offset.y = height * 0.5`) | Diatur otomatis di skrip |

---

## 2. Metrik Entitas (`Player`, `Musuh`, `Senjata`, `Pickup`)

### A. Karakter Utama (`res://entities/player/Player.tscn` & `Player.gd`)
- **Tekstur Aktif:** `res://assets/sprites/player/player_sheet.png` (`768x240` px, `16 kolom × 5 baris`, sel **`48x48` px**, *selective tinted outline*).
  - Baris `0–4`: `Depan (S)`, `Serong Depan (SE / SW flip_h)`, `Samping (E / W flip_h)`, `Serong Belakang (NE / NW flip_h)`, `Belakang (N)`.
  - Kolom `0–3`: `Idle` (4 frame napas lembut + ayunan syal/rambut, `~5.5 FPS`).
  - Kolom `4–11`: `Run` (8 frame: `Contact L`, `Down L`, `Passing L`, `Push-off L`, `Contact R`, `Down R`, `Passing R`, `Push-off R` dengan *follow-through* 1 frame, `12.5 FPS` *base*).
  - Kolom `12–15`: `Dodge / Slide` (4 frame: `lunge`, `mid-slide`, `skid`, `recovery`).
  - Tinggi karakter di kanvas ~`34 px` dengan telapak sepatu bot menyentuh baris terbawah `y = 47` pada semua frame ground (`Idle`, `Contact`, `Down`, `Passing`, dan `Dodge 12/14/15`). Preview `4×` tersedia di `res://assets/sprites/player/player_sheet_preview.png`.
- **Visual `Sprite3D`:**
  - `pixel_size`: `0.046` (auto-fit `0.046 * (48.0 / frame_h)` pada `_apply_asset_hooks()`)
  - `offset`: `Vector2(0, 24)` (`frame_h * 0.5`), node `position.y = 0.0` → telapak bot menapak tepat di tanah `y = 0.0`
  - Dimensi di dunia: tinggi karakter ~`1.56 m` (`34 × 0.046`), selaras dengan `CapsuleShape3D` (`1.60 m`)
  - **Material 360° (`res://shaders/sprite_hd2d_360.gdshader`):** `BILLBOARD_FIXED_Y`, `TEXTURE_FILTER_NEAREST`, `ALPHA_CUT = 0.5`, `up_normal_bias = 0.72` (pencahayaan matahari merata 360° tanpa gelap saat *backlit*, tetap menjaga *hit flash*, kedip *i-frames*, bayangan jatuh, dan senter; didampingi `NightFillLight` `0.24` energi / `2.5 m` jangkauan di malam hari).
- **Preview Audit (`res://assets/sprites/player/`):** `player_sheet_preview.png` (`4×`), `run_side_strip_preview.png` (`6×` baris `2` col `4–11`), `weapon_revolver_preview.png` (`6×`).
- **Senjata (`WeaponPivot/WeaponSprite`):**
  - Tekstur aktif: `res://assets/sprites/player/weapon_revolver_sheet.png` (`120x24` px, `5 kolom × 1 baris`, sel **`24x24` px** + `2–3` px tangan kulit menggenggam gagang).
  - Kolom `0..4`: `S`, `SE (SW flip_h)`, `E (W flip_h)`, `NE (NW flip_h)`, `N`.
  - `pixel_size`: `0.036` (`0.036 * (24.0 / weap_h)` auto-fit), `offset = Vector2.ZERO`, `BILLBOARD_FIXED_Y` + `sprite_hd2d_360.gdshader`
  - `WeaponPivot` rapat di garis bahu/dada (`row 0`: `right=0.08, depth=-0.18, y=0.67`; `row 1`: `±0.19, -0.14, 0.69`; `row 2`: `±0.26, -0.02, 0.70`; `row 3`: `±0.22, 0.22, 0.72`; `row 4`: `0.05, 0.24, 0.71`; `render_priority = -1` di `row 3–4` agar tertutup alami oleh ransel)
- **Collider Fisik (`CharacterBody3D` — `layer = 2`, `mask = 97`):**
  - `CapsuleShape3D`: `radius = 0.52 m`, `height = 1.60 m`, `position = Vector3(0, 0.80, 0)`
- **Slot Override Inspector:** `body_sprite_override`, `weapon_sprite_override` di `Player.gd` (atau timpa file di `res://assets/sprites/player/`).

### B. Musuh (`res://entities/enemies/BaseEnemy.tscn` & `BaseEnemy.gd`)

| Varian | File Resource | Tekstur Aktif (`Body` & `Eyes`) | `sprite_scale` | Tinggi Visual Dunia | `CollisionShape3D` Fisik (`Capsule`, `layer=4`) | `Hurtbox` Peluru (`Cylinder` `Area3D`, `layer=16`) |
|---|---|---|---|---|---|---|
| **Runner** | `RunnerData.tres` | `enemy_runner.png`, `enemy_runner_eyes.png` (`24x32` px) | `0.96` | ~`1.47 m` (`pixel_size = 0.048`, auto-fit `1.536 / tex_h`) | `radius = 0.36 m`, `height = 1.45 m` (`y = 0.725`) | `radius = 0.78 m`, `height = 1.85 m` (`y = 0.925`) |
| **Brute** | `BruteData.tres` | `enemy_brute.png`, `enemy_brute_eyes.png` (`28x36` px) | `1.38` | ~`2.38 m` (`pixel_size = 0.048`, auto-fit `1.728 / tex_h`) | `radius = 0.48 m`, `height = 1.60 m` (`y = 0.80`) | `radius = 1.15 m`, `height = 2.40 m` (`y = 1.20`) |

- **Setelan `BodySprite`:** `billboard = BILLBOARD_FIXED_Y`, `shaded = true`, `alpha_cut = ALPHA_CUT_DISCARD`, `texture_filter = NEAREST`, `cast_shadow = DOUBLE_SIDED`, `position.y = 0.02`.
- **Setelan `EyesSprite`:** `billboard = BILLBOARD_FIXED_Y`, `shaded = false`, `cast_shadow = OFF`, `render_priority = 2`, `modulate` HDR (`Color(3.8, 0.24, 0.2, 1.0)` untuk Runner, `Color(4.2, 0.3, 0.16, 1.0)` untuk Brute).
- **Slot Override Inspector:** `body_texture` & `eyes_texture` pada masing-masing `EnemyData` `.tres` (fallback ke konstanta di `BaseEnemy.gd`).

### C. Pickup (`res://world/props/Pickup.tscn` & `Pickup.gd`)
- **Tekstur Aktif:** `res://assets/sprites/pickups/pickup_ammo.png` & `pickup_medkit.png` (`16x16` px).
- **Visual `Sprite3D`:** `pixel_size = 0.035` (`0.56 / tex_h` auto-fit → ukuran dunia `0.56 x 0.56 m`), `position.y = 0.28 m` (bob `±0.055 m`), `billboard = BILLBOARD_FIXED_Y`, `shaded = false`, `alpha_cut = ALPHA_CUT_DISCARD`, `texture_filter = NEAREST`.
- **Trigger `Area3D` (`layer = 8`, `mask = 2`):** `SphereShape3D` `radius = 0.88 m`, `position.y = 0.35 m`.
- **Glow (`OmniLight3D`):** `omni_range = 1.4 m`, `light_energy = 0.36 ± 0.09`.
- **Slot Override Inspector:** `ammo_texture_override`, `medkit_texture_override` di `Pickup.gd`.

---

## 3. Metrik Arena, Cover, Pohon & Rumput (`MainArena.tscn` & `MainArena.gd`)

### A. Batas & Lantai Arena
- **Arena Bermain (`Ground`):** `PlaneMesh` `30.0 x 30.0 m` (`-15.0` s.d. `+15.0` pada X dan Z), `BoxShape3D` `30.0 x 0.4 x 30.0 m` di `y = -0.2`. Tekstur prosedural `512x512` px (`ground_map.png`).
- **Lantai Hutan Luar (`OuterForestFloor`):** `PlaneMesh` `128.0 x 128.0 m` di `y = -0.02`, tekstur tile `64x64` px dengan `uv1_scale = Vector3(40, 40, 1)` (`outer_forest.png`).
- **Dinding Batas (`ArenaBorders`, `layer = 32`):**
  - North/South (`z = ±14.7, y = 1.0`): `BoxShape3D (30.0, 2.0, 0.6)`
  - West/East (`x = ±14.7, y = 1.0`): `BoxShape3D (0.6, 2.0, 30.0)`
- **Pagar Kayu Luar (`OldRearFence`):** Mengelilingi ke-4 sisi di `±15.05 m`, tinggi tiang `0.88–1.05 m`.
- **Siluet Bukit Latar (`PrismMesh`):** 15 bukit di luar batas (`±30.5 m` s.d. `±42.0 m`), lebar `24.0–36.0 m`, tinggi `5.8–9.6 m`, `cast_shadow = OFF`.

### B. Cover Graybox & Cover Rendah Interior
| Prop | Posisi / Grup | Ukuran Visual (`BoxMesh`) | Ukuran Collider (`BoxShape3D`) | Tekstur Saat Ini & Slot Hot-Swap |
|---|---|---|---|---|
| `RockWest`, `RockEast` | `(-4.2, 0, 0.5)`, `(4.8, 0, -1.5)` | `1.80 x 1.10 x 1.40 m` (`y = 0.55`) | `1.84 x 1.10 x 1.44 m` | Prosedural `32x32` px (`res://assets/textures/props/mossy_stone.png`) |
| `CoverWallNorth` | `(0.0, 0.0, -3.5)` | `3.60 x 1.20 x 0.70 m` (`y = 0.60`) | `3.64 x 1.20 x 0.76 m` | Prosedural `32x32` px (`res://assets/textures/props/wood_crate.png`) |
| `CoverWallSouth` | `(2.2, 0.0, 4.2)` | `3.60 x 1.20 x 0.70 m` (`y = 0.60`) | `3.64 x 1.20 x 0.76 m` | Prosedural `32x32` px (`res://assets/textures/props/old_brick.png`) |
| `LOW_COVER_SPOTS` (`crate_pair`) | Interior (`height <= 0.84 m`) | Besar `0.84^3 m`, kecil `0.62^3 m` | Identik per kotak | `wood_crate.png` |
| `LOW_COVER_SPOTS` (`low_stone`) | Interior (`height <= 0.72 m`) | Utama `1.65 x 0.72 x 1.15 m`, samping `0.75 x 0.48 x 0.65 m` | Identik per kotak | `mossy_stone.png` |
| `LOW_COVER_SPOTS` (`low_fence`) | Interior (`height <= 0.80 m`) | 2 tiang `0.22 x 0.80 x 0.22 m` + 2 papan `2.25 x 0.18 x 0.14 m` | Identik per bagian | `tree_bark.png` + `wood_crate.png` |
| `LanternProp` (`LanternProp.tscn`) | Di atas `CoverWallNorth` `(1.3, 1.2, 0)` | Rangka `0.36 x 0.385 x 0.36 m`, kaca HDR `0.20 x 0.22 x 0.20 m` | Non-fisik (dekorasi + `OmniLight3D` `8.5 m`, `2.6` energi) | Material metalik + emisi HDR (`2.4`) |

### C. Pohon Perimeter (`Tree3D.gd`) & Rumput Interaktif (`GrassMultiMesh`)
- **Pohon (`TREE_SPOTS`, `layer = 64`):**
  - Penempatan: khusus di ke-4 sisi luar arena (`±15.6 m` s.d. `±24.5 m`). **Nol pohon di dalam arena.**
  - Tinggi batang (`trunk_height`): `3.2 m` – `6.4 m` (baris depan `3.2–4.4 m`, baris tengah `4.5–5.8 m`, baris belakang horizon `5.5–6.4 m`).
  - Radius batang: `r_top = 0.22 * trunk_radius_scale`, `r_bot = 0.34 * trunk_radius_scale` (`scale` `0.76–0.88`).
  - Mahkota daun: 9 *leaf card* ukuran `2.05 x 1.85 m` * `canopy_scale` (`1.12–1.50`), `ALPHA_SCISSOR = 0.5`, `cast_shadow = DOUBLE_SIDED`. Memudar halus ke `alpha = 0.26` (`ALPHA_HASH`) saat menghalangi garis pandang kamera → player.
  - Slot hot-swap tekstur: `res://assets/textures/props/tree_bark.png` & `res://assets/textures/foliage/tree_leaf_card.png` (harus punya margin transparan min. `2 px` di pinggir).
- **Rumput Massal (`GrassMultiMesh` + `res://shaders/grass_3d.gdshader`):**
  - Jumlah: `760` instance (`2` *quad* bersilang lebar `0.88 m` x tinggi dasar `0.64 m`, skala instance `0.74–1.08` XZ, `0.36–0.45` Y → tinggi aktual ~`0.23–0.29 m` setinggi mata kaki). Jalur tanah tengah bersih (`dist_trail < 2.15 m`, transisi jarang hingga `3.65 m`).
  - `cast_shadow = SHADOW_CASTING_SETTING_OFF`.
  - Tekstur prosedural `24x24` px (slot hot-swap: `res://assets/textures/foliage/tall_grass.png`).

---

## 4. Daftar Audio Aktif (`res://assets/audio/` & `AudioManager.gd`)

Konfigurasi Bus di `res://default_bus_layout.tres`: `Master` (bus `0`) ← `SFX` (bus `1`, `0.0 dB`) & `Ambience` (bus `2`, `0.0 dB`).
`AudioManager.gd` mendukung `.wav` (default) maupun `.ogg` dengan nama stem sama (*auto-fallback*).

### A. SFX (`res://assets/audio/sfx/`, Pool `14` player, pitch acak `0.92–1.08`)
| ID (`AudioManager`) | File Aktif | Fungsi | `volume_db` Pemanggilan | Cooldown (`ms`) |
|---|---|---|---|---|
| `shot` | `sfx_shot.wav` | Tembakan senapan | `-1.0 dB` (`Player.gd`) | `45` |
| `empty_click` | `sfx_empty_click.wav` | Pelatuk kosong (magazin 0) | `-2.5 dB` (`Player.gd`) | `110` |
| `reload_start` | `sfx_reload_start.wav` | Mulai reload | `-3.0 dB` (`Player.gd`) | `30` |
| `reload_done` | `sfx_reload_done.wav` | Magazin terkunci selesai | `-2.5 dB` (`Player.gd`) | `30` |
| `shell_ting` | `sfx_shell_ting.wav` | Selongsong memantul tanah | `-9.0 dB` (`ShellCasing3D.gd`) | `45` |
| `footstep` | `sfx_footstep.wav` | Langkah kaki player | `-8.0 dB` (`Player.gd`) | `140` |
| `dodge` | `sfx_dodge.wav` | Geseran / dodge | `-3.0 dB` (`Player.gd`) | `30` |
| `flashlight` | `sfx_flashlight.wav` | Klik senter ON/OFF | `-4.0 dB` (`Player.gd`) | `30` |
| `player_hurt` | `sfx_player_hurt.wav` | Player terkena serangan | `-1.5 dB` (`Player.gd`) | `120` |
| `enemy_hit` | `sfx_enemy_hit.wav` | Peluru mengenai musuh | `-2.5 dB` (`BaseEnemy.gd`) | `35` |
| `enemy_die` | `sfx_enemy_die.wav` | Musuh gugur | `-2.5 dB` (`BaseEnemy.gd`) | `55` |
| `enemy_growl` | `sfx_enemy_growl.wav` | Telegraph serangan musuh | `-5.5 dB` (`BaseEnemy.gd`) | `260` |
| `pickup_ammo` | `sfx_pickup_ammo.wav` | Ambil kotak amunisi | `-3.0 dB` (`Pickup.gd`) | `30` |
| `pickup_medkit` | `sfx_pickup_medkit.wav` | Ambil medkit (`no pitch rand`) | `-2.5 dB` (`Pickup.gd`) | `30` |
| `wave_horn` | `sfx_wave_horn.wav` | Mulai gelombang baru (`no pitch rand`) | `-2.5 dB` (`MainArena.gd`) | `30` |
| `victory` | `sfx_victory.wav` | Stinger kemenangan (`no pitch rand`) | `-1.0 dB` (`MainArena.gd`) | `30` |
| `game_over` | `sfx_game_over.wav` | Stinger kekalahan (`no pitch rand`) | `-1.0 dB` (`MainArena.gd`) | `30` |

### B. Ambience (`res://assets/audio/ambience/`, Loop `FORWARD`, Crossfade `1.1s`)
| Preset | File Aktif | Target Level |
|---|---|---|
| `0` (`Sore Cerah`) | `amb_sore_cerah.wav` | `-6.5 dB` |
| `1` (`Berkabut`) | `amb_berkabut.wav` | `-6.5 dB` |
| `2` (`Malam`) | `amb_malam.wav` | `-6.5 dB` |

---

## 5. Rekomendasi Aset Pengganti & Panduan Palet Warna

### A. Rekomendasi Resolusi Pixel Art Pengganti
Karena skrip sudah dilengkapi *auto-scale* proporsional berdasarkan tinggi/lebar tekstur, menaikkan resolusi sprite tidak akan merusak skala dunia maupun posisi kaki:
- **Player (`player_4dir_sheet.png`, 3 frame horizontal):** **`48x48` – `64x64` px per frame** (ukuran sheet `144x48` atau `192x64` px).
- **Senapan (`rifle_3d.png`):** **`48x18` – `64x24` px** (moncong mengarah ke kanan `+X`, gagang di sekitar 31% lebar dari kiri).
- **Musuh Runner (`enemy_runner.png` + `enemy_runner_eyes.png`):** **`48x48` – `64x64` px** (kanvas `eyes` wajib persis sama dengan `body` dan transparan penuh selain 2–4 piksel mata).
- **Musuh Brute (`enemy_brute.png` + `enemy_brute_eyes.png`):** **`64x64` – `80x80` px**.
- **Pickup (`pickup_ammo.png`, `pickup_medkit.png`):** **`24x24` – `32x32` px**.
- **Tekstur Lingkungan *Tileable* (`outer_forest.png`, `mossy_stone.png`, `wood_crate.png`, `old_brick.png`, `tree_bark.png`, `tree_leaf_card.png`):** **`64x64` – `128x128` px** (`ground_map.png` peta penuh arena: `512x512` px).

### B. Panduan Palet Warna (Keterbacaan HD-2D & Stealth Malam)
- **Lingkungan (Lantai, Rumput, Kayu, Batu, Pohon):** Gunakan rona *muted* (saturasi rendah-menengah dan luminansi gelap/hangat, misalnya rumput `#294526`–`#598247`, jalur tanah `#5c4030`–`#916e54`, batu abu `#4d545c`, kayu `#573826`–`#7a5438`) agar tidak menyilaukan dan menyatu di mode *Sore*, *Berkabut*, maupun *Malam*.
- **Player:** Gunakan siluet tegas dengan kontras baju/helm/syal sedikit lebih terang dari rumput latar supaya tetap terbaca saat menerobos semak dan diterangi `NightFillLight` (`0.19` energi) di mode *Malam*.
- **Musuh & Bahaya:** Gunakan tubuh bernuansa gelap/dingin keabuan agar kontras dengan baju pemain, serta sisakan **piksel mata merah pekat** di layer `EyesSprite` (`modulate` HDR `> 3.5`) sebagai penanda posisi di kegelapan.
- **VFX & Pickup:** Simpan warna cerah HDR (`> 1.2` *threshold* Bloom) khusus untuk *muzzle flash*, *tracer* peluru kuning-emas, inti kaca lentera, dan glow pickup.

---

## 6. Struktur Folder `res://assets/` (Siap *Hot-Swap*)

```text
res://assets/
├── sprites/
│   ├── player/      # player_4dir_sheet.png, rifle_3d.png, player_placeholder.png
│   ├── enemies/     # enemy_runner.png, enemy_runner_eyes.png, enemy_brute.png, enemy_brute_eyes.png
│   └── pickups/     # pickup_ammo.png, pickup_medkit.png
├── textures/
│   ├── ground/      # grid_ground_32.png (opsional: ground_map.png, outer_forest.png)
│   ├── props/       # opsional: mossy_stone.png, wood_crate.png, old_brick.png, tree_bark.png
│   └── foliage/     # opsional: tree_leaf_card.png, tall_grass.png
├── models/
│   ├── props/       # slot siap model 3D prop eksternal (.glb/.tscn)
│   └── environment/ # slot siap model 3D lingkungan eksternal
└── audio/
    ├── sfx/         # 17 file sfx_*.wav (atau .ogg fallback otomatis)
    └── ambience/    # 3 file amb_*.wav (looping + crossfade)
```
