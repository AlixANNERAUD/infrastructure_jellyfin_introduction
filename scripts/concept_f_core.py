"""Concept F: "Le Noyau des nôtres" (the core of our own). 8.5 s at 30 fps.

Six forged plates, one for each member of the family, slam onto a seat and form a hexagonal core.
Each plate carries a part of a recess. When the sixth plate lands, the six plates close together and
the recess is the AA monogram: light fills the empty space and leaks through the joints.

Geometry: the plates are built from a 2D constrained triangulation (plate outline minus letters),
so the monogram is a real recess in the metal and no boolean modifier is necessary.

Transforms are keyframed, so the motion blur is correct. Lights, materials, particles and the
compositor are set by the frame handler.
"""
import sys, os, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
from mathutils import Vector, Matrix
from mathutils.geometry import delaunay_2d_cdt, interpolate_bezier
from lib import *

FRAMES = 255
# Contact frame of each plate, in order of arrival. The last one is the final impact.
CONTACTS = [34, 56, 76, 94, 110, 146]
IMPACT = CONTACTS[-1]
# Piece index (0 = upper right, then counter-clockwise) for each arrival.
ORDER = [3, 0, 4, 2, 5, 1]

R = 7.2            # circumradius of the hexagonal core
THICK = 1.7        # thickness of a plate
DEPTH = 0.75       # depth of the monogram recess
GAP = 0.052        # width of a closed joint
MONO_W = 7.5

s = reset_scene(FRAMES, view='AgX', samples=12)
s.view_settings.look = 'AgX - Medium High Contrast'
s.eevee.use_raytracing = False
s.eevee.shadow_pool_size = '1024'
s.render.use_motion_blur = True
s.render.motion_blur_shutter = 0.4
s.eevee.motion_blur_steps = 6

rnd = random.Random(1208)


def link(o):
    s.collection.objects.link(o)
    return o


def point(name, loc, color, radius=0.4):
    ld = bpy.data.lights.new(name, 'POINT'); ld.energy = 0; ld.color = srgb(color)[:3]
    ld.use_shadow = False; ld.shadow_soft_size = radius
    o = link(bpy.data.objects.new(name, ld)); o.location = loc
    return o


def empty(name, parent=None):
    o = link(bpy.data.objects.new(name, None))
    o.parent = parent
    return o


# ---------------------------------------------------------------- world
# Camera rays see black with a faint indigo air behind the core.
# Reflections see a dim studio with soft strips, so the metal reads. The front faces look towards the
# camera side, so the main softbox is there. It moves, and its glint travels across the plates.
w = s.world; nt = w.node_tree; nt.nodes.clear()
N = nt.nodes.new; L = nt.links.new
out = N('ShaderNodeOutputWorld')
geo = N('ShaderNodeTexCoord')


def wmath(op, a, b):
    k = N('ShaderNodeMath'); k.operation = op
    for i, v in enumerate((a, b)):
        if isinstance(v, (int, float)): k.inputs[i].default_value = v
        else: L(v, k.inputs[i])
    return k


def strip(direction, power, gain):
    d = N('ShaderNodeVectorMath'); d.operation = 'DOT_PRODUCT'
    d.inputs[1].default_value = Vector(direction).normalized()
    L(geo.outputs['Generated'], d.inputs[0])
    c = wmath('MAXIMUM', d.outputs['Value'], 0.0).outputs[0]
    p = wmath('POWER', c, power).outputs[0]
    return wmath('MULTIPLY', p, gain).outputs[0], d.inputs[1]


softbox, SOFTBOX_DIR = strip((-0.6, -0.7, 0.4), 22, 1.5)
total = softbox
for args in (((-0.9, -0.15, 0.4), 14, 1.6), ((0.92, -0.3, -0.2), 26, 1.1), ((0.05, -0.3, 0.95), 10, 0.7),
             ((0.55, -0.75, -0.35), 12, 0.3)):
    total = wmath('ADD', total, strip(*args)[0]).outputs[0]
total = wmath('ADD', total, 0.035).outputs[0]
env_gain = wmath('MULTIPLY', total, 1.0)
env = N('ShaderNodeBackground'); env.inputs['Color'].default_value = srgb("#aab4d6")
L(env_gain.outputs[0], env.inputs['Strength'])
ENV_GAIN = env_gain.inputs[1]

