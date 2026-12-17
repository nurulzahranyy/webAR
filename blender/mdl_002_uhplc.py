# -*- coding: utf-8 -*-
"""
mdl_002_uhplc.py  —  Model 3D sistem (U)HPLC modular + animasi cara kerja
Project: Postcard AR BBPOM (MindAR + A-Frame). Gaya: flat, warna teal + oranye,
TANPA logo / tulisan merek pabrikan.

CARA PAKAI
----------
A) Di Blender (GUI): buka tab Scripting > Open file ini > Run Script.
   Model + animasi langsung dibangun (detail "tinggi"). Tekan Spasi untuk play.

B) Lewat command line (bisa juga dengan modul Python `bpy`):
   blender -b -P mdl_002_uhplc.py -- --detail ar --glb mdl_002_uhplc.glb
   blender -b -P mdl_002_uhplc.py -- --detail tinggi --blend mdl_002_uhplc.blend --render preview.png
   Opsi:
     --detail tinggi|ar   tinggi = segmen lebih halus (untuk render/presentasi)
                          ar     = lebih ringan (untuk web AR di HP)
     --glb PATH           export .glb (animasi ikut, 1 klip bernama "LC_Animasi")
     --blend PATH         simpan file .blend
     --render PATH        render preview (Cycles CPU). Frame dipilih dengan --frame N
     --frame N            frame untuk render (default 190)
     --cam jauh|dekat     sudut kamera render (dekat = fokus kolom, injektor, detektor)

STRUKTUR NAMA (untuk sorot bagian di web, cocokkan awalan / prefix)
------------------------------------------------------------------
LC_Bottle_*        botol fase gerak (pelarut)
LC_Controller      pengendali sistem (layar sentuh)
LC_Degasser_1/2    degasser (pembuang gelembung udara)
LC_Pump_A/B        pompa tekanan tinggi
LC_ColumnOven_1/2  oven kolom (di dalam: LC_Column_*)
LC_Autosampler     autosampler / injektor otomatis
LC_Detector_PDA    detektor PDA (UV-Vis photodiode array)
LC_Detector_UV     detektor UV-Vis
LC_Detector_FL     detektor fluoresensi
LC_Tube_*          selang aliran;  LC_Flow_*  tetesan animasi
LC_Waste           wadah limbah;   LC_Chromatogram  panel grafik kromatogram

TIMELINE ANIMASI (24 fps, 288 frame = 12 detik, loop)
------------------------------------------------------
f0-20     pintu modul terbuka (pompa, degasser, autosampler, oven kolom, detektor)
terus     pelarut (tetes teal) mengalir: botol > degasser > pompa > injektor
terus     piston pompa maju-mundur bergantian
f30-116   jarum autosampler ambil sampel dari vial lalu suntik ke port injeksi
f100-128  sampel (tetes oranye) dibawa pelarut ke kolom
f124-240  di kolom: campuran terpisah jadi 3 pita warna (keluar bergantian)
f176-260  tiap pita lewat sel alir detektor > kilat cahaya > puncak muncul di kromatogram
f264-284  pintu menutup lagi
Catatan: urutan sambungan selang dibuat sederhana untuk edukasi. [CEK AHLI]
"""
import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix

# ---------------------------------------------------------------- argumen
def _args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    o = {"detail": "tinggi", "glb": None, "blend": None, "render": None, "frame": 190, "cam": "jauh"}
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
SEG_BOT = 40 if HI else 20      # segmen botol (lathe)
SEG_TUBE = 8 if HI else 5       # sisi selang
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
    "body":   mat("M_Body", "#3a4148", 0.55),
    "panel":  mat("M_Panel", "#47515a", 0.5),
    "glass":  mat("M_GlassDark", "#0f1316", 0.12),
    "hl":     mat("M_GlassHighlight", "#3c444b", 0.2),
    "silver": mat("M_Silver", "#c3c9ce", 0.3, 0.8),
    "steel":  mat("M_Steel", "#d0d5d9", 0.3, 1.0),
    "inner":  mat("M_Interior", "#1b1f23", 0.8),
    "label":  mat("M_Label", "#9aa4aa", 0.6),
    "white":  mat("M_White", "#eef1f2", 0.5),
    "led":    mat("M_LED", "#2bff6a", 0.4, emit="#2bff6a", estr=4.0),
    "ledw":   mat("M_LEDWhite", "#ffffff", 0.4, emit="#ffffff", estr=3.0),
    "teal":   mat("M_Teal", "#0e7c80", 0.4),
    "leaf":   mat("M_Leaf", "#9be7c4", 0.4),
    "bglass": mat("M_BottleGlass", "#e6f3f9", 0.05, alpha=0.28, double=True),
    "liquid": mat("M_Solvent", "#8ccbe8", 0.1, alpha=0.55),
    "cap":    mat("M_CapBlue", "#1f4fd1", 0.4),
    "tube":   mat("M_Tube", "#f4f8fa", 0.3, alpha=0.75),
    "drop":   mat("M_FlowSolvent", "#14c2b8", 0.3, emit="#14c2b8", estr=1.5),
    "sample": mat("M_FlowSample", "#ff8a1f", 0.3, emit="#ff8a1f", estr=1.5),
    "screen": mat("M_Screen", "#0d2f4a", 0.2, emit="#0d2f4a", estr=1.0),
    "scrbar": mat("M_ScreenBar", "#1e6a8f", 0.3, emit="#1e6a8f", estr=1.5),
    "scrtile":mat("M_ScreenTile", "#14c2b8", 0.3, emit="#14c2b8", estr=1.2),
    "orange": mat("M_Orange", "#ff8a1f", 0.4, emit="#ff8a1f", estr=0.6),
    "band1":  mat("M_Band1", "#ff8a1f", 0.4, emit="#ff8a1f", estr=2.0),
    "band2":  mat("M_Band2", "#ffd23f", 0.4, emit="#ffd23f", estr=2.0),
    "band3":  mat("M_Band3", "#b05cff", 0.4, emit="#b05cff", estr=2.0),
    "bandmix":mat("M_BandMix", "#c9673a", 0.4, emit="#c9673a", estr=1.0),
    "colglass":mat("M_ColumnShell", "#dff2f5", 0.05, alpha=0.3, double=True),
    "packing":mat("M_ColumnPacking", "#efe6cf", 0.7, alpha=0.18),
    "lamp":   mat("M_Lamp", "#cfe9ff", 0.2, emit="#cfe9ff", estr=6.0),
    "beam":   mat("M_Beam", "#7fe8ff", 0.2, emit="#7fe8ff", estr=3.0, alpha=0.6),
    "vialcap2":mat("M_VialCapBlue", "#2d63e0", 0.4),
    "vial":   mat("M_VialGlass", "#e9f6fb", 0.05, alpha=0.45),
    "vliq":   mat("M_VialSample", "#ffb46b", 0.3, alpha=0.8),
    "waste":  mat("M_WasteLiquid", "#5fd39a", 0.2, alpha=0.6),
    "plot":   mat("M_PlotBg", "#0c1a22", 0.4, alpha=0.85),
    "plotfr": mat("M_PlotFrame", "#14c2b8", 0.4, emit="#14c2b8", estr=1.0),
    "axis":   mat("M_PlotAxis", "#a9c7cf", 0.5, emit="#a9c7cf", estr=0.6),
    "rubber": mat("M_Rubber", "#111111", 0.9),
}
CLIP_COL = ["#ff3b3b", "#ffd23f", "#22b35a", "#ff8a1f", "#2d63e0", "#ff6fb5", "#8b5cf6", "#ffffff"]
for i, c in enumerate(CLIP_COL):
    M["clip%d" % i] = mat("M_Clip%d" % i, c, 0.5)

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
D = 0.45
YF = -D / 2
YT = YF - 0.013          # jalur selang di depan panel
ROOT = bpy.data.objects.new("LC_UHPLC", None)
SC.collection.objects.link(ROOT)
ROOT.location = (0.085, 0, 0)   # supaya tumpukan berada di tengah (x=0)
ROOT.parent = None

