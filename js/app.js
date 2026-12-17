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
    target.appendChild(pose);
    scene.appendChild(target);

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
    state.models[id] = { root, materials, parts, mixer };
    if (state.aktif && state.aktif.id === id) aturTombolAnim();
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

  function sorot(awalan) {
    const md = state.aktif && state.models[state.aktif.id];
    if (!md) return;
    let ketemu = 0;
    md.materials.forEach((x) => {
      const mat = x.mesh.material;
      const kena = awalan && cocokBagian(x.mesh, md.root, awalan);
      if (kena) ketemu++;
      if (mat.emissive) mat.emissive.copy(kena ? new THREE.Color("#ff7a1a") : x.emissive);
      if (mat.emissive) mat.emissiveIntensity = kena ? 0.55 : x.emissiveIntensity;
      mat.transparent = awalan && !kena ? true : x.transparent;
      mat.opacity = awalan && !kena ? 0.25 : x.opacity;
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
    scene.setAttribute(
      "mindar-image",
      `imageTargetSrc: ${CFG.app.targetSrc}; maxTrack: ${CFG.app.maxTrack || 1}; autoStart: false; uiLoading: no; uiScanning: no; uiError: no`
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
    stopPlay(); sorot(null);
    ["#topbar", "#scan-guide", "#actions", "#sheet-diagram", "#detail", "#scan-tips"].forEach((s) => ($(s).hidden = true));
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
    clearTimeout(state.tipsTimer);
    $("#scan-guide").hidden = true;
    $("#scan-tips").hidden = true;
    if (!state.aktif || state.aktif.id !== m.id) isiKonten(m);
    state.aktif = m;
    $("#chip-nama").textContent = m.nama;
    $("#actions").hidden = false;
    aturTombolAnim();
    if (state.langkah >= 0) pilihLangkah(state.langkah);
  }

  function onLost() {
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
    $("#diag-detail").textContent = "Ketuk salah satu langkah untuk melihat bagiannya di model 3D.";
    state.langkah = -1;

    document.querySelector('[data-act="bongkar"]').hidden = !(m.fitur && m.fitur.bongkar);
  }

  /* ------------------------------------------------------------------ */
  /* 8. Panel & tombol                                                   */
  /* ------------------------------------------------------------------ */
  function bukaSheet(id) {
    ["#sheet-diagram"].forEach((s) => ($(s).hidden = s !== id || !$(s).hidden));
    if ($("#sheet-diagram").hidden) { stopPlay(); sorot(null); }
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
    if (act === "bongkar") {
      state.bongkar = !state.bongkar;
      b.setAttribute("aria-pressed", state.bongkar);
    }
  });

  document.querySelectorAll("[data-tutup-detail]").forEach((b) =>
    b.addEventListener("click", () => ($("#detail").hidden = true))
  );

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
    sorot(l.part);
  }
  $("#diag-prev").addEventListener("click", () => { stopPlay(); pilihLangkah(state.langkah - 1); });
  $("#diag-next").addEventListener("click", () => { stopPlay(); pilihLangkah(state.langkah + 1); });
  $("#diag-play").addEventListener("click", () => (state.playTimer ? stopPlay() : startPlay()));

  function startPlay() {
    $("#diag-play").setAttribute("aria-pressed", "true");
    $("#diag-play").textContent = "Jeda";
    pilihLangkah(state.langkah + 1);
    state.playTimer = setInterval(() => pilihLangkah(state.langkah + 1), 3500);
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
  let drag = null;
  const canvasEl = () => scene.canvas;
  window.addEventListener("pointerdown", (e) => { if (e.target === canvasEl()) drag = e.clientX; });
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

  // Untuk uji di laptop: window.__ar.onFound(AR_CONFIG.markers[0])
  window.__ar = { state, onFound, onLost, pilihLangkah, sorot };
})();
