# InsideLab — Postcard AR web (Jalur A)

**Update 17 Des 2026:** tampilan mengikuti desain Figma InsideLab (Onboarding → Petunjuk Penggunaan → Scan AR → Detail).
Postcard UHPLC (targetIndex 0) memakai model `assets/models/mdl_002_uhplc.glb` + animasi `LC_Animasi`
(diputar app.js dengan THREE.AnimationMixer, tombol "Jeda animasi"). Marker = `assets/targets/mkr_002_uhplc-postcard.png`
(dari NewPostcard.png versi contoh) — compile ulang `targets.mind` dari postcard FINAL. GC-MS pindah ke targetIndex 1 (kartu contoh MindAR).


Kerangka website AR marker-based: **A-Frame 1.5.0 + MindAR 1.2.5** (versi terbaru MindAR per Des 2026). Statis, tanpa backend.

```
web/
├─ index.html            # layar intro, error, AR + panel UI
├─ css/style.css
├─ js/config.js          # SEMUA konten (nama alat, model, info, diagram)
├─ js/app.js             # logika: preload, kamera, found/lost, panel, sorot, putar, bongkar
└─ assets/
   ├─ targets/targets.mind               # SEMENTARA: contoh bawaan MindAR
   ├─ targets/mkr_000_contoh-mindar.png  # gambar marker contoh (buat uji)
   ├─ models/            # taruh mdl_001_gcms.glb di sini
   └─ images/
```

## Status placeholder
- **Marker** (21 Des 2026): `targets.mind` = [0] `mkr_002_uhplc-postcard.png`, [1] `mkr_003_gcms-postcard.png` (postcard GC-MS final). Compile ulang kalau desain cetak berubah (MindAR Image Target Compiler: https://hiukim.github.io/mind-ar-js-doc/tools/compile).
- **Model**: kalau `assets/models/mdl_001_gcms.glb` belum ada, app.js otomatis menampilkan model GC-MS sederhana dari kotak/tabung (bagian bernama `GC_`, `MS_`, `AS_`, `GAS_`, `PC_`).
- **Teks** bertanda `[CEK AHLI]` masih draft.

## Cara uji cepat
1. **Di laptop** (localhost dihitung aman, jadi kamera boleh):
   `cd web && python3 -m http.server 8000` → buka `http://localhost:8000` di Chrome.
   Tampilkan `assets/targets/mkr_003_gcms-postcard.png` (atau `mkr_002_uhplc-postcard.png`) di layar HP, arahkan ke webcam.
2. **Di HP** (wajib HTTPS): upload folder `web/` ke GitHub Pages / Netlify (drag & drop) / Vercel,
   atau sementara pakai tunnel HTTPS (mis. `npx localtunnel --port 8000` / `cloudflared tunnel --url http://localhost:8000`).
3. Debug tanpa kamera: buka console lalu `__ar.onFound(AR_CONFIG.markers[0])` untuk memunculkan UI.

Sudah diuji di Chrome headless + kamera palsu (video dari gambar marker contoh): postcard terdeteksi, model placeholder muncul, panel Info/Alur proses/Putar/Bongkar jalan. **Belum** diuji di HP asli.

## Menambah postcard baru
1. Compile semua PNG marker sekaligus → `targets.mind` (urutan = `targetIndex`).
2. Taruh `.glb` di `assets/models/`.
3. Tambah 1 objek di `markers` pada `js/config.js`. app.js tidak perlu diubah.

## Supaya sorotan diagram tepat
Langkah diagram punya `part` = awalan nama objek Blender. Sorotan mencari node glTF yang namanya diawali teks itu.
Makin detail nama objek di script Blender (mis. `GC_Injector`, `GC_Column`, `MS_IonSource`, `MS_Quadrupole`, `MS_Detector`), makin tepat sorotannya: tinggal ganti `part` di config.

## Catatan teknis
- Model .glb terkompres Draco didukung (decoder dari gstatic).
- `rotation: "0 0 0"` = model "pop-up" menghadap kamera; `"90 0 0"` = berdiri tegak lurus permukaan postcard.
- Tombol **Bongkar** = eksperimen fase lanjut (memisahkan bagian model). Nanti bisa diganti animasi buatan Blender.

## Fitur interaksi (Des 21 2026)
- **Anti tremor**: model tidak menempel langsung ke target MindAR, tapi "mengejar" posenya dengan halus (lerp + zona diam), ditambah filter MindAR yang lebih halus. Atur di `app.stabil` (config.js). Uji kamera palsu: getaran turun dari ~1,5–2,3 px/frame jadi ~0,3 px/frame.
- **Kunci posisi**: tombol chip. Model diam di layar walau HP digeser atau postcard hilang.
- **Alur proses animasi**: buka "Alur proses" → "Putar alur". Garis oranye menyala dan bola cahaya bergerak berurutan lewat tiap modul (nomor 1..n + label 3D), modul aktif disorot. Titik diambil dari `diagram.langkah[].part`.
- **Ketuk bagian alat → fokus**: ketuk modul di model 3D. Modul membesar & maju ke depan, bagian lain transparan, panel info muncul + tombol "Kembali ke alat utuh". Isi panel dari `modul` di config.js (awalan nama objek Blender `LC_...`).

## GC-MS (Des 21 2026)
- Model `assets/models/mdl_001_gcms.glb` (0,55 MB, dari `blender/mdl_001_gcms.py`) + animasi `GCMS_Animasi` (12 detik, loop).
- Anak langsung node `GCMS` = modul yang bisa diketuk: `GAS_Supply`, `AS_Autosampler`, `GC_Unit`, `GC_Injector`, `GC_Oven`,
  `MS_Unit`, `MS_TransferLine`, `MS_Vacuum`, `MS_IonSource`, `MS_Quadrupole`, `MS_Detector`, `DATA_Chromatogram`.
- Alur proses 9 langkah (gas → autosampler → injektor → kolom → transfer line → sumber ion → quadrupole → detektor → data).
- Marker = postcard GC-MS final `mkr_003_gcms-postcard.png` (targetIndex 1). Dulu sempat pakai kartu contoh MindAR: Catatan: PNG kartu contoh punya tag orientasi EXIF,
  jadi di browser tampil TEGAK (372x674). Kalau uji dengan gambar ini, tampilkan versi tegaknya.
- Ukuran model diperbesar: UHPLC skala 1,1, GC-MS 1,05 (1 = selebar postcard). `app.fokusMaks` = batas perbesaran saat bagian diketuk.
- **Auto zoom alur** (21 Des 2026): saat panel Alur proses terbuka (Putar alur atau pilih langkah), model otomatis "mendekat"
  ke modul langkah aktif (pusat modul dipindah ke tengah, diperbesar s.d. `app.zoomAlurMaks` = 2,5x). Tutup panel = kembali utuh.
  Atur di config.js: `zoomAlur`, `zoomAlurMaks`, `zoomKecepatan`.
- **Petunjuk Penggunaan** (21 Des 2026, desain Figma terbaru): 5 langkah alur penggunaan termasuk Kunci posisi & Alur proses.
  Kunci posisi: model tetap tampil walau postcard tidak lagi terlihat; postcard LAIN yang tertangkap kamera diabaikan sampai kunci dilepas.