DOORS = []   # (obj, axis_index, sudut_buka_derajat)

def facade_std(mb, x0, x1, z0, z1, led="bar", glass_ratio=0.40, label=None, door=False, hinge_parent=None, door_name=None):
    """Muka modul standar: kaca gelap kiri + strip perak + panel abu kanan."""
    m = 0.006; W = x1 - x0; gw = glass_ratio * W
    gx0, gx1 = x0 + m, x0 + m + gw
    yP = YF - 0.002
    # panel kanan
    mb.box(((gx1 + 0.009 + x1 - m) / 2, yP, (z0 + z1) / 2), (x1 - m - gx1 - 0.009, 0.004, z1 - z0 - 2 * m), M["panel"], 0.0015)
    mb.box((gx1 + 0.0045, yP - 0.001, (z0 + z1) / 2), (0.006, 0.005, z1 - z0 - 2 * m), M["silver"])
    # lencana eco (lingkaran teal + daun) tanpa tulisan
    br = min(0.011, (z1 - z0) * 0.09)
    bx, bz = x1 - m - 0.022, z0 + m + 0.016 + br + 0.008
    mb.cyl((bx, yP - 0.003, bz), br, 0.002, M["teal"], "Y", SEG_S)
    if HI:
        mb.sphere((bx, yP - 0.0045, bz), br * 0.45, M["leaf"], 8, (1.0, 0.25, 0.55))
    mb.box((x1 - m - 0.04, yP - 0.0025, z0 + m + 0.008), (0.055, 0.002, 0.007), M["label"])
    if label == "sticker":
        mb.box(((gx1 + x1) / 2, yP - 0.0025, z0 + (z1 - z0) * 0.62), (0.05, 0.002, 0.035), M["white"])
    elif label == "strip":
        mb.box(((gx1 + x1) / 2 + 0.01, yP - 0.0025, z1 - m - 0.02), (0.05, 0.002, 0.01), M["white"])
    # panel kaca (bisa jadi pintu)
    gb = MB() if door else mb
    ox, oz = (gx0, 0) if door else (0, 0)
    def P(x, y, z):
        return (x - ox, y - (YF if door else 0), z)
    gb.box(P((gx0 + gx1) / 2, yP, (z0 + z1) / 2), (gw, 0.004, z1 - z0 - 2 * m), M["glass"], 0.0015)
    if HI:
        L = min(gw, z1 - z0) * 1.0
        ang = math.degrees(math.atan2(z1 - z0 - 2 * m, gw))
        gb.box(P((gx0 + gx1) / 2, yP - 0.0022, (z0 + z1) / 2), (L * 0.9, 0.0008, 0.0016), M["hl"], 0, ("Y", -ang))
    if led == "bar":
        hz = (z1 - z0) * 0.38
        gb.box(P(gx0 + 0.014, yP - 0.0025, (z0 + z1) / 2 - 0.005), (0.004, 0.002, hz), M["led"], 0.001)
        gb.cyl(P(gx0 + 0.014, yP - 0.0025, (z0 + z1) / 2 + hz / 2 + 0.008), 0.0025, 0.002, M["ledw"], "Y", 10)
    elif led == "dots":
        for k in (0, 1):
            gb.cyl(P(gx0 + 0.02 + k * 0.022, yP - 0.0025, (z0 + z1) / 2 + 0.006), 0.0028, 0.002, M["led"], "Y", 10)
        gb.box(P(gx0 + 0.031, yP - 0.0025, (z0 + z1) / 2 - 0.004), (0.03, 0.0015, 0.002), M["hl"])
    if door:
        d = obj(door_name, gb, hinge_parent, loc=(gx0, YF, 0))
        DOORS.append((d, 2, -105))
        return d, (gx0, gx1)
    return None, (gx0, gx1)

def body(mb, x0, x1, z0, z1, cav=None, vents=True):
    """Badan modul. cav=(cx0,cx1,cz0,cz1,depth) membuat rongga di depan (untuk isi yg terlihat saat pintu dibuka)."""
    W = x1 - x0; H = z1 - z0; cx = (x0 + x1) / 2
    if not cav:
        mb.box((cx, 0, z0 + H / 2), (W, D, H), M["body"], 0.004)
    else:
        a0, a1, b0, b1, dep = cav
        mb.box((cx, (YF + dep + D / 2) / 2, z0 + H / 2), (W, D / 2 - (YF + dep), H), M["body"], 0.003)
        yc = YF + dep / 2
        mb.box(((x0 + a0) / 2, yc, z0 + H / 2), (a0 - x0, dep, H), M["body"])
        mb.box(((a1 + x1) / 2, yc, z0 + H / 2), (x1 - a1, dep, H), M["body"])
        mb.box(((a0 + a1) / 2, yc, (z0 + b0) / 2), (a1 - a0, dep, b0 - z0), M["body"])
        mb.box(((a0 + a1) / 2, yc, (b1 + z1) / 2), (a1 - a0, dep, z1 - b1), M["body"])
        # pelapis dalam rongga (gelap)
        e = 0.0015
        mb.box(((a0 + a1) / 2, YF + dep - e, (b0 + b1) / 2), (a1 - a0, 2 * e, b1 - b0), M["inner"])
        mb.box((a0 + e, yc, (b0 + b1) / 2), (2 * e, dep, b1 - b0), M["inner"])
        mb.box((a1 - e, yc, (b0 + b1) / 2), (2 * e, dep, b1 - b0), M["inner"])
        mb.box(((a0 + a1) / 2, yc, b0 + e), (a1 - a0, dep, 2 * e), M["inner"])
        mb.box(((a0 + a1) / 2, yc, b1 - e), (a1 - a0, dep, 2 * e), M["inner"])
    if vents and HI and H > 0.06:
        # kisi ventilasi di sisi kanan
        for k in range(5):
            mb.box((x1 + 0.0004, 0.06 + k * 0.025, z0 + H * 0.5), (0.0015, 0.008, H * 0.45), M["inner"])
    if HI:
        # kaki karet & konektor belakang
        mb.box((cx, D / 2 + 0.002, z0 + H * 0.5), (W * 0.5, 0.004, H * 0.35), M["inner"])
        for sx in (-1, 1):
            mb.box((cx + sx * W * 0.25, D / 2 + 0.006, z0 + H * 0.5), (0.012, 0.006, 0.008), M["steel"])

