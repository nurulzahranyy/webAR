/*
 * config.js — SEMUA konten AR ada di sini.
 * Menambah postcard baru = tambah 1 objek di `markers`, tanpa mengubah app.js.
 *
 * Catatan:
 * - targetIndex = urutan gambar saat compile di MindAR Image Target Compiler (0, 1, 2, ...).
 * - model.src boleh kosong / file belum ada: app.js otomatis memakai model placeholder.
 * - Teks bertanda [CEK AHLI] masih draft dan perlu diperiksa oleh analis/ahli lab.
 */
window.AR_CONFIG = {
  app: {
    judul: "InsideLab",
    subjudul: "BBPOM di MATARAM",
    // targets.mind berisi 2 gambar (urutan = targetIndex):
    //   0 = assets/targets/mkr_002_uhplc-postcard.png (postcard UHPLC desain Nurul, versi contoh)
    //   1 = assets/targets/mkr_000_contoh-mindar.png  (kartu contoh MindAR, sementara untuk GC-MS)
    // WAJIB compile ulang dari file postcard FINAL yang dicetak.
    targetSrc: "assets/targets/targets.mind",
    maxTrack: 1,
    // Detik tanpa deteksi sebelum tips scan muncul
    tipsSetelahDetik: 8,

    // ---- Stabilitas tampilan (anti tremor) ----
    // Lapis 1: filter bawaan MindAR (One Euro Filter).
    //   filterMinCF kecil = lebih halus, filterBeta kecil = lebih halus tapi lebih telat.
    //   Bawaan MindAR: filterMinCF 0.001, filterBeta 1000.
    // Lapis 2: penghalus di app.js (lerp + zona diam), angka di bawah.
    // Kalau model terasa "telat ikut", naikkan `responsif` atau filterBeta.
    // Kalau masih goyang, turunkan `responsif` atau naikkan `zonaDiam`.
    // Saat panel Alur proses / info bagian terbuka, model digeser naik (satuan lebar postcard)
    angkatSaatPanel: 0.35,
    // Lama tiap langkah saat "Putar alur" (detik)
    detikPerLangkah: 3.5,

    stabil: {
      filterMinCF: 0.0001,
      filterBeta: 10,
      warmupTolerance: 5,   // frame berturut-turut sebelum dianggap "ketemu"
      missTolerance: 10,    // frame berturut-turut sebelum dianggap "hilang" (biar tidak kedip)
      responsif: 10,        // kecepatan model mengejar posisi postcard (makin besar makin cepat)
      zonaDiam: 0.006,      // geseran < 0,6% lebar postcard diabaikan (meredam getaran kecil)
      zonaDiamSudut: 0.6,   // putaran < 0,6 derajat diabaikan
      tahanHilangMs: 600,   // model tetap tampil sebentar saat postcard sekilas hilang
    },
  },

  markers: [
    {
      id: "002",
      targetIndex: 0,
      nama: "UHPLC",
      namaPanjang: "Ultra-High Performance Liquid Chromatography",
      kategori: "Instrumen analisis kimia",
      lokasi: "Laboratorium Kimia [CEK AHLI: nama ruang]",
      gambar: "assets/images/img_008_hplc-diagram.webp",
      ringkas:
        "UHPLC (kromatografi cair kinerja ultra tinggi) adalah teknik pemisahan kimia yang mengembangkan HPLC dengan tekanan jauh lebih tinggi, sehingga senyawa bisa dipisahkan, dikenali, dan diukur lebih cepat serta lebih tajam.",
      fungsi:
        "Memisahkan, mengidentifikasi, dan mengukur kadar senyawa di dalam sampel cair. Contohnya kadar bahan aktif obat, pengawet atau pemanis pada pangan, dan bahan kimia obat yang dilarang pada obat tradisional atau kosmetik. [CEK AHLI]",

      model: {
        src: "assets/models/mdl_002_uhplc.glb",
        // Lebar postcard = 1 unit. Model asli kira-kira 1 m lebar; skala 0,9 = hampir selebar postcard.
        // Pengguna juga bisa cubit 2 jari (pinch) untuk perbesar/perkecil.
        scale: 0.9,
        position: "0 -0.3 0.08",
        rotation: "0 0 0",
        // Klip animasi dari Blender (mdl_002_uhplc.py). Diputar otomatis saat postcard terdeteksi.
        animasi: { klip: "LC_Animasi", autoplay: true, kecepatan: 1 },
      },

      info: [
        {
          judul: "Contoh pengujian",
          isi: "Penetapan kadar zat aktif obat, analisis pengawet/pemanis pada pangan, dan deteksi bahan kimia obat pada jamu. [CONTOH, CEK AHLI]",
        },
      ],

      // `part` = awalan nama objek di model Blender (LC_...). Saat langkah dipilih, bagian itu disorot.
      diagram: {
        judul: "Alur proses di dalam UHPLC",
        langkah: [
          { id: "botol", label: "Botol pelarut", part: "LC_Bottle", tahap: "Fase gerak",
            isi: "Pelarut (fase gerak), misalnya air dan asetonitril atau metanol, disedot dari botol lewat selang. [CEK AHLI]" },
          { id: "degasser", label: "Degasser", part: "LC_Degasser", tahap: "Persiapan",
            isi: "Gelembung udara di pelarut dibuang lewat membran bervakum supaya aliran dan sinyal stabil. [CEK AHLI]" },
          { id: "pompa", label: "Pompa", part: "LC_Pump", tahap: "Tekanan tinggi",
            isi: "Piston pompa mendorong pelarut dengan laju tetap dan tekanan sangat tinggi. Pada UHPLC tekanannya bisa ratusan sampai lebih dari seribu bar. [CEK AHLI]" },
          { id: "autosampler", label: "Autosampler", part: "LC_Autosampler", tahap: "Injeksi",
            isi: "Jarum otomatis mengambil beberapa mikroliter sampel dari vial lalu menyuntikkannya ke aliran pelarut. [CEK AHLI]" },
          { id: "kolom", label: "Kolom & oven", part: "LC_Column", tahap: "Pemisahan",
            isi: "Kolom berisi partikel sangat halus. Tiap senyawa tertahan berbeda-beda sehingga keluar di waktu berbeda (waktu retensi). Oven menjaga suhu kolom tetap. [CEK AHLI]" },
          { id: "detektor", label: "Detektor PDA", part: "LC_Detector_PDA", tahap: "Deteksi",
            isi: "Cahaya UV-Vis melewati sel alir. Senyawa yang lewat menyerap cahaya dan terbaca sebagai sinyal. PDA merekam banyak panjang gelombang sekaligus. [CEK AHLI]" },
          { id: "data", label: "Kromatogram", part: "LC_Chromatogram", tahap: "Data",
            isi: "Sinyal digambar jadi kromatogram. Posisi puncak membantu mengenali senyawa, luas puncak menunjukkan kadarnya. Sisa cairan masuk wadah limbah. [CEK AHLI]" },
        ],
      },
      // Bagian yang bisa DIKETUK di model 3D (mode fokus).
      // `part` = awalan nama objek Blender. Urutan dicek dari atas, yang pertama cocok dipakai.
      // `langkah` = id langkah di diagram (opsional), supaya panel bisa bilang "langkah ke-n".
      modul: [
        { part: "LC_Bottle", nama: "Botol pelarut (reservoir)", langkah: "botol",
          isi: "Wadah fase gerak, misalnya air, asetonitril, atau metanol. Selang di tiap botol menyalurkan pelarut ke degasser. [CEK AHLI]" },
        { part: "LC_Degasser", nama: "Degasser", langkah: "degasser",
          isi: "Membuang gelembung udara dari pelarut lewat membran bervakum, supaya tekanan dan sinyal detektor stabil. [CEK AHLI]" },
        { part: "LC_Pump", nama: "Pompa", langkah: "pompa",
          isi: "Dua piston bergantian mendorong pelarut dengan laju tetap dan tekanan sangat tinggi. Dua pompa (A dan B) bisa mencampur pelarut (gradien). [CEK AHLI]" },
        { part: "LC_Autosampler", nama: "Autosampler (injektor)", langkah: "autosampler",
          isi: "Rak vial sampel dan jarum otomatis. Jarum mengambil beberapa mikroliter sampel lalu menyuntikkannya ke aliran pelarut. [CEK AHLI]" },
        { part: "LC_ColumnOven", nama: "Oven kolom & kolom", langkah: "kolom",
          isi: "Kolom berisi partikel sangat halus tempat senyawa dipisahkan. Oven menjaga suhu kolom tetap supaya hasil konsisten. [CEK AHLI]" },
        { part: "LC_Detector_PDA", nama: "Detektor PDA", langkah: "detektor",
          isi: "Membaca senyawa yang keluar dari kolom dengan cahaya UV-Vis di banyak panjang gelombang sekaligus. [CEK AHLI]" },
        { part: "LC_Detector_UV", nama: "Detektor UV-Vis",
          isi: "Detektor tambahan yang membaca serapan cahaya UV-Vis pada panjang gelombang tertentu. [CEK AHLI]" },
        { part: "LC_Detector_FL", nama: "Detektor fluoresensi",
          isi: "Detektor untuk senyawa yang bisa berpendar (fluoresensi). Sangat peka untuk kadar sangat kecil. [CEK AHLI]" },
        { part: "LC_Controller", nama: "Pengendali sistem",
          isi: "Panel kendali untuk mengatur dan memantau semua modul (laju alir, suhu, status). [CEK AHLI]" },
        { part: "LC_Chromatogram", nama: "Kromatogram (data)", langkah: "data",
          isi: "Hasil akhir berupa grafik puncak. Waktu munculnya puncak membantu mengenali senyawa, luas puncak menunjukkan kadarnya. [CEK AHLI]" },
        { part: "LC_Waste", nama: "Wadah limbah",
          isi: "Menampung cairan sisa yang sudah melewati detektor. [CEK AHLI]" },
      ],

      fitur: { bongkar: false },
    },

    {
      id: "001",
      targetIndex: 1,
      nama: "GC-MS",
      namaPanjang: "Gas Chromatography – Mass Spectrometry",
      lokasi: "Laboratorium [CEK AHLI: nama ruang]",
      kategori: "Instrumen analisis kimia",
      ringkas:
        "Alat untuk memisahkan campuran senyawa (GC) lalu mengenali tiap senyawa dari massanya (MS). [CEK AHLI]",

      model: {
        src: "assets/models/mdl_001_gcms.glb", // belum ada -> placeholder dipakai
        placeholder: "gcms",
        // Lebar postcard = 1 unit di MindAR. Model GC-MS asli kira-kira 1,6 m,
        // jadi skala ~0,45 supaya pas di atas postcard. Sesuaikan setelah .glb jadi.
        scale: 0.45,
        position: "0 -0.4 0.05", // x y z dalam satuan lebar postcard (0,0 = tengah postcard)
        // "0 0 0" = model "pop-up" menghadap kamera (paling enak saat postcard dipegang tegak).
        // "90 0 0" = model berdiri tegak lurus dari permukaan (enak kalau postcard di meja).
        rotation: "0 0 0",
      },

      info: [
        {
          judul: "Fungsi utama",
          isi: "Mengidentifikasi dan mengukur senyawa yang mudah menguap di dalam sampel, misalnya pelarut, residu pestisida, atau bahan aktif tertentu. [CEK AHLI]",
        },
        {
          judul: "Cara kerja singkat",
          isi: "Sampel diuapkan, dibawa gas helium melewati kolom panjang sehingga senyawanya keluar satu per satu, lalu tiap senyawa dipecah jadi ion dan 'ditimbang' massanya. Pola massanya seperti sidik jari senyawa. [CEK AHLI]",
        },
        {
          judul: "Contoh pengujian",
          isi: "Contoh: cemaran pelarut pada produk, residu pestisida, atau bahan berbahaya pada kosmetik dan obat tradisional. [CONTOH, CEK AHLI]",
        },
      ],

      // Diagram alur proses. `part` = awalan nama objek di Blender
      // (GC_, MS_, AS_, GAS_, PC_). Saat langkah dipilih, bagian itu disorot di 3D.
      // Kalau nanti nama objek Blender lebih detail (mis. "GC_Injector"),
      // isi `part` dengan nama itu supaya sorotannya lebih tepat.
      diagram: {
        judul: "Alur proses di dalam GC-MS",
        langkah: [
          { id: "sampel", label: "Autosampler", part: "AS_", tahap: "Persiapan",
            isi: "Jarum otomatis mengambil sedikit sampel cair (sekitar 1 µL) dari vial. [CEK AHLI]" },
          { id: "injektor", label: "Injektor", part: "GC_", tahap: "GC",
            isi: "Sampel disuntikkan ke ruang panas sehingga langsung menguap. [CEK AHLI]" },
          { id: "gas", label: "Gas pembawa", part: "GAS_", tahap: "GC",
            isi: "Gas helium dari tabung mendorong uap sampel masuk ke kolom. [CEK AHLI]" },
          { id: "kolom", label: "Kolom dalam oven", part: "GC_", tahap: "GC",
            isi: "Kolom tipis berpuluh meter di dalam oven memisahkan senyawa. Tiap senyawa keluar di waktu berbeda (waktu retensi). [CEK AHLI]" },
          { id: "ionisasi", label: "Sumber ion", part: "MS_", tahap: "MS",
            isi: "Senyawa yang keluar ditembak elektron sehingga pecah menjadi ion-ion bermuatan. [CEK AHLI]" },
          { id: "analisator", label: "Penganalisis massa", part: "MS_", tahap: "MS",
            isi: "Filter (umumnya quadrupole) memilah ion berdasarkan perbandingan massa per muatan (m/z). [CEK AHLI]" },
          { id: "detektor", label: "Detektor", part: "MS_", tahap: "MS",
            isi: "Ion yang lolos dihitung dan diubah menjadi sinyal listrik. [CEK AHLI]" },
          { id: "data", label: "Komputer", part: "PC_", tahap: "Data",
            isi: "Hasilnya berupa kromatogram dan spektrum massa, dicocokkan dengan pustaka untuk mengenali senyawa. [CEK AHLI]" },
        ],
      },

      // FASE LANJUT (eksperimen): tombol "Bongkar" memisahkan bagian-bagian model
      // supaya bagian dalam terlihat. Nanti bisa diganti animasi buatan Blender
      // (clip glTF bernama "explode") yang diputar dengan animation-mixer.
      fitur: { bongkar: true },
    },
  ],
};