hz, _ = strip((0.0, 1.0, 0.05), 14, 1.0)
nz = N('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 5.0; nz.inputs['Detail'].default_value = 5.0
L(geo.outputs['Generated'], nz.inputs['Vector'])
hz = wmath('MULTIPLY', hz, nz.outputs['Fac']).outputs[0]
haze_gain = wmath('MULTIPLY', hz, 0.0)
back = N('ShaderNodeBackground'); back.inputs['Color'].default_value = srgb("#39458c")
L(haze_gain.outputs[0], back.inputs['Strength'])
HAZE_GAIN = haze_gain.inputs[1]

lp = N('ShaderNodeLightPath')
mixw = N('ShaderNodeMixShader')
L(lp.outputs['Is Camera Ray'], mixw.inputs['Fac'])
L(env.outputs[0], mixw.inputs[1]); L(back.outputs[0], mixw.inputs[2])
L(mixw.outputs[0], out.inputs['Surface'])


# ---------------------------------------------------------------- materials
def forged_metal(name, base, rough_lo, rough_hi, brush=(1.0, 1.0, 40.0), bump=0.25, tilt=0.0):
    """Brushed metal with broad patches, fine brush lines and a few pits."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    n = m.node_tree.nodes; l = m.node_tree.links
    b = n["Principled BSDF"]
    b.inputs['Metallic'].default_value = 1.0
    tc = n.new('ShaderNodeTexCoord')
    rot = n.new('ShaderNodeMapping'); rot.inputs['Rotation'].default_value = (0, tilt, 0)
    l.new(tc.outputs['Object'], rot.inputs['Vector'])
    mp = n.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = brush
    l.new(rot.outputs[0], mp.inputs['Vector'])
    lines = n.new('ShaderNodeTexNoise'); lines.inputs['Scale'].default_value = 2.2; lines.inputs['Detail'].default_value = 4.0
    l.new(mp.outputs[0], lines.inputs['Vector'])
    patch = n.new('ShaderNodeTexNoise'); patch.inputs['Scale'].default_value = 0.55; patch.inputs['Detail'].default_value = 8.0
    patch.inputs['Roughness'].default_value = 0.68
    l.new(tc.outputs['Object'], patch.inputs['Vector'])
    rr = n.new('ShaderNodeMapRange')
    rr.inputs['From Min'].default_value = 0.3; rr.inputs['From Max'].default_value = 0.7
    rr.inputs['To Min'].default_value = rough_lo; rr.inputs['To Max'].default_value = rough_hi
    l.new(patch.outputs['Fac'], rr.inputs['Value']); l.new(rr.outputs[0], b.inputs['Roughness'])
    ramp = n.new('ShaderNodeValToRGB')
    c = srgb(base)
    ramp.color_ramp.elements[0].position = 0.32
    ramp.color_ramp.elements[0].color = (c[0] * 0.55, c[1] * 0.55, c[2] * 0.58, 1)
    ramp.color_ramp.elements[1].position = 0.7
    ramp.color_ramp.elements[1].color = (c[0] * 1.2, c[1] * 1.2, c[2] * 1.2, 1)
    l.new(patch.outputs['Fac'], ramp.inputs['Fac']); l.new(ramp.outputs[0], b.inputs['Base Color'])
    fine = n.new('ShaderNodeTexNoise'); fine.inputs['Scale'].default_value = 9.0; fine.inputs['Detail'].default_value = 5.0
    l.new(tc.outputs['Object'], fine.inputs['Vector'])
    h = n.new('ShaderNodeMath'); h.operation = 'ADD'
    l.new(lines.outputs['Fac'], h.inputs[0]); l.new(fine.outputs['Fac'], h.inputs[1])
    bp = n.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = 0.05
    l.new(h.outputs[0], bp.inputs['Height']); l.new(bp.outputs[0], b.inputs['Normal'])
    return m


def add_glow(m, color, depth, power, ignite_gain, flash_gain, floor=0.0):
    """Emission driven by the object colour: red = ignition, green = contact flash.
    The strength grows with the depth below the front face (object space y)."""
    n = m.node_tree.nodes; l = m.node_tree.links
    b = n["Principled BSDF"]
    b.inputs['Emission Color'].default_value = srgb(color)
    info = n.new('ShaderNodeObjectInfo')
    sp = n.new('ShaderNodeSeparateColor'); l.new(info.outputs['Color'], sp.inputs[0])
    tc = n.new('ShaderNodeTexCoord')
    xyz = n.new('ShaderNodeSeparateXYZ'); l.new(tc.outputs['Object'], xyz.inputs[0])

    def math_node(op, a, b_):
        k = n.new('ShaderNodeMath'); k.operation = op
        for i, v in enumerate((a, b_)):
            if isinstance(v, (int, float)): k.inputs[i].default_value = v
            else: l.new(v, k.inputs[i])
        return k.outputs[0]

    t = math_node('DIVIDE', xyz.outputs['Y'], depth)
    t = math_node('MINIMUM', math_node('MAXIMUM', t, 0.0), 1.0)
    t = math_node('ADD', math_node('POWER', t, power), floor)
    g = math_node('ADD', math_node('MULTIPLY', sp.outputs['Red'], ignite_gain),
                  math_node('MULTIPLY', sp.outputs['Green'], flash_gain))
    l.new(math_node('MULTIPLY', t, g), b.inputs['Emission Strength'])
    return m


def floor_material(name, color, gain):
    """Floor of the recess: black metal until the ignition, then light. A slow noise gives it depth."""
    m = forged_metal(name, "#15171d", 0.4, 0.6, bump=0.1)
    n = m.node_tree.nodes; l = m.node_tree.links
    b = n["Principled BSDF"]
    b.inputs['Emission Color'].default_value = srgb(color)
    info = n.new('ShaderNodeObjectInfo')
    sp = n.new('ShaderNodeSeparateColor'); l.new(info.outputs['Color'], sp.inputs[0])
    geo_ = n.new('ShaderNodeNewGeometry')
    nz = n.new('ShaderNodeTexNoise'); nz.noise_dimensions = '4D'; nz.inputs['Scale'].default_value = 0.8
    nz.inputs['Detail'].default_value = 3.0
    l.new(geo_.outputs['Position'], nz.inputs['Vector'])
    mr = n.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = 0.3; mr.inputs['From Max'].default_value = 0.7
    mr.inputs['To Min'].default_value = 0.55 * gain; mr.inputs['To Max'].default_value = 1.35 * gain
    l.new(nz.outputs['Fac'], mr.inputs['Value'])
    mul = n.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'
    l.new(sp.outputs['Red'], mul.inputs[0]); l.new(mr.outputs[0], mul.inputs[1])
    l.new(mul.outputs[0], b.inputs['Emission Strength'])
    return m, nz.inputs['W'], mr


PLATE = [forged_metal(f"Graphite{i}", "#7c8294", 0.3, 0.56, tilt=math.radians(60 * i + 12)) for i in range(6)]
RING = [forged_metal(f"Steel{i}", "#cdd2de", 0.2, 0.42, brush=(0.6, 1.0, 55.0), bump=0.18,
                     tilt=math.radians(60 * i + 90)) for i in range(6)]
BOLT = forged_metal("Bolt", "#b0b6c2", 0.2, 0.4, bump=0.1)
SEAT = forged_metal("Seat", "#3c404e", 0.4, 0.65, bump=0.35)
FLOOR_A1, W1, MR1 = floor_material("FloorA1", "#d4dbff", 1.7)
FLOOR_A2, W2, MR2 = floor_material("FloorA2", "#4d60f0", 3.1)
POCKET = add_glow(forged_metal("PocketWall", "#8d93a6", 0.25, 0.45, bump=0.12), "#7f93ff", DEPTH, 2.0, 2.6, 0.0, 0.04)
JOINT = add_glow(forged_metal("JointWall", "#5b606e", 0.25, 0.45, bump=0.12), "#6d82ff", THICK, 2.6, 2.4, 4.0)


# ---------------------------------------------------------------- 2D helpers
def inside(p, loops):
    """Even-odd test against a list of closed polylines."""
    x, y = p; c = False
    for loop in loops:
        j = len(loop) - 1
        for i in range(len(loop)):
            a, b = loop[i], loop[j]
            if (a.y > y) != (b.y > y) and x < (b.x - a.x) * (y - a.y) / (b.y - a.y) + a.x:
                c = not c
            j = i
    return c


def seg_dist(p, a, b):
    ab = b - a
    t = clamp((p - a).dot(ab) / max(ab.length_squared, 1e-12))
    return (p - a - ab * t).length


def loop_dist(p, loops):
    return min(seg_dist(p, l[i - 1], l[i]) for l in loops for i in range(len(l)))


def area_of(loop):
    return sum(loop[i - 1].x * loop[i].y - loop[i].x * loop[i - 1].y for i in range(len(loop))) / 2


def offset(loop, d):
    """Moves each edge of a closed polyline by d to the left of its direction (inwards if counter-clockwise)."""
    res = []
    n = len(loop)
    for i in range(n):
        a, b, c = loop[i - 1], loop[i], loop[(i + 1) % n]
        e1 = (b - a).normalized(); e2 = (c - b).normalized()
        n1 = Vector((-e1.y, e1.x)); n2 = Vector((-e2.y, e2.x))
        k = 1 + n1.dot(n2)
        res.append(b + (n1 + n2) * (d / max(k, 0.35)))
    return res


def dedupe(loop):
    res = []
    for p in loop:
        if not res or (p - res[-1]).length > 0.004: res.append(p)
    if len(res) > 1 and (res[0] - res[-1]).length <= 0.004: res.pop()
    return res


def letter_loops():
    """Closed polylines of the two A, in core coordinates (u right, v up)."""
    objs = import_monogram(MONO_W)
    result = []
    for o in objs:
        loops = []
        for sp in o.data.splines:
            bps = sp.bezier_points
            pts = []
            for i in range(len(bps)):
                a, b = bps[i], bps[(i + 1) % len(bps)]
                chord = (b.co - a.co)
                flat = all(chord.length < 1e-6 or (h - a.co).cross(chord).length / chord.length < 0.004
                           for h in (a.handle_right, b.handle_left))
                seg = [a.co, b.co] if flat else interpolate_bezier(a.co, a.handle_right, b.handle_left, b.co, 9)
                pts += [Vector((p.x + o.location.x, p.y + o.location.y)) for p in seg[:-1]]
            loops.append(dedupe(pts))
        result.append(loops)
    for o in objs:
        bpy.data.objects.remove(o)
    return result


A1_LOOPS, A2_LOOPS = letter_loops()
RIB = 0.11


def a2_rib_loops():
    res = []
    for loop in A2_LOOPS:
        probe = offset(loop, 0.02)
        # Choose the sign that moves the outline away from the ink.
        sign = 1 if not inside(probe[0], A2_LOOPS) else -1
        res.append(offset(loop, sign * RIB))
    return res


A2_RIB = a2_rib_loops()


# ---------------------------------------------------------------- hexagonal pieces
def polar(r, deg):
    return Vector((r * math.cos(math.radians(deg)), r * math.sin(math.radians(deg))))


HEX = [polar(R, 60 * i) for i in range(6)]


def hex_hit(deg, scale=1.0):
    """Point of the hexagon boundary in the given direction."""
    d = polar(1, deg)
    i = int((deg % 360) // 60)
    a, b = HEX[i] * scale, HEX[(i + 1) % 6] * scale
    e = b - a
    t = (a.x * e.y - a.y * e.x) / (d.x * e.y - d.y * e.x)
    return d * t


def joint_line(i):
    """Joint between piece i-1 and piece i: from the centre outwards, with one dog-leg."""
    th = 60 * i - 16
    return [Vector((0, 0)), polar(3.7, th), polar(4.9, th + 17), hex_hit(th + 17)]


def piece_outline(i):
    a, b = joint_line(i), joint_line(i + 1)
    return a + [HEX[(60 * i + 60) // 60 % 6]] + b[::-1][:-1]


def on_rim(p):
    return abs(p.length - hex_hit(math.degrees(math.atan2(p.y, p.x)) % 360).length) < 0.12


def build_mesh(name, outline, letters=True, y0=0.0, y1=THICK, mats=(), rim_mat=0, letters_only=False):
    """Extrudes a 2D outline from y0 (front) to y1 (back). The letters cut a recess in the front."""
    verts, edges = [], []

    def add_loop(loop):
        k = len(verts); verts.extend(loop)
        edges.extend((k + i, k + (i + 1) % len(loop)) for i in range(len(loop)))

    add_loop(outline)
    if letters:
        for loop in A1_LOOPS + A2_LOOPS + A2_RIB:
            add_loop(loop)
    co, _, tris, *_ = delaunay_2d_cdt(verts, edges, [], 0, 1e-5)
    kind = {}
    for t, tri in enumerate(tris):
        c = (co[tri[0]] + co[tri[1]] + co[tri[2]]) / 3
        if not inside(c, [outline]): continue
        k = 'm'
        if letters:
            if inside(c, A2_LOOPS): k = 'a2'
            elif inside(c, A1_LOOPS) and loop_dist(c, A2_LOOPS) > RIB: k = 'a1'
        kind[t] = k

    owner = {}
    for t in kind:
        tri = tris[t]
        for i in range(3):
            owner[(tri[i], tri[(i + 1) % 3])] = t

    bm = bmesh.new()
    vmap = {}

    def V(i, y):
        key = (i, round(y, 4))
        if key not in vmap:
            vmap[key] = bm.verts.new((co[i].x, y, co[i].y))
        return vmap[key]

    def face(vs, mat):
        try:
            f = bm.faces.new(vs)
        except ValueError:
            return
        f.material_index = mat

    for t, k in kind.items():
        tri = list(tris[t])
        if area_of([co[i] for i in tri]) < 0: tri.reverse()
        yf = y0 + DEPTH if k != 'm' else y0
        if letters_only:
            if k != 'm': face([V(i, yf) for i in tri], 1 if k == 'a1' else 2)
            continue
        face([V(i, yf) for i in tri], {'m': 0, 'a1': 1, 'a2': 2}[k])
        face([V(i, y1) for i in tri[::-1]], 0)
        for j in range(3):
            a, b = tri[j], tri[(j + 1) % 3]
            other = owner.get((b, a), owner.get((a, b)) if owner.get((a, b)) != t else None)
            if other is None:
                mid = (co[a] + co[b]) / 2
                face([V(a, yf), V(b, yf), V(b, y1), V(a, y1)], rim_mat if on_rim(mid) else 4)
            elif k == 'm' and kind[other] != 'm':
                face([V(a, y0), V(b, y0), V(b, y0 + DEPTH), V(a, y0 + DEPTH)], 3)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(0.6), verts=bm.verts, edges=bm.edges,
                             delimit={'MATERIAL'})
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    return me


def solid(name, me, parent=None, bevel=0.05, segments=2):
    o = link(bpy.data.objects.new(name, me))
    o.parent = parent
    if bevel:
        mod = o.modifiers.new('bevel', 'BEVEL')
        mod.width = bevel; mod.segments = segments
        mod.limit_method = 'ANGLE'; mod.angle_limit = math.radians(35)
        mod.use_clamp_overlap = True
    return o


def clip_sector(i, r_in, r_out, margin):
    """Segment of a hexagonal ring that stays inside piece i."""
    a, b = joint_line(i), joint_line(i + 1)

    def cross_at(line, scale):
        # Intersection of a joint polyline with the hexagon of size R * scale.
        for k in range(len(line) - 1):
            p, q = line[k], line[k + 1]
            gp = p.length - hex_hit(math.degrees(math.atan2(p.y, p.x)) % 360, scale).length if p.length else -1
            gq = q.length - hex_hit(math.degrees(math.atan2(q.y, q.x)) % 360, scale).length
            if gp <= 0 < gq:
                lo, hi = 0.0, 1.0
                for _ in range(30):
                    m = (lo + hi) / 2; x = p.lerp(q, m)
                    if x.length > hex_hit(math.degrees(math.atan2(x.y, x.x)) % 360, scale).length: hi = m
                    else: lo = m
                return k, p.lerp(q, lo)
        return len(line) - 2, line[-1]

    kai, ai = cross_at(a, r_in); kao, ao = cross_at(a, r_out)
    kbi, bi = cross_at(b, r_in); kbo, bo = cross_at(b, r_out)
    corner = 60 * i + 60
    side_a = [ai] + a[kai + 1:kao + 1] + [ao]
    side_b = [bi] + b[kbi + 1:kbo + 1] + [bo]
    loop = side_a + [polar(R * r_out, corner)] + side_b[::-1] + [polar(R * r_in, corner)]
    loop = dedupe(loop)
    if area_of(loop) < 0: loop.reverse()
    return dedupe(offset(loop, margin))


def bolt(name, p, y, parent, mat_idx):
    """Washer plus hexagonal head."""
    for radius, depth, seg, lift in ((0.27, 0.07, 32, 0.035), (0.17, 0.2, 6, 0.1)):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=radius, radius2=radius, depth=depth)
        bmesh.ops.transform(bm, matrix=Matrix.Rotation(math.pi / 2, 4, 'X'), verts=bm.verts)
        bmesh.ops.transform(bm, matrix=Matrix.Rotation(rnd.uniform(0, 1), 4, 'Y'), verts=bm.verts)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        me.materials.append(BOLT)
        o = solid(name, me, parent, bevel=0.022, segments=2)
        o.location = (p.x, y - lift, p.y)


# ---------------------------------------------------------------- the core
core = empty("Core")
plates, centroids, outlines = [], [], []
for i in range(6):
    outline = piece_outline(i)
    if area_of(outline) < 0: outline.reverse()
    outline = dedupe(offset(outline, GAP / 2))
    outlines.append(outline)
    me = build_mesh(f"Plate{i}", outline, mats=(PLATE[i], FLOOR_A1, FLOOR_A2, POCKET, JOINT))
    root = solid(f"Plate{i}", me, core, bevel=0.045)
    plates.append(root)
    # Raised steel ring segment, thin inner bead and outer lip: the three levels catch the grazing light.
    for label, r_in, r_out, height, margin, mat, bevel in (
            ("Ring", 0.735, 0.915, 0.26, 0.2, RING[i], 0.07),
            ("Bead", 0.665, 0.69, 0.07, 0.12, RING[i], 0.022),
            ("Lip", 0.955, 0.992, 0.12, 0.09, PLATE[i], 0.035)):
        loop = clip_sector(i, r_in, r_out, margin)
        m2 = build_mesh(label, loop, letters=False, y0=-height, y1=0.01, mats=(mat, mat, mat, mat, mat))
        solid(f"{label}{i}", m2, root, bevel=bevel, segments=2)
    mid = 60 * i + 30
    for da in (-17, 17):
        bolt(f"Bolt{i}", polar(1, mid + da) * hex_hit((mid + da) % 360, 0.825).length, -0.26, root, i)
    c = polar(4.8, mid + 1)
    centroids.append(Vector((c.x, 0, c.y)))

# The flood: after the final impact, light fills the whole recess. It sits just above the floors,
# so the joints stay in the metal and the two letters are unbroken.
flood = link(bpy.data.objects.new("Flood", build_mesh(
    "Flood", dedupe([polar(R * 0.9, 60 * i) for i in range(6)]), mats=(None, FLOOR_A1, FLOOR_A2),
    letters_only=True, y0=-0.012)))
flood.parent = core

# Seat: the dark chassis behind the plates. The plates slam onto it.
seat_outline = [polar(R * 0.975, 60 * i) for i in range(6)]
solid("Seat", build_mesh("Seat", seat_outline, letters=False, y0=THICK + 0.1, y1=THICK + 1.5,
                                mats=(SEAT,) * 5), core, bevel=0.18, segments=3)
for r_in, r_out in ((0.93, 0.95), (0.62, 0.64), (0.30, 0.315)):
    for k in range(6):
        a0, a1_ = 60 * k + 2, 60 * k + 58
        loop = [hex_hit(a0, r_in), hex_hit(a0, r_out), hex_hit(a1_, r_out), hex_hit(a1_, r_in)]
        if area_of(loop) < 0: loop.reverse()
        solid("SeatBead", build_mesh("SeatBead", loop, letters=False, y0=THICK - 0.02, y1=THICK + 0.12,
                                     mats=(SEAT,) * 5), core, bevel=0.025)

# Light strips on the seat, under the joints. A strip lights when its two plates are in place.
joint_strips = []
for i in range(6):
    line = joint_line(i)
    mat, em = emission_material(f"Leak{i}", "#6478ff", 0.0, use_object_alpha=False)
    mat.surface_render_method = 'DITHERED'
    pts = [Vector((p.x, THICK + 0.07, p.y)) for p in line]
    pts[-1] = pts[-2].lerp(pts[-1], 0.97)
    bm = bmesh.new()
    for k in range(len(pts) - 1):
        a, b = pts[k], pts[k + 1]
        side = (b - a).cross(Vector((0, 1, 0))).normalized() * 0.065
        ext = (b - a).normalized() * 0.06
        bm.faces.new([bm.verts.new(v) for v in (a - side - ext, b - side + ext, b + side + ext, a + side - ext)])
    me = bpy.data.meshes.new(f"Leak{i}"); bm.to_mesh(me); bm.free(); me.materials.append(mat)
    o = link(bpy.data.objects.new(f"Leak{i}", me)); o.parent = core
    joint_strips.append((o, em))


# Ember: a soft indigo light on the empty seat. The plates cover it.
ember_light = point("EmberLight", (0, THICK - 0.35, 0), "#5a6cf0", 0.3)
ember_light.parent = core


# ---------------------------------------------------------------- atmosphere
def soft_card(name, color, noise_scale):
    """Camera facing card with a soft round noisy shape. Object alpha sets the density."""
    m = bpy.data.materials.new(name); m.use_nodes = True; m.surface_render_method = 'BLENDED'
    n = m.node_tree.nodes; l = m.node_tree.links; n.clear()
    outn = n.new('ShaderNodeOutputMaterial')
    tc = n.new('ShaderNodeTexCoord')
    ln = n.new('ShaderNodeVectorMath'); ln.operation = 'LENGTH'; l.new(tc.outputs['Object'], ln.inputs[0])
    fall = n.new('ShaderNodeMapRange'); fall.interpolation_type = 'SMOOTHSTEP'
    fall.inputs['From Min'].default_value = 1.0; fall.inputs['From Max'].default_value = 0.05
    l.new(ln.outputs['Value'], fall.inputs['Value'])
    info = n.new('ShaderNodeObjectInfo')
    off = n.new('ShaderNodeVectorMath'); off.operation = 'ADD'
    l.new(tc.outputs['Object'], off.inputs[0]); l.new(info.outputs['Location'], off.inputs[1])
    nz = n.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = noise_scale
    nz.inputs['Detail'].default_value = 5.0; nz.inputs['Roughness'].default_value = 0.65
    l.new(off.outputs[0], nz.inputs['Vector'])
    con = n.new('ShaderNodeMapRange')
    con.inputs['From Min'].default_value = 0.38; con.inputs['From Max'].default_value = 0.75
    l.new(nz.outputs['Fac'], con.inputs['Value'])
    a1_ = n.new('ShaderNodeMath'); a1_.operation = 'MULTIPLY'
    l.new(fall.outputs[0], a1_.inputs[0]); l.new(con.outputs[0], a1_.inputs[1])
    a2_ = n.new('ShaderNodeMath'); a2_.operation = 'MULTIPLY'
    l.new(a1_.outputs[0], a2_.inputs[0]); l.new(info.outputs['Alpha'], a2_.inputs[1])
    em = n.new('ShaderNodeEmission'); em.inputs['Color'].default_value = srgb(color)
    tr = n.new('ShaderNodeBsdfTransparent')
    mix = n.new('ShaderNodeMixShader')
    l.new(a2_.outputs[0], mix.inputs['Fac']); l.new(tr.outputs[0], mix.inputs[1]); l.new(em.outputs[0], mix.inputs[2])
    l.new(mix.outputs[0], outn.inputs['Surface'])
    return m


def card_mesh(name, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)], [], [(0, 1, 2, 3)])
    me.materials.append(mat)
    return me


# Dust puffs: a few soft cards for each contact, thrown out from the edges of the plate.
dust_mat = soft_card("Dust", "#a6abc4", noise_scale=2.8)
dust_me = card_mesh("Dust", dust_mat)
puffs = []
for k, piece in enumerate(ORDER):
    outline = outlines[piece]
    count = 12 if k == 5 else 8
    for j in range(count):
        a, b = outline[(j * 2 + 1) % len(outline) - 1], outline[(j * 2 + 1) % len(outline)]
        p = a.lerp(b, rnd.random())
        if k == 5: p = polar(R * 0.98, 30 * j + rnd.uniform(-9, 9))
        o = link(bpy.data.objects.new(f"Puff{k}_{j}", dust_me))
        out2 = p.normalized() if p.length > 0.5 else Vector((0, 1))
        vel = Vector((out2.x, -rnd.uniform(0.1, 0.7), out2.y)) * rnd.uniform(0.5, 1.0)
        puffs.append((o, CONTACTS[k], Vector((p.x, -0.3, p.y)), vel, rnd.uniform(0.7, 1.5), k == 5))
        o.color = (1, 1, 1, 0); o.hide_render = True

# Dust motes in the air: parallax gives the scale.
mote_mat, _ = emission_material("Mote", "#9aa6dc", 0.55, use_object_alpha=False)
bm = bmesh.new()
for _ in range(520):
    p = Vector((rnd.uniform(-22, 22), rnd.uniform(-16, 5), rnd.uniform(-13, 13)))
    r = rnd.uniform(0.006, 0.022)
    vs = [bm.verts.new(p + Vector(d) * r) for d in ((1, 0, 0), (0, 0, 1), (-1, 0, 0), (0, 0, -1))]
    bm.faces.new(vs)
me = bpy.data.meshes.new("Motes"); bm.to_mesh(me); bm.free(); me.materials.append(mote_mat)
link(bpy.data.objects.new("Motes", me))

# Sparks: stretched quads on ballistic paths, rebuilt on each frame.
sparks = []
for k, piece in enumerate(ORDER):
    final = k == 5
    # The five first contacts throw sparks from the edges of the plate, the last one from the whole rim.
    outline = [polar(R, 60 * i) for i in range(6)] if final else outlines[piece]
    lengths = [(outline[i] - outline[i - 1]).length for i in range(len(outline))]
    for _ in range(300 if final else 75):
        i = rnd.choices(range(len(outline)), weights=lengths)[0]
        a, b = outline[i - 1], outline[i]
        p = a.lerp(b, rnd.random())
        e = (b - a).normalized()
        nrm = Vector((e.y, -e.x))
        if final:
            spread = p.normalized() + Vector((rnd.gauss(0, 0.45), rnd.gauss(0, 0.45)))
        else:
            spread = nrm * rnd.choice((-1, 1)) * rnd.uniform(0.1, 1.0) + e * rnd.gauss(0, 0.8) + p.normalized() * 0.5
        vel = Vector((spread.x, -abs(rnd.gauss(0.4, 0.5)), spread.y)).normalized()
        vel *= 0.08 + rnd.random() ** 2 * (1.5 if final else 0.9)
        p += Vector((rnd.gauss(0, 0.12), rnd.gauss(0, 0.12)))
        start = CONTACTS[k] - rnd.random() * 1.5 + rnd.random() ** 3 * 3
        sparks.append((start, Vector((p.x, -0.08, p.y)), vel, rnd.uniform(3, 18 if final else 13),
                       0.002 + rnd.random() ** 3 * 0.018))
spark_mat, _ = emission_material("Spark", "#bcc8ff", 6.0, use_object_alpha=False)
spark_mat.surface_render_method = 'DITHERED'
spark_me = bpy.data.meshes.new("Sparks")
spark_me.from_pydata([(0, 0, 0)] * (len(sparks) * 4), [],
                     [(4 * i, 4 * i + 1, 4 * i + 2, 4 * i + 3) for i in range(len(sparks))])
spark_me.materials.append(spark_mat)
spark_obj = link(bpy.data.objects.new("Sparks", spark_me))
spark_obj.visible_shadow = False


# ---------------------------------------------------------------- lights
def area(name, loc, power, color, size_x, size_y, shadow=True):
    ld = bpy.data.lights.new(name, 'AREA'); ld.shape = 'RECTANGLE'; ld.size = size_x; ld.size_y = size_y
    ld.energy = power; ld.color = srgb(color)[:3]; ld.use_shadow = shadow
    o = link(bpy.data.objects.new(name, ld)); o.location = loc
    aim(o, (0, 0, 0))
    return o


def aim(o, target):
    o.rotation_euler = (Vector(target) - o.location).to_track_quat('-Z', 'Y').to_euler()


key = area("Key", (-14, -3, 7), 0, "#e6ebff", 1.4, 8.0)
rim = area("Rim", (12.5, -1.2, -3), 0, "#7384e6", 1.5, 12.0, shadow=False)
top = area("Top", (2, -2.0, 11), 0, "#f2f4ff", 10.0, 1.2, shadow=False)
flash_light = point("ContactFlash", (0, -1.5, 0), "#c9d2ff", 0.6)
spill = point("Spill", (0, -1.4, 0), "#6e80ff", 2.0)

# ---------------------------------------------------------------- camera and titles
cam = camera(lens=45)
cam.data.clip_start = 0.1
title = text("Anneraud", "Newsreader-Static.ttf", 0.6, (0, 0, -10), TEXT, "Title", strength=1.5)
sub = text("CINÉMA SOUVERAIN", "JetBrainsMono-Static.ttf", 0.15, (0, 0, -10), SUBTLE, "Subtitle",
           spacing=1.9, strength=1.7)
for o in (title, sub): o.parent = cam

# frame: target x, target z, azimuth, elevation, distance, vertical shift
CAM = [
    (1, -3.9, -3.2, -56, -14, 14.0, 0.0),
    (34, -3.2, -2.8, -49, -9, 14.5, 0.0),
    (56, -0.6, -0.4, -40, 5, 22.0, 0.0),
    (76, 0.4, -0.9, -33, -7, 22.5, 0.0),
    (100, -0.2, -0.1, -24, 13, 28.0, 0.0),
    (124, 0.0, 0.0, -19, 6, 29.0, 0.0),
    (IMPACT - 1, 0.0, 0.0, -13, -3, 26.5, 0.0),
    (168, 0.0, 0.0, 6, -1, 23.5, 0.0),
    (192, 0.0, 0.0, 0, 0, 29.5, -0.072),
    (255, 0.0, 0.0, 0, 0, 31.5, -0.072),
]


def spline(keys, f):
    """Catmull-Rom through (frame, values...) keys."""
    if f <= keys[0][0]: return list(keys[0][1:])
    if f >= keys[-1][0]: return list(keys[-1][1:])
    i = next(i for i in range(len(keys) - 1) if keys[i][0] <= f <= keys[i + 1][0])
    p1, p2 = keys[i], keys[i + 1]
    p0 = keys[max(i - 1, 0)]; p3 = keys[min(i + 2, len(keys) - 1)]
    h = p2[0] - p1[0]; t = (f - p1[0]) / h
    res = []
    for j in range(1, len(p1)):
        m1 = (p2[j] - p0[j]) / max(p2[0] - p0[0], 1) * h
        m2 = (p3[j] - p1[j]) / max(p3[0] - p1[0], 1) * h
        t2, t3 = t * t, t * t * t
        res.append((2*t3 - 3*t2 + 1) * p1[j] + (t3 - 2*t2 + t) * m1 + (-2*t3 + 3*t2) * p2[j] + (t3 - t2) * m2)
    return res


def kick(f):
    """Camera and block shake after each contact."""
    v = Vector((0, 0, 0))
    for k, c in enumerate(CONTACTS):
        d = f - c
        if 0 <= d < 20:
            amp = (0.55 if k == 5 else 0.2) * math.exp(-d / (4.0 if k == 5 else 2.8))
            v += Vector((math.sin(d * 2.9 + k) * 0.6, 0, math.cos(d * 2.3 + 2 * k))) * amp
    return v


def camera_state(f):
    tx, tz, az, el, dist, shift = spline(CAM, f)
    # A short push on each contact, a recoil on the final impact.
    for k, c in enumerate(CONTACTS):
        d = f - c
        if 0 <= d < 24:
            dist += (1.5 if k == 5 else 0.35) * math.sin(min(d / 4.0, 1) * math.pi / 2) * math.exp(-d / 7.0)
    az, el = math.radians(az), math.radians(el)
    target = Vector((tx, 0, tz))
    pos = target + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * dist
    sh = kick(f)
    return pos + sh * 0.7, target + sh * 0.35, shift, dist


# Offset of each arriving plate at the start of its flight, and its tumble (radians).
FLIGHT = [
    (Vector((-5.0, -8.5, -4.5)), (0.5, -0.45, 0.3)),
    (Vector((9.0, -7.0, 6.0)), (-0.45, 0.5, -0.35)),
    (Vector((1.5, -6.0, -11.0)), (0.7, 0.3, 0.25)),
    (Vector((-11.0, -5.0, 6.0)), (0.2, -0.6, 0.5)),
    (Vector((10.0, -9.0, -5.0)), (-0.3, 0.7, 0.2)),
    (Vector((-3.0, -13.0, 10.0)), (-0.75, -0.3, -0.25)),
]


def plate_pose(k, f):
    """Position and rotation of the plate that arrives as number k."""
    piece = ORDER[k]
    c = CONTACTS[k]
    off, tumble = FLIGHT[k]
    radial = centroids[piece].normalized()
    dur = 28 if k == 0 else (22 if k < 5 else 32)
    t = lin(f, c - dur, c)
    # Slow glide, then a violent last pull: the mass reads in the acceleration.
    d = 1.0 - (0.42 * smooth(t) + 0.58 * t ** 5)
    # Until the final impact, the plates stay a little apart.
    loose = radial * 0.2 * (1 - in_cubic(lin(f, IMPACT - 4, IMPACT)))
    if f >= IMPACT: loose = Vector((0, 0, 0))
    pos = off * d + loose
    rot = Vector(tumble) * d ** 1.2
    if f >= c:
        e = f - c
        pos = loose + Vector((0, -0.22, 0)) * math.exp(-e / 2.0) * abs(math.sin(e * 1.25))
    # Placed plates jump when another one hits.
    for k2, c2 in enumerate(CONTACTS):
        e = f - c2
        if k2 > k and 0 <= e < 12:
            pos += Vector((0, -0.09 if k2 < 5 else -0.2, 0)) * math.exp(-e / 2.5) * math.sin(e * 1.4)
    return pos, rot, f >= c - dur


# Bake the transforms, one key for each frame, so the motion blur sees real motion.
for f in range(1, FRAMES + 1):
    pos, look, shift, dist = camera_state(f)
    cam.location = pos
    cam.rotation_euler = (look - pos).to_track_quat('-Z', 'Y').to_euler()
    cam.keyframe_insert('location', frame=f); cam.keyframe_insert('rotation_euler', frame=f)
    for k in range(6):
        o = plates[ORDER[k]]
        p, r, _ = plate_pose(k, f)
        # Tumble around the centre of the plate, not around the centre of the core.
        rm = Matrix.Rotation(r.x, 3, 'X') @ Matrix.Rotation(r.y, 3, 'Y') @ Matrix.Rotation(r.z, 3, 'Z')
        c = centroids[ORDER[k]]
        o.location = p + c - rm @ c
        o.rotation_euler = rm.to_euler()
        o.keyframe_insert('location', frame=f); o.keyframe_insert('rotation_euler', frame=f)
    # The whole core turns like a lock bolt into the final position.
    twist = math.radians(-9) * (1 - in_cubic(lin(f, IMPACT - 6, IMPACT)))
    core.rotation_euler = (0, twist, 0)
    core.keyframe_insert('rotation_euler', frame=f)

PARTS = [[o for o in [p] + list(p.children_recursive)] for p in plates]

# ---------------------------------------------------------------- compositor
# Bloom on the picture. Anamorphic streak and light shafts read the emission pass only.
# The streak is a wide blur of a thin slit: the Streaks glare gives hard stepped bands on long edges.
s.view_layers[0].use_pass_emit = True
s.use_nodes = True
ct = s.node_tree
for n in list(ct.nodes): ct.nodes.remove(n)
CN = ct.nodes.new; CL = ct.links.new
rl = CN('CompositorNodeRLayers')
bloom = CN('CompositorNodeGlare')
bloom.glare_type = 'FOG_GLOW'; bloom.quality = 'MEDIUM'; bloom.threshold = 1.0; bloom.size = 9; bloom.mix = -0.68
streak = CN('CompositorNodeBlur'); streak.filter_type = 'FAST_GAUSS'; streak.size_x = 620; streak.size_y = 7
core_streak = CN('CompositorNodeBlur'); core_streak.filter_type = 'FAST_GAUSS'
core_streak.size_x = 220; core_streak.size_y = 2
line = CN('CompositorNodeBoxMask'); line.x = 0.5; line.y = 0.5
line.mask_width = 0.42; line.mask_height = 0.006
slit = CN('CompositorNodeMixRGB'); slit.blend_type = 'MULTIPLY'; slit.inputs[0].default_value = 1.0
flare = CN('CompositorNodeMixRGB'); flare.blend_type = 'ADD'; flare.inputs[0].default_value = 1.0
flare_tint = CN('CompositorNodeMixRGB'); flare_tint.blend_type = 'MULTIPLY'; flare_tint.inputs[0].default_value = 1.0
flare_tint.inputs[2].default_value = (1.6, 2.2, 6.0, 1.0)
# Only the hottest points flare.
hot = CN('CompositorNodeMixRGB'); hot.blend_type = 'SUBTRACT'; hot.inputs[0].default_value = 1.0
hot.inputs[2].default_value = (1.1, 1.1, 1.1, 1.0); hot.use_clamp = True
beams = CN('CompositorNodeSunBeams')
beams.source = (0.5, 0.5); beams.ray_length = 0.22
tint = CN('CompositorNodeMixRGB'); tint.blend_type = 'MULTIPLY'; tint.inputs[0].default_value = 1.0
tint.inputs[2].default_value = (0.35, 0.45, 1.0, 1.0)
add1 = CN('CompositorNodeMixRGB'); add1.blend_type = 'ADD'
add2 = CN('CompositorNodeMixRGB'); add2.blend_type = 'ADD'
mask = CN('CompositorNodeEllipseMask'); mask.width = 0.92; mask.height = 0.7
blur = CN('CompositorNodeBlur'); blur.filter_type = 'FAST_GAUSS'; blur.size_x = 330; blur.size_y = 330
lift = CN('CompositorNodeMapRange')
lift.inputs['To Min'].default_value = 0.42; lift.inputs['To Max'].default_value = 1.0
vig = CN('CompositorNodeMixRGB'); vig.blend_type = 'MULTIPLY'; vig.inputs[0].default_value = 1.0
comp = CN('CompositorNodeComposite')
CL(rl.outputs['Image'], bloom.inputs['Image'])
CL(rl.outputs['Emit'], hot.inputs[1])
CL(hot.outputs[0], slit.inputs[1]); CL(line.outputs[0], slit.inputs[2])
CL(slit.outputs[0], streak.inputs['Image']); CL(slit.outputs[0], core_streak.inputs['Image'])
CL(streak.outputs[0], flare.inputs[1]); CL(core_streak.outputs[0], flare.inputs[2])
CL(flare.outputs[0], flare_tint.inputs[1])
CL(rl.outputs['Emit'], tint.inputs[1])
CL(tint.outputs[0], beams.inputs['Image'])
CL(bloom.outputs[0], add1.inputs[1]); CL(beams.outputs[0], add1.inputs[2])
CL(add1.outputs[0], add2.inputs[1]); CL(flare_tint.outputs[0], add2.inputs[2])
CL(mask.outputs[0], blur.inputs['Image']); CL(blur.outputs[0], lift.inputs['Value'])
CL(add2.outputs[0], vig.inputs[1]); CL(lift.outputs[0], vig.inputs[2])
CL(vig.outputs[0], comp.inputs['Image'])
BEAMS = add1.inputs[0]
STREAK = add2.inputs[0]


# ---------------------------------------------------------------- animation
def pulse(f, c, rise=0.6, fall=4.0):
    d = f - c
    if d < -2: return 0.0
    if d < 0: return math.exp(d / rise)
    return math.exp(-d / fall)


def update(_):
    f = int(round(s.frame_current_final))
    campos, look, shift, dist = camera_state(f)
    cam.data.shift_y = shift
    view = (look - campos).normalized()

    ignite = 0.0
    if f >= IMPACT:
        ignite = 1.0 + 1.0 * math.exp(-(f - IMPACT) / 6.0)
        # A slow breath while the light holds.
        ignite *= 1.0 + 0.07 * math.sin((f - IMPACT) * 0.14)
    end = smooth(lin(f, 172, 196))

    for k in range(6):
        c = CONTACTS[k]
        _, _, visible = plate_pose(k, f)
        flash = pulse(f, c, 0.5, 5.0) if f >= c else 0.0
        if f >= IMPACT: flash = max(flash, 0.7 * pulse(f, IMPACT, 0.5, 6.0))
        for o in PARTS[ORDER[k]]:
            o.hide_render = not visible
            o.color = (ignite, flash, 0, 1)

    flood.hide_render = f < IMPACT
    flood.color = (ignite, 0, 0, 1)

    # Joint strips: strip i lies between piece i-1 and piece i.
    arrive = {ORDER[k]: CONTACTS[k] for k in range(6)}
    for i, (o, em) in enumerate(joint_strips):
        c = max(arrive[i], arrive[(i - 1) % 6])
        on = f >= c
        o.hide_render = not on
        v = 0.0
        if on:
            v = 0.7 + 9.0 * pulse(f, c, 0.5, 4.0)
            if f >= IMPACT: v = 0.9 + 24.0 * math.exp(-(f - IMPACT) / 4.0)
            else: v *= 1.0 + 0.8 * smooth(lin(f, IMPACT - 24, IMPACT))
        v *= 1 - end * (1.0 if i in (4, 5) else 0.45)
        em.inputs['Strength'].default_value = v

    # The ember beats like a heart before the first contact.
    beat = max(0.0, math.sin(f * 0.3)) ** 6
    ember_light.data.energy = smooth(lin(f, 4, 20)) * (70 + 160 * beat) * (1 - smooth(lin(f, 90, IMPACT)))

    MR1.inputs['To Min'].default_value = 0.9 - 0.2 * end
    W1.default_value = f * 0.018; W2.default_value = f * 0.018 + 7.0

    # Contact light at the centre of the plate that hits.
    k_last = max([k for k in range(6) if CONTACTS[k] <= f], default=None)
    if k_last is None:
        flash_light.data.energy = 0
    else:
        c = centroids[ORDER[k_last]]
        e = pulse(f, CONTACTS[k_last], 0.5, 3.0)
        if k_last == 5:
            flash_light.location = (0, -3.0, 0)
            flash_light.data.energy = 2400 * e
        else:
            flash_light.location = (c.x * 1.15, -1.3, c.z * 1.15)
            flash_light.data.energy = 1500 * e
    spill.data.energy = (260 * min(ignite, 2.2) * (1 - 0.6 * end)) if f >= IMPACT else 0.0

    # Grazing key: it fades in, then sweeps from the side to a higher angle.
    intro = smooth(lin(f, 3, 34))
    sweep = in_out_cubic(lin(f, 20, IMPACT))
    swing = smooth(lin(f, IMPACT, 200))
    key.location = Vector((-13, -2.2, 2.0)).lerp(Vector((-10, -3.8, 8.0)), sweep).lerp(Vector((-5, -4.5, 10.0)), swing)
    aim(key, (0, 0, 0))
    dim = 1 - 0.96 * end
    hush = 1 - 0.35 * smooth(lin(f, IMPACT - 22, IMPACT - 5)) * (1 - float(f >= IMPACT))
    after = 1 - 0.45 * smooth(lin(f, IMPACT + 3, IMPACT + 30))
    key.data.energy = (14000 - 3000 * float(f >= IMPACT)) * intro * dim * hush * after
    rim.data.energy = (1500 + 2600 * smooth(lin(f, 30, 120))) * smooth(lin(f, 1, 24)) * (1 - 0.92 * end)
    top.data.energy = 2500 * intro * dim * hush
    ENV_GAIN.default_value = (0.12 + 0.88 * intro) * (1 - 0.93 * end) * hush * (0.4 + 0.6 * after)

    HAZE_GAIN.default_value = (0.05 * intro + 0.1 * smooth(lin(f, 40, 150))
                               + (0.3 * math.exp(-(f - IMPACT) / 14.0) + 0.1 if f >= IMPACT else 0.0)) * (1 - 0.6 * end)
    # The softbox travels from the left edge to above the camera: the glint crosses the plates.
    travel = smooth(lin(f, 10, 126)) * 0.55 + smooth(lin(f, IMPACT, 220)) * 0.45
    SOFTBOX_DIR.default_value = Vector((-0.85, -0.5, 0.25)).lerp(Vector((0.15, -0.85, 0.5)), travel).normalized()

    # Dust puffs.
    for o, c, p0, vel, size, big in puffs:
        d = f - c
        life = 46 if big else 28
        o.hide_render = not (0 <= d < life)
        if o.hide_render: continue
        travel = (1 - math.exp(-d / 9.0)) * (4.2 if big else 2.0)
        o.location = p0 + vel * travel
        sc = size * (0.35 + 1.3 * (1 - math.exp(-d / 12.0))) * (1.6 if big else 1.0)
        o.scale = (sc, 1, sc)
        o.rotation_euler = (campos - o.location).to_track_quat('-Y', 'Z').to_euler()
        o.color = (1, 1, 1, (0.2 if big else 0.16) * (1 - d / life) ** 1.6 * smooth(lin(d, 0, 2)))

    # Sparks.
    co = [0.0] * (len(sparks) * 12)
    g = Vector((0, 0, -0.008))

    def where(p0, vel, t):
        drag = 0.24
        return p0 + vel * ((1 - math.exp(-drag * t)) / drag) + g * t * t * 0.5

    for i, (c, p0, vel, life, width) in enumerate(sparks):
        t = f - c + 0.7
        if not (0 < t < life): continue
        head = where(p0, vel, t); tail = where(p0, vel, max(t - 1.4, 0))
        fade = 1 - (t / life) ** 2
        side = (head - tail).cross(view)
        if side.length < 1e-6: continue
        side = side.normalized() * width * fade
        for j, v in enumerate((tail - side * 0.2, head - side, head + side, tail + side * 0.2)):
            co[12 * i + 3 * j: 12 * i + 3 * j + 3] = v
    spark_me.vertices.foreach_set('co', co)
    spark_me.update()

    # Compositor: shafts and streak only at the final impact and while the light holds.
    burst = math.exp(-(f - IMPACT) / 9.0) if f >= IMPACT else 0.0
    BEAMS.default_value = 0.0 if f < IMPACT else min(1.0, 0.07 + 0.4 * burst) * (1 - end)
    beams.mute = BEAMS.default_value == 0.0
    STREAK.default_value = 0.6 if f < IMPACT else (0.5 + 2.2 * math.exp(-(f - IMPACT) / 7.0)) * (1 - 0.8 * end)
    # The line follows the monogram when the camera shifts for the end card.
    line.y = 0.5 - cam.data.shift_y * 1920 / 1080

    # Depth of field for the close shots only: the end card titles are close to the camera.
    cam.data.dof.use_dof = f < IMPACT - 20
    cam.data.dof.focus_distance = dist - 0.5
    cam.data.dof.aperture_fstop = 0.34 + 2.0 * smooth(lin(f, 34, 118))

    # Titles, placed in pixels of the final picture.
    def screen(px_y):
        return (540 - px_y) / 240 + cam.data.shift_y * 8.0

    tt = out_cubic(lin(f, 180, 196)); st = out_cubic(lin(f, 186, 198))
    title.color = (1, 1, 1, tt); title.location = (0, screen(742 + 18 * (1 - tt)), -10)
    sub.color = (1, 1, 1, st); sub.location = (0, screen(852), -10)
    title.hide_render = tt <= 0; sub.hide_render = st <= 0


frames = [int(x) for x in os.environ.get("STILLS", "").split(",") if x]
run(update, os.path.join(BUILD, "renders", "F"), frames or None)