GAP = 0.003

# ---------------------------------------------------------------- kolom 1: controller, degasser, pompa
C1 = (-0.50, -0.24)

def std_module(name, x0, x1, z0, z1, led="bar", label=None, cav=None, door=False, glass_ratio=0.40):
    par = empty(name)
    mb = MB()
    z1 -= GAP
    body(mb, x0, x1, z0, z1, cav)
    d, gx = facade_std(mb, x0, x1, z0, z1, led, glass_ratio, label, door, par, name + "_Door")
    obj(name + "_Body", mb, par)
    return par, d, gx

# Pompa B (bawah) & Pompa A (dengan rongga + piston)
std_module("LC_Pump_B", *C1, 0.00, 0.13, "bar", "strip")
W1 = C1[1] - C1[0]
pa_gx0, pa_gx1 = C1[0] + 0.006, C1[0] + 0.006 + 0.40 * W1
CAV_PA = (pa_gx0 + 0.004, pa_gx1 - 0.002, 0.13 + 0.012, 0.26 - 0.015, 0.12)
pumpA, pumpA_door, _ = std_module("LC_Pump_A", *C1, 0.13, 0.26, "bar", "sticker", CAV_PA, True)

# isi pompa A: kepala pompa, 2 ruang piston, piston, katup cek, motor/cam
hx = (CAV_PA[0] + CAV_PA[1]) / 2 + 0.012; hz = 0.195; hy = YF + 0.045
mb = MB()
mb.box((hx, hy, hz), (0.026, 0.05, 0.07), M["steel"], 0.002)              # kepala pompa
mb.cyl((hx, hy, hz - 0.045), 0.0055, 0.02, M["silver"], "Z", SEG_S)       # katup cek inlet (bawah)
mb.cyl((hx, hy, hz + 0.045), 0.0055, 0.02, M["silver"], "Z", SEG_S)       # katup cek outlet (atas)
for dz in (-0.018, 0.018):
    mb.cyl((hx - 0.022, hy, hz + dz), 0.008, 0.02, M["steel"], "X", SEG_S)  # ruang piston
mb.cyl((CAV_PA[0] + 0.012, hy, hz), 0.012, 0.02, M["inner"], "X", SEG_S)  # rumah cam
mb.cyl((CAV_PA[0] + 0.012, hy, hz), 0.009, 0.022, M["orange"], "X", SEG_S)
obj("LC_Pump_A_Head", mb, pumpA)
PISTONS = []
for i, dz in enumerate((-0.018, 0.018)):
    mb = MB()
    mb.cyl((0, 0, 0), 0.0025, 0.03, M["white"], "X", SEG_S)
    mb.cyl((-0.016, 0, 0), 0.006, 0.004, M["silver"], "X", SEG_S)
    p = obj("LC_Pump_A_Piston_%d" % (i + 1), mb, pumpA, loc=(hx - 0.035, hy, hz + dz))
    PISTONS.append((p, hx - 0.035, i * math.pi))

# Degasser 2 & Degasser 1 (dengan rongga + kumparan membran)
std_module("LC_Degasser_2", *C1, 0.26, 0.325, "dots")
dg_gx0, dg_gx1 = C1[0] + 0.006, C1[0] + 0.006 + 0.40 * W1
CAV_DG = (dg_gx0 + 0.004, dg_gx1 - 0.002, 0.325 + 0.01, 0.39 - 0.013, 0.07)
deg1, deg1_door, _ = std_module("LC_Degasser_1", *C1, 0.325, 0.39, "dots", None, CAV_DG, True)
DG_C = Vector(((CAV_DG[0] + CAV_DG[1]) / 2 + 0.004, YF + 0.02, (CAV_DG[2] + CAV_DG[3]) / 2))
DG_R = 0.016
mb = MB()
mb.torus((DG_C.x, YF + 0.055, DG_C.z), DG_R + 0.006, 0.002, M["steel"], "Y")
mb.cyl((DG_C.x, YF + 0.062, DG_C.z), DG_R + 0.008, 0.004, M["inner"], "Y")
obj("LC_Degasser_1_Chamber", mb, deg1)

# Controller (layar sentuh) di atas
ctrl = empty("LC_Controller")
x0, x1, z0, z1 = C1[0], C1[1], 0.39, 0.52 - GAP
mb = MB(); body(mb, x0, x1, z0, z1)
yP = YF - 0.002
mb.box(((x0 + x1) / 2, yP, (z0 + z1) / 2), (x1 - x0 - 0.008, 0.004, z1 - z0 - 0.008), M["glass"], 0.002)
sx0, sx1, sz0, sz1 = x0 + 0.06, x0 + 0.20, z0 + 0.02, z1 - 0.022
mb.box(((sx0 + sx1) / 2, yP - 0.0025, (sz0 + sz1) / 2), (sx1 - sx0 + 0.006, 0.002, sz1 - sz0 + 0.006), M["label"])
mb.box(((sx0 + sx1) / 2, yP - 0.0035, (sz0 + sz1) / 2), (sx1 - sx0, 0.002, sz1 - sz0), M["screen"])
mb.box(((sx0 + sx1) / 2, yP - 0.0045, sz1 - 0.006), (sx1 - sx0, 0.001, 0.01), M["scrbar"])
for k in range(4):
    tx = sx0 + 0.02 + k * 0.034
    mb.box((tx, yP - 0.0045, sz1 - 0.03), (0.026, 0.001, 0.022), M["scrtile"])
for k in range(5):
    mb.box((sx0 + 0.016 + k * 0.027, yP - 0.0045, sz0 + 0.006), (0.022, 0.001, 0.007), M["scrbar"])
# kromatogram mini di layar
pk = [(0, 0), (0.01, 0), (0.014, 0.02), (0.018, 0), (0.03, 0), (0.034, 0.012), (0.038, 0), (0.05, 0), (0.053, 0.007), (0.056, 0), (0.07, 0)]
mb.tube([(sx0 + 0.008 + x, yP - 0.005, sz0 + 0.02 + z) for x, z in pk], 0.0009, M["orange"], 4)
mb.box((sx1 - 0.03, yP - 0.0045, sz0 + 0.03), (0.026, 0.001, 0.008), M["teal"])
mb.box((sx1 - 0.03, yP - 0.0045, sz0 + 0.042), (0.026, 0.001, 0.008), M["orange"])
mb.torus((x0 + 0.022, yP - 0.003, z0 + 0.025), 0.006, 0.0012, M["white"], "Y", SEG_S, 6)
mb.box((x1 - 0.03, yP - 0.003, z0 + 0.025), (0.012, 0.002, 0.012), M["teal"], 0.002)
mb.box((x1 - 0.03, yP - 0.003, z1 - 0.012), (0.022, 0.002, 0.006), M["white"])
obj("LC_Controller_Body", mb, ctrl)

