/*
 * app.js — logika utama Postcard AR (A-Frame 1.5.0 + MindAR 1.2.5).
 * Konten TIDAK ditulis di sini; semuanya dibaca dari window.AR_CONFIG (config.js).
 *
 * Alur:
 *   onboarding (preload model) -> Berikutnya -> Petunjuk Penggunaan -> Mulai -> izin kamera
 *   -> scanning -> targetFound: nama alat + model 3D beranimasi + Alur proses / Putar
 *      + "Lihat Penjelasan Lengkap" (halaman Detail)
 *   -> targetLost: panduan scan muncul lagi
 */
(() => {
  "use strict";

  const CFG = window.AR_CONFIG;
  const THREE = AFRAME.THREE;
  const $ = (s) => document.querySelector(s);
  const scene = $("#scene");

  const state = {
    aktif: null,        // marker yang sedang tampil
    models: {},         // id -> { root, parts, materials }
    putar: false,
    bongkar: false,
    langkah: -1,
    playTimer: null,
    anim: true,         // animasi glTF diputar?
    tipsTimer: null,
    started: false,
    ikut: {},           // id -> { el, target, sudahAda, hilangSejak }  (model yang mengikuti postcard dengan halus)
    kunci: false,       // kunci posisi model di layar
    fokus: null,        // { md, mod, cfg } modul yang sedang difokuskan
    fokusT: 0,          // 0 = normal, 1 = fokus penuh (dianimasikan)
    hintKetuk: false,
  };

  /* ------------------------------------------------------------------ */
  /* 1. Intro + cek lingkungan                                           */
  /* ------------------------------------------------------------------ */
  $("#app-judul").textContent = CFG.app.judul;
  $("#app-sub").textContent = CFG.app.subjudul;
  document.title = CFG.app.judul;

  function tampil(id) {
    ["#onboard", "#petunjuk", "#error"].forEach((s) => ($(s).hidden = s !== id));
  }
  $("#btn-berikutnya").addEventListener("click", () => tampil("#petunjuk"));
  $("#btn-kembali-ob").addEventListener("click", () => tampil("#onboard"));

  function cekLingkungan() {
    const ua = navigator.userAgent;
    if (!window.isSecureContext) {
      return "Halaman ini harus dibuka lewat HTTPS supaya kamera bisa dipakai.";
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      return "Browser ini belum mendukung kamera untuk web. Coba buka di Chrome (Android) atau Safari (iPhone).";
    }
    // Browser bawaan aplikasi (Instagram, Facebook, Line, dll.) sering memblokir kamera.
    if (/FBAN|FBAV|Instagram|Line\/|Twitter|TikTok/i.test(ua)) {
      return "Sepertinya kamu membuka link dari dalam aplikasi. Kalau kamera tidak muncul, ketuk menu ⋮ lalu pilih 'Buka di browser'.";
    }
    return null;
  }
  const peringatan = cekLingkungan();
  if (peringatan) {
    $("#intro-warn").textContent = peringatan;
    $("#intro-warn").hidden = false;
  }

  /* ------------------------------------------------------------------ */
  /* 2. Preload model (.glb) dengan progress bar nyata                  */
  /* ------------------------------------------------------------------ */
  const preload = { total: CFG.markers.length, selesai: 0, bytes: 0 };

  function updatePreload(teks) {
    const pct = Math.round((preload.selesai / preload.total) * 100);
    $("#preload-bar").style.width = pct + "%";
    $("#preload-txt").textContent = teks || (pct >= 100 ? "Konten siap ✓" : `Memuat model… ${pct}%`);
  }

  async function ambilModel(src) {
    // Mengembalikan blob URL kalau file ada, atau null (=> pakai placeholder).
    if (!src) return null;
    try {
      const res = await fetch(src);
      if (!res.ok) return null;
      const reader = res.body && res.body.getReader ? res.body.getReader() : null;
      if (!reader) return URL.createObjectURL(await res.blob());
      const parts = [];
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        parts.push(value);
        preload.bytes += value.length;
        $("#preload-txt").textContent = `Memuat model… ${(preload.bytes / 1048576).toFixed(1)} MB`;
      }
      return URL.createObjectURL(new Blob(parts, { type: "model/gltf-binary" }));
    } catch (e) {
      return null; // file:// atau offline -> placeholder
    }
  }

  /* ------------------------------------------------------------------ */
  /* 3. Placeholder GC-MS dari bentuk dasar (dipakai sampai .glb siap)  */
  /*    Nama objek mengikuti awalan Blender: GC_, MS_, AS_, GAS_, PC_    */
  /*    Satuan meter, origin di tengah bawah, depan menghadap +Z.        */
  /* ------------------------------------------------------------------ */
  const PLACEHOLDER = {
    gcms: [
      // [nama, primitif, atribut]
      ["GAS_tabung", "a-cylinder", { radius: 0.1, height: 1.15, position: "-0.82 0.575 -0.1", color: "#6f8f99" }],
      ["GAS_katup", "a-cylinder", { radius: 0.035, height: 0.08, position: "-0.82 1.19 -0.1", color: "#3d4f55" }],
      ["GC_badan", "a-box", { width: 0.6, height: 0.5, depth: 0.55, position: "-0.32 0.25 0", color: "#e9edef" }],
      ["GC_pintuOven", "a-box", { width: 0.42, height: 0.34, depth: 0.02, position: "-0.32 0.24 0.285", color: "#c7d2d6" }],
      ["GC_injektor", "a-cylinder", { radius: 0.03, height: 0.06, position: "-0.2 0.53 0.05", color: "#8a9aa0" }],
      ["AS_menara", "a-cylinder", { radius: 0.11, height: 0.28, position: "-0.42 0.64 0.02", color: "#f0b27a" }],
      ["AS_rakVial", "a-cylinder", { radius: 0.16, height: 0.03, position: "-0.42 0.515 0.02", color: "#d98c4a" }],
      ["MS_badan", "a-box", { width: 0.46, height: 0.46, depth: 0.6, position: "0.23 0.23 -0.02", color: "#dbe5ea" }],
      ["MS_panel", "a-box", { width: 0.3, height: 0.12, depth: 0.02, position: "0.23 0.32 0.29", color: "#2f4b57" }],
      ["PC_monitor", "a-box", { width: 0.46, height: 0.3, depth: 0.03, position: "0.78 0.42 0", color: "#22323a" }],
      ["PC_layar", "a-plane", { width: 0.42, height: 0.26, position: "0.78 0.42 0.017", color: "#7fd1d8" }],
      ["PC_kaki", "a-box", { width: 0.06, height: 0.26, depth: 0.06, position: "0.78 0.13 0", color: "#22323a" }],
    ],
  };

  function buatPlaceholder(jenis) {
    const g = document.createElement("a-entity");
    (PLACEHOLDER[jenis] || PLACEHOLDER.gcms).forEach(([nama, tag, attr]) => {
      const e = document.createElement(tag);
      Object.entries(attr).forEach(([k, v]) => e.setAttribute(k, v));
      e.setAttribute("material", "roughness: 0.6; metalness: 0.1");
      e.addEventListener("loaded", () => (e.object3D.name = nama));
      g.appendChild(e);
    });
    return g;
  }

  /* ------------------------------------------------------------------ */
  /* 4. Bangun entitas target dari config                               */
  /* ------------------------------------------------------------------ */
  async function bangunTarget(m) {
    const target = document.createElement("a-entity");
    target.setAttribute("mindar-image-target", `targetIndex: ${m.targetIndex}`);

    const pose = document.createElement("a-entity");
    pose.setAttribute("position", m.model.position || "0 0 0");
    pose.setAttribute("rotation", m.model.rotation || "0 0 0");

    const spin = document.createElement("a-entity");
    spin.classList.add("spin");

    const model = document.createElement("a-entity");
    const s = m.model.scale || 1;
    model.setAttribute("scale", `${s} ${s} ${s}`);

    const url = await ambilModel(m.model.src);
    if (url) {
      model.setAttribute("gltf-model", `url(${url})`);
      model.addEventListener("model-loaded", () => siapkanModel(m.id, model.getObject3D("mesh")));
      model.addEventListener("model-error", () => {
        console.warn("Model gagal dimuat, pakai placeholder:", m.model.src);
        model.removeAttribute("gltf-model");
        pasangPlaceholder(m, model);
      });
    } else {
      console.info(`[${m.id}] ${m.model.src} belum ada -> model placeholder dipakai.`);
      pasangPlaceholder(m, model);
    }

    spin.appendChild(model);
    pose.appendChild(spin);
    // Model TIDAK ditaruh langsung di dalam target MindAR. Ia ditaruh di entitas "ikut"
    // yang mengejar posisi postcard dengan halus (lerp + zona diam), supaya tidak tremor.
    const ikut = document.createElement("a-entity");
    ikut.classList.add("ikut");
    ikut.setAttribute("visible", "false");
    ikut.appendChild(pose);
    scene.appendChild(target);
    scene.appendChild(ikut);
    state.ikut[m.id] = { el: ikut, target, pose, model, skala: s, sudahAda: false, hilangSejak: 0 };

    target.addEventListener("targetFound", () => onFound(m));
    target.addEventListener("targetLost", () => onLost(m));

    preload.selesai++;
    updatePreload();
  }

  function pasangPlaceholder(m, model) {
    const ph = buatPlaceholder(m.model.placeholder);
    model.appendChild(ph);
    // Tunggu semua primitif selesai dibuat, baru catat bagian-bagiannya.
    setTimeout(() => siapkanModel(m.id, model.object3D), 300);
  }

  // Simpan material asli (di-clone supaya sorotan tidak bocor ke model lain)
  function siapkanModel(id, root) {
    if (!root) return;
    const materials = [];
    root.traverse((o) => {
      if (!o.isMesh) return;
      o.material = o.material.clone();
      materials.push({
        mesh: o,
        emissive: o.material.emissive ? o.material.emissive.clone() : null,
        emissiveIntensity: o.material.emissiveIntensity,
        opacity: o.material.opacity,
        transparent: o.material.transparent,
      });
    });
    // "parts" = anak langsung yang bernama (dipakai untuk efek bongkar)
    const parts = [];
    root.traverse((o) => {
      if (o !== root && o.name && /^(GC|MS|AS|GAS|PC)_/i.test(o.name) && !/^(GC|MS|AS|GAS|PC)_/i.test(o.parent.name || "")) {
        parts.push({ obj: o, asal: o.position.clone() });
      }
    });
    // Animasi dari Blender (klip glTF), diputar dengan THREE.AnimationMixer
    let mixer = null;
    const m = CFG.markers.find((x) => x.id === id);
    const anim = m && m.model.animasi;
    const clips = root.animations || [];
    if (anim && clips.length) {
      mixer = new THREE.AnimationMixer(root);
      const klip = THREE.AnimationClip.findByName(clips, anim.klip) || clips[0];
      mixer.clipAction(klip).play();
      mixer.timeScale = anim.kecepatan || 1;
    }
    const md = { root, materials, parts, mixer };
    if (m) siapkanModul(md, m);
    if (m) buatAlur(md, m);
    state.models[id] = md;
    if (state.aktif && state.aktif.id === id) aturTombolAnim();
  }

  /* ------------------------------------------------------------------ */
  /* 4b. Analisis model: kotak tiap modul + jalur alur proses            */
  /* ------------------------------------------------------------------ */
  // Objek aliran/partikel animasi: tidak dihitung sebagai modul & tidak bisa diketuk
  const BUKAN_MODUL = /^(LC_(Flow|Tube)|GAS_Flow|GC_Band|MS_Ion(_|$))/i;
  const AWALAN_MODUL = /^(LC|GC|MS|AS|GAS|DATA)_/;
  const _m4 = new THREE.Matrix4();
  const _b3 = new THREE.Box3();

  // Kotak (bounding box) semua mesh yang lolos `saring`, dalam koordinat lokal `wadah`
  function boxLokal(wadah, saring) {
    wadah.updateMatrixWorld(true);
    const inv = wadah.matrixWorld.clone().invert();
    const box = new THREE.Box3();
    wadah.traverse((o) => {
      if (!o.isMesh || !o.geometry || !saring(o)) return;
      if (!o.geometry.boundingBox) o.geometry.computeBoundingBox();
      _b3.copy(o.geometry.boundingBox).applyMatrix4(_m4.multiplyMatrices(inv, o.matrixWorld));
      box.union(_b3);
    });
    return box;
  }
  const bukanAliran = (o) => {
    for (let p = o; p; p = p.parent) if (BUKAN_MODUL.test(p.name || "")) return false;
    return true;
  };

  function siapkanModul(md, m) {
    // Wadah = objek induk yang anak-anaknya adalah modul (UHPLC: "LC_UHPLC", GC-MS: "GCMS")
    let wadah = null;
    md.root.traverse((o) => { if (!wadah && o.children.filter((c) => AWALAN_MODUL.test(c.name)).length > 2) wadah = o; });
    md.wadah = wadah || md.root;
    md.modul = [];
    md.kotakSemua = boxLokal(md.wadah, bukanAliran);
    md.wadah.children.forEach((obj) => {
      if (!obj.name || BUKAN_MODUL.test(obj.name)) return;
      const box = boxLokal(md.wadah, (o) => bukanAliran(o) && cocokBagian(o, md.root, obj.name));
      if (box.isEmpty()) return;
      const cfg = (m.modul || []).find((x) => obj.name.toLowerCase().startsWith(x.part.toLowerCase()));
      md.modul.push({ obj, box, cfg, asalPos: obj.position.clone(), asalScale: obj.scale.clone() });
    });
  }

  // Gambar teks ke kanvas -> tekstur sprite (label 3D)
  function kanvasLabel(teksLabel, aktif) {
    const c = document.createElement("canvas");
    c.width = 512; c.height = 128;
    const g = c.getContext("2d");
    g.font = "700 46px Ubuntu, system-ui, sans-serif";
    const w = Math.min(500, g.measureText(teksLabel).width + 60);
    const x = (512 - w) / 2;
    g.fillStyle = aktif ? "#ff8a1f" : "#1f4a57";
    g.beginPath(); g.roundRect ? g.roundRect(x, 20, w, 88, 44) : g.rect(x, 20, w, 88); g.fill();
    g.strokeStyle = "#ffffff"; g.lineWidth = 5; g.stroke();
    g.fillStyle = "#fff"; g.textAlign = "center"; g.textBaseline = "middle";
    g.fillText(teksLabel, 256, 66);
    return c;
  }
  function kanvasNomor(n) {
    const c = document.createElement("canvas");
    c.width = c.height = 128;
    const g = c.getContext("2d");
    g.fillStyle = "#14c2b8"; g.beginPath(); g.arc(64, 64, 54, 0, Math.PI * 2); g.fill();
    g.strokeStyle = "#fff"; g.lineWidth = 8; g.stroke();
    g.fillStyle = "#fff"; g.font = "700 64px Ubuntu, system-ui, sans-serif";
    g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(String(n), 64, 70);
    return c;
  }
  const matAtas = (opt) => Object.assign(new THREE.MeshBasicMaterial(opt), { depthTest: false, depthWrite: false, transparent: true });

  // Jalur alur proses: garis menyala yang melewati tiap modul berurutan + nomor + label
  function buatAlur(md, m) {
    const langkah = (m.diagram && m.diagram.langkah) || [];
    const titik = [];
    langkah.forEach((l, i) => {
      const b = boxLokal(md.wadah, (o) => bukanAliran(o) && cocokBagian(o, md.root, l.part));
      if (b.isEmpty()) return;
      const c = b.getCenter(new THREE.Vector3());
      const pusat = c.clone();
      c.z = b.max.z + 0.03; // sedikit di depan modul
      // Besar zoom saat langkah ini aktif: modul kecil di-zoom lebih banyak
      const sA = md.kotakSemua.getSize(new THREE.Vector3()), sB = b.getSize(new THREE.Vector3());
      const zoom = THREE.MathUtils.clamp((0.6 * Math.max(sA.x, sA.y)) / Math.max(sB.x, sB.y, 0.001), 1, CFG.app.zoomAlurMaks || 2.5);
      titik.push({ i, pos: c, pusat, zoom });
    });
    if (titik.length < 2) return;
    const grup = new THREE.Group();
    grup.name = "ALUR";
    grup.visible = false;
    const kurva = new THREE.CatmullRomCurve3(titik.map((t) => t.pos), false, "centripetal");
    const seg = (titik.length - 1) * 24, rad = 8;
    const dasar = new THREE.Mesh(new THREE.TubeGeometry(kurva, seg, 0.006, rad), matAtas({ color: "#14c2b8", opacity: 0.45 }));
    const nyala = new THREE.Mesh(new THREE.TubeGeometry(kurva, seg, 0.011, rad), matAtas({ color: "#ff8a1f", opacity: 0.95 }));
    nyala.geometry.setDrawRange(0, 0);
    const bola = new THREE.Mesh(new THREE.SphereGeometry(0.022, 16, 12), matAtas({ color: "#fff3e0" }));
    const halo = new THREE.Mesh(new THREE.SphereGeometry(0.04, 16, 12), matAtas({ color: "#ff8a1f", opacity: 0.35 }));
    bola.add(halo);
    [dasar, nyala, bola, halo].forEach((o, k) => (o.renderOrder = 990 + k));
    grup.add(dasar, nyala, bola);
    const nomor = titik.map((t) => {
      const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(kanvasNomor(t.i + 1)), depthTest: false, depthWrite: false }));
      sp.position.copy(t.pos); sp.scale.setScalar(0.05); sp.renderOrder = 995;
      grup.add(sp);
      return sp;
    });
    const label = new THREE.Sprite(new THREE.SpriteMaterial({ depthTest: false, depthWrite: false }));
    label.scale.set(0.34, 0.085, 1); label.renderOrder = 996; label.visible = false;
    grup.add(label);
    md.wadah.add(grup);
    md.alur = { grup, kurva, titik, nyala, bola, nomor, label, seg, rad, pos: 0, tujuan: 0, labelUntuk: -1 };
  }

  // Posisi alur (indeks titik, boleh pecahan) -> gambar garis & bola
  function gambarAlur(a, now) {
    const n = a.titik.length;
    const t = Math.max(0, Math.min(1, a.pos / (n - 1)));
    a.nyala.geometry.setDrawRange(0, Math.floor(t * a.seg) * a.rad * 6);
    a.kurva.getPoint(t, a.bola.position);
    // Saat auto zoom, nomor/label/bola dikecilkan balik supaya ukurannya di layar tetap
    const iz = 1 / (a.skalaZoom || 1);
    a.bola.scale.setScalar((1 + 0.25 * Math.sin(now / 160)) * iz);
    a.nomor.forEach((sp, k) => sp.scale.setScalar((k <= a.pos + 0.01 ? 0.065 : 0.045) * iz));
    a.label.scale.set(0.34 * iz, 0.085 * iz, 1);
  }

  function tampilAlur(on) {
    Object.values(state.models).forEach((md) => md.alur && (md.alur.grup.visible = !!on));
  }

  // Langkah diagram ke-i dipilih -> bola bergerak ke modul itu + label muncul
  function alurKe(i) {
    const md = state.aktif && state.models[state.aktif.id];
    const a = md && md.alur;
    if (!a) return;
    const k = a.titik.findIndex((t) => t.i === i);
    if (k < 0) return;
    if (k < a.pos - 0.01) a.pos = k; // mundur (atau mulai ulang dari 1) = lompat langsung
    a.tujuan = k;
    if (a.labelUntuk !== i) {
      const l = state.aktif.diagram.langkah[i];
      if (a.label.material.map) a.label.material.map.dispose();
      a.label.material.map = new THREE.CanvasTexture(kanvasLabel(`${i + 1}. ${l.label}`, true));
      a.label.material.needsUpdate = true;
      a.label.position.copy(a.titik[k].pos).add(new THREE.Vector3(0, 0.075, 0.02));
      a.label.visible = true;
      a.labelUntuk = i;
    }
  }

  /* ------------------------------------------------------------------ */
  /* 5. Sorot bagian model sesuai langkah diagram                        */
  /* ------------------------------------------------------------------ */
  function cocokBagian(mesh, root, awalan) {
    const a = awalan.toLowerCase();
    for (let o = mesh; o && o !== root.parent; o = o.parent) {
      if ((o.name || "").toLowerCase().startsWith(a)) return true;
    }
    return false;
  }

  // awalan = bagian yang disorot. opsi.nyala (oranye menyala, default true), opsi.redup (opacity bagian lain)
  function sorot(awalan, opsi = {}) {
    const md = state.aktif && state.models[state.aktif.id];
    if (!md) return;
    const nyala = opsi.nyala !== false, redup = opsi.redup ?? 0.25;
    let ketemu = 0;
    md.materials.forEach((x) => {
      const mat = x.mesh.material;
      const kena = awalan && cocokBagian(x.mesh, md.root, awalan);
      if (kena) ketemu++;
      const glow = kena && nyala;
      if (mat.emissive) mat.emissive.copy(glow ? new THREE.Color("#ff7a1a") : x.emissive);
      if (mat.emissive) mat.emissiveIntensity = glow ? 0.55 : x.emissiveIntensity;
      mat.transparent = awalan && !kena ? true : x.transparent;
      mat.opacity = awalan && !kena ? redup : x.opacity;
      mat.depthWrite = !(awalan && !kena);
      mat.needsUpdate = true;
    });
    if (awalan && !ketemu) toast("Bagian ini belum ditandai di model 3D");
  }

  /* ------------------------------------------------------------------ */
  /* 6. Mulai AR                                                         */
  /* ------------------------------------------------------------------ */
  function sceneSiap() {
    return new Promise((r) => (scene.hasLoaded ? r() : scene.addEventListener("loaded", r, { once: true })));
  }

  async function init() {
    await sceneSiap();
    const st = CFG.app.stabil || {};
    const opsiFilter = ["filterMinCF", "filterBeta", "warmupTolerance", "missTolerance"]
      .filter((k) => st[k] != null).map((k) => `${k}: ${st[k]}`).join("; ");
    scene.setAttribute(
      "mindar-image",
      `imageTargetSrc: ${CFG.app.targetSrc}; maxTrack: ${CFG.app.maxTrack || 1}; autoStart: false; uiLoading: no; uiScanning: no; uiError: no` +
        (opsiFilter ? "; " + opsiFilter : "")
    );
    await Promise.all(CFG.markers.map(bangunTarget));
    updatePreload();
  }
  const siap = init();

  $("#btn-mulai").addEventListener("click", mulai);
  $("#btn-coba-lagi").addEventListener("click", () => location.reload());
  $("#btn-kembali-scan").addEventListener("click", berhenti);

  async function mulai() {
    const btn = $("#btn-mulai");
    btn.disabled = true;
    btn.textContent = "Membuka kamera…";
    if (state.started) return; // sudah jalan
    // Minta izin kamera di sini (langsung dari ketukan pengguna) supaya
    // kita bisa tahu jenis error-nya (ditolak / tidak ada kamera / dipakai app lain).
    try {
      const st = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" }, audio: false });
      st.getTracks().forEach((t) => t.stop());
    } catch (e) {
      return tampilError(e && e.name);
    }
    await siap;
    tampil(null);
    $("#topbar").hidden = false;
    $("#scan-guide").hidden = false;
    $("#chip-nama").textContent = "Cari postcard…";
    scene.addEventListener("arReady", onReady, { once: true });
    scene.addEventListener("arError", () => tampilError("VIDEO_FAIL"), { once: true });
    scene.systems["mindar-image-system"].start();
    state.started = true;
    btn.disabled = false;
    btn.textContent = "Mulai";
  }

  // Tombol kembali di layar scan: matikan kamera, balik ke Petunjuk
  function berhenti() {
    try { scene.systems["mindar-image-system"].stop(); } catch (e) { /* abaikan */ }
    state.started = false;
    state.aktif = null;
    clearTimeout(state.tipsTimer);
    stopPlay(); tutupFokus(true); sorot(null); tampilAlur(false);
    state.kunci = false; aturTombolKunci();
    Object.values(state.ikut).forEach((k) => { k.sudahAda = false; k.el.object3D.visible = false; });
    ["#topbar", "#scan-guide", "#actions", "#sheet-diagram", "#sheet-modul", "#detail", "#scan-tips"].forEach((s) => ($(s).hidden = true));
    tampil("#petunjuk");
  }

  function onReady() {
    clearTimeout(state.tipsTimer);
    state.tipsTimer = setTimeout(() => ($("#scan-tips").hidden = !!state.aktif), (CFG.app.tipsSetelahDetik || 8) * 1000);
  }

  function tampilError(nama) {
    const ios = /iPhone|iPad|iPod/i.test(navigator.userAgent);
    const pesan = {
      NotAllowedError: [
        "Izin kamera ditolak",
        "Website butuh kamera untuk mengenali postcard.",
        ios
          ? ["Buka Pengaturan > Safari > Kamera, pilih 'Izinkan'.", "Atau ketuk ikon 'aA' di bilah alamat > Pengaturan Situs Web > Kamera > Izinkan.", "Kembali ke sini lalu ketuk Coba lagi."]
          : ["Ketuk ikon gembok/pengaturan di sebelah alamat website.", "Pilih Izin > Kamera > Izinkan.", "Ketuk Coba lagi."],
      ],
      NotFoundError: ["Kamera tidak ditemukan", "Perangkat ini tidak punya kamera yang bisa dipakai.", ["Coba buka link ini di HP."]],
      NotReadableError: ["Kamera sedang dipakai", "Kamera sedang dipakai aplikasi lain.", ["Tutup aplikasi kamera / video call lain.", "Ketuk Coba lagi."]],
    }[nama] || [
      "Kamera tidak bisa dibuka",
      "Browser ini mungkin belum mendukung AR di web, atau halaman tidak dibuka lewat HTTPS.",
      ["Pakai Chrome (Android) atau Safari (iPhone) versi terbaru.", "Pastikan alamat diawali https://", "Kalau dibuka dari Instagram/WhatsApp, pilih 'Buka di browser'."],
    ];
    $("#error-judul").textContent = pesan[0];
    $("#error-isi").textContent = pesan[1];
    $("#error-langkah").innerHTML = "";
    pesan[2].forEach((t) => {
      const li = document.createElement("li");
      li.textContent = t;
      $("#error-langkah").appendChild(li);
    });
    tampil("#error");
  }

  /* ------------------------------------------------------------------ */
  /* 7. Target ditemukan / hilang                                        */
  /* ------------------------------------------------------------------ */
  function onFound(m) {
    // Posisi dikunci & postcard lain ikut tertangkap kamera (mis. orang lain sedang scan): abaikan
    if (state.kunci && state.aktif && state.aktif.id !== m.id) return;
    clearTimeout(state.tipsTimer);
    $("#scan-guide").hidden = true;
    $("#scan-tips").hidden = true;
    if (!state.aktif || state.aktif.id !== m.id) isiKonten(m);
    state.aktif = m;
    $("#chip-nama").textContent = m.nama;
    $("#actions").hidden = false;
    aturTombolAnim();
    if (state.fokus) terapkanSorotFokus();
    else if (state.langkah >= 0 && !$("#sheet-diagram").hidden) pilihLangkah(state.langkah);
    if (!state.hintKetuk) {
      state.hintKetuk = true;
      setTimeout(() => toast("Ketuk bagian alat untuk melihat lebih dekat"), 900);
    }
  }

  function onLost() {
    if (state.kunci) return; // posisi dikunci: model tetap tampil
    $("#scan-guide").hidden = false;
    toast("Postcard tidak terlihat, arahkan kamera lagi");
  }

  // Teks dengan penanda [CEK AHLI] diberi warna oranye supaya mudah dicek
  function teks(el, str) {
    el.textContent = "";
    String(str || "").split(/(\[[^\]]+\])/).forEach((bag) => {
      if (!bag) return;
      if (/^\[.*\]$/.test(bag)) {
        const c = document.createElement("span"); c.className = "cek"; c.textContent = bag; el.appendChild(c);
      } else el.appendChild(document.createTextNode(bag));
    });
    return el;
  }

  function isiKonten(m) {
    $("#chip-nama").textContent = m.nama;

    // Halaman Detail
    const fig = $("#dt-gambar");
    fig.hidden = !m.gambar;
    if (m.gambar) { fig.querySelector("img").src = m.gambar; fig.querySelector("img").alt = "Diagram alur " + m.nama; }
    $("#dt-nama").textContent = m.nama;
    $("#dt-panjang").textContent = m.namaPanjang || "";
    teks($("#dt-lokasi"), m.lokasi || "Penempatan Lab");
    const tl = $("#dt-timeline");
    tl.innerHTML = "";
    const blok = (judul, warna, isiFn) => {
      const li = document.createElement("li");
      const dot = document.createElement("span"); dot.className = "dot"; dot.style.setProperty("--c", warna);
      const h = document.createElement("h3"); h.textContent = judul;
      li.append(dot, h); isiFn(li); tl.appendChild(li);
    };
    blok("Fungsi", "#1559d6", (li) => {
      if (m.ringkas) li.appendChild(teks(document.createElement("p"), m.ringkas));
      const f = m.fungsi || (m.info && m.info[0] && m.info[0].isi);
      if (f) li.appendChild(teks(document.createElement("p"), f));
    });
    const langkah = (m.diagram && m.diagram.langkah) || [];
    if (langkah.length) blok("Mekanisme Alat", "#ffd66b", (li) => {
      const ol = document.createElement("ol");
      langkah.forEach((l) => {
        const x = document.createElement("li");
        const b = document.createElement("b"); b.textContent = l.label + ". ";
        x.append(b); teks(x.appendChild(document.createElement("span")), l.isi); ol.appendChild(x);
      });
      li.appendChild(ol);
    });
    (m.fungsi ? m.info || [] : (m.info || []).slice(1)).forEach((b) =>
      blok(b.judul, "#14c2b8", (li) => li.appendChild(teks(document.createElement("p"), b.isi)))
    );

    // Diagram
    $("#diag-judul").textContent = (m.diagram && m.diagram.judul) || "Alur proses";
    const flow = $("#diag-flow");
    flow.innerHTML = "";
    ((m.diagram && m.diagram.langkah) || []).forEach((l, i) => {
      const li = document.createElement("li");
      const b = document.createElement("button");
      b.dataset.i = i;
      const no = document.createElement("span"); no.className = "no"; no.textContent = i + 1;
      const lbl = document.createElement("span"); lbl.className = "lbl"; lbl.textContent = l.label;
      const th = document.createElement("span"); th.className = "tahap"; th.textContent = l.tahap || "";
      b.append(no, lbl, th);
      b.addEventListener("click", () => { stopPlay(); pilihLangkah(i); });
      li.appendChild(b);
      flow.appendChild(li);
    });
    $("#diag-detail").textContent = "Ketuk salah satu langkah, atau tekan Putar alur untuk melihat aliran cairan di model 3D.";
    state.langkah = -1;
    tutupFokus(true);

    document.querySelector('[data-act="bongkar"]').hidden = !(m.fitur && m.fitur.bongkar);
  }

  /* ------------------------------------------------------------------ */
  /* 8. Panel & tombol                                                   */
  /* ------------------------------------------------------------------ */
  function bukaSheet(id) {
    if (id && state.fokus) tutupFokus();
    ["#sheet-diagram"].forEach((s) => ($(s).hidden = s !== id || !$(s).hidden));
    const diagBuka = !$("#sheet-diagram").hidden;
    tampilAlur(diagBuka);
    if (!diagBuka) { stopPlay(); if (!state.fokus) sorot(null); }
    else if (state.langkah < 0) pilihLangkah(0);
  }
  document.querySelectorAll("[data-close]").forEach((b) =>
    b.addEventListener("click", () => bukaSheet(null))
  );

  $("#actions").addEventListener("click", (e) => {
    const b = e.target.closest("[data-act]");
    if (!b) return;
    const act = b.dataset.act;
    if (act === "detail") { bukaSheet(null); $("#detail").hidden = false; $("#detail").scrollTop = 0; }
    if (act === "diagram") bukaSheet("#sheet-diagram");
    if (act === "anim") { state.anim = !state.anim; aturTombolAnim(); }
    if (act === "putar") {
      state.putar = !state.putar;
      b.setAttribute("aria-pressed", state.putar);
    }
    if (act === "kunci") {
      state.kunci = !state.kunci;
      aturTombolKunci();
      toast(state.kunci ? "Posisi dikunci. HP boleh digeser, model tetap diam" : "Kunci dilepas, model ikut postcard lagi");
      const k = state.aktif && state.ikut[state.aktif.id];
      if (!state.kunci && k && !k.target.object3D.visible) onLost();
    }
    if (act === "bongkar") {
      state.bongkar = !state.bongkar;
      b.setAttribute("aria-pressed", state.bongkar);
    }
  });

  document.querySelectorAll("[data-tutup-detail]").forEach((b) =>
    b.addEventListener("click", () => ($("#detail").hidden = true))
  );

  function aturTombolKunci() {
    const b = document.querySelector('[data-act="kunci"]');
    b.setAttribute("aria-pressed", state.kunci);
    b.textContent = state.kunci ? "Lepas kunci" : "Kunci posisi";
  }

  function aturTombolAnim() {
    const b = document.querySelector('[data-act="anim"]');
    const md = state.aktif && state.models[state.aktif.id];
    b.hidden = !(md && md.mixer);
    b.setAttribute("aria-pressed", state.anim);
    b.textContent = state.anim ? "Jeda animasi" : "Putar animasi";
  }

  function pilihLangkah(i) {
    const m = state.aktif;
    const daftar = (m && m.diagram && m.diagram.langkah) || [];
    if (!daftar.length) return;
    i = (i + daftar.length) % daftar.length;
    state.langkah = i;
    document.querySelectorAll("#diag-flow button").forEach((b) => b.classList.toggle("on", +b.dataset.i === i));
    const l = daftar[i];
    teks($("#diag-detail"), `${i + 1}. ${l.label}: ${l.isi}`);
    const aktifBtn = document.querySelector(`#diag-flow button[data-i="${i}"]`);
    if (aktifBtn) aktifBtn.scrollIntoView({ block: "nearest", behavior: "smooth" });
    sorot(l.part, { redup: CFG.app.redupAlur ?? 0.8 });
    alurKe(i);
  }
  $("#diag-prev").addEventListener("click", () => { stopPlay(); pilihLangkah(state.langkah - 1); });
  $("#diag-next").addEventListener("click", () => { stopPlay(); pilihLangkah(state.langkah + 1); });
  $("#diag-play").addEventListener("click", () => (state.playTimer ? stopPlay() : startPlay()));

  function startPlay() {
    $("#diag-play").setAttribute("aria-pressed", "true");
    $("#diag-play").textContent = "Jeda";
    pilihLangkah(state.langkah + 1);
    state.playTimer = setInterval(() => pilihLangkah(state.langkah + 1), CFG.app.detikPerLangkah ? CFG.app.detikPerLangkah * 1000 : 3500);
  }
  function stopPlay() {
    clearInterval(state.playTimer);
    state.playTimer = null;
    $("#diag-play").setAttribute("aria-pressed", "false");
    $("#diag-play").textContent = "Putar alur";
  }

  let toastTimer;
  function toast(t) {
    const el = $("#toast");
    el.textContent = t;
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => (el.hidden = true), 2200);
  }

  /* ------------------------------------------------------------------ */
  /* 9. Putar (otomatis & geser jari) + Bongkar (fase lanjut, eksperimen) */
  /* ------------------------------------------------------------------ */
  let drag = null, tekan = null;
  const canvasEl = () => scene.canvas;
  window.addEventListener("pointerdown", (e) => {
    if (e.target !== canvasEl()) return;
    drag = e.clientX;
    tekan = { x: e.clientX, y: e.clientY, t: performance.now() };
  });
  window.addEventListener("pointerup", (e) => {
    // Ketukan singkat (bukan geser) -> cek bagian alat yang diketuk
    if (tekan && !pinch && Math.hypot(e.clientX - tekan.x, e.clientY - tekan.y) < 12 && performance.now() - tekan.t < 500) {
      ketuk(e.clientX, e.clientY);
    }
    tekan = null;
  });
  window.addEventListener("pointermove", (e) => {
    if (drag === null || pinch) return;
    putarSemua((e.clientX - drag) * 0.01);
    drag = e.clientX;
  });
  window.addEventListener("pointerup", () => (drag = null));

  // Cubit 2 jari (pinch) untuk perbesar / perkecil model (0,5x sampai 3x)
  let pinch = null, zoom = 1;
  const jarak = (t) => Math.hypot(t[0].clientX - t[1].clientX, t[0].clientY - t[1].clientY);
  window.addEventListener("touchstart", (e) => {
    if (e.touches.length === 2) { pinch = { d: jarak(e.touches), z: zoom }; drag = null; }
  }, { passive: true });
  window.addEventListener("touchmove", (e) => {
    if (!pinch || e.touches.length !== 2) return;
    zoom = Math.max(0.5, Math.min(3, pinch.z * jarak(e.touches) / pinch.d));
    document.querySelectorAll(".spin").forEach((s) => s.object3D.scale.setScalar(zoom));
  }, { passive: true });
  window.addEventListener("touchend", (e) => { if (e.touches.length < 2) pinch = null; });

  function putarSemua(rad) {
    document.querySelectorAll(".spin").forEach((s) => (s.object3D.rotation.y += rad));
  }

  const tmpBox = new THREE.Box3();
  const tmpV = new THREE.Vector3();
  let bongkarT = 0; // 0 = rapat, 1 = terbongkar
  let last = performance.now();
  function loop(now) {
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    if (state.putar) putarSemua(dt * 0.6);
    if (state.anim) Object.values(state.models).forEach((md) => md.mixer && md.mixer.update(dt));
    ikutiPostcard(dt, now);
    angkatModel(dt);
    animasiFokus(dt);
    zoomAlur(dt);
    Object.values(state.models).forEach((md) => {
      const a = md.alur;
      if (!a || !a.grup.visible) return;
      if (a.pos < a.tujuan) a.pos = Math.min(a.tujuan, a.pos + dt * 1.1); // kecepatan aliran: ~1 modul / detik
      gambarAlur(a, now);
    });

    const tujuan = state.bongkar ? 1 : 0;
    if (bongkarT !== tujuan) {
      bongkarT += Math.sign(tujuan - bongkarT) * dt * 2;
      bongkarT = Math.max(0, Math.min(1, bongkarT));
      const ease = bongkarT * bongkarT * (3 - 2 * bongkarT);
      Object.values(state.models).forEach((md) => {
        md.parts.forEach((p) => {
          if (!p.arah) {
            // arah = dari tengah model ke tengah bagian (horizontal + sedikit ke atas)
            tmpBox.setFromObject(p.obj).getCenter(tmpV);
            p.obj.parent.worldToLocal(tmpV);
            p.arah = new THREE.Vector3(tmpV.x, 0.35, tmpV.z * 2 + 0.2).normalize().multiplyScalar(0.3);
          }
          p.obj.position.copy(p.asal).addScaledVector(p.arah, ease);
        });
      });
    }
    requestAnimationFrame(loop);
  }
  requestAnimationFrame(loop);

  /* ------------------------------------------------------------------ */
  /* 10. Anti tremor: model mengejar pose postcard dengan halus          */
  /* ------------------------------------------------------------------ */
  const _p = new THREE.Vector3(), _q = new THREE.Quaternion(), _s = new THREE.Vector3();
  function ikutiPostcard(dt, now) {
    const S = CFG.app.stabil || {};
    const zona = S.zonaDiam ?? 0.006, zonaSdt = S.zonaDiamSudut ?? 0.6;
    Object.entries(state.ikut).forEach(([id, k]) => {
      const o = k.el.object3D, t = k.target.object3D;
      if (!o || !t) return;
      if (state.kunci && o.visible) return; // dikunci: diam di tempat walau postcard sudah tidak terlihat
      if (state.kunci && state.aktif && state.aktif.id !== id) return; // postcard lain tidak dimunculkan saat dikunci
      if (t.visible) {
        t.matrix.decompose(_p, _q, _s);
        k.hilangSejak = 0;
        if (!k.sudahAda) {
          o.position.copy(_p); o.quaternion.copy(_q); o.scale.copy(_s);
          k.sudahAda = true;
        } else {
          const lebar = _s.x || 1;
          const dPos = o.position.distanceTo(_p) / lebar;          // dalam satuan lebar postcard
          const dSdt = THREE.MathUtils.radToDeg(o.quaternion.angleTo(_q));
          // Gerakan besar dikejar lebih cepat, getaran kecil diredam kuat (zona diam lunak)
          const cepat = dPos > 0.08 || dSdt > 8 ? 2.5 : 1;
          const a = 1 - Math.exp(-dt * (S.responsif || 10) * cepat);
          const fPos = dPos < zona ? (dPos / zona) ** 2 : 1;
          const fSdt = dSdt < zonaSdt ? (dSdt / zonaSdt) ** 2 : 1;
          o.position.lerp(_p, a * fPos);
          o.quaternion.slerp(_q, a * fSdt);
          o.scale.lerp(_s, a);
        }
        o.visible = true;
      } else if (k.sudahAda) {
        if (!k.hilangSejak) k.hilangSejak = now;
        if (now - k.hilangSejak > (S.tahanHilangMs ?? 600)) { o.visible = false; k.sudahAda = false; }
      }
    });
  }

  // Saat panel bawah terbuka, model digeser naik sedikit supaya tidak tertutup panel
  let angkat = 0;
  function angkatModel(dt) {
    const panel = !$("#sheet-diagram").hidden || !$("#sheet-modul").hidden;
    const tujuan = panel ? CFG.app.angkatSaatPanel ?? 0.3 : 0;
    if (Math.abs(angkat - tujuan) < 1e-4) return;
    angkat += (tujuan - angkat) * (1 - Math.exp(-dt * 8));
    Object.values(state.ikut).forEach((k) => {
      const o = k.pose.object3D;
      if (o.userData.y0 === undefined) o.userData.y0 = o.position.y;
      o.position.y = o.userData.y0 + angkat;
    });
  }

  /* ------------------------------------------------------------------ */
  /* 10b. Auto zoom: saat Alur proses terbuka, model di-zoom ke modul     */
  /*      langkah yang sedang aktif (seperti kamera mendekat)              */
  /* ------------------------------------------------------------------ */
  const _rel = new THREE.Matrix4();
  function zoomAlur(dt) {
    Object.entries(state.models).forEach(([id, md]) => {
      const k = state.ikut[id];
      if (!md.alur || !md.kotakSemua || !k || !k.model) return;
      const a = md.alur;
      const cA = md.kotakSemua.getCenter(new THREE.Vector3());
      let tc = cA, tz = 1;
      const aktif = CFG.app.zoomAlur !== false && state.aktif && state.aktif.id === id &&
        a.grup.visible && state.langkah >= 0 && !state.fokus;
      if (aktif) {
        const t = a.titik.find((x) => x.i === state.langkah);
        if (t) { tc = t.pusat; tz = t.zoom; }
      }
      if (!md.zoom) md.zoom = { c: cA.clone(), z: 1 };
      const zm = md.zoom;
      if (!aktif && zm.z < 1.001 && zm.c.distanceTo(cA) < 1e-4) return; // sudah normal
      const f = 1 - Math.exp(-dt * (CFG.app.zoomKecepatan || 2.5));
      zm.c.lerp(tc, f);
      zm.z += (tz - zm.z) * f;
      a.skalaZoom = zm.z;
      // Titik di koordinat wadah -> koordinat lokal entitas model
      const o = k.model.object3D;
      md.wadah.updateWorldMatrix(true, false);
      _rel.copy(o.matrixWorld).invert().multiply(md.wadah.matrixWorld);
      const cm = zm.c.clone().applyMatrix4(_rel), am = cA.clone().applyMatrix4(_rel);
      // Pusat modul aktif ditaruh di tempat pusat alat semula, lalu diperbesar
      o.scale.setScalar(k.skala * zm.z);
      o.position.copy(am.multiplyScalar(k.skala)).sub(cm.multiplyScalar(k.skala * zm.z));
    });
  }

  /* ------------------------------------------------------------------ */
  /* 11. Ketuk bagian alat -> modul membesar & maju, bagian lain redup   */
  /* ------------------------------------------------------------------ */
  const ray = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  function ketuk(x, y) {
    const m = state.aktif;
    const md = m && state.models[m.id];
    const k = m && state.ikut[m.id];
    if (!md || !md.modul || !md.modul.length || !k || !k.el.object3D.visible) return;
    const r = canvasEl().getBoundingClientRect();
    ndc.set(((x - r.left) / r.width) * 2 - 1, -((y - r.top) / r.height) * 2 + 1);
    scene.object3D.updateMatrixWorld(true);
    ray.setFromCamera(ndc, scene.camera);
    const hits = ray.intersectObjects(md.modul.map((x) => x.obj), true);
    for (const h of hits) {
      if (!bukanAliran(h.object)) continue;
      let o = h.object;
      while (o && o.parent !== md.wadah) o = o.parent;
      const mod = md.modul.find((x) => x.obj === o);
      if (mod) { if (!state.fokus || state.fokus.mod !== mod) bukaFokus(md, mod); return; }
    }
  }

  function bukaFokus(md, mod) {
    if (!$("#sheet-diagram").hidden) { $("#sheet-diagram").hidden = true; stopPlay(); tampilAlur(false); }
    if (state.fokus && state.fokus.mod !== mod) resetModul(state.fokus.mod);
    // Target: pusat modul pindah ke depan-tengah alat, diperbesar sampai ~70% ukuran alat
    const A = md.kotakSemua, B = mod.box;
    const cA = A.getCenter(new THREE.Vector3()), sA = A.getSize(new THREE.Vector3());
    const cB = B.getCenter(new THREE.Vector3()), sB = B.getSize(new THREE.Vector3());
    // Bagian kecil (mis. kuadrupol GC-MS) boleh diperbesar lebih banyak, maks `app.fokusMaks` kali
    const skala = THREE.MathUtils.clamp((0.5 * Math.max(sA.x, sA.y)) / Math.max(sB.x, sB.y, 0.001), 1.2, CFG.app.fokusMaks || 3);
    const P = new THREE.Vector3(cA.x, cA.y, A.max.z + sB.z * skala * 0.5 + 0.06);
    mod.tujuanPos = P.sub(cB.clone().multiplyScalar(skala)).add(mod.asalPos);
    mod.tujuanScale = skala;
    state.fokus = { md, mod, cfg: mod.cfg };
    state.fokusT = 0;
    terapkanSorotFokus();

    const cfg = mod.cfg || {};
    $("#mod-nama").textContent = cfg.nama || mod.obj.name.replace(AWALAN_MODUL, "").replace(/_/g, " ");
    teks($("#mod-isi"), cfg.isi || "Penjelasan bagian ini belum ditulis di config.js. [CEK AHLI]");
    const daftar = (state.aktif.diagram && state.aktif.diagram.langkah) || [];
    const idx = cfg.langkah ? daftar.findIndex((l) => l.id === cfg.langkah) : -1;
    $("#mod-langkah").hidden = idx < 0;
    if (idx >= 0) $("#mod-langkah").textContent = `Langkah ${idx + 1} dari ${daftar.length} di alur proses · ${daftar[idx].tahap || ""}`;
    $("#sheet-modul").hidden = false;
  }

  function terapkanSorotFokus() {
    if (state.fokus) sorot(state.fokus.mod.obj.name, { nyala: false, redup: CFG.app.redupFokus ?? 0.65 });
  }

  function resetModul(mod) {
    mod.obj.position.copy(mod.asalPos);
    mod.obj.scale.copy(mod.asalScale);
  }

  // langsung = tanpa animasi (dipakai saat ganti marker / keluar AR)
  function tutupFokus(langsung) {
    $("#sheet-modul").hidden = true;
    if (!state.fokus) return;
    if (langsung) { resetModul(state.fokus.mod); state.fokus = null; state.fokusT = 0; sorot(null); return; }
    state.fokus.keluar = true;
  }
  document.querySelectorAll("[data-tutup-fokus]").forEach((b) => b.addEventListener("click", () => tutupFokus()));

  function animasiFokus(dt) {
    const f = state.fokus;
    if (!f) return;
    state.fokusT = THREE.MathUtils.clamp(state.fokusT + (f.keluar ? -dt : dt) * 2.2, 0, 1);
    const t = state.fokusT, e = t * t * (3 - 2 * t);
    const mod = f.mod;
    mod.obj.position.lerpVectors(mod.asalPos, mod.tujuanPos, e);
    mod.obj.scale.copy(mod.asalScale).multiplyScalar(1 + (mod.tujuanScale - 1) * e);
    if (f.keluar && t === 0) { resetModul(mod); state.fokus = null; sorot(null); }
  }

  // Untuk uji di laptop: window.__ar.onFound(AR_CONFIG.markers[0])
  window.__ar = { state, onFound, onLost, pilihLangkah, sorot, ketuk, bukaFokus, tutupFokus, bukaSheet };
})();
