# -*- coding: utf-8 -*-
"""
mdl_001_gcms.py  —  Model 3D sistem GC-MS (autosampler + GC + MS + gas pembawa) + animasi cara kerja
Project: Postcard AR BBPOM (MindAR + A-Frame). Gaya flat, aksen teal + oranye,
TANPA komputer, TANPA logo / tulisan merek pabrikan.
Referensi bentuk: foto lab GC-MS BBPOM Mataram (autosampler rel di atas, unit MS kiri,
unit GC kanan, tabung gas di belakang kiri).

CARA PAKAI
----------
A) Di Blender (GUI): buka tab Scripting > Open file ini > Run Script.
   Model + animasi langsung dibangun (detail "tinggi"). Tekan Spasi untuk play.

B) Lewat command line (bisa juga dengan modul Python `bpy`):
   blender -b -P mdl_001_gcms.py -- --detail ar --glb mdl_001_gcms.glb
   blender -b -P mdl_001_gcms.py -- --detail tinggi --blend mdl_001_gcms.blend --render preview.png
   Opsi:
     --detail tinggi|ar   tinggi = segmen lebih halus (render/presentasi), ar = ringan (web AR di HP)
     --glb PATH           export .glb (animasi ikut, 1 klip bernama "GCMS_Animasi")
     --blend PATH         simpan file .blend
     --render PATH        render preview (Cycles CPU). Frame dipilih dengan --frame N
     --frame N            frame untuk render (default 200)
     --cam jauh|dekat|depan  sudut kamera render (dekat = isi oven GC + ruang vakum MS, depan = tampak depan)

STRUKTUR NAMA (anak langsung "GCMS" = modul yang bisa diketuk / disorot di web AR)
-----------------------------------------------------------------------------------
GAS_Supply        tabung gas pembawa (GAS_Cylinder, GAS_Regulator, GAS_Line, GAS_Flow_*)
AS_Autosampler    autosampler: AS_Rail, AS_Head (AS_Syringe, AS_Plunger), AS_Tray_1/2, AS_WashStation, AS_Shield
GC_Unit           badan GC + pintu oven (GC_Body, GC_Door, GC_Screen)
GC_Injector       injektor (port suntik di atas GC)
GC_Oven           isi oven: GC_Oven_Fan, GC_Oven_Grille, GC_Column_Coil, GC_Column_Ends, GC_Band_* (pita senyawa)
MS_Unit           badan MS + pintu depan (MS_Body, MS_Door)
MS_TransferLine   saluran transfer GC -> MS
MS_Vacuum         ruang vakum + pompa turbo (MS_VacuumChamber, MS_TurboPump, MS_TurboPump_Rotor)
MS_IonSource      sumber ion (+ MS_IonSource_Glow)
MS_Quadrupole     4 batang kuadrupol (+ MS_Ion_* ion yang terbang)
MS_Detector       detektor (+ MS_Detector_Flash)
DATA_Chromatogram panel kromatogram (TIC) + DATA_Spectrum_* spektrum massa

TIMELINE ANIMASI (24 fps, 288 frame = 12 detik, loop)
------------------------------------------------------
terus     gas pembawa (tetes teal) mengalir dari tabung > regulator > GC; kipas oven & pompa turbo berputar
f0-20     pintu oven GC & pintu MS terbuka
f20-68    kepala autosampler ke vial, jarum turun, plunger menarik sampel
f68-118   kepala ke injektor, jarum menyuntik sampel ke port injeksi (f96-106)
f104-226  di kolom: sampel terpisah jadi 3 pita warna (keluar bergantian di f170, f198, f226)
tiap pita masuk MS: sumber ion menyala > ion terbang lewat kuadrupol > kilat di detektor
          > puncak muncul di kromatogram + spektrum massanya tampil
f118-166  kepala kembali, jarum dicuci di stasiun cuci
f264-284  pintu menutup, grafik di-reset
Catatan: jalur gas, injektor dan sambungan kolom disederhanakan untuk edukasi. [CEK AHLI]
"""
import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix

# ---------------------------------------------------------------- argumen
def _args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    o = {"detail": "tinggi", "glb": None, "blend": None, "render": None, "frame": 200, "cam": "jauh"}
    i = 0
    while i < len(a):
        k = a[i].lstrip("-")
        if k in o and i + 1 < len(a):
            o[k] = a[i + 1]; i += 2
        else:
            i += 1
    o["frame"] = int(o["frame"])
    return o

ARG = _args()
HI = ARG["detail"] != "ar"
SEG = 32 if HI else 14          # segmen silinder umum
SEG_S = 16 if HI else 8         # segmen silinder kecil
SEG_BOT = 40 if HI else 18      # segmen lathe (tabung gas)
SEG_TUBE = 8 if HI else 5       # sisi selang / kolom
BEV = 2 if HI else 1            # segmen bevel

FPS, F_END = 24, 288

# ---------------------------------------------------------------- scene bersih
bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene
SC.render.fps = FPS
SC.frame_start, SC.frame_end = 0, F_END
SC.unit_settings.system = 'METRIC'
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'

# ---------------------------------------------------------------- material
def _lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def hexc(h):
    h = h.lstrip("#")
    return tuple(_lin(int(h[i:i + 2], 16)) for i in (0, 2, 4))

def mat(name, hx, rough=0.5, metal=0.0, emit=None, estr=0.0, alpha=1.0, double=False):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*hexc(hx), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*hexc(emit), 1)
        b.inputs["Emission Strength"].default_value = estr
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        for attr, val in (("blend_method", "BLEND"), ("surface_render_method", "BLENDED")):
            try:
                setattr(m, attr, val)
            except Exception:
                pass
    m.use_backface_culling = not double
    m.diffuse_color = (*hexc(hx), alpha)
    return m

M = {
    "body":   mat("M_Body", "#eef1f2", 0.45),
    "panel":  mat("M_Panel", "#d6dbde", 0.5),
    "grey":   mat("M_Grey", "#a5adb3", 0.5),
    "dark":   mat("M_DarkGrey", "#4a535a", 0.55),
    "pad":    mat("M_TopPad", "#35414a", 0.6),
    "side":   mat("M_SideTeal", "#1f7a99", 0.45),
    "glass":  mat("M_GlassDark", "#0f1316", 0.12),
    "silver": mat("M_Silver", "#c3c9ce", 0.3, 0.8),
    "steel":  mat("M_Steel", "#d0d5d9", 0.3, 1.0),
    "inner":  mat("M_Interior", "#1b1f23", 0.8),
    "white":  mat("M_White", "#ffffff", 0.5),
    "led":    mat("M_LED", "#2bff6a", 0.4, emit="#2bff6a", estr=4.0),
    "red":    mat("M_RedMark", "#d9342b", 0.5),
    "teal":   mat("M_Teal", "#0e7c80", 0.4),
    "screen": mat("M_Screen", "#0d2f4a", 0.2, emit="#0d2f4a", estr=1.0),
    "scrbar": mat("M_ScreenBar", "#1e6a8f", 0.3, emit="#1e6a8f", estr=1.5),
    "scrtile":mat("M_ScreenTile", "#14c2b8", 0.3, emit="#14c2b8", estr=1.2),
    "scrtil2":mat("M_ScreenTile2", "#ff8a1f", 0.3, emit="#ff8a1f", estr=1.2),
    "orange": mat("M_Orange", "#ff8a1f", 0.4, emit="#ff8a1f", estr=0.6),
    "heater": mat("M_Heater", "#e07a2c", 0.5, emit="#e07a2c", estr=0.3),
    "column": mat("M_Column", "#c8892f", 0.35, 0.4),
    "band1":  mat("M_Band1", "#ff8a1f", 0.4, emit="#ff8a1f", estr=2.0),
    "band2":  mat("M_Band2", "#ffd23f", 0.4, emit="#ffd23f", estr=2.0),
    "band3":  mat("M_Band3", "#b05cff", 0.4, emit="#b05cff", estr=2.0),
    "drop":   mat("M_FlowGas", "#14c2b8", 0.3, emit="#14c2b8", estr=1.5),
    "glowis": mat("M_IonSourceGlow", "#ffb347", 0.3, emit="#ffb347", estr=5.0),
    "flash":  mat("M_DetectorFlash", "#e9fbff", 0.2, emit="#7fe8ff", estr=6.0),
    "chamb":  mat("M_ChamberGlass", "#dff2f5", 0.05, alpha=0.22, double=True),
    "trans":  mat("M_TransferSheath", "#ffd2a6", 0.1, alpha=0.35, double=True),
    "acryl":  mat("M_Acrylic", "#e6f6f8", 0.05, alpha=0.25, double=True),
    "amber":  mat("M_AmberWindow", "#e8b45a", 0.1, alpha=0.35, double=True),
    "vial":   mat("M_VialGlass", "#e9f6fb", 0.05, alpha=0.45),
    "vliq":   mat("M_VialSample", "#ffb46b", 0.3, alpha=0.8),
    "capr":   mat("M_VialCapRed", "#d8322f", 0.45),
    "capb":   mat("M_VialCapBlue", "#2d4fc8", 0.45),
    "capw":   mat("M_VialCapWhite", "#f4f4f4", 0.45),
    "copper": mat("M_Copper", "#c4733a", 0.3, 0.9),
    "cyl":    mat("M_GasCylinder", "#4f7f9c", 0.45, 0.2),
    "gauge":  mat("M_GaugeFace", "#f6f6f2", 0.4),
    "plot":   mat("M_PlotBg", "#0c1a22", 0.4, alpha=0.85),
    "plotfr": mat("M_PlotFrame", "#14c2b8", 0.4, emit="#14c2b8", estr=1.0),
    "axis":   mat("M_PlotAxis", "#a9c7cf", 0.5, emit="#a9c7cf", estr=0.6),
    "rubber": mat("M_Rubber", "#111111", 0.9),
}