# Rak botol di atas controller + label klip berwarna
bot = empty("LC_Bottle")
TRAY_Z = 0.52
mb = MB()
mb.box(((x0 + x1) / 2, 0, TRAY_Z + 0.003), (x1 - x0 - 0.01, D - 0.04, 0.006), M["silver"])
for sx in (x0 + 0.008, x1 - 0.008):
    for sy in (YF + 0.025, -YF - 0.025):
        mb.cyl((sx, sy, TRAY_Z + 0.03), 0.002, 0.055, M["silver"], "Z", 8)
for sy in (YF + 0.025, -YF - 0.025):
    mb.cyl(((x0 + x1) / 2, sy, TRAY_Z + 0.055), 0.002, x1 - x0 - 0.016, M["silver"], "X", 8)
for sx in (x0 + 0.008, x1 - 0.008):
    mb.cyl((sx, 0, TRAY_Z + 0.055), 0.002, D - 0.05, M["silver"], "Y", 8)
# klip label warna-warni pada selang
for i in range(8):
    mb.box((x0 + 0.06 + i * 0.019, YF + 0.024, TRAY_Z + 0.06), (0.013, 0.008, 0.013), M["clip%d" % i], 0.002)
obj("LC_Bottle_Tray", mb, bot)

def bottle(name, c, scale, liquid=0.55):
    s = scale
    prof = [(0.0, 0.0), (0.045 * s, 0.0), (0.05 * s, 0.006 * s), (0.05 * s, 0.15 * s), (0.044 * s, 0.175 * s),
            (0.026 * s, 0.195 * s), (0.018 * s, 0.205 * s), (0.018 * s, 0.225 * s)]
    mb = MB()
    mb.lathe(prof[1:], c, M["bglass"], cap_bot=True)
    lh = 0.15 * s * liquid
    mb.lathe([(0.047 * s, 0.003), (0.047 * s, lh)], c, M["liquid"], cap_bot=True, cap_top=True)
    cz = c[2] + 0.225 * s
    mb.cyl((c[0], c[1], cz + 0.012), 0.024 * s, 0.026, M["cap"], "Z", SEG)
    if HI:
        for k in range(16):
            a = 2 * math.pi * k / 16
            mb.box((c[0] + 0.0245 * s * math.cos(a), c[1] + 0.0245 * s * math.sin(a), cz + 0.012),
                   (0.003, 0.003, 0.022), M["cap"], 0, ("Z", math.degrees(a)))
    mb.cyl((c[0], c[1], cz + 0.027), 0.012 * s, 0.006, M["cap"], "Z", SEG_S)
    # filter hisap di dasar
    mb.cyl((c[0], c[1], c[2] + 0.012), 0.008, 0.016, M["steel"], "Z", SEG_S)
    mb.box((c[0] + 0.035 * s, c[1] - 0.05 * s, c[2] + 0.09 * s), (0.04 * s, 0.002, 0.025 * s), M["white"])
    return obj(name, mb, bot), cz + 0.03

BA = (-0.43, -0.03, TRAY_Z + 0.006)
BB = (-0.31, -0.04, TRAY_Z + 0.006)
_, ba_top = bottle("LC_Bottle_A", BA, 1.05)
_, bb_top = bottle("LC_Bottle_B", BB, 0.85, 0.7)

# ---------------------------------------------------------------- kolom 2: oven kolom 1 (dibuka)
def oven(name, x0, x1, h, door=False, sticker=False):
    par = empty(name)
    z0, z1 = 0.0, h - GAP
    W = x1 - x0; m = 0.006; yP = YF - 0.002
    gz0 = z1 - 0.27 * h
    cav = (x0 + m + 0.004, x1 - m - 0.004, 0.022, gz0 - 0.012, 0.11) if door else None
    mb = MB(); body(mb, x0, x1, z0, z1, cav)
    # kaca atas + LED
    mb.box(((x0 + x1) / 2, yP, (gz0 + z1 - m) / 2), (W - 2 * m, 0.004, z1 - m - gz0), M["glass"], 0.0015)
    if HI:
        ang = math.degrees(math.atan2(z1 - m - gz0, W - 2 * m))
        mb.box(((x0 + x1) / 2, yP - 0.0022, (gz0 + z1 - m) / 2), ((W - 2 * m) * 1.05, 0.0008, 0.0016), M["hl"], 0, ("Y", -ang))
    mb.box((x0 + 0.02, yP - 0.0025, (gz0 + z1) / 2 - 0.005), (0.004, 0.002, (z1 - gz0) * 0.42), M["led"], 0.001)
    mb.cyl((x0 + 0.02, yP - 0.0025, (gz0 + z1) / 2 + (z1 - gz0) * 0.23), 0.0025, 0.002, M["ledw"], "Y", 10)
    # pintu bawah
    db = MB() if door else mb
    ox = x0 + m if door else 0
    oy = YF if door else 0
    def P(x, y, z):
        return (x - ox, y - oy, z)
    dz0, dz1 = m, gz0 - 0.006
    db.box(P((x0 + x1) / 2, yP, (dz0 + dz1) / 2), (W - 2 * m, 0.004, dz1 - dz0), M["panel"], 0.0015)
    db.box(P((x0 + x1) / 2, yP - 0.0022, dz0 + (dz1 - dz0) * 0.32), (W * 0.55, 0.001, W * 0.55), M["label"])
    db.box(P((x0 + x1) / 2, yP - 0.0028, dz0 + (dz1 - dz0) * 0.32), (W * 0.5, 0.001, W * 0.5), M["panel"])
    db.cyl(P(x1 - m - 0.02, yP - 0.003, dz0 + 0.03), 0.009, 0.002, M["teal"], "Y", SEG_S)
    if sticker:
        db.box(P((x0 + x1) / 2 - 0.01, yP - 0.0025, dz1 - 0.025), (0.06, 0.002, 0.014), M["white"])
    db.box(P(x1 - m - 0.035, yP - 0.0025, dz0 + 0.008), (0.045, 0.002, 0.006), M["label"])
    obj(name + "_Body", mb, par)
    d = None
    if door:
        d = obj(name + "_Door", db, par, loc=(x0 + m, YF, 0))
        DOORS.append((d, 2, -105))
    return par, cav, gz0

C2 = (-0.235, -0.095)
oven1, CAV_OV, _ = oven("LC_ColumnOven_1", *C2, 0.51, door=True)
BC = (-0.165, -0.06, 0.51)
_, bc_top = bottle("LC_Bottle_C", BC, 0.9, 0.5)

# kolom HPLC di dalam oven (cutaway transparan)
COL_X = (C2[0] + C2[1]) / 2; COL_Y = YF + 0.04
COL_TOP, COL_BOT = 0.322, 0.078
mb = MB()
mb.box((COL_X, YF + 0.098, (CAV_OV[2] + CAV_OV[3]) / 2), (CAV_OV[1] - CAV_OV[0] - 0.01, 0.01, CAV_OV[3] - CAV_OV[2] - 0.01), M["silver"])
if HI:
    for k in range(9):   # sirip blok pemanas
        mb.box((COL_X, YF + 0.088, CAV_OV[2] + 0.02 + k * 0.034), (CAV_OV[1] - CAV_OV[0] - 0.02, 0.012, 0.004), M["steel"])
