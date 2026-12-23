"""Builds the models of the intro scene: satellite (solar wings unfold over 60 frames), grain elevator, tree.
blender -b --factory-startup -P models.py        -> satellite.glb, elevator.glb, tree.glb, preview.png"""
import math, os
import bpy
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__))


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30


def mat(name, rgb, metal=0.0, rough=0.6, emit=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if emit:
        b.inputs['Emission Color'].default_value = (*rgb, 1)
        b.inputs['Emission Strength'].default_value = emit
    return m


def done(name, m, parent=None, bevel=0.0):
    o = bpy.context.object
    o.name = name
    o.data.materials.append(m)
    if bevel:
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        k = o.modifiers.new('bevel', 'BEVEL')
        k.width, k.segments = bevel, 2
    if parent:
        o.parent = parent
    return o


def box(name, size, loc, m, parent=None, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    bpy.context.object.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return done(name, m, parent, bevel)


def cyl(name, r, h, loc, m, parent=None, rot=(0, 0, 0), n=24, r2=None):
    bpy.ops.mesh.primitive_cone_add(vertices=n, radius1=r, radius2=r if r2 is None else r2, depth=h, location=loc, rotation=rot)
    o = done(name, m, parent)
    if n > 8:
        bpy.ops.object.shade_auto_smooth(angle=math.radians(35))
    return o


def empty(name, loc=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(e)
    e.location = loc
    e.parent = parent
    return e


def satellite():
    foil = mat('foil', (0.83, 0.53, 0.16), 0.85, 0.36)
    white = mat('white', (0.86, 0.86, 0.83), 0.1, 0.5)
    dark = mat('dark', (0.045, 0.05, 0.055), 0.4, 0.4)
    cell = mat('cell', (0.02, 0.06, 0.2), 0.55, 0.24)
    line = mat('line', (0.62, 0.65, 0.7), 0.8, 0.35)
    lens = mat('lens', (0.03, 0.2, 0.17), 0.2, 0.08)
    root = empty('satellite')
    box('bus', (1.0, 1.25, 1.35), (0, 0, 0), foil, root, 0.05)
    box('deck', (1.08, 1.33, 0.08), (0, 0, 0.71), white, root, 0.02)
    box('base', (1.08, 1.33, 0.08), (0, 0, -0.71), white, root, 0.02)
    for y in (-0.36, 0.36):                       # radiator plates
        box('plate', (0.03, 0.5, 0.9), (0.51 if y > 0 else -0.51, y * 0.2, 0.0), white, root)
    # the camera looks down
    cyl('barrel', 0.33, 0.62, (0, 0.18, -1.02), dark, root)
    cyl('ring', 0.37, 0.08, (0, 0.18, -1.32), white, root)
    cyl('lens', 0.29, 0.02, (0, 0.18, -1.365), lens, root)
    box('sensor', (0.3, 0.26, 0.24), (0, -0.4, -0.86), dark, root, 0.02)
    # dish on a mast, and two whip aerials
    cyl('mast', 0.03, 0.5, (0.2, -0.3, 0.98), line, root)
    cyl('dish', 0.05, 0.17, (0.2, -0.3, 1.3), white, root, (0.5, 0.25, 0), 28, 0.42)
    cyl('horn', 0.03, 0.3, (0.24, -0.38, 1.44), dark, root, (0.5, 0.25, 0), 12)
    for x, y in ((-0.38, 0.45), (-0.38, -0.45)):
        cyl('whip', 0.012, 0.8, (x, y, 1.12), line, root, (0, -0.25, 0), 8)
    # wings: three hinged panels each side, folded up against the body at the start
    L, W = 1.25, 1.2
    for side in (1, -1):
        s = 'R' if side > 0 else 'L'
        prev = empty(f'hinge{s}0', (side * 0.55, 0, 0.3), root)
        hinges = [prev]
        box(f'arm{s}', (0.3, 0.07, 0.07), (side * 0.15, 0, 0), line, prev)
        off = 0.3
        for k in range(3):
            if k:
                h = empty(f'hinge{s}{k}', (side * (off + L), 0, 0), prev)
                hinges.append(h)
                prev, off = h, 0.03
            cx = side * (off + L / 2)
            box(f'panel{s}{k}', (L - 0.04, W, 0.035), (cx, 0, 0), white, prev)
            for a in range(4):                    # cells stand a little proud of the frame, on both faces
                for b in range(3):
                    x = cx + (a - 1.5) * (L - 0.1) / 4
                    y = (b - 1) * (W - 0.06) / 3
                    box(f'cell{s}{k}{a}{b}', ((L - 0.1) / 4 - 0.025, (W - 0.06) / 3 - 0.025, 0.05), (x, y, 0), cell, prev)
        for k, h in enumerate(hinges):
            folded = -side * math.radians(88) if k == 0 else side * math.radians(174) * (1 if k == 1 else -1)
            f0 = 1 + k * 9
            h.rotation_euler = (0, folded, 0)
            h.keyframe_insert('rotation_euler', frame=1)
            h.keyframe_insert('rotation_euler', frame=f0)
            h.rotation_euler = (0, 0, 0)
            h.keyframe_insert('rotation_euler', frame=f0 + 38)
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, 60
    return root


def elevator():
    conc = mat('concrete', (0.78, 0.75, 0.67), 0, 0.85)
    roof = mat('roof', (0.42, 0.2, 0.1), 0, 0.8)
    dark = mat('window', (0.08, 0.1, 0.1), 0, 0.5)
    root = empty('elevator')
    for i in range(5):
        for j in (-1, 1):
            cyl('silo', 0.5, 3.0, ((i - 2) * 0.98, j * 0.5, 1.5), conc, root, n=20)
    box('gallery', (5.2, 0.9, 0.5), (0, 0, 3.25), conc, root)
    box('galleryroof', (5.3, 1.05, 0.1), (0, 0, 3.55), roof, root)
    box('tower', (1.15, 1.5, 5.0), (-3.0, 0, 2.5), conc, root)
    box('towerroof', (1.3, 1.65, 0.14), (-3.0, 0, 5.07), roof, root)
    for z in (1.4, 2.4, 3.4, 4.4):
        box('win', (0.7, 1.53, 0.22), (-3.0, 0, z), dark, root)
    box('shed', (1.8, 1.4, 0.9), (3.5, 0, 0.45), conc, root)
    box('shedroof', (1.95, 1.55, 0.1), (3.5, 0, 0.95), roof, root)
    return root


def tree():
    root = empty('tree')
    cyl('trunk', 0.07, 0.6, (0, 0, 0.3), mat('trunk', (0.8, 0.78, 0.7), 0, 0.9), root, n=6)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.5, location=(0, 0, 1.05))
    bpy.context.object.scale = (0.8, 0.8, 1.25)
    done('crown', mat('leaf', (0.2, 0.32, 0.12), 0, 0.9), root)
    return root


def export(name, anim=False):
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, name), export_format='GLB', export_apply=True, export_yup=True,
                              export_animations=anim, **({'export_animation_mode': 'SCENE'} if anim else {}))
    tris = 0
    dg = bpy.context.evaluated_depsgraph_get()
    for o in bpy.context.scene.objects:
        if o.type == 'MESH':
            me = o.evaluated_get(dg).to_mesh()
            me.calc_loop_triangles()
            tris += len(me.loop_triangles)
    print('MODEL', name, tris, 'triangles', os.path.getsize(os.path.join(HERE, name)) // 1024, 'KB')


def preview():
    sc = bpy.context.scene
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.75, 0.8, 0.85, 1)
    w.node_tree.nodes['Background'].inputs[1].default_value = 0.7
    s = bpy.data.lights.new('sun', 'SUN'); s.energy = 4; so = bpy.data.objects.new('sun', s); so.rotation_euler = (0.7, 0.3, 0.6)
    bpy.context.collection.objects.link(so)
    c = bpy.data.cameras.new('c'); c.lens = 42; co = bpy.data.objects.new('c', c); bpy.context.collection.objects.link(co)
    co.location = (6.5, -9.5, -1.5)
    co.rotation_euler = (Vector((0, 0, 0)) - co.location).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = co
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.render.resolution_x, sc.render.resolution_y = 900, 480
    for f in (1, 26, 60):
        sc.frame_set(f); sc.render.filepath = os.path.join(HERE, f'preview-{f:02d}.png'); bpy.ops.render.render(write_still=True)


clear(); satellite(); export('satellite.glb', True); preview()
clear(); elevator(); export('elevator.glb')
clear(); tree(); export('tree.glb')