# ---------------------------------------------------------------- mesh builder
def _orient(axis):
    if isinstance(axis, str):
        axis = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}[axis]
    q = Vector((0, 0, 1)).rotation_difference(Vector(axis).normalized())
    return q.to_matrix().to_4x4()

class MB:
    """Kumpulkan banyak primitif (beda material) ke 1 mesh = draw call lebih sedikit."""
    def __init__(self):
        self.bm = bmesh.new(); self.mats = []

    def _put(self, t, m, smooth_fn=None):
        if m not in self.mats:
            self.mats.append(m)
        idx = self.mats.index(m)
        for f in t.faces:
            f.material_index = idx
            f.smooth = bool(smooth_fn(f)) if smooth_fn else False
        me = bpy.data.meshes.new("_tmp"); t.to_mesh(me); t.free()
        self.bm.from_mesh(me); bpy.data.meshes.remove(me)
        return self

    def box(self, c, s, m, bev=0.0, rot=None):
        t = bmesh.new()
        R = Matrix.Rotation(math.radians(rot[1]), 4, rot[0]) if rot else Matrix()
        bmesh.ops.create_cube(t, size=1.0, matrix=Matrix.Translation(c) @ R @ Matrix.Diagonal((*s, 1)))
        if bev > 0:
            bmesh.ops.bevel(t, geom=list(t.edges), offset=bev, segments=BEV, profile=0.5,
                            affect='EDGES', clamp_overlap=True)
        return self._put(t, m)

    def cyl(self, c, r, d, m, axis="Z", segs=None, r2=None, caps=True):
        t = bmesh.new()
        ax = _orient(axis)
        bmesh.ops.create_cone(t, cap_ends=caps, cap_tris=False, segments=segs or SEG,
                              radius1=r, radius2=r if r2 is None else r2, depth=d,
                              matrix=Matrix.Translation(c) @ ax)
        axv = (ax @ Vector((0, 0, 1, 0))).xyz
        return self._put(t, m, lambda f: abs(f.normal.dot(axv)) < 0.9)

    def sphere(self, c, r, m, segs=None, scale=(1, 1, 1)):
        t = bmesh.new()
        s = segs or SEG_S
        bmesh.ops.create_uvsphere(t, u_segments=s, v_segments=max(4, s // 2), radius=r,
                                  matrix=Matrix.Translation(c) @ Matrix.Diagonal((*scale, 1)))
        return self._put(t, m, lambda f: True)

    def lathe(self, prof, c, m, segs=None, cap_bot=True, cap_top=False):
        """prof = [(radius, z), ...] dari bawah ke atas."""
        t = bmesh.new(); s = segs or SEG_BOT; rings = []
        for r, z in prof:
            rings.append([t.verts.new((c[0] + r * math.cos(2 * math.pi * k / s),
                                       c[1] + r * math.sin(2 * math.pi * k / s), c[2] + z))
                          for k in range(s)])
        for i in range(len(rings) - 1):
            for k in range(s):
                a, b = rings[i][k], rings[i][(k + 1) % s]
                t.faces.new((a, b, rings[i + 1][(k + 1) % s], rings[i + 1][k]))
        if cap_bot:
            t.faces.new(list(reversed(rings[0])))
        if cap_top:
            t.faces.new(rings[-1])
        return self._put(t, m, lambda f: len(f.verts) == 4)

    def torus(self, c, R, r, m, axis="Z", seg_major=None, seg_minor=None):
        t = bmesh.new(); A = _orient(axis)
        sm, sn = seg_major or SEG, seg_minor or SEG_S // 2 + 2; rings = []
        for i in range(sm):
            u = 2 * math.pi * i / sm
            rings.append([t.verts.new(Vector(c) + (A @ Vector(((R + r * math.cos(2 * math.pi * k / sn)) * math.cos(u),
                                                               (R + r * math.cos(2 * math.pi * k / sn)) * math.sin(u),
                                                               r * math.sin(2 * math.pi * k / sn), 0))).xyz)
                          for k in range(sn)])
        for i in range(sm):
            for k in range(sn):
                t.faces.new((rings[i][k], rings[(i + 1) % sm][k], rings[(i + 1) % sm][(k + 1) % sn], rings[i][(k + 1) % sn]))
        bmesh.ops.recalc_face_normals(t, faces=list(t.faces))
        return self._put(t, m, lambda f: True)

    def tube(self, pts, r, m, sides=None):
        """Sapuan lingkaran sepanjang polyline (selang)."""
        s = sides or SEG_TUBE; t = bmesh.new(); P = [Vector(p) for p in pts]
        T = []
        for i in range(len(P)):
            a = P[max(i - 1, 0)]; b = P[min(i + 1, len(P) - 1)]
            T.append((b - a).normalized())
        n = T[0].orthogonal().normalized(); rings = []
        for i, p in enumerate(P):
            if i > 0:
                n = (T[i - 1].rotation_difference(T[i]) @ n)
                n = (n - T[i] * n.dot(T[i])).normalized()
            bvec = T[i].cross(n)
            rings.append([t.verts.new(p + r * (math.cos(2 * math.pi * k / s) * n + math.sin(2 * math.pi * k / s) * bvec))
                          for k in range(s)])
        for i in range(len(rings) - 1):
            for k in range(s):
                t.faces.new((rings[i][k], rings[i][(k + 1) % s], rings[i + 1][(k + 1) % s], rings[i + 1][k]))
        return self._put(t, m, lambda f: True)

    def poly(self, verts2d, y, m, z0=0.0):
        """Bidang datar (x,z) menghadap depan pada kedalaman y (untuk kurva puncak dsb)."""
        t = bmesh.new()
        vs = [t.verts.new((x, y, z + z0)) for x, z in verts2d]
        t.faces.new(vs)
        return self._put(t, m)

ROOT = None

def empty(name, parent=None, loc=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.05
    SC.collection.objects.link(e)
    e.location = loc
    e.parent = parent if parent else ROOT
    return e

def obj(name, mb, parent=None, loc=(0, 0, 0), mesh=None):
    if mesh is None:
        mesh = bpy.data.meshes.new(name)
        mb.bm.to_mesh(mesh); mb.bm.free()
        for m in mb.mats:
            mesh.materials.append(m)
    o = bpy.data.objects.new(name, mesh)
    SC.collection.objects.link(o)
    o.parent = parent if parent else ROOT
    o.location = loc
    return o

# ---------------------------------------------------------------- path helpers
def round_path(pts, rad=0.02, segs=6):
    P = [Vector(p) for p in pts]; out = [P[0]]
    for i in range(1, len(P) - 1):
        a, b, c = P[i - 1], P[i], P[i + 1]
        la, lc = (b - a).length, (c - b).length
        if la < 1e-6 or lc < 1e-6:
            continue
        d = min(rad, la * 0.45, lc * 0.45)
        p0 = b + (a - b).normalized() * d; p2 = b + (c - b).normalized() * d
        for k in range(segs + 1):
            u = k / segs
            out.append((1 - u) ** 2 * p0 + 2 * (1 - u) * u * b + u * u * p2)
    out.append(P[-1])
    clean = [out[0]]
    for p in out[1:]:
        if (p - clean[-1]).length > 1e-5:
            clean.append(p)
    return clean

class PathS:
    def __init__(self, pts):
        self.p = pts; self.L = [0.0]
        for i in range(1, len(pts)):
            self.L.append(self.L[-1] + (pts[i] - pts[i - 1]).length)
        self.total = self.L[-1]
    def at(self, t):
        d = max(0.0, min(1.0, t)) * self.total
        for i in range(1, len(self.L)):
            if self.L[i] >= d:
                seg = self.L[i] - self.L[i - 1]
                u = 0 if seg == 0 else (d - self.L[i - 1]) / seg
                return self.p[i - 1].lerp(self.p[i], u)
        return self.p[-1]

def key(o, path, f, val):
    setattr(o, path, val) if path != "rotation_euler" else None
    if path == "rotation_euler":
        o.rotation_euler = val
    o.keyframe_insert(data_path=path, frame=f)

def ease(u):
    return 0.5 - 0.5 * math.cos(math.pi * max(0, min(1, u)))


# ================================================================ TATA LETAK
# Satuan meter, mendekati ukuran asli. Depan alat menghadap -Y (= +Z di glTF).
D = 0.60
YF = -D / 2
H = 0.47                     # tinggi unit GC & MS
MX0, MX1 = -0.40, -0.06      # unit MS (kiri)
GX0, GX1 = -0.055, 0.42      # unit GC (kanan)
ROOT = bpy.data.objects.new("GCMS", None)
SC.collection.objects.link(ROOT)
ROOT.location = (0.05, 0, 0)   # supaya keseluruhan alat kira-kira di tengah (x=0)
ROOT.parent = None

DOORS = []   # (obj, axis_index, sudut_buka_derajat)

def shell(mb, x0, x1, z0, z1, cav=None, m=None):
    """Badan kotak. cav=(cx0,cx1,cz0,cz1,depth) membuat rongga di depan (isi terlihat saat pintu dibuka)."""
    m = m or M["body"]
    W = x1 - x0; Hh = z1 - z0; cx = (x0 + x1) / 2
    if not cav:
        mb.box((cx, 0, z0 + Hh / 2), (W, D, Hh), m, 0.004)
        return
    a0, a1, b0, b1, dep = cav
    mb.box((cx, (YF + dep + D / 2) / 2, z0 + Hh / 2), (W, D / 2 - (YF + dep), Hh), m, 0.004)
    yc = YF + dep / 2
    mb.box(((x0 + a0) / 2, yc, z0 + Hh / 2), (a0 - x0, dep, Hh), m)
    mb.box(((a1 + x1) / 2, yc, z0 + Hh / 2), (x1 - a1, dep, Hh), m)
    mb.box(((a0 + a1) / 2, yc, (z0 + b0) / 2), (a1 - a0, dep, b0 - z0), m)
    mb.box(((a0 + a1) / 2, yc, (b1 + z1) / 2), (a1 - a0, dep, z1 - b1), m)
    e = 0.0015
    mb.box(((a0 + a1) / 2, YF + dep - e, (b0 + b1) / 2), (a1 - a0, 2 * e, b1 - b0), M["inner"])
    mb.box((a0 + e, yc, (b0 + b1) / 2), (2 * e, dep, b1 - b0), M["inner"])
    mb.box((a1 - e, yc, (b0 + b1) / 2), (2 * e, dep, b1 - b0), M["inner"])
    mb.box(((a0 + a1) / 2, yc, b0 + e), (a1 - a0, dep, 2 * e), M["inner"])
    mb.box(((a0 + a1) / 2, yc, b1 - e), (a1 - a0, dep, 2 * e), M["inner"])

def helix_x(cx, cz, R, a0, a1, y0, y1, n):
    """Heliks dengan sumbu Y (kolom kapiler di oven)."""
    return [Vector((cx + R * math.cos(a0 + (a1 - a0) * k / n), y0 + (y1 - y0) * k / n,
                    cz + R * math.sin(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]

def helix_ax(cy, cz, R, a0, a1, x0, x1, n):
    """Heliks dengan sumbu X (gulungan selang tembaga gas)."""
    return [Vector((x0 + (x1 - x0) * k / n, cy + R * math.cos(a0 + (a1 - a0) * k / n),
                    cz + R * math.sin(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]

# ================================================================ UNIT GC (kanan)
gc = empty("GC_Unit")
CAV_GC = (GX0 + 0.035, GX0 + 0.30, 0.06, 0.41, 0.30)
mb = MB()
shell(mb, GX0, GX1, 0, H, CAV_GC)
mb.box((GX1 + 0.006, 0.01, H / 2), (0.014, D - 0.02, H - 0.01), M["side"], 0.004)        # panel samping teal
mb.box(((GX0 + GX1) / 2, YF - 0.002, 0.016), (GX1 - GX0, 0.006, 0.03), M["side"])        # plint bawah
yP = YF - 0.003
sx0 = GX0 + 0.318
mb.box(((sx0 + GX1 - 0.01) / 2, yP, H / 2 + 0.012), (GX1 - 0.01 - sx0, 0.006, H - 0.07), M["panel"], 0.003)
mb.box((GX1 - 0.045, yP - 0.004, H / 2 + 0.012), (0.045, 0.003, H - 0.12), M["grey"], 0.003)  # strip kanan
mb.box(((sx0 + GX1 - 0.07) / 2, yP - 0.0035, H - 0.05), (0.06, 0.002, 0.018), M["white"])      # label polos
if HI:
    for k in range(6):   # kisi ventilasi samping
        mb.box((GX1 + 0.0135, 0.02 + k * 0.035, H * 0.55), (0.002, 0.012, H * 0.45), M["side"])
# bantalan penutup di atas GC (2x2), satu berisi injektor
for px in (GX0 + 0.24, GX0 + 0.34):
    for py in (YF + 0.12, YF + 0.24):
        mb.box((px, py, H + 0.006), (0.088, 0.1, 0.012), M["pad"], 0.003)
obj("GC_Body", mb, gc)

# pintu oven (engsel di kanan, membuka ke depan-kanan)
HXG = GX0 + 0.31
def LG(x, y, z):
    return (x - HXG, y - YF, z)
gd = MB()
gd.box(LG((GX0 + 0.02 + HXG) / 2, YF - 0.008, 0.2375), (HXG - GX0 - 0.02, 0.012, 0.415), M["panel"], 0.006)
gd.box(LG((GX0 + 0.02 + HXG) / 2, YF - 0.0145, 0.17), (HXG - GX0 - 0.06, 0.002, 0.24), M["body"], 0.003)
gd.box(LG(GX0 + 0.045, YF - 0.022, 0.22), (0.012, 0.014, 0.10), M["grey"], 0.004)        # pegangan
gd.box(LG(GX0 + 0.29, YF - 0.0155, 0.425), (0.012, 0.002, 0.012), M["red"])              # tanda merah
door_gc = obj("GC_Door", gd, gc, loc=(HXG, YF, 0))
DOORS.append((door_gc, 2, 100))
# layar sentuh (ikut pintu)
sc = MB()
S0, S1, Z0s, Z1s = GX0 + 0.13, GX0 + 0.27, 0.305, 0.415
yS = YF - 0.0155
sc.box(LG((S0 + S1) / 2, yS, (Z0s + Z1s) / 2), (S1 - S0 + 0.012, 0.003, Z1s - Z0s + 0.012), M["dark"], 0.002)
sc.box(LG((S0 + S1) / 2, yS - 0.002, (Z0s + Z1s) / 2), (S1 - S0, 0.002, Z1s - Z0s), M["screen"])
sc.box(LG((S0 + S1) / 2, yS - 0.003, Z0s + 0.006), (S1 - S0, 0.001, 0.008), M["scrbar"])
sc.cyl(LG(S0 + 0.035, yS - 0.003, (Z0s + Z1s) / 2 + 0.005), 0.024, 0.001, M["scrbar"], "Y", SEG_S)
sc.sphere(LG(S0 + 0.035, yS - 0.004, (Z0s + Z1s) / 2 + 0.005), 0.014, M["scrtile"], 10, (1, 0.2, 1))
for i in range(3):
    for j in range(2):
        sc.box(LG(S0 + 0.075 + i * 0.022, yS - 0.003, Z0s + 0.04 + j * 0.03), (0.016, 0.001, 0.02),
               M["scrtil2" if (i + j) % 3 == 0 else "scrtile"])
obj("GC_Screen", sc, door_gc)

# injektor di atas GC
IX, IY = GX0 + 0.24, YF + 0.12
INJ_TOP = H + 0.045
mb = MB()
mb.cyl((IX, IY, H + 0.022), 0.02, 0.02, M["silver"], "Z")
mb.cyl((IX, IY, H + 0.038), 0.011, 0.014, M["steel"], "Z", SEG_S)
mb.cyl((IX, IY, INJ_TOP), 0.006, 0.002, M["rubber"], "Z", SEG_S)                 # septum
mb.cyl((IX + 0.026, IY, H + 0.022), 0.003, 0.03, M["silver"], "X", 8)           # saluran gas
inj = empty("GC_Injector")
obj("GC_Injector_Body", mb, inj)

# isi oven: kipas + kisi + kolom kapiler bergulung
CX, CZ, CR = GX0 + 0.155, 0.235, 0.085
YB = YF + CAV_GC[4]
oven = empty("GC_Oven")
mb = MB()
mb.torus((CX, YB - 0.006, CZ), 0.07, 0.0025, M["steel"], "Y")
mb.torus((CX, YB - 0.006, CZ), 0.045, 0.0025, M["steel"], "Y")
for k in range(8):
    a = k * math.pi / 4
    mb.box((CX + 0.035 * math.cos(a), YB - 0.006, CZ + 0.035 * math.sin(a)), (0.07, 0.003, 0.003), M["steel"], 0, ("Y", -math.degrees(a)))
obj("GC_Oven_Grille", mb, oven)
mb = MB()
mb.cyl((0, 0, 0), 0.012, 0.012, M["silver"], "Y", SEG_S)
for k in range(6):
    a = k * 60
    mb.box((0.03 * math.cos(math.radians(a)), 0, 0.03 * math.sin(math.radians(a))), (0.05, 0.003, 0.016), M["grey"], 0, ("Y", -a))
fan = obj("GC_Oven_Fan", mb, oven, loc=(CX, YB - 0.02, CZ))

NT = 4
HN = (40 if HI else 20) * NT
y_c0, y_c1 = YF + 0.12, YF + 0.20
coil = helix_x(CX, CZ, CR, 0.0, NT * 2 * math.pi + math.pi, y_c0, y_c1, HN)
mb = MB()
mb.tube(coil, 0.0022, M["column"])
for dy in (YF + 0.115, YF + 0.205):     # keranjang/gantungan kolom
    mb.torus((CX, dy, CZ), CR, 0.002, M["steel"], "Y")
for k in range(4):
    a = k * math.pi / 2 + math.pi / 4
    mb.box((CX + CR * math.cos(a), YF + 0.16, CZ + CR * math.sin(a)), (0.004, 0.095, 0.004), M["steel"])
mb.cyl((CX, YF + 0.16, CZ + CR + 0.07), 0.003, 0.15, M["steel"], "Z", 8)   # batang gantungan ke atap oven
obj("GC_Column_Coil", mb, oven)

# ================================================================ UNIT MS (kiri)
ms = empty("MS_Unit")
CAV_MS = (MX0 + 0.045, MX1 - 0.03, 0.07, 0.41, 0.30)
mb = MB()
shell(mb, MX0, MX1 - 0.004, 0, H, CAV_MS)
mb.box((MX0 - 0.006, 0.01, H / 2), (0.014, D - 0.02, H - 0.01), M["side"], 0.004)
mb.box(((MX0 + MX1) / 2, YF - 0.002, 0.016), (MX1 - MX0, 0.006, 0.03), M["side"])
if HI:
    for k in range(6):
        mb.box((MX0 - 0.0135, 0.02 + k * 0.035, H * 0.55), (0.002, 0.012, H * 0.45), M["side"])
obj("MS_Body", mb, ms)

# pintu MS (engsel di kiri, membuka ke depan-kiri)
HXM = MX0 + 0.04
def LM(x, y, z):
    return (x - HXM, y - YF, z)
md = MB()
DW = (MX1 - 0.025) - HXM
md.box(LM(HXM + DW / 2, YF - 0.008, 0.24), (DW, 0.012, 0.37), M["panel"], 0.006)
md.box(LM(HXM + DW / 2, YF - 0.0145, 0.12), (DW - 0.03, 0.002, 0.10), M["body"], 0.003)
md.box(LM(HXM + DW / 2, YF - 0.0155, 0.07), (0.05, 0.002, 0.04), M["grey"], 0.003)       # ceruk bawah
for k in range(4):   # lampu status
    md.cyl(LM(HXM + 0.03 + k * 0.022, YF - 0.016, 0.39), 0.004, 0.003, M["led" if k < 3 else "dark"], "Y", 10)
md.box(LM(HXM + 0.06, YF - 0.016, 0.33), (0.075, 0.003, 0.03), M["grey"], 0.004)        # panel tombol
md.cyl(LM(HXM + 0.04, YF - 0.0185, 0.33), 0.005, 0.003, M["led"], "Y", 10)
md.box(LM(HXM + 0.075, YF - 0.0185, 0.33), (0.02, 0.002, 0.006), M["white"])
# pelat logam + kenop "bunga" (katup ventilasi)
PX = HXM + DW - 0.075
md.box(LM(PX, YF - 0.016, 0.28), (0.10, 0.004, 0.17), M["steel"], 0.003)
md.box(LM(PX, YF - 0.0185, 0.28), (0.07, 0.002, 0.13), M["silver"], 0.002)
md.cyl(LM(PX, YF - 0.022, 0.29), 0.022, 0.006, M["white"], "Y", SEG)
for k in range(5):
    a = math.radians(90 + k * 72)
    md.cyl(LM(PX + 0.022 * math.cos(a), YF - 0.022, 0.29 + 0.022 * math.sin(a)), 0.009, 0.006, M["white"], "Y", SEG_S)
md.cyl(LM(PX, YF - 0.026, 0.29), 0.007, 0.004, M["grey"], "Y", SEG_S)
md.box(LM(HXM + 0.05, YF - 0.0155, 0.24), (0.06, 0.002, 0.03), M["white"])              # label polos
door_ms = obj("MS_Door", md, ms, loc=(HXM, YF, 0))
DOORS.append((door_ms, 2, -100))

# isi MS: ruang vakum (kaca) + sumber ion + kuadrupol + detektor + pompa turbo
CHY, CHZ = YF + 0.15, 0.25
CH0, CH1 = MX0 + 0.065, MX1 - 0.04
ISX = MX1 - 0.07              # sumber ion (dekat GC)
Q0, Q1 = ISX - 0.03, MX0 + 0.12
DETX = MX0 + 0.095
mb = MB()
mb.cyl(((CH0 + CH1) / 2, CHY, CHZ), 0.06, CH1 - CH0, M["chamb"], "X", SEG, caps=False)
for x in (CH0, CH1):
    mb.torus((x, CHY, CHZ), 0.06, 0.005, M["steel"], "X")
mb.cyl((CH0 - 0.004, CHY, CHZ), 0.064, 0.006, M["steel"], "X")
vac = empty("MS_Vacuum")
obj("MS_VacuumChamber", mb, vac)

mb = MB()
mb.box((ISX, CHY, CHZ), (0.028, 0.03, 0.03), M["steel"], 0.002)
mb.cyl((ISX - 0.018, CHY, CHZ), 0.012, 0.004, M["silver"], "X", SEG_S)
for k, dx in enumerate((0.023, 0.028)):
    mb.torus((ISX - dx, CHY, CHZ), 0.01, 0.0015, M["silver"], "X", SEG_S, 6)    # lensa ion
isrc = empty("MS_IonSource")
obj("MS_IonSource_Body", mb, isrc)
mb = MB(); mb.sphere((0, 0, 0), 0.009, M["glowis"], 12)
is_glow = obj("MS_IonSource_Glow", mb, isrc, loc=(ISX, CHY - 0.016, CHZ))

mb = MB()
for sy in (-1, 1):
    for sz in (-1, 1):
        mb.cyl(((Q0 + Q1) / 2, CHY + sy * 0.011, CHZ + sz * 0.011), 0.0045, Q0 - Q1, M["steel"], "X", SEG_S)
for x in (Q0 - 0.008, Q1 + 0.008):
    mb.torus((x, CHY, CHZ), 0.02, 0.003, M["white"], "X", SEG_S, 6)
quad = empty("MS_Quadrupole")
obj("MS_Quadrupole_Rods", mb, quad)

mb = MB()
mb.cyl((DETX, CHY, CHZ), 0.02, 0.026, M["silver"], "X", SEG)
mb.cyl((DETX + 0.02, CHY, CHZ), 0.006, 0.016, M["orange"], "X", SEG_S, r2=0.016)   # corong dinoda
det = empty("MS_Detector")
obj("MS_Detector_Body", mb, det)
mb = MB(); mb.sphere((0, 0, 0), 0.012, M["flash"], 12)
det_flash = obj("MS_Detector_Flash", mb, det, loc=(DETX + 0.03, CHY, CHZ))

TPX = (CH0 + CH1) / 2
mb = MB()
mb.cyl((TPX, CHY, 0.13), 0.042, 0.10, M["steel"], "Z")
mb.cyl((TPX, CHY, 0.183), 0.03, 0.01, M["silver"], "Z")
mb.cyl((TPX + 0.05, CHY, 0.10), 0.006, 0.04, M["dark"], "X", SEG_S)
obj("MS_TurboPump", mb, vac)
mb = MB()
mb.cyl((0, 0, 0), 0.008, 0.012, M["silver"], "Z", SEG_S)
for k in range(8):
    a = k * 45
    mb.box((0.017 * math.cos(math.radians(a)), 0.017 * math.sin(math.radians(a)), 0), (0.026, 0.006, 0.0025),
           M["orange"], 0, ("Z", a))
rotor = obj("MS_TurboPump_Rotor", mb, vac, loc=(TPX, CHY, 0.193))   # bilah rotor di mulut pompa

# saluran transfer (GC -> MS) — selubung bening, kolom di dalamnya
TL = [Vector((CAV_GC[0] + 0.03, CHY, CHZ)), Vector((ISX + 0.014, CHY, CHZ))]
mb = MB()
mb.tube(TL, 0.008, M["trans"], SEG_TUBE + 2)
mb.cyl((CAV_GC[0] + 0.006, CHY, CHZ), 0.014, 0.012, M["heater"], "X", SEG_S)
mb.cyl((CAV_MS[1] - 0.006, CHY, CHZ), 0.014, 0.012, M["heater"], "X", SEG_S)
tline = empty("MS_TransferLine")
obj("MS_TransferLine_Tube", mb, tline)

# jalur kolom lengkap: injektor > gulungan > keluar oven > saluran transfer > sumber ion
ex = coil[-1]
col_path = [Vector((IX, IY, INJ_TOP - 0.005)), Vector((IX, IY, CAV_GC[3] - 0.01))] + coil[1:] + \
           round_path([ex, Vector((ex.x - 0.01, CHY + 0.02, CHZ)), Vector((CAV_GC[0] + 0.02, CHY, CHZ)),
                       Vector((ISX + 0.012, CHY, CHZ))], 0.02, 4)[1:]
mb = MB()
mb.tube([Vector((IX, IY, H + 0.01)), Vector((IX, IY, CAV_GC[3] - 0.01)), coil[0]], 0.0022, M["column"])
mb.tube(round_path([ex, Vector((ex.x - 0.01, CHY + 0.02, CHZ)), Vector((CAV_GC[0] + 0.02, CHY, CHZ)),
                    Vector((ISX + 0.012, CHY, CHZ))], 0.02, 4), 0.0022, M["column"])
obj("GC_Column_Ends", mb, oven)
S_COL = PathS(col_path)

# ================================================================ TABUNG GAS PEMBAWA (belakang kiri)
gas = empty("GAS_Supply")
GSX, GSY = MX0 - 0.13, 0.10
prof = [(0.0, 0.0), (0.08, 0.0), (0.085, 0.01), (0.085, 0.56), (0.075, 0.60), (0.05, 0.63), (0.025, 0.645), (0.02, 0.66)]
mb = MB()
mb.lathe(prof, (GSX, GSY, 0), M["cyl"], SEG_BOT, True, True)
mb.cyl((GSX, GSY, 0.30), 0.0855, 0.05, M["white"], "Z", SEG_BOT)          # pita label polos
mb.cyl((GSX, GSY, 0.675), 0.016, 0.03, M["silver"], "Z", SEG_S)           # katup tabung
mb.cyl((GSX, GSY, 0.70), 0.022, 0.012, M["dark"], "Z", SEG_S)
obj("GAS_Cylinder", mb, gas)
mb = MB()
RGX, RGZ = GSX + 0.02, 0.73
mb.box((RGX, GSY, RGZ), (0.05, 0.035, 0.04), M["silver"], 0.004)
mb.cyl((GSX, GSY, 0.715), 0.008, 0.02, M["steel"], "Z", 8)
for gx, gz in ((RGX - 0.03, RGZ + 0.035), (RGX + 0.035, RGZ + 0.03)):
    mb.cyl((gx, GSY - 0.01, gz), 0.022, 0.012, M["steel"], "Y", SEG)
    mb.cyl((gx, GSY - 0.017, gz), 0.019, 0.002, M["gauge"], "Y", SEG)
    mb.box((gx + 0.006, GSY - 0.019, gz + 0.004), (0.016, 0.001, 0.0022), M["red"], 0, ("Y", -35))
    mb.cyl((gx, GSY - 0.01, (gz + RGZ) / 2), 0.004, abs(gz - RGZ), M["steel"], "Z", 8)
mb.cyl((RGX + 0.035, GSY - 0.025, RGZ), 0.012, 0.02, M["dark"], "Y", SEG_S)  # kenop regulator
obj("GAS_Regulator", mb, gas)

gas_pts = [Vector((RGX + 0.025, GSY, RGZ - 0.01)), Vector((RGX + 0.06, GSY, RGZ - 0.03))]
coil_g = helix_ax(GSY, RGZ - 0.075, 0.035, math.pi / 2, math.pi / 2 + 5 * 2 * math.pi, RGX + 0.07, RGX + 0.14,
                  (24 if HI else 12) * 5)
gas_tail = round_path([coil_g[-1], Vector((RGX + 0.17, GSY + 0.03, 0.60)), Vector((RGX + 0.18, D / 2 + 0.03, 0.50)),
                       Vector((GX0 + 0.12, D / 2 + 0.03, 0.40)), Vector((GX0 + 0.12, D / 2 - 0.002, 0.40))], 0.05, 6)
gas_path = round_path(gas_pts + [coil_g[0]], 0.02, 4) + coil_g[1:] + gas_tail[1:]
mb = MB()
mb.tube(gas_path, 0.0032, M["copper"])
mb.cyl((GX0 + 0.12, D / 2 + 0.004, 0.40), 0.008, 0.012, M["silver"], "Y", SEG_S)
obj("GAS_Line", mb, gas)
S_GAS = PathS(gas_path)

# ================================================================ AUTOSAMPLER (rel di atas)
asu = empty("AS_Autosampler")
RZ0, RZ1 = 0.84, 0.92
RY = YF + 0.22
RX0, RX1 = MX0 - 0.01, GX1 + 0.01
mb = MB()
mb.box(((RX0 + RX1) / 2, RY, (RZ0 + RZ1) / 2), (RX1 - RX0, 0.07, RZ1 - RZ0), M["body"], 0.008)
mb.box(((RX0 + RX1) / 2, RY - 0.036, RZ0 + 0.012), (RX1 - RX0 - 0.03, 0.003, 0.006), M["grey"])    # alur rel
mb.cyl((RX1 - 0.02, RY - 0.036, RZ0 + 0.02), 0.003, 0.003, M["led"], "Y", 8)
for px in (MX0 + 0.03, GX1 - 0.025):
    mb.box((px, RY, (H + RZ0) / 2), (0.04, 0.05, RZ0 - H), M["body"], 0.006)                   # tiang
    mb.box((px, RY, H + 0.005), (0.06, 0.07, 0.01), M["grey"], 0.003)
obj("AS_Rail", mb, asu)

TZ = 0.555        # permukaan dudukan rak
TP0, TP1 = MX0 + 0.06, GX0 + 0.17
mb = MB()
mb.box(((TP0 + TP1) / 2, YF + 0.115, TZ - 0.006), (TP1 - TP0, 0.17, 0.012), M["panel"], 0.003)
for lx in (TP0 + 0.02, TP1 - 0.02, (TP0 + TP1) / 2):
    for ly in (YF + 0.05, YF + 0.18):
        mb.box((lx, ly, (H + TZ - 0.012) / 2), (0.018, 0.018, TZ - 0.012 - H), M["grey"])
obj("AS_TrayHolder", mb, asu)

VIAL_H, VIAL_R = 0.04, 0.006
vial_b = MB()
vial_b.cyl((0, 0, VIAL_H / 2), VIAL_R, VIAL_H, M["vial"], "Z", SEG_S)
vial_b.cyl((0, 0, VIAL_H * 0.33), VIAL_R * 0.85, VIAL_H * 0.55, M["vliq"], "Z", SEG_S)
VIAL_ME = {}
for ck in ("capr", "capb", "capw"):
    b = MB(); b.cyl((0, 0, VIAL_H / 2), VIAL_R, VIAL_H, M["vial"], "Z", SEG_S)
    b.cyl((0, 0, VIAL_H * 0.33), VIAL_R * 0.85, VIAL_H * 0.55, M["vliq"], "Z", SEG_S)
    b.cyl((0, 0, VIAL_H + 0.006), VIAL_R * 1.05, 0.012, M[ck], "Z", SEG_S)
    me = bpy.data.meshes.new("AS_Vial_" + ck); b.bm.to_mesh(me); b.bm.free()
    for m_ in b.mats:
        me.materials.append(m_)
    VIAL_ME[ck] = me
vial_b.bm.free()

ROWS = [IY + k * 0.024 for k in (-2, -1, 0, 1)]

def rack(name, xc, ncol, fill):
    par = empty(name, asu)
    mb = MB()
    w = ncol * 0.022 + 0.014
    mb.box((xc, YF + 0.108, TZ + 0.01), (w, 0.11, 0.02), M["white"], 0.003)
    for i in range(ncol):
        for r, ry in enumerate(ROWS):
            mb.cyl((xc + (i - (ncol - 1) / 2) * 0.022, ry, TZ + 0.0205), VIAL_R * 1.15, 0.002, M["inner"], "Z", 8)
    obj(name + "_Rack", mb, par)
    for i in range(ncol):
        for r, ry in enumerate(ROWS):
            ck = fill(i, r)
            if ck:
                obj("%s_Vial_%d%d" % (name, r + 1, i + 1), None, par, mesh=VIAL_ME[ck],
                    loc=(xc + (i - (ncol - 1) / 2) * 0.022, ry, TZ + 0.002))
    return par

T1X = MX0 + 0.135
T2X = GX0 + 0.09
rack("AS_Tray_1", T1X, 5, lambda i, r: "capw" if (i == 0 and r < 2) else None)
rack("AS_Tray_2", T2X, 6, lambda i, r: ("capr", "capb", "capr", "capb")[r] if (i + r) % 5 != 4 else None)
VX = T2X + (1 - 2.5) * 0.022     # vial sasaran (kolom ke-2, baris injeksi)

WX = MX1 - 0.04                  # stasiun cuci jarum
mb = MB()
mb.box((WX, YF + 0.11, TZ + 0.022), (0.05, 0.10, 0.044), M["grey"], 0.004)
for k in (-1, 0, 1):
    mb.cyl((WX, IY + k * 0.028, TZ + 0.0445), 0.009, 0.002, M["inner"], "Z", SEG_S)
    mb.cyl((WX, IY + k * 0.028, TZ + 0.035), 0.008, 0.016, M["drop"], "Z", SEG_S)
obj("AS_WashStation", mb, asu)

# pelindung akrilik bening di depan
mb = MB()
mb.box(((RX0 + RX1) / 2, YF - 0.03, TZ + 0.06), (RX1 - RX0 - 0.02, 0.004, 0.06), M["acryl"])
for px in (RX0 + 0.04, RX1 - 0.04):
    mb.box((px, YF - 0.0, TZ + 0.085), (0.01, 0.06, 0.006), M["acryl"])
obj("AS_Shield", mb, asu)

# kepala autosampler (bergerak di X) + syringe (turun-naik) + plunger
HZ0, HZW, HZ1 = 0.68, 0.86, 1.16
HY = IY
head = empty("AS_Head", asu, loc=(WX, 0, 0))
mb = MB()
hw, hd = 0.075, 0.09
mb.box((0, HY, (HZW + HZ1) / 2), (hw, hd, HZ1 - HZW), M["body"], 0.006)
mb.box((0, HY, HZ1 + 0.004), (hw - 0.01, hd - 0.01, 0.008), M["grey"], 0.003)
mb.box((0, HY + hd / 2 - 0.004, (HZ0 + HZW) / 2), (hw, 0.008, HZW - HZ0), M["body"])            # punggung
for sx in (-1, 1):
    mb.box((sx * (hw / 2 - 0.004), HY, (HZ0 + HZW) / 2), (0.008, hd, HZW - HZ0), M["body"])      # sisi
mb.box((0, HY, HZ0 + 0.005), (hw, hd, 0.01), M["grey"], 0.003)                                  # kaki
mb.box((0, HY - hd / 2 + 0.002, (HZ0 + HZW) / 2), (hw - 0.016, 0.003, HZW - HZ0 - 0.012), M["amber"])
mb.box((0, (HY + hd / 2 + RY - 0.035) / 2, (RZ0 + RZ1) / 2), (0.06, RY - 0.035 - HY - hd / 2 + 0.004, 0.07), M["grey"], 0.003)
mb.box((0, HY - hd / 2 - 0.001, HZ1 - 0.08), (0.03, 0.002, 0.05), M["white"])                    # label polos
obj("AS_Head_Body", mb, head)
syr = empty("AS_Syringe", head, loc=(0, 0, 0))
mb = MB()
mb.cyl((0, HY, 0.78), 0.0075, 0.10, M["vial"], "Z", SEG_S)
mb.cyl((0, HY, 0.755), 0.006, 0.04, M["vliq"], "Z", SEG_S)
mb.cyl((0, HY, 0.725), 0.004, 0.01, M["steel"], "Z", SEG_S)
mb.cyl((0, HY, 0.6875), 0.0012, 0.065, M["steel"], "Z", 6)
mb.box((0, HY + 0.012, 0.80), (0.03, 0.01, 0.012), M["grey"], 0.002)
obj("AS_Syringe_Barrel", mb, syr)
mb = MB()
mb.cyl((0, HY, 0.86), 0.0022, 0.12, M["steel"], "Z", 8)
mb.cyl((0, HY, 0.922), 0.008, 0.006, M["dark"], "Z", SEG_S)
plunger = obj("AS_Plunger", mb, syr)

# ================================================================ PANEL KROMATOGRAM + SPEKTRUM (melayang di atas rel)
chrom = empty("DATA_Chromatogram")
PX0, PX1, PZ0, PZ1, PY = MX0 - 0.07, MX0 + 0.25, 0.97, 1.15, RY
mb = MB()
mb.box(((PX0 + PX1) / 2, PY + 0.003, (PZ0 + PZ1) / 2), (PX1 - PX0 + 0.012, 0.002, PZ1 - PZ0 + 0.012), M["plotfr"])
mb.box(((PX0 + PX1) / 2, PY, (PZ0 + PZ1) / 2), (PX1 - PX0, 0.003, PZ1 - PZ0), M["plot"])
AX0, AX1, AZ0 = PX0 + 0.02, PX0 + 0.20, PZ0 + 0.02
SX0, SX1 = PX0 + 0.22, PX1 - 0.012
for x0, x1 in ((AX0, AX1), (SX0, SX1)):
    mb.box(((x0 + x1) / 2, PY - 0.002, AZ0), (x1 - x0, 0.001, 0.0018), M["axis"])
    mb.box((x0, PY - 0.002, (AZ0 + PZ1 - 0.012) / 2), (0.0018, 0.001, PZ1 - 0.012 - AZ0), M["axis"])
for k in range(1, 6):
    mb.box((AX0 + k * (AX1 - AX0) / 6, PY - 0.002, AZ0 - 0.004), (0.0012, 0.001, 0.006), M["axis"])
mb.box(((AX1 + SX0) / 2 + 0.002, PY - 0.002, (PZ0 + PZ1) / 2), (0.0012, 0.001, PZ1 - PZ0 - 0.02), M["plotfr"])
obj("DATA_Chromatogram_Panel", mb, chrom)
mb = MB(); mb.cyl(((PX0 + PX1) / 2, PY + 0.01, (RZ1 + PZ0) / 2 - 0.003), 0.003, PZ0 - RZ1 + 0.006, M["silver"], "Z", 8)
obj("DATA_Chromatogram_Stand", mb, chrom)

BAND_T = (170, 198, 226)       # frame tiap pita tiba di sumber ion
F_P0, F_P1 = 150, 252
def f2x(f):
    return AX0 + 0.008 + (f - F_P0) / (F_P1 - F_P0) * (AX1 - AX0 - 0.016)
PEAKS = []
for i, (T, (hh, ww)) in enumerate(zip(BAND_T, ((0.10, 0.004), (0.13, 0.0045), (0.075, 0.005)))):
    pts = []
    n = 20 if HI else 10
    for k in range(n + 1):
        x = -3 * ww + 6 * ww * k / n
        pts.append((x, hh * math.exp(-0.5 * (x / ww) ** 2)))
    pts = [(-3 * ww, 0.0)] + pts + [(3 * ww, 0.0)]
    mb = MB(); mb.poly(pts, 0, M["band%d" % (i + 1)])
    mb.tube([(x, -0.0005, z) for x, z in pts[1:-1]], 0.001, M["white"], 4)
    pk = obj("DATA_Chromatogram_Peak_%d" % (i + 1), mb, chrom, loc=(f2x(T + 16), PY - 0.003, AZ0 + 0.001))
    PEAKS.append((pk, T))
mb = MB(); mb.box((0, 0, (PZ1 - 0.012 - AZ0) / 2), (0.002, 0.002, PZ1 - 0.012 - AZ0), M["orange"])
pen = obj("DATA_Chromatogram_Cursor", mb, chrom, loc=(f2x(F_P0), PY - 0.004, AZ0))

# spektrum massa per pita (batang m/z) — contoh ilustratif, bukan data asli [CEK AHLI]
SPEC_H = ((0.35, 1.0, 0.2, 0.55, 0.15, 0.4), (0.9, 0.25, 0.5, 1.0, 0.1, 0.3), (0.2, 0.45, 1.0, 0.15, 0.7, 0.25))
SPECS = []
for i, hs in enumerate(SPEC_H):
    mb = MB()
    n = len(hs); bw = (SX1 - SX0 - 0.01) / n
    for k, h in enumerate(hs):
        hz = h * (PZ1 - AZ0 - 0.03)
        mb.box((0.006 + bw * (k + 0.5), 0, hz / 2), (bw * 0.45, 0.002, hz), M["band%d" % (i + 1)])
    sp = obj("DATA_Spectrum_%d" % (i + 1), mb, chrom, loc=(SX0, PY - 0.003, AZ0 + 0.001))
    SPECS.append(sp)


# ================================================================ ANIMASI
# 1) pintu: buka f0-20, tutup f264-284
for d, ax, ang in DOORS:
    for f in range(0, 21, 4):
        r = [0, 0, 0]; r[ax] = math.radians(ang) * ease(f / 20); key(d, "rotation_euler", f, tuple(r))
    for f in range(264, 285, 4):
        r = [0, 0, 0]; r[ax] = math.radians(ang) * (1 - ease((f - 264) / 20)); key(d, "rotation_euler", f, tuple(r))
    key(d, "rotation_euler", F_END, (0, 0, 0))

# 2) kipas oven & rotor pompa turbo berputar terus (loop mulus)
for f in range(0, F_END + 1, 4):
    key(fan, "rotation_euler", f, (0, 2 * math.pi * f / 48, 0))
    key(rotor, "rotation_euler", f, (0, 0, 2 * math.pi * f / 32))

# 3) gas pembawa (tetes teal) mengalir di selang tembaga
drop_b = MB(); drop_b.sphere((0, 0, 0), 0.0045, M["drop"], 10)
DROP_ME = bpy.data.meshes.new("GAS_Flow_Drop_Mesh"); drop_b.bm.to_mesh(DROP_ME); drop_b.bm.free()
DROP_ME.materials.append(M["drop"])
gflow = empty("GAS_Flow", gas)
NG = 16 if HI else 12
for j in range(NG):
    o = obj("GAS_Flow_%02d" % (j + 1), None, gflow, mesh=DROP_ME)
    for f in range(0, F_END + 1, 2):
        t = (f / 96 + j / NG) % 1.0
        o.location = S_GAS.at(t); o.keyframe_insert("location", frame=f)
        s = 0.0 if (t < 0.02 or t > 0.98) else 1.0
        key(o, "scale", f, (s, s, s))

# 4) autosampler: ambil sampel dari vial > suntik ke injektor > cuci jarum
for f, x in ((0, WX), (20, WX), (38, VX), (66, VX), (84, IX), (118, IX), (140, WX), (F_END, WX)):
    key(head, "location", f, (x, 0, 0))
DV, DI = -0.07, -0.15
for f, z in ((0, 0), (40, 0), (48, DV), (62, DV), (68, 0), (86, 0), (96, DI), (110, DI), (116, 0),
             (142, 0), (150, DV), (160, DV), (166, 0), (F_END, 0)):
    key(syr, "location", f, (0, 0, z))
for f, z in ((0, 0), (50, 0), (60, 0.03), (98, 0.03), (106, 0), (F_END, 0)):
    key(plunger, "location", f, (0, 0, z))

# 5) di kolom: sampel terpisah jadi 3 pita (kecepatan beda) lalu masuk MS
F_INJ = 104
BAND_ME = []
for i in range(3):
    b = MB(); b.sphere((0, 0, 0), 0.0055, M["band%d" % (i + 1)], 10)
    me = bpy.data.meshes.new("GC_Band_Mesh_%d" % (i + 1)); b.bm.to_mesh(me); b.bm.free()
    me.materials.append(M["band%d" % (i + 1)]); BAND_ME.append(me)
bands = empty("GC_Band", oven)
for i, T in enumerate(BAND_T):
    for k in range(3):
        o = obj("GC_Band_%d_%d" % (i + 1, k + 1), None, bands, mesh=BAND_ME[i])
        key(o, "scale", 0, (0, 0, 0)); o.location = S_COL.at(0); o.keyframe_insert("location", frame=0)
        for f in range(F_INJ - 2, T + 4, 2):
            t = (f - F_INJ) / (T - F_INJ) - k * 0.006
            vis = 0 <= t <= 1 and f <= T
            o.location = S_COL.at(t); o.keyframe_insert("location", frame=f)
            s = 1.0 if vis else 0.0
            key(o, "scale", f, (s, s, s))
        key(o, "scale", F_END, (0, 0, 0))

# 6) MS: sumber ion menyala > ion terbang lewat kuadrupol (berayun) > kilat detektor
gk = [(0, 1.0)]
for T in BAND_T:
    gk += [(T - 2, 1.0), (T + 3, 2.2), (T + 12, 1.0)]
gk.append((F_END, 1.0))
for f, s in gk:
    key(is_glow, "scale", f, (s, s, s))
ION_ME = BAND_ME
ions = empty("MS_Ion", quad)
NI, TRAV = (5 if HI else 4), 14
for i, T in enumerate(BAND_T):
    for k in range(NI):
        o = obj("MS_Ion_%d_%d" % (i + 1, k + 1), None, ions, mesh=ION_ME[i])
        f0 = T + 1 + 2 * k
        key(o, "scale", 0, (0, 0, 0)); o.location = (ISX, CHY, CHZ); o.keyframe_insert("location", frame=0)
        for f in range(f0 - 2, f0 + TRAV + 3, 1 if HI else 2):
            u = (f - f0) / TRAV
            uu = max(0.0, min(1.0, u))
            x = (ISX - 0.02) + (DETX + 0.03 - (ISX - 0.02)) * uu
            ph = 2 * math.pi * 3 * uu + k
            amp = 0.007 * math.sin(math.pi * uu)
            o.location = (x, CHY + amp * math.sin(ph), CHZ + amp * math.cos(ph)); o.keyframe_insert("location", frame=f)
            s = 0.75 if 0 <= u <= 1 else 0.0
            key(o, "scale", f, (s, s, s))
        key(o, "scale", F_END, (0, 0, 0))
fk = [(0, 0)]
for T in BAND_T:
    fk += [(T + 13, 0), (T + 17, 1.6), (T + 26, 0)]
fk.append((F_END, 0))
for f, s in fk:
    key(det_flash, "scale", f, (s, s, s))

# 7) puncak kromatogram tumbuh, spektrum massa tiap pita tampil bergantian, kursor jalan
for pk, T in PEAKS:
    for f, s in ((0, 0), (T + 14, 0), (T + 24, 1), (268, 1), (282, 0), (F_END, 0)):
        key(pk, "scale", f, (1, 1, s) if s else (1, 1, 0.001))
for i, sp in enumerate(SPECS):
    T = BAND_T[i]
    t_off = BAND_T[i + 1] + 16 if i + 1 < len(BAND_T) else 268
    for f, s in ((0, 0), (T + 15, 0), (T + 22, 1), (t_off - 1, 1), (t_off + 3, 0), (F_END, 0)):
        key(sp, "scale", f, (1, 1, s) if s else (1, 1, 0.001))
for f, x in ((0, f2x(F_P0)), (F_P0, f2x(F_P0)), (F_P1, f2x(F_P1)), (268, f2x(F_P1)), (282, f2x(F_P0)), (F_END, f2x(F_P0))):
    key(pen, "location", f, (x, pen.location.y, pen.location.z))

SC.frame_set(0)

# ================================================================ KAMERA, LAMPU, RENDER
def setup_render():
    world = bpy.data.worlds.new("W"); SC.world = world
    try:
        world.use_nodes = True
    except Exception:
        pass
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (*hexc("#e9eef0"), 1); bg.inputs["Strength"].default_value = 0.9
    cam_d = bpy.data.cameras.new("Cam"); cam_d.lens = 42
    cam = bpy.data.objects.new("Kamera", cam_d); SC.collection.objects.link(cam)
    cam.location = (-0.85, -2.35, 1.25)
    tgt = Vector((0.0, 0, 0.55))
    if ARG["cam"] == "depan":
        cam.location = (0.0, -2.6, 0.62); tgt = Vector((0.0, 0, 0.58)); cam_d.lens = 40
    if ARG["cam"] == "dekat":
        cam.location = (-0.30, -1.05, 0.55); tgt = Vector((-0.08, -0.12, 0.25)); cam_d.lens = 35
    dvec = tgt - cam.location
    cam.rotation_euler = dvec.to_track_quat('-Z', 'Y').to_euler()
    SC.camera = cam
    for nm, loc, en, sz in (("Key", (-1.2, -1.6, 2.0), 160, 1.4), ("Fill", (1.6, -1.2, 1.1), 70, 1.6), ("Rim", (0.3, 1.6, 1.8), 70, 1.2)):
        ld = bpy.data.lights.new(nm, 'AREA'); ld.energy = en; ld.size = sz
        lo = bpy.data.objects.new(nm, ld); SC.collection.objects.link(lo); lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 0.5)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    mb = MB(); mb.box((0.0, 0.05, -0.01), (2.6, 1.6, 0.02), mat("M_Meja", "#d9dee0", 0.6))
    fl_o = obj("Meja", mb, None); fl_o.parent = None
    return cam, fl_o

if __name__ == "__main__":
    if ARG["glb"]:
        out = os.path.abspath(ARG["glb"])
        os.makedirs(os.path.dirname(out), exist_ok=True)
        SC.name = "GCMS_Animasi"
        bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_apply=True, export_yup=True,
                                  export_animations=True, export_animation_mode='SCENE', export_anim_scene_split_object=False,
                                  export_nla_strips_merged_animation_name='GCMS_Animasi',
                                  export_force_sampling=True, export_frame_step=2,
                                  export_optimize_animation_size=True, export_cameras=False, export_lights=False,
                                  export_extras=False)
        print("GLB:", out, round(os.path.getsize(out) / 1024 / 1024, 2), "MB")
    cam = floor = None
    if ARG["render"] or ARG["blend"]:
        cam, floor = setup_render()
    if ARG["render"]:
        SC.render.engine = 'CYCLES'
        SC.cycles.device = 'CPU'; SC.cycles.samples = 48; SC.cycles.use_denoising = True
        SC.render.resolution_x, SC.render.resolution_y = 1200, 1000
        SC.render.film_transparent = False
        SC.frame_set(ARG["frame"])
        SC.render.filepath = os.path.abspath(ARG["render"])
        bpy.ops.render.render(write_still=True)
        print("Render:", SC.render.filepath)
    if ARG["blend"]:
        SC.frame_set(0)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(ARG["blend"]))
        print("Blend:", ARG["blend"])