for zc in (0.13, 0.27):  # klip penahan kolom
    mb.box((COL_X, COL_Y + 0.025, zc), (0.006, 0.05, 0.006), M["inner"])
    mb.torus((COL_X, COL_Y, zc), 0.0135, 0.002, M["inner"], "Z", SEG_S, 6)
obj("LC_ColumnOven_1_Heater", mb, oven1)
col = empty("LC_Column", oven1)
mb = MB()
L = COL_TOP - COL_BOT
mb.cyl((COL_X, COL_Y, (COL_TOP + COL_BOT) / 2), 0.0118, L, M["colglass"], "Z", SEG, caps=False)
mb.cyl((COL_X, COL_Y, (COL_TOP + COL_BOT) / 2), 0.0104, L - 0.004, M["packing"], "Z", SEG)
for zz, sgn in ((COL_TOP, 1), (COL_BOT, -1)):
    mb.cyl((COL_X, COL_Y, zz + sgn * 0.004), 0.0135, 0.012, M["steel"], "Z", 6)      # fitting heksagonal
    mb.cyl((COL_X, COL_Y, zz + sgn * 0.013), 0.006, 0.008, M["steel"], "Z", SEG_S)
obj("LC_Column_Body", mb, col)

def band(name, m, r=0.0103, h=0.007):
    mb = MB(); mb.cyl((0, 0, 0), r, h, m, "Z", SEG)
    return obj(name, mb, col, loc=(COL_X, COL_Y, 0.31))

BAND_MIX = band("LC_Column_Band_Campuran", M["bandmix"], h=0.01)
BANDS = [(band("LC_Column_Band_%d" % (i + 1), M["band%d" % (i + 1)]), T) for i, T in enumerate((172, 202, 238))]

# ---------------------------------------------------------------- kolom 3: autosampler, PDA, UV, FL
C3 = (-0.085, 0.185)
W3 = C3[1] - C3[0]

# Autosampler
asp = empty("LC_Autosampler")
x0, x1, z0, z1 = C3[0], C3[1], 0.0, 0.245 - GAP
m = 0.006; yP = YF - 0.002
up0 = 0.115
lgx1 = x0 + m + 0.33 * W3
wx0, wx1 = lgx1 + 0.01, x1 - m
CAV_AS = (wx0 + 0.004, wx1 - 0.004, up0 + 0.006, z1 - m - 0.004, 0.16)
mb = MB(); body(mb, x0, x1, z0, z1, CAV_AS)
# kaca kiri atas + LED
mb.box(((x0 + m + lgx1) / 2, yP, (up0 + z1 - m) / 2), (lgx1 - x0 - m, 0.004, z1 - m - up0), M["glass"], 0.0015)
mb.box((x0 + m + 0.014, yP - 0.0025, (up0 + z1) / 2 - 0.005), (0.004, 0.002, (z1 - up0) * 0.45), M["led"], 0.001)
mb.cyl((x0 + m + 0.014, yP - 0.0025, (up0 + z1) / 2 + (z1 - up0) * 0.27), 0.0025, 0.002, M["ledw"], "Y", 10)
mb.box((lgx1 + 0.005, yP - 0.001, (up0 + z1 - m) / 2), (0.006, 0.005, z1 - m - up0), M["silver"])
# laci tengah & baki bawah menonjol
mb.box(((x0 + m + x1 - 0.07) / 2, yP, 0.08), (x1 - 0.07 - x0 - m, 0.004, 0.06), M["panel"], 0.0015)
mb.box(((x0 + x1) / 2 - 0.03, yP - 0.004, 0.08), (0.07, 0.004, 0.008), M["inner"], 0.002)
mb.box(((x0 + x1) / 2, YF - 0.012, 0.025), (W3 - 0.01, 0.024, 0.044), M["body"], 0.003)
mb.box(((x0 + x1) / 2, YF - 0.025, 0.04), (W3 - 0.04, 0.004, 0.012), M["inner"], 0.0015)
mb.cyl((x1 - 0.03, YF - 0.025, 0.02), 0.008, 0.002, M["teal"], "Y", SEG_S)
mb.box((x1 - 0.06, YF - 0.025, 0.008), (0.045, 0.002, 0.006), M["label"])
# isi rongga: rak vial, port injeksi, rel jarum
rack_z = CAV_AS[2] + 0.008
mb.box(((CAV_AS[0] + CAV_AS[1]) / 2 + 0.01, YF + 0.075, rack_z), (CAV_AS[1] - CAV_AS[0] - 0.03, 0.12, 0.012), M["label"], 0.002)
PORT = Vector((CAV_AS[0] + 0.012, YF + 0.03, rack_z + 0.012))
mb.box((PORT.x, PORT.y, PORT.z - 0.006), (0.016, 0.02, 0.022), M["steel"], 0.002)
mb.cyl((PORT.x, PORT.y, PORT.z + 0.0055), 0.003, 0.001, M["inner"], "Z", SEG_S)
VIALS = []
vx0 = PORT.x + 0.026
for row, vy in enumerate((YF + 0.03, YF + 0.055, YF + 0.08)):
    for k in range(6):
        vx = vx0 + k * 0.0185
        if vx > CAV_AS[1] - 0.008:
            continue
        mb.cyl((vx, vy, rack_z + 0.006 + 0.016), 0.0055, 0.032, M["vial"], "Z", SEG_S)
        mb.cyl((vx, vy, rack_z + 0.006 + 0.010), 0.0048, 0.018, M["vliq"], "Z", SEG_S)
        mb.cyl((vx, vy, rack_z + 0.006 + 0.035), 0.006, 0.007, M["orange"] if (k + row) % 2 == 0 else M["vialcap2"], "Z", SEG_S)
        if row == 0:
            VIALS.append(vx)
RAIL_Z = CAV_AS[3] - 0.012
mb.box(((CAV_AS[0] + CAV_AS[1]) / 2, YF + 0.03 + 0.012, RAIL_Z), (CAV_AS[1] - CAV_AS[0] - 0.006, 0.006, 0.008), M["steel"])
obj("LC_Autosampler_Body", mb, asp)
# pintu jendela (engsel di atas)
db = MB()
db.box((0, -0.002, -(z1 - m - up0) / 2), (wx1 - wx0, 0.004, z1 - m - up0), M["glass"], 0.0015)
if HI:
    db.box((0, -0.0042, -(z1 - m - up0) / 2), ((wx1 - wx0) * 0.95, 0.0008, 0.0016), M["hl"], 0, ("Y", -35))
as_door = obj("LC_Autosampler_Door", db, asp, loc=((wx0 + wx1) / 2, YF, z1 - m))
DOORS.append((as_door, 0, -100))
# kereta jarum + jarum
mb = MB()
mb.box((0, 0, 0), (0.016, 0.014, 0.014), M["orange"], 0.002)
mb.box((0, 0.012, 0), (0.006, 0.012, 0.006), M["steel"])
CAR_HOME = Vector((PORT.x, PORT.y, RAIL_Z - 0.008))
carriage = obj("LC_Autosampler_Carriage", mb, asp, loc=CAR_HOME)
mb = MB()
mb.cyl((0, 0, -0.014), 0.0035, 0.012, M["steel"], "Z", SEG_S)
mb.cyl((0, 0, -0.036), 0.0011, 0.034, M["silver"], "Z", 8)
mb.cyl((0, 0, -0.054), 0.0011, 0.004, M["silver"], "Z", 8, r2=0.0002)
needle = obj("LC_Autosampler_Needle", mb, carriage, loc=(0, 0, 0))
needle.parent = carriage

