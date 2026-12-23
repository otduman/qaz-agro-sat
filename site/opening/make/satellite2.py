"""Detailed survey satellite (after Sentinel-2): foil body, stepped camera head, one three-panel wing that unfolds.
blender -b --factory-startup -P satellite2.py [-- render]     -> satellite2.glb, tex/*.jpg, sat2-*.png
Body lies along X (camera head at +X), looks down (-Z), wing on +Y."""
import math, os, random, sys
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler
HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, 'tex'); os.makedirs(TEX, exist_ok=True)
random.seed(4); RNG = np.random.default_rng(4)
bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene; SC.render.fps = 30
R = math.radians


# ---------- textures ----------
def save_image(name, rgb, data=False, quality=88):
    h, w = rgb.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=False, is_data=data)
    px = np.ones((h, w, 4), np.float32); px[..., :3] = np.clip(rgb[::-1], 0, 1)
    im.pixels.foreach_set(px.ravel())
    im.filepath_raw = os.path.join(TEX, name + '.jpg'); im.file_format = 'JPEG'
    SC.render.image_settings.quality = quality
    im.save(quality=quality)
    out = bpy.data.images.load(im.filepath_raw)
    if data:
        out.colorspace_settings.name = 'Non-Color'
    return out


def blur(a, n):
    for _ in range(n):
        a = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0) + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 5
    return a


