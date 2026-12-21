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
    //   1 = assets/targets/mkr_003_gcms-postcard.png  (postcard GC-MS FINAL desain Nurul, 21 Des 2026)
    // Kalau desain postcard yang dicetak berubah, compile ulang targets.mind dari file finalnya.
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
    // Saat Alur proses diputar / langkah dipilih: model otomatis zoom ke modul yang sedang aktif
    zoomAlur: true,
    // Bagian lain yang TIDAK disorot: 1 = tetap utuh berwarna, 0 = hilang. Nilai tinggi = warna tetap kelihatan.
    redupAlur: 0.8,        // saat Alur proses
    redupFokus: 0.65,      // saat bagian alat diketuk (fokus)
    zoomAlurMaks: 2.5,     // zoom maksimal (modul kecil seperti kuadrupol)
    zoomKecepatan: 2.5,    // makin besar makin cepat pindah fokus
    // Saat bagian alat diketuk: bagian itu diperbesar maksimal sekian kali (bagian kecil seperti kuadrupol jadi jelas)
    fokusMaks: 3,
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
        // Lebar postcard = 1 unit. Model asli kira-kira 1 m lebar; skala 1,1 = sedikit lebih lebar dari postcard.
        // Pengguna juga bisa cubit 2 jari (pinch) untuk perbesar/perkecil.
        scale: 1.1,
        position: "0 -0.36 0.1",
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
          { id: "kolom", label: "Kolom & oven", part: "LC_ColumnOven_1", tahap: "Pemisahan",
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
      kategori: "Instrumen analisis kimia",
      lokasi: "Laboratorium [CEK AHLI: nama ruang]",
      gambar: "assets/images/img_014_gcms-alat.webp",
      ringkas:
        "GC-MS (Kromatografi Gas – Spektrometri Massa) menggabungkan dua alat: GC memisahkan campuran senyawa satu per satu, lalu MS mengenali tiap senyawa dari pola pecahan massanya, seperti sidik jari.",
      fungsi:
        "Mengenali dan mengukur kadar senyawa yang mudah menguap dan tahan panas, misalnya cemaran pada pangan, residu pestisida, atau bahan terlarang pada kosmetik. [CEK AHLI]",

      model: {
        src: "assets/models/mdl_001_gcms.glb",
        placeholder: "gcms",
        // Lebar postcard = 1 unit. Model asli kira-kira 1 m lebar x 1,16 m tinggi (dengan autosampler).
        // Skala 1,05 = kira-kira selebar postcard. Pengguna juga bisa cubit 2 jari untuk zoom.
        scale: 1.05,
        position: "0.04 -0.42 0.1",
        rotation: "0 0 0",
        // Klip animasi dari Blender (mdl_001_gcms.py). Diputar otomatis saat postcard terdeteksi.
        animasi: { klip: "GCMS_Animasi", autoplay: true, kecepatan: 1 },
      },

      info: [
        {
          judul: "Cara kerja singkat",
          isi: "Bayangkan lomba lari: semua senyawa start bareng di kolom panjang, tapi sampai finish di waktu berbeda. Di garis finish, tiap senyawa dipecah jadi kepingan kecil dan polanya dicocokkan dengan pustaka sidik jari senyawa.",
        },
        {
          judul: "Contoh pengujian",
          isi: "Cemaran 3-MCPD pada kecap, residu pestisida, minyak mineral pada air minum kemasan, 1,4-dioksan pada kosmetik, serta identifikasi bahan obat (mikonazol, metronidazol) yang tidak boleh ada di kosmetik. [CONTOH, CEK AHLI]",
        },
        {
          judul: "Kenapa harus hampa udara?",
          isi: "Bagian MS dijaga hampa udara oleh pompa vakum, supaya ion bisa terbang ke detektor tanpa menabrak molekul udara. [CEK AHLI]",
        },
      ],

      // `part` = nama/awalan objek di model Blender (anak langsung "GCMS"). Saat langkah dipilih, bagian itu disorot.
      diagram: {
        judul: "Alur proses di dalam GC-MS",
        langkah: [
          { id: "gas", label: "Gas pembawa", part: "GAS_Supply", tahap: "Persiapan",
            isi: "Gas inert, umumnya helium, mengalir terus dari tabung lewat regulator ke GC. Gas ini yang nanti mendorong sampel melewati kolom. [CEK AHLI]" },
          { id: "sampel", label: "Autosampler", part: "AS_Autosampler", tahap: "Persiapan",
            isi: "Lengan robot bergerak ke vial, jarum suntik mengambil sekitar 1 µL sampel. Pada metode headspace, vial dipanaskan dulu dan yang diambil uapnya. [CEK AHLI]" },
          { id: "injektor", label: "Injektor", part: "GC_Injector", tahap: "GC",
            isi: "Sampel disuntik ke injektor yang sangat panas (bisa sampai 400 °C) sehingga langsung menguap dan terbawa gas pembawa. [CEK AHLI]" },
          { id: "kolom", label: "Kolom dalam oven", part: "GC_Oven", tahap: "GC",
            isi: "Kolom tipis sepanjang puluhan meter digulung di dalam oven. Suhu oven dinaikkan bertahap sehingga senyawa keluar satu per satu (waktu retensi). [CEK AHLI]" },
          { id: "transfer", label: "Transfer line", part: "MS_TransferLine", tahap: "GC → MS",
            isi: "Pipa berpemanas membawa senyawa dari kolom GC ke MS supaya tidak mengembun di jalan. [CEK AHLI]" },
          { id: "ionisasi", label: "Sumber ion", part: "MS_IonSource", tahap: "MS",
            isi: "Di ruang hampa udara, senyawa ditembak elektron (standar 70 eV) sehingga pecah jadi ion-ion dengan pola yang khas. [CEK AHLI]" },
          { id: "analisator", label: "Quadrupole", part: "MS_Quadrupole", tahap: "MS",
            isi: "Empat batang logam bertegangan listrik menyaring ion berdasarkan massa per muatan (m/z), hanya ion tertentu yang lolos tiap saat. [CEK AHLI]" },
          { id: "detektor", label: "Detektor", part: "MS_Detector", tahap: "MS",
            isi: "Ion yang lolos dihitung oleh pengganda elektron (electron multiplier) dan diubah jadi sinyal listrik. [CEK AHLI]" },
          { id: "data", label: "Data", part: "DATA_Chromatogram", tahap: "Data",
            isi: "Hasilnya kromatogram dan spektrum massa. Spektrum dicocokkan dengan pustaka (mis. NIST) untuk mengenali senyawa, luas puncak untuk menghitung kadar. [CEK AHLI]" },
        ],
      },

      // Bagian yang bisa DIKETUK di model 3D (mode fokus). Dicek dari atas, yang pertama cocok dipakai.
      modul: [
        { part: "GAS_Supply", nama: "Tabung gas pembawa", langkah: "gas",
          isi: "Sumber gas inert (umumnya helium) yang mengalir terus selama alat bekerja. Regulator menurunkan tekanan gas dari tabung. [CEK AHLI: jenis gas di BBPOM Mataram]" },
        { part: "AS_Autosampler", nama: "Autosampler (robot sampel)", langkah: "sampel",
          isi: "Robot yang bergerak di rel dengan jarum suntik, rak vial, dan stasiun cuci jarum. Bisa menyuntik cairan, uap headspace, atau memakai serat SPME secara otomatis. [CEK AHLI]" },
        { part: "GC_Injector", nama: "Injektor", langkah: "injektor",
          isi: "Port suntik berpemanas di atas GC. Sampel cair langsung menguap di sini lalu didorong gas pembawa ke kolom. [CEK AHLI]" },
        { part: "GC_Oven", nama: "Oven & kolom kapiler", langkah: "kolom",
          isi: "Kolom kapiler tipis yang digulung, dipanaskan oven berkipas sampai sekitar 450 °C. Di sinilah campuran senyawa dipisahkan. [CEK AHLI]" },
        { part: "GC_Unit", nama: "Kromatografi gas (GC)", langkah: "kolom",
          isi: "Badan GC dengan pintu oven dan layar sentuh untuk mengatur suhu dan aliran gas. [CEK AHLI]" },
        { part: "MS_TransferLine", nama: "Transfer line", langkah: "transfer",
          isi: "Pipa berpemanas yang menghubungkan ujung kolom GC ke sumber ion MS. [CEK AHLI]" },
        { part: "MS_IonSource", nama: "Sumber ion", langkah: "ionisasi",
          isi: "Filamen panas menembakkan elektron ke senyawa sehingga pecah jadi ion bermuatan. [CEK AHLI]" },
        { part: "MS_Quadrupole", nama: "Quadrupole (penyaring massa)", langkah: "analisator",
          isi: "Empat batang logam sejajar dengan tegangan listrik yang berubah cepat. Hanya ion dengan m/z tertentu yang bisa lolos sampai ujung. [CEK AHLI]" },
        { part: "MS_Detector", nama: "Detektor ion", langkah: "detektor",
          isi: "Pengganda elektron yang mengubah tiap ion yang datang menjadi sinyal listrik yang bisa dihitung. [CEK AHLI]" },
        { part: "MS_Vacuum", nama: "Ruang vakum & pompa turbo",
          isi: "Pompa turbo berputar sangat cepat untuk menjaga ruang MS hampa udara, supaya ion tidak menabrak molekul udara. [CEK AHLI]" },
        { part: "MS_Unit", nama: "Spektrometer massa (MS)", langkah: "ionisasi",
          isi: "Badan MS berisi ruang hampa udara dengan sumber ion, quadrupole, dan detektor. [CEK AHLI]" },
        { part: "DATA_Chromatogram", nama: "Kromatogram & spektrum massa", langkah: "data",
          isi: "Kiri: kromatogram (tiap puncak = satu senyawa). Kanan: spektrum massa senyawa itu, pola batangnya seperti sidik jari. Contoh grafik ilustratif. [CEK AHLI]" },
      ],

      fitur: { bongkar: false },
    },
  ],
};