# Detektor PDA (dengan rongga: lampu > sel alir > kisi difraksi > larik fotodioda)
pda_gx0, pda_gx1 = C3[0] + 0.006, C3[0] + 0.006 + 0.40 * W3
CAV_PDA = (pda_gx0 + 0.004, pda_gx1 - 0.002, 0.245 + 0.012, 0.38 - 0.016, 0.1)
pda, pda_door, _ = std_module("LC_Detector_PDA", *C3, 0.245, 0.38, "bar", None, CAV_PDA, True)
cz = (CAV_PDA[2] + CAV_PDA[3]) / 2; cy = YF + 0.035
LAMP_X = CAV_PDA[0] + 0.012; CELL = Vector((CAV_PDA[0] + 0.045, cy, cz)); GRAT_X = CAV_PDA[0] + 0.072; ARR_X = CAV_PDA[1] - 0.006
mb = MB()
mb.cyl((LAMP_X, cy, cz), 0.009, 0.02, M["inner"], "X", SEG_S)
mb.sphere((LAMP_X + 0.007, cy, cz), 0.005, M["lamp"], 12)
mb.cyl(((LAMP_X + GRAT_X) / 2 + 0.004, cy, cz), 0.0014, GRAT_X - LAMP_X - 0.006, M["beam"], "X", 8)
mb.box((CELL.x, CELL.y, CELL.z), (0.012, 0.016, 0.03), M["steel"], 0.0015)
mb.box((CELL.x, CELL.y - 0.0085, CELL.z), (0.006, 0.002, 0.012), M["colglass"])
mb.box((GRAT_X, cy + 0.004, cz), (0.003, 0.016, 0.022), M["silver"], 0, ("Z", 30))
for k in range(8):   # spektrum ke larik fotodioda
    zz = cz - 0.021 + k * 0.006
    col_k = ["#8b5cf6", "#2d63e0", "#14c2b8", "#22b35a", "#ffd23f", "#ff8a1f", "#ff3b3b", "#a01818"][k]
    key_m = "spec%d" % k
    if key_m not in M:
        M[key_m] = mat("M_Spec%d" % k, col_k, 0.4, emit=col_k, estr=1.5)
    mb.box((ARR_X, cy, zz), (0.004, 0.012, 0.005), M[key_m])
mb.box((ARR_X + 0.003, cy, cz), (0.002, 0.016, 0.05), M["inner"])
obj("LC_Detector_PDA_Optics", mb, pda)
FLASHES = []
for i, (b, T) in enumerate(BANDS):
    mb = MB(); mb.sphere((0, 0, 0), 0.009, M["band%d" % (i + 1)], 12)
    FLASHES.append((obj("LC_Detector_PDA_Flash_%d" % (i + 1), mb, pda, loc=CELL - Vector((0, 0.012, 0))), T))

std_module("LC_Detector_UV", *C3, 0.38, 0.515, "bar")

# Detektor fluoresensi (atas, sedikit lebih lebar)
fl = empty("LC_Detector_FL")
x0, x1, z0, z1 = C3[0] + 0.005, C3[1] + 0.012, 0.515, 0.735
m = 0.006; yP = YF - 0.002
mb = MB(); body(mb, x0, x1, z0, z1)
lx1 = x0 + 0.36 * (x1 - x0)
mb.box(((x0 + m + lx1) / 2, yP, (z0 + z1) / 2), (lx1 - x0 - m, 0.004, z1 - z0 - 2 * m), M["glass"], 0.0015)
for r in range(4):
    for c in range(4):
        mb.box((x0 + 0.02 + c * 0.017, yP - 0.003, z1 - 0.06 - r * 0.02), (0.011, 0.003, 0.011), M["inner"], 0.0012)
for r in range(5):
    mb.torus((lx1 - 0.016, yP - 0.003, z1 - 0.045 - r * 0.026), 0.0075, 0.0015, M["label"], "Y", SEG_S, 6)
for k in range(3):
    mb.box((x0 + 0.025 + k * 0.024, yP - 0.003, z1 - 0.03), (0.018, 0.002, 0.004), M["label"])
mb.box((x0 + 0.035, yP - 0.003, z0 + 0.02), (0.04, 0.003, 0.009), M["inner"], 0.002)
mb.box(((lx1 + x1) / 2, yP, z0 + (z1 - z0) * 0.68), (x1 - lx1 - 0.008, 0.004, (z1 - z0) * 0.58), M["panel"], 0.0015)
mb.box(((lx1 + x1) / 2, yP, z0 + (z1 - z0) * 0.2), (x1 - lx1 - 0.008, 0.004, (z1 - z0) * 0.34), M["panel"], 0.0015)
mb.box((x1 - 0.05, yP - 0.003, z0 + 0.02), (0.06, 0.002, 0.008), M["label"])
mb.box(((x0 + x1) / 2 + 0.03, yP - 0.002, z1 - 0.004), (0.06, 0.003, 0.01), M["white"])
obj("LC_Detector_FL_Body", mb, fl)

# ---------------------------------------------------------------- kolom 4: oven kolom 2
oven("LC_ColumnOven_2", 0.195, 0.33, 0.52, door=False, sticker=True)

# ---------------------------------------------------------------- wadah limbah
WASTE = (0.40, -0.17, 0.0)
wst = empty("LC_Waste")
mb = MB()
prof = [(0.055, 0.0), (0.058, 0.008), (0.05, 0.05), (0.022, 0.13), (0.016, 0.145), (0.016, 0.175), (0.019, 0.178)]
mb.lathe(prof, WASTE, M["bglass"], cap_bot=True)
mb.lathe([(0.054, 0.002), (0.047, 0.04), (0.04, 0.06)], WASTE, M["waste"], cap_bot=True, cap_top=True)
mb.cyl((WASTE[0], WASTE[1], 0.17), 0.019, 0.016, M["cap"], "Z", SEG_S)
obj("LC_Waste_Flask", mb, wst)

# ================================================================ SELANG + JALUR ALIRAN
def P(x, y, z):
    return Vector((x, y, z))

# Segmen 1: botol A > degasser 1 (kumparan) > pompa A > port injeksi autosampler
helix = []
turns = 2.75
for k in range(int(turns * 24) + 1):
    a = math.pi + 2 * math.pi * k / 24
    helix.append(P(DG_C.x + DG_R * math.cos(a), DG_C.y + 0.03 * k / (turns * 24), DG_C.z + DG_R * math.sin(a)))