def foil_normals(S=512):
    """Taut foil: gentle waves, long thin creases that cross, a few soft facets. The tile repeats without a seam."""
    y, x = np.mgrid[0:S, 0:S] / S
    h = np.zeros((S, S))
    for _ in range(26):                                   # soft waves
        a, b = RNG.integers(-5, 6, 2)
        h += RNG.uniform(0.2, 1) * 0.0045 / (1 + math.hypot(a, b)) * np.sin(2 * np.pi * (a * x + b * y + RNG.random()))
    for i in range(210):                                  # creases, long and faint to short and sharp
        cx, cy, t = RNG.random(), RNG.random(), RNG.uniform(0, np.pi)
        ln = RNG.uniform(0.05, 0.42); w = RNG.uniform(0.004, 0.02) * (0.6 + ln)
        dx = (x - cx + 0.5) % 1 - 0.5; dy = (y - cy + 0.5) % 1 - 0.5
        u = dx * math.cos(t) + dy * math.sin(t); v = -dx * math.sin(t) + dy * math.cos(t) + RNG.uniform(-0.6, 0.6) * u * u
        along = np.clip(1 - (u / ln) ** 2, 0, 1)
        side = np.where(v > 0, np.exp(-v / w), np.exp(v / (w * RNG.uniform(1.5, 5))))
        h += RNG.choice((-1, 1), p=(0.35, 0.65)) * RNG.uniform(0.15, 0.55) * w * along * side
    h = blur(h, 2)
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * S / 2; gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * S / 2
    n = np.dstack([-gx, -gy, np.ones_like(gx)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * 0.5 + 0.5


def cells(cols=12, rows=16, px=44):
    """Solar panel face: blue cells, silver gaps, thin collector lines, a little difference from cell to cell."""
    H, W = rows * px, cols * px
    im = np.zeros((H, W, 3)); y, x = np.mgrid[0:H, 0:W]
    u, v = x % px, y % px
    tone = RNG.normal(1, 0.10, (rows, cols))[y // px, x // px][..., None]
    im[:] = np.array([0.045, 0.10, 0.36]) * tone * (0.9 + 0.2 * (v / px))[..., None]
    im[(v % 11 == 5)] = im[(v % 11 == 5)] * 1.35 + 0.02
    im[np.abs(u - px * 0.5) < 1] = (0.45, 0.5, 0.62)
    im[(u < 2) | (v < 2)] = (0.72, 0.75, 0.8)
    corner = (np.minimum(u, px - u) + np.minimum(v, px - v)) < 8
    im[corner] = (0.72, 0.75, 0.8)
    im[(x < 5) | (y < 5) | (x > W - 6) | (y > H - 6)] = (0.12, 0.12, 0.13)
    return im


# ---------- materials ----------
def mat(name, rgb, metal=0.0, rough=0.6, tex=None, normal=None, strength=1.0, emit=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Metallic'].default_value = metal; b.inputs['Roughness'].default_value = rough
    if emit:
        b.inputs['Emission Color'].default_value = (*rgb, 1); b.inputs['Emission Strength'].default_value = emit
    if tex:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = tex; nt.links.new(t.outputs[0], b.inputs['Base Color'])
    if normal:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = normal
        n = nt.nodes.new('ShaderNodeNormalMap'); n.inputs['Strength'].default_value = strength
        nt.links.new(t.outputs[0], n.inputs['Color']); nt.links.new(n.outputs[0], b.inputs['Normal'])
    return m


N = save_image('foil_n', foil_normals(), True, 86)
PANEL = save_image('cells', cells(), quality=86)
FOIL = mat('foil', (0.95, 0.44, 0.07), 1.0, 0.27, normal=N)
FOILD = mat('foil_dark', (0.56, 0.21, 0.035), 1.0, 0.30, normal=N)
TAPE = mat('tape', (0.75, 0.42, 0.13), 1.0, 0.38)
SILVER = mat('silver_foil', (0.80, 0.81, 0.83), 1.0, 0.28, normal=N, strength=0.55)
WHITE = mat('white', (0.80, 0.81, 0.79), 0.0, 0.45)
BLACK = mat('black', (0.012, 0.013, 0.015), 0.1, 0.55)
CARBON = mat('carbon', (0.035, 0.037, 0.042), 0.3, 0.42)
STEEL = mat('steel', (0.62, 0.63, 0.65), 1.0, 0.3)
COPPER = mat('copper', (0.72, 0.30, 0.14), 1.0, 0.3)
BLUE = mat('antenna', (0.02, 0.24, 0.55), 0.55, 0.22)
GLASS = mat('glass', (0.02, 0.10, 0.12), 0.6, 0.05)
SOLAR = mat('solar', (1, 1, 1), 0.35, 0.2, tex=PANEL)


# ---------- shapes ----------
def link(me, name, m, parent):
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    me.materials.append(m); o.parent = parent
    return o


def box_uv(o, scale=0.9):
    """Texture laid on by the face's main direction, in metres; every piece starts at its own spot and turn."""
    me = o.data; uv = me.uv_layers.active or me.uv_layers.new(name='UVMap')
    ox, oy, a = random.random(), random.random(), random.choice((0, 1, 2, 3)) * math.pi / 2 + random.uniform(-0.3, 0.3)
    ca, sa = math.cos(a), math.sin(a)
    for p in me.polygons:
        n = p.normal; k = max(range(3), key=lambda i: abs(n[i]))
        i, j = [q for q in range(3) if q != k]
        for li in p.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co; u, v = c[i] * scale, c[j] * scale
            uv.data[li].uv = (u * ca - v * sa + ox, u * sa + v * ca + oy)


def finish(bm, name, m, parent, loc=(0, 0, 0), rot=(0, 0, 0), smooth=None, uv=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = link(me, name, m, parent)
    if uv:
        box_uv(o)
    if smooth:
        for p in me.polygons: p.use_smooth = True
        me.set_sharp_from_angle(angle=R(smooth))
    me.transform(Matrix.Translation(loc) @ Euler(rot).to_matrix().to_4x4())
    return o


def box(name, size, loc, m, parent=None, bevel=0.0, rot=(0, 0, 0), seg=2):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=seg, profile=0.5, affect='EDGES')
    return finish(bm, name, m, parent, loc, rot, 40 if bevel else None)


def cyl(name, r, h, loc, m, parent=None, rot=(0, 0, 0), n=20, r2=None, caps=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=caps, segments=n, radius1=r, radius2=r if r2 is None else r2, depth=h)
    return finish(bm, name, m, parent, loc, rot, 40)


def lathe(name, prof, loc, m, parent=None, rot=(0, 0, 0), n=24):
    """prof = [(radius, height)…] turned round Z."""
    bm = bmesh.new(); rings = []
    for r, z in prof:
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z)) for i in range(n)])
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    return finish(bm, name, m, parent, loc, rot, 40)


