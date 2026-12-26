# Three.js 3D-to-2D Pixel Art Sprite Sheet Baker

Tool web mandiri untuk memanggang (bake) model 3D menjadi sprite sheet pixel art **2.5D** tajam (`Filter = Nearest`, zero anti-aliasing, selective tinted outline) yang siap dipakai langsung di proyek Godot 4 (`GAME 2/assets/sprites/player/`).

Folder ini memiliki `.gdignore` agar tidak ikut terimpor oleh Godot Engine maupun terbawa saat export `.apk`.

## Cara Menjalankan (Tanpa Perlu Internet / CDN)

Seluruh modul Three.js (`three.module.js`, `OrbitControls`, `GLTFLoader`, `FBXLoader`) sudah tersedia lokal di `./vendor/three/`. Jalankan salah satu perintah server HTTP lokal dari dalam folder `tools/sprite_baker/`:

**Menggunakan Python:**
```bash
cd "GAME 2/tools/sprite_baker"
python -m http.server 8080
```
Lalu buka browser ke `http://localhost:8080`.

**Atau menggunakan Node.js:**
```bash
npx serve "GAME 2/tools/sprite_baker" -p 8080
```

## Spesifikasi Output

- `player_sheet.png` — `768 x 240 px` (grid `16 x 5`, sel `48 x 48 px`, telapak bot menapak di baris terbawah `y = 47`):
  - Baris `0..4`: `S (Depan)`, `SE`, `E (Samping)`, `NE`, `N (Belakang)`
  - Kolom `0..3`: `Idle` (4 frame)
  - Kolom `4..11`: `Run` (8 frame biomekanik penuh: `Contact → Down → Passing → Push-off` kiri & kanan bergantian)
  - Kolom `12..15`: `Dodge/Slide` (4 frame)
- `weapon_revolver_sheet.png` — `120 x 24 px` (grid `5 x 1`, sel `24 x 24 px`, 5 arah kompas).
- Preview scaled (`Nearest Neighbor`): `player_sheet_preview.png` (`4x`), `run_side_strip_preview.png` (`6x`), `weapon_revolver_preview.png` (`6x`).