seg1 = [P(BA[0], BA[1], BA[2] + 0.02), P(BA[0], BA[1], ba_top + 0.03), P(BA[0] - 0.03, -0.12, ba_top + 0.05),
        P(-0.515, YT, 0.62), P(-0.515, YT, DG_C.z), P(DG_C.x - DG_R - 0.01, YF + 0.004, DG_C.z)] + helix + [
        P(DG_C.x, YT, helix[-1].z - 0.004), P(-0.512, YT, 0.31), P(-0.512, YT, hz - 0.06),
        P(hx, hy - 0.03, hz - 0.06), P(hx, hy, hz - 0.055), P(hx, hy, hz + 0.055), P(hx, YT, 0.25),
        P(-0.10, YT, 0.25), P(-0.03, YT, PORT.z + 0.02), P(PORT.x, YT, PORT.z + 0.02), P(PORT.x, PORT.y, PORT.z)]
# Segmen 2: port injeksi > kolom (sampel)
seg2 = [P(PORT.x, PORT.y, PORT.z), P(PORT.x + 0.0, YT - 0.004, PORT.z - 0.012), P(-0.215, YT - 0.004, PORT.z - 0.012),
        P(-0.215, YT - 0.004, COL_TOP + 0.03), P(COL_X, COL_Y - 0.02, COL_TOP + 0.03), P(COL_X, COL_Y, COL_TOP + 0.017)]
# Segmen 3: keluar kolom > sel alir PDA > limbah
seg3 = [P(COL_X, COL_Y, COL_BOT - 0.017), P(COL_X, COL_Y, 0.05), P(COL_X + 0.03, YT, 0.045), P(-0.09, YT, 0.045),
        P(-0.09, YT, CELL.z - 0.04), P(CELL.x, YT, CELL.z - 0.04), P(CELL.x, CELL.y, CELL.z - 0.03),
        P(CELL.x, CELL.y, CELL.z + 0.03), P(CELL.x, YT, CELL.z + 0.045), P(0.345, YT, CELL.z + 0.045),
        P(0.38, YT - 0.01, 0.3), P(WASTE[0], WASTE[1], 0.2), P(WASTE[0], WASTE[1], 0.05)]

S1 = PathS(round_path(seg1, 0.02)); S2 = PathS(round_path(seg2, 0.02)); S3 = PathS(round_path(seg3, 0.02))
tub = empty("LC_Tube")
for nm, S in (("LC_Tube_Solvent", S1), ("LC_Tube_Sample", S2), ("LC_Tube_Outlet", S3)):
    mb = MB(); mb.tube(S.p, 0.0022, M["tube"]); obj(nm, mb, tub)
# selang statis lain (botol B & C ke degasser 2) — dekorasi
extra = [
    [P(BB[0], BB[1], BB[2] + 0.02), P(BB[0], BB[1], bb_top + 0.03), P(BB[0] - 0.04, -0.14, bb_top + 0.06),
     P(-0.525, YT - 0.004, 0.6), P(-0.525, YT - 0.004, 0.292), P(-0.47, YF + 0.0, 0.292)],
    [P(BC[0], BC[1], BC[2] + 0.02), P(BC[0], BC[1], bc_top + 0.03), P(BC[0] - 0.06, -0.1, bc_top + 0.09),
     P(-0.25, -0.17, 0.7), P(-0.232, YT, 0.45), P(-0.232, YT, 0.3), P(-0.25, YT, 0.29), P(-0.30, YF, 0.292)],
    [P(-0.30, YT, 0.06), P(-0.22, YT, 0.012), P(-0.10, YT - 0.006, 0.012), P(-0.085, YT, 0.03)],
]
mb = MB()
for e in extra:
    mb.tube(round_path(e, 0.03), 0.0022, M["tube"])
obj("LC_Tube_Lain", mb, tub)

# ================================================================ PANEL KROMATOGRAM (melayang)
chrom = empty("LC_Chromatogram")
PX0, PX1, PZ0, PZ1, PY = -0.06, 0.27, 0.78, 0.94, YF + 0.06
mb = MB()
mb.box(((PX0 + PX1) / 2, PY + 0.003, (PZ0 + PZ1) / 2), (PX1 - PX0 + 0.012, 0.002, PZ1 - PZ0 + 0.012), M["plotfr"])
mb.box(((PX0 + PX1) / 2, PY, (PZ0 + PZ1) / 2), (PX1 - PX0, 0.003, PZ1 - PZ0), M["plot"])
AX0, AZ0 = PX0 + 0.02, PZ0 + 0.02
mb.box(((AX0 + PX1 - 0.012) / 2, PY - 0.002, AZ0), (PX1 - 0.012 - AX0, 0.001, 0.0018), M["axis"])
mb.box((AX0, PY - 0.002, (AZ0 + PZ1 - 0.012) / 2), (0.0018, 0.001, PZ1 - 0.012 - AZ0), M["axis"])
for k in range(1, 6):
    mb.box((AX0 + k * (PX1 - 0.012 - AX0) / 6, PY - 0.002, AZ0 - 0.004), (0.0012, 0.001, 0.006), M["axis"])
obj("LC_Chromatogram_Panel", mb, chrom)
# pilar penyangga tipis supaya tidak "melayang"
mb = MB(); mb.cyl(((PX0 + PX1) / 2, PY + 0.02, 0.757), 0.0025, 0.045, M["silver"], "Z", 8)
obj("LC_Chromatogram_Stand", mb, chrom)

F_P0, F_P1 = 130, 256
def f2x(f):
    return AX0 + 0.01 + (f - F_P0) / (F_P1 - F_P0) * (PX1 - 0.03 - AX0)
PEAKS = []
for i, ((b, T), (hh, ww)) in enumerate(zip(BANDS, ((0.11, 0.008), (0.075, 0.011), (0.09, 0.015)))):
    xc = f2x(T + 10); pts = []
    n = 24 if HI else 12
    for k in range(n + 1):
        x = -3 * ww + 6 * ww * k / n
        pts.append((x, hh * math.exp(-0.5 * (x / ww) ** 2)))
    pts = [(-3 * ww, 0.0)] + pts + [(3 * ww, 0.0)]
    mb = MB(); mb.poly(pts, 0, M["band%d" % (i + 1)])
    mb.tube([(x, -0.0005, z) for x, z in pts[1:-1]], 0.0012, M["white"], 4)
    pk = obj("LC_Chromatogram_Peak_%d" % (i + 1), mb, chrom, loc=(xc, PY - 0.003, AZ0 + 0.001))
    PEAKS.append((pk, T))
mb = MB(); mb.box((0, 0, (PZ1 - 0.012 - AZ0) / 2), (0.0022, 0.002, PZ1 - 0.012 - AZ0), M["orange"])
pen = obj("LC_Chromatogram_Cursor", mb, chrom, loc=(f2x(F_P0), PY - 0.004, AZ0))

# ================================================================ ANIMASI
# 1) pintu: buka f0-20, tutup f264-284
for d, ax, ang in DOORS:
    for f in range(0, 21, 4):
        r = [0, 0, 0]; r[ax] = math.radians(ang) * ease(f / 20); key(d, "rotation_euler", f, tuple(r))
    for f in range(264, 285, 4):
        r = [0, 0, 0]; r[ax] = math.radians(ang) * (1 - ease((f - 264) / 20)); key(d, "rotation_euler", f, tuple(r))
    key(d, "rotation_euler", F_END, (0, 0, 0))