def prism(name, prof, y0, y1, m, parent=None, bevel=0.0):
    """prof = [(x, z)…] pulled out along Y."""
    bm = bmesh.new()
    a = [bm.verts.new((x, y0, z)) for x, z in prof]; b = [bm.verts.new((x, y1, z)) for x, z in prof]
    bm.faces.new(a); bm.faces.new(b[::-1])
    for i in range(len(prof)):
        j = (i + 1) % len(prof); bm.faces.new((a[i], a[j], b[j], b[i]))
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, profile=0.5, affect='EDGES')
    return finish(bm, name, m, parent, smooth=40)


def tube(name, pts, r, m, parent=None, n=6):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 1; cu.resolution_u = 4
    s = cu.splines.new('BEZIER'); s.bezier_points.add(len(pts) - 1)
    for p, c in zip(s.bezier_points, pts):
        p.co = c; p.handle_left_type = p.handle_right_type = 'AUTO'
    o = bpy.data.objects.new(name, cu); bpy.context.collection.objects.link(o)
    me = bpy.data.meshes.new_from_object(o); bpy.data.objects.remove(o)
    for p in me.polygons: p.use_smooth = True
    o = link(me, name, m, parent); box_uv(o)
    return o


def drape(name, p00, p10, p01, p11, m, parent, amp=0.045, nu=34, nv=12, folds=()):
    """Loose foil hung between four corners: real folds that run from the top edge to the bottom one."""
    c = [Vector(p) for p in (p00, p10, p01, p11)]
    nrm = (c[1] - c[0]).cross(c[2] - c[0]).normalized()
    bm = bmesh.new(); g = []
    for j in range(nv + 1):
        v = j / nv; row = []
        for i in range(nu + 1):
            u = i / nu
            p = (c[0] * (1 - u) + c[1] * u) * (1 - v) + (c[2] * (1 - u) + c[3] * u) * v
            d = sum(h * max(0, 1 - abs(u - (a * (1 - v) + b * v)) / w) for a, b, h, w in folds)
            edge = min(1, 6 * min(u, 1 - u, v, 1 - v))
            row.append(bm.verts.new(p + nrm * (amp * d * edge + 0.006 * math.sin(37 * u + 19 * v) * edge)))
        g.append(row)
    for j in range(nv):
        for i in range(nu):
            bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
    return finish(bm, name, m, parent, smooth=50)