# 2) piston pompa: maju-mundur, periode 24 frame, berlawanan fase
for p, x0p, ph in PISTONS:
    for f in range(0, F_END + 1, 3):
        x = x0p + 0.012 * (0.5 - 0.5 * math.cos(2 * math.pi * f / 24 + ph))
        key(p, "location", f, (x, p.location.y, p.location.z))

# 3) tetesan aliran (satu mesh dipakai bersama = file kecil)
drop_mesh_b = MB(); drop_mesh_b.sphere((0, 0, 0), 0.0045, M["drop"], 10, (1, 1, 1))
DROP_ME = bpy.data.meshes.new("LC_Flow_Drop_Mesh"); drop_mesh_b.bm.to_mesh(DROP_ME); DROP_ME.materials.append(M["drop"])
samp_b = MB(); samp_b.sphere((0, 0, 0), 0.005, M["sample"], 10)
SAMP_ME = bpy.data.meshes.new("LC_Flow_Sample_Mesh"); samp_b.bm.to_mesh(SAMP_ME); SAMP_ME.materials.append(M["sample"])
flow = empty("LC_Flow")

def loop_drops(prefix, S, n, period, mesh):
    for j in range(n):
        o = obj("%s_%02d" % (prefix, j + 1), None, flow, mesh=mesh)
        for f in range(0, F_END + 1, 2):
            t = (f / period + j / n) % 1.0
            o.location = S.at(t)
            o.keyframe_insert("location", frame=f)
            s = 0.0 if (t < 0.02 or t > 0.98) else 1.0
            key(o, "scale", f, (s, s, s))

loop_drops("LC_Flow_Solvent", S1, 18, 144, DROP_ME)
loop_drops("LC_Flow_Outlet", S3, 10, 96, DROP_ME)

# sampel (oranye) dibawa dari port ke kolom, f100-128
for j in range(5):
    o = obj("LC_Flow_Sample_%02d" % (j + 1), None, flow, mesh=SAMP_ME)
    key(o, "scale", 0, (0, 0, 0)); o.location = S2.at(0); o.keyframe_insert("location", frame=0)
    for f in range(98, 132, 2):
        t = (f - 100) / 26 - j * 0.05
        vis = 0 <= t <= 1
        o.location = S2.at(t); o.keyframe_insert("location", frame=f)
        s = 1.0 if vis else 0.0
        key(o, "scale", f, (s, s, s))
    key(o, "scale", F_END, (0, 0, 0))

# 4) autosampler: ambil sampel dari vial lalu suntik ke port
vx = VIALS[2] if len(VIALS) > 2 else VIALS[-1]
home = CAR_HOME.copy(); over = Vector((vx, home.y, home.z))
for f, pos in ((0, home), (30, home), (48, over), (76, over), (94, home), (F_END, home)):
    key(carriage, "location", f, pos)
NEED_DOWN = -0.032
for f, z in ((0, 0), (50, 0), (60, NEED_DOWN), (66, NEED_DOWN), (74, 0), (96, 0), (104, NEED_DOWN + 0.006),
             (110, NEED_DOWN + 0.006), (118, 0), (F_END, 0)):
    key(needle, "location", f, (0, 0, z))

# 5) pita di kolom: campuran > terpisah 3 pita dengan kecepatan beda
def setkeys(o, f, z, s):
    o.location = (COL_X, COL_Y, z); o.keyframe_insert("location", frame=f)
    key(o, "scale", f, s)
setkeys(BAND_MIX, 0, 0.31, (0, 0, 0)); setkeys(BAND_MIX, 122, 0.31, (0, 0, 0))
setkeys(BAND_MIX, 128, 0.31, (1, 1, 1)); setkeys(BAND_MIX, 134, 0.30, (1, 1, 1.3))
setkeys(BAND_MIX, 142, 0.29, (0, 0, 0)); setkeys(BAND_MIX, F_END, 0.31, (0, 0, 0))
ZB = COL_BOT + 0.012
for b, T in BANDS:
    setkeys(b, 0, 0.31, (0, 0, 0)); setkeys(b, 130, 0.305, (0, 0, 0))
    z140 = 0.305 - (0.305 - ZB) * (10 / (T - 130))
    setkeys(b, 140, z140, (1, 1, 1.1))
    setkeys(b, T, ZB, (1, 1, 2.4))
    setkeys(b, T + 4, ZB - 0.004, (0, 0, 0))
    setkeys(b, F_END, 0.31, (0, 0, 0))

# 6) kilat di sel alir detektor + puncak kromatogram + kursor
for fo, T in FLASHES:
    for f, s in ((0, 0), (T + 3, 0), (T + 8, 1.6), (T + 16, 0), (F_END, 0)):
        key(fo, "scale", f, (s, s, s))
for pk, T in PEAKS:
    for f, s in ((0, 0), (T + 4, 0), (T + 16, 1), (268, 1), (282, 0), (F_END, 0)):
        key(pk, "scale", f, (1, 1, s) if s else (1, 1, 0.001))
for f, x in ((0, f2x(F_P0)), (F_P0, f2x(F_P0)), (F_P1, f2x(F_P1)), (268, f2x(F_P1)), (282, f2x(F_P0)), (F_END, f2x(F_P0))):
    key(pen, "location", f, (x, pen.location.y, pen.location.z))
key(pen, "scale", 0, (1, 1, 1))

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
    cam_d = bpy.data.cameras.new("Cam"); cam_d.lens = 45
    cam = bpy.data.objects.new("Kamera", cam_d); SC.collection.objects.link(cam)
    cam.location = (-0.75, -1.75, 0.95)
    tgt = Vector((0.03, 0, 0.42))
    if ARG["cam"] == "dekat":
        cam.location = (-0.38, -0.95, 0.42); tgt = Vector((-0.02, -0.15, 0.22)); cam_d.lens = 40
    dvec = tgt - cam.location
    cam.rotation_euler = dvec.to_track_quat('-Z', 'Y').to_euler()
    SC.camera = cam
    for nm, loc, en, sz in (("Key", (-1.0, -1.4, 1.6), 120, 1.2), ("Fill", (1.4, -1.0, 0.9), 50, 1.5), ("Rim", (0.3, 1.5, 1.5), 60, 1.0)):
        ld = bpy.data.lights.new(nm, 'AREA'); ld.energy = en; ld.size = sz
        lo = bpy.data.objects.new(nm, ld); SC.collection.objects.link(lo); lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 0.4)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    # lantai meja
    mb = MB(); mb.box((0.0, 0.05, -0.01), (2.4, 1.4, 0.02), mat("M_Meja", "#d9dee0", 0.6))
    fl_o = obj("Meja", mb, None); fl_o.parent = None
    return cam, fl_o

if __name__ == "__main__":
    if ARG["glb"]:
        out = os.path.abspath(ARG["glb"])
        os.makedirs(os.path.dirname(out), exist_ok=True)
        SC.name = "LC_Animasi"
        bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_apply=True, export_yup=True,
                                  export_animations=True, export_animation_mode='SCENE', export_anim_scene_split_object=False,
                                  export_nla_strips_merged_animation_name='LC_Animasi',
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