def empty(name, loc=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(e); e.location = loc; e.parent = parent
    return e


def studs(x0, x1, y0, y1, z, parent, axis='z', step=0.3):
    """The little buttons that hold a foil blanket."""
    xs = np.linspace(x0, x1, max(2, round((x1 - x0) / step) + 1)); ys = np.linspace(y0, y1, max(2, round((y1 - y0) / step) + 1))
    for a in xs:
        for b in ys:
            if a in (xs[0], xs[-1]) or b in (ys[0], ys[-1]):
                loc, rot = {'z': ((a, b, z), (0, 0, 0)), 'y': ((a, z, b), (R(90), 0, 0)), 'x': ((z, a, b), (0, R(90), 0))}[axis]
                cyl('stud', 0.013, 0.014, loc, TAPE, parent, rot, 6)


# ---------- the satellite ----------
root = empty('satellite')
# service body: x -1.65…0.25
BX0, BX1, HY, HZ = -1.65, 0.25, 0.60, 0.58
box('core', (BX1 - BX0, 2 * HY, 2 * HZ), ((BX0 + BX1) / 2, 0, 0), FOILD, root, 0.03)
for s in (-1, 1):                                    # blankets on the sides, in two sheets each
    for x0, x1 in ((BX0 + 0.04, -0.74), (-0.70, BX1 - 0.04)):
        box('blanket', (x1 - x0, 0.03, 2 * HZ - 0.08), ((x0 + x1) / 2, s * (HY + 0.008), 0), FOIL, root, 0.012)
        studs(x0 + 0.04, x1 - 0.04, -HZ + 0.09, HZ - 0.09, s * (HY + 0.028), root, 'y')
for x0, x1 in ((BX0 + 0.04, -1.02), (-0.98, -0.36), (-0.32, BX1 - 0.04)):   # top
    box('blanket', (x1 - x0, 2 * HY - 0.08, 0.03), ((x0 + x1) / 2, 0, HZ + 0.008), FOIL, root, 0.012)
    studs(x0 + 0.04, x1 - 0.04, -HY + 0.09, HY - 0.09, HZ + 0.028, root)
for y in (-HY, HY):                                  # tape along the edges
    for z in (-HZ, HZ):
        box('tape', (BX1 - BX0, 0.05, 0.05), ((BX0 + BX1) / 2, y * 0.985, z * 0.985), TAPE, root, 0.012)
box('neck', (0.12, 1.12, 1.06), (0.30, 0, 0), CARBON, root, 0.01)
for y in (-0.5, -0.17, 0.17, 0.5):                   # struts between body and camera head
    for z in (-0.52, 0.52):
        cyl('strut', 0.018, 0.2, (0.29, y, z * 1.04), COPPER, root, (0, R(90), 0), 8)

# underside of the body: blue radiators, two horn boxes, the downlink antenna, a small slanted one
for x, w in ((-1.33, 0.52), (-0.42, 0.26)):
    o = box('radiator', (w, 1.0, 0.03), (x, 0, -HZ - 0.018), SOLAR, root)
for y in (-0.36, 0.36):
    box('horn_box', (0.30, 0.30, 0.24), (-0.82, y, -HZ - 0.12), FOIL, root, 0.02)
    box('horn_lid', (0.26, 0.26, 0.02), (-0.82, y, -HZ - 0.25), TAPE, root, 0.006)
lathe('downlink', [(0.0, 0.0), (0.10, 0.0), (0.10, 0.05), (0.06, 0.08), (0.075, 0.20), (0.055, 0.22), (0.05, 0.40), (0.0, 0.40)],
      (-0.82, 0, -HZ - 0.02), BLUE, root, (R(180), 0, 0), 20)
lathe('downlink_ring', [(0.082, 0.18), (0.095, 0.18), (0.095, 0.23), (0.07, 0.23)], (-0.82, 0, -HZ - 0.02), STEEL, root, (R(180), 0, 0), 20)
lathe('downlink_tip', [(0.052, 0.38), (0.075, 0.39), (0.075, 0.45), (0.03, 0.49), (0.0, 0.49)], (-0.82, 0, -HZ - 0.02), COPPER, root, (R(180), 0, 0), 12)
lathe('s_band', [(0.0, 0.0), (0.06, 0.0), (0.045, 0.08), (0.032, 0.30), (0.0, 0.32)], (-0.06, -0.3, -HZ), BLUE, root, (R(205), R(20), 0), 16)
lathe('s_band', [(0.0, 0.0), (0.06, 0.0), (0.045, 0.08), (0.032, 0.30), (0.0, 0.32)], (-0.06, 0.32, -HZ), BLUE, root, (R(155), R(20), 0), 16)
tube('cable', [(-0.70, 0.12, -HZ - 0.02), (-0.55, 0.2, -HZ - 0.035), (-0.3, 0.44, -HZ - 0.04), (0.1, 0.5, -HZ - 0.02)], 0.012, COPPER, root)
tube('cable', [(-0.70, -0.12, -HZ - 0.02), (-0.58, -0.3, -HZ - 0.035), (-0.3, -0.48, -HZ - 0.04), (0.1, -0.46, -HZ - 0.02)], 0.012, BLACK, root)

# thrusters in pairs at the corners
for x, dx in ((BX0 + 0.12, -1), (0.12, 1)):
    for y in (-1, 1):
        box('thr_block', (0.13, 0.10, 0.10), (x, y * (HY + 0.05), -HZ + 0.05), COPPER, root, 0.012)
        for k in (-0.035, 0.035):
            lathe('thruster', [(0.012, 0), (0.016, 0.05), (0.034, 0.12), (0.030, 0.12), (0.010, 0.04)],
                  (x + k, y * (HY + 0.07), -HZ + 0.02), COPPER, root, (R(180 - y * 38), 0, 0), 12)

# tail: launcher ring, engine plate
lathe('ring', [(0.42, 0), (0.47, 0), (0.47, 0.035), (0.445, 0.05), (0.445, 0.11), (0.50, 0.125), (0.50, 0.155), (0.43, 0.155), (0.42, 0)],
      (BX0, 0, 0), CARBON, root, (0, R(-90), 0), 40)
lathe('tail_plate', [(0.0, 0.03), (0.40, 0.03), (0.42, 0.0)], (BX0, 0, 0), SILVER, root, (0, R(-90), 0), 32)
for a in range(16):
    t = a * math.pi / 8
    cyl('bolt', 0.014, 0.02, (BX0 - 0.16, 0.465 * math.cos(t), 0.465 * math.sin(t)), STEEL, root, (0, R(90), 0), 6)
for y in (-0.12, 0.12):
    lathe('engine', [(0.02, 0), (0.025, 0.05), (0.06, 0.16), (0.054, 0.16), (0.018, 0.05)], (BX0 - 0.03, y, 0), COPPER, root, (0, R(-90), 0), 16)

# cold side (-Y): white radiator with ribs; electronics boxes
box('cold_plate', (0.80, 0.03, 0.72), (-1.14, -HY - 0.035, 0.04), WHITE, root, 0.008)
for i in range(9):
    box('rib', (0.018, 0.035, 0.68), (-1.48 + i * 0.085, -HY - 0.06, 0.04), WHITE, root)
box('ebox', (0.34, 0.12, 0.30), (-0.36, -HY - 0.07, 0.18), SILVER, root, 0.015)
box('ebox', (0.24, 0.09, 0.22), (-0.34, -HY - 0.055, -0.20), CARBON, root, 0.012)
for k in range(3):
    cyl('plug', 0.022, 0.05, (-0.42 + k * 0.08, -HY - 0.12, -0.20), STEEL, root, (R(90), 0, 0), 10)
tube('harness', [(-0.36, -HY - 0.03, 0.04), (-0.38, -HY - 0.05, -0.03), (-0.34, -HY - 0.05, -0.1)], 0.02, BLACK, root)
tube('harness', [(-0.20, -HY - 0.03, 0.2), (-0.02, -HY - 0.05, 0.26), (0.18, -HY - 0.05, 0.22), (0.36, -HY - 0.08, 0.28)], 0.017, BLACK, root)

# top: the laser link turret, a GPS puck pair, a handling rail
box('laser_base', (0.42, 0.42, 0.10), (-0.70, 0.05, HZ + 0.07), SILVER, root, 0.015)
cyl('laser_turn', 0.15, 0.10, (-0.70, 0.05, HZ + 0.17), STEEL, root, n=28)
for y in (-0.13, 0.13):
    box('laser_fork', (0.12, 0.035, 0.24), (-0.70, 0.05 + y, HZ + 0.32), WHITE, root, 0.01)
lathe('laser_tube', [(0.0, -0.13), (0.09, -0.13), (0.10, -0.10), (0.10, 0.13), (0.115, 0.14), (0.115, 0.17), (0.09, 0.17), (0.088, 0.10)],
      (-0.70, 0.05, HZ + 0.36), WHITE, root, (0, R(-55), 0), 24)
d = Vector((math.sin(R(-55)), 0, math.cos(R(-55)))) * 0.1
cyl('laser_glass', 0.088, 0.012, (-0.70 + d.x, 0.05, HZ + 0.36 + d.z), GLASS, root, (0, R(-55), 0), 24)
for x, y in ((-1.40, -0.36), (-1.40, 0.36)):
    cyl('gps_base', 0.085, 0.03, (x, y, HZ + 0.035), STEEL, root, n=20)
    lathe('gps', [(0.07, 0), (0.07, 0.03), (0.045, 0.055), (0, 0.06)], (x, y, HZ + 0.05), WHITE, root, n=20)
tube('cable', [(-1.30, 0.34, HZ + 0.04), (-1.1, 0.4, HZ + 0.04), (-0.92, 0.2, HZ + 0.045), (-0.86, 0.1, HZ + 0.05)], 0.012, BLACK, root)
tube('cable', [(-1.32, -0.34, HZ + 0.04), (-0.8, -0.44, HZ + 0.04), (-0.1, -0.42, HZ + 0.045), (0.3, -0.40, HZ + 0.05)], 0.012, BLACK, root)

# camera head: a deep chin where it looks out, foil draped over the step
HW = 0.80
head = [(0.38, -0.86), (1.16, -0.86), (1.16, -0.60), (1.52, -0.42), (1.92, -0.42), (1.92, 0.52), (1.80, 0.66), (0.38, 0.66)]
prism('head', head, -HW, HW, FOIL, root, 0.022)
drape('fold', (1.17, -HW + 0.01, -0.62), (1.17, HW - 0.01, -0.62), (1.58, -HW + 0.03, -0.43), (1.58, HW - 0.03, -0.43), FOIL, root, 0.10,
      folds=((0.1, 0.24, 0.6, 0.06), (0.32, 0.2, 0.9, 0.07), (0.38, 0.47, 0.7, 0.05), (0.55, 0.49, 1.0, 0.08), (0.62, 0.76, 0.7, 0.05), (0.86, 0.72, 0.9, 0.07), (0.94, 0.95, 0.5, 0.05)))
for y in (-HW, HW):
    box('tape', (0.05, 0.03, 0.24), (1.15, y * 0.985, -0.73), TAPE, root, 0.008)
    s = 1 if y > 0 else -1
    box('side_sheet', (0.62, 0.03, 0.92), (0.76, y + s * 0.006, 0.08), FOILD, root, 0.012)
    studs(0.50, 1.02, -0.32, 0.48, y + s * 0.024, root, 'y', 0.26)
box('open_frame', (0.36, 1.36, 0.05), (0.62, 0, -0.875), CARBON, root, 0.012)     # the long slit the camera looks through
box('open_dark', (0.27, 1.24, 0.012), (0.62, 0, -0.903), BLACK, root)
for i in range(5):
    box('open_glass', (0.055, 0.20, 0.006), (0.62 + (0.04 if i % 2 else -0.04), (i - 2) * 0.235, -0.911), GLASS, root)
box('shutter', (0.05, 1.30, 0.09), (0.835, 0, -0.90), STEEL, root, 0.01)
box('radiator', (0.21, 0.72, 0.03), (1.0, 0.18, -0.875), SOLAR, root)
box('cold_top', (0.72, 1.1, 0.03), (1.30, 0, 0.672), WHITE, root, 0.01)
for i in range(12):
    box('rib', (0.68, 0.016, 0.03), (1.30, -0.495 + i * 0.09, 0.695), WHITE, root)
# three star trackers, each looking its own way
for k, (y, rx, ry) in enumerate(((-0.5, 32, -8), (0.0, 0, -30), (0.5, -32, -8))):
    box('st_foot', (0.17, 0.17, 0.09), (0.62, y, 0.70), SILVER, root, 0.012)
    lathe('tracker', [(0.0, 0), (0.06, 0), (0.06, 0.15), (0.075, 0.16), (0.115, 0.36), (0.105, 0.36), (0.06, 0.17), (0.0, 0.17)],
          (0.62, y, 0.73), BLACK if k == 1 else CARBON, root, (R(-rx) * -1, R(ry), 0), 24)
for y in (-0.7, 0.7):
    tube('lug', [(1.70, y - 0.06, 0.67), (1.70, y, 0.76), (1.70, y + 0.06, 0.67)], 0.014, STEEL, root)

# wing: drive, yoke, three panels; hinge axes run along X
drive = empty('drive', (-0.70, HY, 0.10), root)
cyl('drive_can', 0.13, 0.12, (-0.70, HY + 0.07, 0.10), STEEL, root, (R(90), 0, 0), 28)
cyl('drive_ring', 0.17, 0.03, (-0.70, HY + 0.03, 0.10), TAPE, root, (R(90), 0, 0), 28)
L, W, T, YK = 1.42, 1.62, 0.028, 0.62
hinges = [empty('hinge0', (0, 0.17, 0), drive)]
h = hinges[0]
box('yoke_hub', (0.22, 0.07, 0.07), (0, 0.0, 0), CARBON, h, 0.01)
for s in (-1, 1):
    a = Vector((s * 0.08, 0.02, 0)); b = Vector((s * 0.62, YK - 0.05, 0)); q = b - a
    box('yoke_arm', (0.055, q.length, 0.045), tuple((a + b) / 2), CARBON, h, 0.008, (0, 0, -math.atan2(q.x, q.y)))
box('yoke_bar', (1.40, 0.055, 0.045), (0, YK - 0.05, 0), CARBON, h, 0.008)
prev, off = h, YK
for k in range(3):
    e = empty(f'hinge{k + 1}', (0, off, 0), prev); hinges.append(e)
    cy = 0.03 + L / 2
    box('panel', (W, L, T), (0, cy, 0), CARBON, e, 0.006, seg=1)
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    bmesh.ops.scale(bm, vec=(W - 0.03, L - 0.03, 1), verts=bm.verts)
    o = finish(bm, 'face', SOLAR, e, uv=False); me = o.data; uv = me.uv_layers.new(name='UVMap')
    for p in me.polygons:
        for li in p.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co; uv.data[li].uv = (c.y / (L - 0.03) + 0.5, c.x / (W - 0.03) + 0.5)
    me.transform(Matrix.Translation((0, cy, T / 2 + 0.002)))
    if me.polygons[0].normal.z < 0: me.flip_normals()
    for s in (-1, 1):
        box('hinge', (0.12, 0.075, 0.05), (s * 0.60, 0, 0), BLACK, e, 0.008)
        cyl('hinge_pin', 0.016, 0.17, (s * 0.60, 0, 0), STEEL, e, (0, R(90), 0), 8)
        box('spar', (0.05, L - 0.1, 0.03), (s * 0.5, cy, -T / 2 - 0.012), STEEL, e, 0.004)
        cyl('snubber', 0.035, 0.03, (s * 0.72, cy + 0.55, -T / 2 - 0.015), WHITE, e, n=12)
    tube('wire', [(-0.25, 0.05, -0.024), (-0.22, 0.5, -0.03), (-0.28, 1.0, -0.03), (-0.25, L, -0.024)], 0.012, COPPER, e)
    tube('wire', [(-0.20, 0.05, -0.024), (-0.17, 0.5, -0.03), (-0.23, 1.0, -0.03), (-0.20, L, -0.024)], 0.012, BLACK, e)
    prev, off = e, 0.03 + L + 0.03
END = 80
for k, h in enumerate(hinges):                       # folded like a map against the side, then opened outwards
    fold = [R(86), R(-172), R(176), R(-176)][k]
    f0 = [1, 14, 24, 34][k]
    h.rotation_euler = (fold, 0, 0); h.keyframe_insert('rotation_euler', frame=1); h.keyframe_insert('rotation_euler', frame=f0)
    h.rotation_euler = (0, 0, 0); h.keyframe_insert('rotation_euler', frame=f0 + 44)
SC.frame_start, SC.frame_end = 1, END

# solar texture on the small blue radiators: whole cells, not a stretched panel
for o in list(SC.objects):
    if o.type == 'MESH' and o.name.startswith('radiator'):
        uv = o.data.uv_layers.active
        for p in o.data.polygons:
            for li in p.loop_indices:
                c = o.data.vertices[o.data.loops[li].vertex_index].co; uv.data[li].uv = (c.x * 0.70 + 0.1, c.y * 0.62 + 0.5)

# one mesh per moving part: fewer things for the browser to draw
groups = {}
for o in SC.objects:
    if o.type == 'MESH': groups.setdefault(o.parent.name, []).append(o)
for pn, obs in groups.items():
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]; bpy.ops.object.join(); obs[0].name = 'm_' + pn

SC.frame_set(END)
out = os.path.join(HERE, 'satellite2.glb')
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_apply=True, export_yup=True, export_animations=True,
                          export_animation_mode='SCENE', export_image_format='AUTO')
tris = sum(len(p.vertices) - 2 for o in SC.objects if o.type == 'MESH' for p in o.data.polygons)
print('MODEL satellite2.glb', tris, 'triangles', os.path.getsize(out) // 1024, 'KB; textures', {f: os.path.getsize(os.path.join(TEX, f)) // 1024 for f in os.listdir(TEX)})
