"""Concept G: "La Cle de voute" (the keystone). 8.5 s at 30 fps.

The camera leaves a lit stone passage and pulls back. The arch is the first A of the monogram, built
from stone blocks. The turned A comes down from the sky and locks into it. Then the end card.

Requires Blender 4.3 (the compositor setup uses the 4.x API).
STILLS=<frame>,<frame> renders still images. SPAN=<first>-<last> renders a part of the animation.

World units: one unit is one unit of the 64x64 favicon drawing. X is horizontal, Z is the height
(the baseline of the letters is Z = 0), Y is the depth (the camera looks toward +Y).
"""
import sys, os, math, random, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
from mathutils import Vector, noise
from mathutils.geometry import tessellate_polygon
from lib import *

FRAMES = 255
IMPACT = 156
rnd = random.Random(7)

s = reset_scene(FRAMES, view='AgX', samples=12)
s.view_settings.look = 'AgX - Medium High Contrast'
ee = s.eevee
ee.use_raytracing = True
ee.ray_tracing_method = 'SCREEN'
ee.ray_tracing_options.resolution_scale = '2'
ee.volumetric_tile_size = '16'
ee.volumetric_samples = 40
ee.volumetric_start = 0.3
ee.volumetric_end = 260.0
ee.use_volumetric_shadows = False
ee.shadow_pool_size = '1024'

def link(o):
    s.collection.objects.link(o)
    return o

# ---------------------------------------------------------------- monogram geometry

def monogram_loops():
    """Returns [first_a_loops, turned_a_loops]. Each is [outline, counter] in (X, Z)."""
    letters = []
    for d in re.findall(r'<path d="([^"]+)"', MONOGRAM_SVG):
        loops = []
        for part in d.split('Z'):
            nums = [float(n) for n in re.findall(r'-?\d+(?:\.\d+)?', part)]
            if not nums: continue
            pts = [(nums[i] - 32.0, 48.56 - nums[i + 1]) for i in range(0, len(nums), 2)]
            if len(pts) > 1 and math.dist(pts[0], pts[-1]) < 1e-4: pts.pop()
            loops.append(pts)
        letters.append(loops)
    return letters

FIRST, TURNED = monogram_loops()

def area(p):
    return 0.5 * sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))

def offset_loop(pts, d, hole=False):
    """Miter offset of a closed loop. Positive d makes the solid thinner."""
    ccw = area(pts) > 0
    sign = (1 if ccw else -1) * (-1 if hole else 1)
    out = []
    n = len(pts)
    for i in range(n):
        p0, p1, p2 = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % n])
        e1 = (p1 - p0).normalized(); e2 = (p2 - p1).normalized()
        n1 = Vector((-e1.y, e1.x)) * sign; n2 = Vector((-e2.y, e2.x)) * sign
        k = 1 + n1.dot(n2)
        m = (n1 + n2) / max(k, 0.25)
        q = p1 + m * d
        out.append((q.x, q.y))
    return out

def flat_bmesh(loops):
    """Triangulated 2D face set in the XZ plane (y = 0)."""
    veclists = [[Vector((x, z, 0)) for x, z in lp] for lp in loops]
    tris = tessellate_polygon(veclists)
    flat = [p for lp in loops for p in lp]
    bm = bmesh.new()
    vs = [bm.verts.new((x, 0, z)) for x, z in flat]
    for t in tris:
        try: bm.faces.new([vs[i] for i in t])
        except ValueError: pass
    return bm

def extrude_to_mesh(bm, y0, y1, name):
    """Gives the flat faces a depth from y0 to y1."""
    if bm.faces:
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.02)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=0.05)
    # skip degenerate pieces only: a higher limit leaves notches in the thin leg
    outline = sum(e.calc_length() for e in bm.edges if len(e.link_faces) == 1)
    if not bm.faces or sum(f.calc_area() for f in bm.faces) < max(0.1, 0.09 * outline):
        bm.free(); return None
    bmesh.ops.dissolve_limit(bm, angle_limit=0.01, verts=bm.verts[:], edges=bm.edges[:])
    for v in bm.verts: v.co.y = y0
    res = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
    for v in [g for g in res['geom'] if isinstance(g, bmesh.types.BMVert)]: v.co.y = y1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    return me

def mesh_obj(name, me, mat, bevel=0.0):
    o = bpy.data.objects.new(name, me); link(o)
    me.materials.append(mat)
    if bevel:
        md = o.modifiers.new("bevel", 'BEVEL'); md.width = bevel; md.segments = 2
        md.limit_method = 'ANGLE'; md.angle_limit = math.radians(40)
    return o

def clip_block(loops, x0, x1, z0, z1):
    bm = flat_bmesh(loops)
    for co, no in (((x0, 0, 0), (-1, 0, 0)), ((x1, 0, 0), (1, 0, 0)), ((0, 0, z0), (0, 0, -1)), ((0, 0, z1), (0, 0, 1))):
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no,
                               clear_outer=True, dist=1e-5)
        if not bm.faces: break
    return bm

# ---------------------------------------------------------------- materials

def nodes_of(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    return m, nt

def n_(nt, kind, **kw):
    node = nt.nodes.new(kind)
    for k, v in kw.items(): setattr(node, k, v)
    return node

def math_(nt, op, a, b=None):
    node = n_(nt, 'ShaderNodeMath', operation=op)
    for i, v in enumerate((a, b)):
        if v is None: continue
        if isinstance(v, (int, float)): node.inputs[i].default_value = v
        else: nt.links.new(v, node.inputs[i])
    return node.outputs[0]

def stone_material(name, dark, light, rough=0.72, bump=0.7, scale=1.0):
    m, nt = nodes_of(name)
    L = nt.links.new
    out = n_(nt, 'ShaderNodeOutputMaterial')
    bsdf = n_(nt, 'ShaderNodeBsdfPrincipled')
    geo = n_(nt, 'ShaderNodeNewGeometry')
    big = n_(nt, 'ShaderNodeTexNoise'); big.inputs['Scale'].default_value = 0.22 * scale
    big.inputs['Detail'].default_value = 8; big.inputs['Roughness'].default_value = 0.65
    fine = n_(nt, 'ShaderNodeTexNoise'); fine.inputs['Scale'].default_value = 2.2 * scale
    fine.inputs['Detail'].default_value = 6; fine.inputs['Roughness'].default_value = 0.7
    pit = n_(nt, 'ShaderNodeTexVoronoi'); pit.inputs['Scale'].default_value = 1.1 * scale
    for t in (big, fine, pit): L(geo.outputs['Position'], t.inputs['Vector'])
    info = n_(nt, 'ShaderNodeObjectInfo')
    ramp = n_(nt, 'ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.34; ramp.color_ramp.elements[1].position = 0.68
    ramp.color_ramp.elements[0].color = (*dark, 1); ramp.color_ramp.elements[1].color = (*light, 1)
    fac = math_(nt, 'ADD', big.outputs['Fac'], math_(nt, 'MULTIPLY', math_(nt, 'SUBTRACT', info.outputs['Random'], 0.5), 0.22))
    fac = math_(nt, 'ADD', fac, math_(nt, 'MULTIPLY', math_(nt, 'SUBTRACT', fine.outputs['Fac'], 0.5), 0.5))
    L(fac, ramp.inputs['Fac'])
    L(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Specular IOR Level'].default_value = 0.35
    height = math_(nt, 'ADD', math_(nt, 'MULTIPLY', big.outputs['Fac'], 1.4), math_(nt, 'MULTIPLY', fine.outputs['Fac'], 0.35))
    height = math_(nt, 'ADD', height, math_(nt, 'MULTIPLY', math_(nt, 'MINIMUM', pit.outputs['Distance'], 0.35), 0.5))
    bp = n_(nt, 'ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = 0.45 / scale
    L(height, bp.inputs['Height']); L(bp.outputs['Normal'], bsdf.inputs['Normal'])
    L(bsdf.outputs[0], out.inputs['Surface'])
    return m, bsdf

stone, _ = stone_material("Stone", (0.095, 0.088, 0.084), (0.36, 0.34, 0.325))
stone_in, _ = stone_material("StoneInner", (0.07, 0.055, 0.045), (0.27, 0.22, 0.18), bump=0.9, scale=1.5)
# The turned A is the same stone as the first A, a little cooler and darker. Its blue tone comes from
# the cold lights that only it receives (see "lights"), so both letters read as stone.
keystone_mat, key_bsdf = stone_material("Keystone", (0.080, 0.082, 0.090), (0.30, 0.305, 0.32), rough=0.7, bump=0.8)
key_bsdf.inputs['Emission Color'].default_value = srgb(INDIGO)

def seam_material():
    """Mortar core of the first A. Light runs through the joints as a ring around the impact point."""
    m, nt = nodes_of("Seam")
    L = nt.links.new
    out = n_(nt, 'ShaderNodeOutputMaterial')
    bsdf = n_(nt, 'ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = (0.006, 0.006, 0.008, 1)
    bsdf.inputs['Roughness'].default_value = 1.0
    geo = n_(nt, 'ShaderNodeNewGeometry')
    d = n_(nt, 'ShaderNodeVectorMath', operation='DISTANCE')
    L(geo.outputs['Position'], d.inputs[0]); d.inputs[1].default_value = (1.0, 0.0, 15.0)
    radius = n_(nt, 'ShaderNodeValue'); power = n_(nt, 'ShaderNodeValue'); rest = n_(nt, 'ShaderNodeValue')
    rel = math_(nt, 'DIVIDE', math_(nt, 'SUBTRACT', d.outputs['Value'], radius.outputs[0]), 5.0)
    ring = math_(nt, 'POWER', 2.718, math_(nt, 'MULTIPLY', math_(nt, 'MULTIPLY', rel, rel), -1.0))
    inside = math_(nt, 'LESS_THAN', d.outputs['Value'], radius.outputs[0])
    strength = math_(nt, 'ADD', math_(nt, 'MULTIPLY', ring, power.outputs[0]), math_(nt, 'MULTIPLY', inside, rest.outputs[0]))
    bsdf.inputs['Emission Color'].default_value = srgb(INDIGO)
    L(strength, bsdf.inputs['Emission Strength'])
    L(bsdf.outputs[0], out.inputs['Surface'])
    return m, radius.outputs[0], power.outputs[0], rest.outputs[0]
seam, seam_radius, seam_power, seam_rest = seam_material()

# ---------------------------------------------------------------- the first A: stone blocks

GAP = 0.09
blocks = []
def courses(z0, z1, h):
    out = [z0]
    while out[-1] < z1 - h * 1.4:
        out.append(out[-1] + h * rnd.uniform(0.85, 1.15))
    out.append(z1)
    return out

# Course limits follow the serifs, the crossbar and the two counter apexes of the drawing.
# Both letters use the same courses, so the horizontal joints line up after the lock.
limits = [0.0, 2.75]
for a, b, h in ((2.75, 6.87, 2.0), (6.87, 14.89, 2.0), (14.89, 18.23, 3.4), (18.23, 26.25, 2.0), (26.25, 30.37, 2.0),
                (30.37, 31.73, 1.4), (31.73, 33.12, 1.4)):
    limits += courses(a, b, h)[1:]

# Where the turned A covers the right leg of the first A, its left edge (the diagonal, then the underside
# of the top serif) cuts the courses at a slant. The turned A replaces this edge with steps: in each course,
# its first block ends at a vertical joint where the slanted edge crosses the middle of the course.
# The boundary between the two letters then follows the joints, as in a bonded wall.
EDGE = TURNED[0][:3]                  # (6.57, 0) -> (-6.37, 30.29) -> (-10.12, 31.73)
def edge_x(z):
    for (xa, za), (xb, zb) in zip(EDGE, EDGE[1:]):
        if za <= z <= zb: return xa + (xb - xa) * (z - za) / (zb - za)
    raise ValueError(z)
TOOTH = {ci: edge_x((limits[ci] + limits[ci + 1]) / 2) for ci in range(len(limits) - 1) if limits[ci + 1] <= EDGE[-1][1] + 1e-6}
stair = [EDGE[0]]
for ci in sorted(TOOTH):
    stair += [(TOOTH[ci], limits[ci]), (TOOTH[ci], limits[ci + 1])]
stair.append(EDGE[-1])
stair = [p for i, p in enumerate(stair) if i == 0 or math.dist(p, stair[i - 1]) > 1e-6]
TURNED_BUILT = [stair + TURNED[0][3:], TURNED[1]]
for ci in range(len(limits) - 1):
    z0, z1 = limits[ci], limits[ci + 1]
    x = -29.5 + rnd.uniform(0, 2.0)
    cuts = [-31.0]
    while x < 12.0:
        cuts.append(x); x += rnd.uniform(3.2, 5.8)
    cuts.append(14.0)
    # no joint close to the outer edge of the left leg: it would leave a thin triangle there
    left_edge = -25.02 + (min(z1, 33.12) - 2.75) / (33.12 - 2.75) * 12.43
    cuts = [c for c in cuts if not -30.0 < c < left_edge + 2.4]
    # no joint close to the step of the turned A: it would leave a thin piece of brick beside it
    removed = 0
    if ci in TOOTH:
        before = len(cuts)
        cuts = [c for c in cuts if not TOOTH[ci] - 1.6 < c < TOOTH[ci] + 3.0]
        removed = before - len(cuts)
    for k in range(len(cuts) - 1):
        for dk, (y0, y1) in enumerate(((0.0, 3.4), (3.4, 6.7), (6.7, 10.0))):
            front = y0 + (rnd.uniform(-0.4, 0.28) if dk == 0 else GAP)
            bm = clip_block(FIRST, cuts[k] + GAP, cuts[k + 1] - GAP, z0 + GAP, z1 - GAP)
            me = extrude_to_mesh(bm, front, y1 - GAP, f"block{ci}_{k}_{dk}")
            if me: blocks.append(mesh_obj(me.name, me, stone, bevel=0.2))
    # each removed joint skips one random draw: take it here, so the rest of the scene keeps its layout
    for _ in range(removed): rnd.uniform(-0.4, 0.28)

core = [offset_loop(FIRST[0], 0.34), offset_loop(FIRST[1], 0.34, hole=True)]
me = extrude_to_mesh(clip_block(core, -40.0, 40.0, 2.9, 40.0), 0.45, 9.5, "mortar")
mesh_obj("mortar", me, seam)

def box(name, x0, x1, y0, y1, z0, z1, mat, bevel=0.12):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((x0 if v.co.x < 0 else x1, y0 if v.co.y < 0 else y1, z0 if v.co.z < 0 else z1))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    return mesh_obj(name, me, mat, bevel=bevel)

# ---------------------------------------------------------------- passage under the arch

DOOR_X = -11.79
def door_half(z):
    """Half width of the opening below the crossbar."""
    return 4.56 + (14.89 - z) / (14.89 - 2.75) * (9.45 - 4.56)

# chamber behind the door: side walls, ceiling and back wall
z = 0.0
row = 0
while z < 14.8:
    h = min(rnd.uniform(1.7, 2.3), 14.9 - z)
    y = 10.0 - (row % 2) * 1.5
    while y < 24:
        ln = rnd.uniform(3.0, 4.8)
        y0, y1 = max(y, 10.0), min(y + ln, 24.0)
        if y1 - y0 > 0.5:
            for side in (-1, 1):
                inner = DOOR_X + side * (door_half(z + h / 2) + rnd.uniform(-0.12, 0.12))
                outer = inner + side * 1.4
                box("wall", min(inner, outer), max(inner, outer), y0 + GAP, y1 - GAP, z + GAP, z + h - GAP, stone_in)
        y += ln
    x = DOOR_X - 10.0 + (row % 2) * 1.7
    while x < DOOR_X + 10:
        ln = rnd.uniform(2.8, 4.2)
        a, b = max(x, DOOR_X - door_half(z) - 0.8), min(x + ln, DOOR_X + door_half(z) + 0.8)
        if b - a > 0.4:
            box("back", a + GAP, b - GAP, 23.4 + rnd.uniform(-0.15, 0.15), 25.0, z + GAP, z + h - GAP, stone_in)
        x += ln
    z += h; row += 1
for i in range(5):
    y0 = 10.0 + i * 2.8
    box("ceil", DOOR_X - 5.6, DOOR_X + 5.6, y0 + GAP, y0 + 2.8 - GAP, 14.9, 16.2, stone_in)

def arch_points(half, spring_z, apex_z, steps):
    """Right half of a pointed arch, from the spring line to the apex, as (x, z)."""
    rise = apex_z - spring_z
    cx = (half * half - rise * rise) / (2 * half)   # circle centre on the spring line
    r = half - cx
    a_top = math.atan2(rise, -cx)
    return [(cx + r * math.cos(a_top * i / steps), spring_z + r * math.sin(a_top * i / steps)) for i in range(steps + 1)]

def arch_rib(y0, y1):
    SPRING = 7.2
    inner = arch_points(4.9, SPRING, 12.7, 6)
    outer = arch_points(6.7, SPRING, 14.75, 6)
    for side in (-1, 1):
        for i in range(6):
            quad = [inner[i], outer[i], outer[i + 1], inner[i + 1]]
            # shrink each stone a little to show the joint
            cx = sum(p[0] for p in quad) / 4; cz = sum(p[1] for p in quad) / 4
            quad = [(DOOR_X + side * (cx + (p[0] - cx) * 0.93), cz + (p[1] - cz) * 0.93) for p in quad]
            me = extrude_to_mesh(flat_bmesh([quad]), y0 + rnd.uniform(-0.06, 0.06), y1, "voussoir")
            mesh_obj("voussoir", me, stone_in, bevel=0.12)
        zz = 0.0
        while zz < SPRING - 0.1:
            h = min(1.8, SPRING - zz)
            a = DOOR_X + side * 4.9; b = DOOR_X + side * 6.7
            box("jamb", min(a, b), max(a, b), y0, y1, zz + 0.05, zz + h - 0.05, stone_in)
            zz += h

for y0 in (1.0, 8.2, 15.6):
    arch_rib(y0, y0 + 1.7)

# steps in front of the door and a hearth stone inside
for i, (y0, h) in enumerate(((-5.2, 0.35), (-3.4, 0.7), (-1.6, 1.05))):
    x = DOOR_X - 12.5
    while x < DOOR_X + 12.4:
        ln = min(rnd.uniform(3.4, 5.6), DOOR_X + 12.5 - x)
        # keep the middle of the steps open under the camera path
        box("step", x + 0.06, x + ln - 0.06, y0, y0 + 1.8, 0.0, h * 0.8, stone, bevel=0.1)
        x += ln

box("hearthstone", DOOR_X - 3.4, DOOR_X + 3.4, 17.4, 21.6, 0.0, 0.7, stone_in, bevel=0.25)
for i in range(16):
    a = i / 16 * 2 * math.pi
    cx = DOOR_X + 3.1 * math.cos(a); cy = 19.5 + 1.9 * math.sin(a)
    box("rim", cx - 0.5, cx + 0.5, cy - 0.45, cy + 0.45, 0.5, 1.15 + rnd.uniform(0, 0.25), stone_in, bevel=0.25)

# ---------------------------------------------------------------- ground

def ground():
    m, nt = nodes_of("Ground")
    L = nt.links.new
    out = n_(nt, 'ShaderNodeOutputMaterial')
    bsdf = n_(nt, 'ShaderNodeBsdfPrincipled')
    geo = n_(nt, 'ShaderNodeNewGeometry')
    wet = n_(nt, 'ShaderNodeTexNoise'); wet.inputs['Scale'].default_value = 0.09; wet.inputs['Detail'].default_value = 5
    grain = n_(nt, 'ShaderNodeTexNoise'); grain.inputs['Scale'].default_value = 1.6; grain.inputs['Detail'].default_value = 4
    brick = n_(nt, 'ShaderNodeTexBrick')
    brick.inputs['Scale'].default_value = 1.0; brick.inputs['Mortar Size'].default_value = 0.07
    brick.inputs['Brick Width'].default_value = 5.5; brick.inputs['Row Height'].default_value = 3.2
    brick.inputs['Color1'].default_value = (0.5, 0.5, 0.5, 1); brick.inputs['Color2'].default_value = (1, 1, 1, 1)
    brick.inputs['Mortar'].default_value = (0, 0, 0, 1)
    for t in (wet, grain, brick): L(geo.outputs['Position'], t.inputs['Vector'])
    base = n_(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY')
    base.inputs['Factor'].default_value = 1.0
    base.inputs[6].default_value = (0.032, 0.030, 0.034, 1)
    L(brick.outputs['Color'], base.inputs[7]); L(base.outputs[2], bsdf.inputs['Base Color'])
    mr = n_(nt, 'ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = 0.42; mr.inputs['From Max'].default_value = 0.62
    mr.inputs['To Min'].default_value = 0.07; mr.inputs['To Max'].default_value = 0.55
    L(wet.outputs['Fac'], mr.inputs['Value']); L(mr.outputs['Result'], bsdf.inputs['Roughness'])
    height = math_(nt, 'ADD', brick.outputs['Color'], math_(nt, 'MULTIPLY', grain.outputs['Fac'], 0.5))
    bp = n_(nt, 'ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.22; bp.inputs['Distance'].default_value = 0.15
    L(height, bp.inputs['Height']); L(bp.outputs['Normal'], bsdf.inputs['Normal'])
    L(bsdf.outputs[0], out.inputs['Surface'])
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=420)
    me = bpy.data.meshes.new("ground"); bm.to_mesh(me); bm.free()
    mesh_obj("ground", me, m)
ground()

# ---------------------------------------------------------------- the turned A (keystone)

key_root = bpy.data.objects.new("keystone_root", None); link(key_root)
# The front of the turned A stays just in front of the first A, so the two faces do not mix.
KY0, KY1 = -0.75, 5.0
key_blocks = []
# The blocks use their own random sequence. The main sequence advances as before, so the rest of the
# scene (fire, sparks, dust) does not change.
key_rnd = random.Random(11)
for ci in range(len(limits) - 1):
    x = -8.0 + rnd.uniform(0, 3.0); n = 1
    while x < 27.0: x += rnd.uniform(4.6, 7.5); n += 1
    for k in range(n): rnd.uniform(-0.4, 0.3)
for ci in range(len(limits) - 1):
    z0, z1 = limits[ci], limits[ci + 1]
    # same brick lengths as the first A
    x = -29.5 + key_rnd.uniform(0, 2.0)
    cuts = [-31.0]
    while x < 27.0:
        cuts.append(x); x += key_rnd.uniform(3.2, 5.8)
    cuts.append(31.0)
    if ci in TOOTH:
        cuts = [c for c in cuts if not TOOTH[ci] - 0.5 < c < TOOTH[ci] + 2.6]
    for k in range(len(cuts) - 1):
        bm = clip_block(TURNED_BUILT, cuts[k] + GAP, cuts[k + 1] - GAP, z0 + GAP, z1 - GAP)
        me = extrude_to_mesh(bm, KY0 + key_rnd.uniform(-0.15, 0.1), KY1, f"key{ci}_{k}")
        if me:
            o = mesh_obj(me.name, me, keystone_mat, bevel=0.2); o.parent = key_root
            key_blocks.append(o)

key_core_mat, key_core_em = emission_material("KeyCore", INDIGO, 0.3, use_object_alpha=False)
key_core_mat.surface_render_method = 'DITHERED'
key_core = [offset_loop(TURNED_BUILT[0], 0.34), offset_loop(TURNED[1], 0.34, hole=True)]
me = extrude_to_mesh(flat_bmesh(key_core), KY0 + 0.75, KY1 - 0.4, "key_mortar")
o = mesh_obj("key_mortar", me, key_core_mat); o.parent = key_root

# ---------------------------------------------------------------- fire, embers, motes

def flame_material():
    m, nt = nodes_of("Flame")
    m.surface_render_method = 'BLENDED'
    L = nt.links.new
    out = n_(nt, 'ShaderNodeOutputMaterial')
    tc = n_(nt, 'ShaderNodeTexCoord')
    info = n_(nt, 'ShaderNodeObjectInfo')
    time = n_(nt, 'ShaderNodeValue')
    sep = n_(nt, 'ShaderNodeSeparateXYZ'); L(tc.outputs['Object'], sep.inputs[0])
    u, v = sep.outputs['X'], sep.outputs['Z']          # u in -1..1, v in 0..1
    off = n_(nt, 'ShaderNodeCombineXYZ')
    L(math_(nt, 'MULTIPLY', info.outputs['Random'], 40.0), off.inputs['X'])
    L(math_(nt, 'MULTIPLY', time.outputs[0], -1.0), off.inputs['Z'])
    coord = n_(nt, 'ShaderNodeVectorMath', operation='MULTIPLY_ADD')
    L(tc.outputs['Object'], coord.inputs[0]); coord.inputs[1].default_value = (2.2, 1, 2.4); L(off.outputs[0], coord.inputs[2])
    nz = n_(nt, 'ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 1.0; nz.inputs['Detail'].default_value = 3
    L(coord.outputs[0], nz.inputs['Vector'])
    turb = math_(nt, 'SUBTRACT', nz.outputs['Fac'], 0.5)
    ub = math_(nt, 'ADD', u, math_(nt, 'MULTIPLY', turb, math_(nt, 'MULTIPLY', v, 2.0)))
    width = math_(nt, 'MAXIMUM', math_(nt, 'SUBTRACT', 1.0, v), 0.05)
    side = math_(nt, 'SUBTRACT', 1.0, math_(nt, 'ABSOLUTE', math_(nt, 'DIVIDE', ub, width)))
    shape = math_(nt, 'ADD', math_(nt, 'MULTIPLY', side, width), math_(nt, 'MULTIPLY', turb, 2.2))
    shape = math_(nt, 'MINIMUM', math_(nt, 'MAXIMUM', shape, 0.0), 1.0)
    foot = math_(nt, 'MINIMUM', math_(nt, 'MAXIMUM', math_(nt, 'MULTIPLY', v, 6.0), 0.0), 1.0)
    shape = math_(nt, 'MULTIPLY', shape, foot)
    ramp = n_(nt, 'ShaderNodeValToRGB')
    el = ramp.color_ramp.elements
    el[0].position = 0.0; el[0].color = (0.25, 0.015, 0.0, 1); el[1].position = 1.0; el[1].color = (1.0, 0.72, 0.36, 1)
    e = ramp.color_ramp.elements.new(0.45); e.color = (1.0, 0.18, 0.015, 1)
    L(shape, ramp.inputs['Fac'])
    em = n_(nt, 'ShaderNodeEmission'); L(ramp.outputs['Color'], em.inputs['Color'])
    gain = n_(nt, 'ShaderNodeValue')
    L(math_(nt, 'MULTIPLY', gain.outputs[0], math_(nt, 'ADD', 0.4, math_(nt, 'MULTIPLY', shape, 3.0))), em.inputs['Strength'])
    tr = n_(nt, 'ShaderNodeBsdfTransparent'); mix = n_(nt, 'ShaderNodeMixShader')
    L(math_(nt, 'MINIMUM', math_(nt, 'MULTIPLY', shape, 1.6), 1.0), mix.inputs['Fac'])
    L(tr.outputs[0], mix.inputs[1]); L(em.outputs[0], mix.inputs[2]); L(mix.outputs[0], out.inputs['Surface'])
    return m, time.outputs[0], gain.outputs[0]
flame, flame_time, flame_gain = flame_material()

def card(name, x0, x1, z0, z1, mat, loc):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x0, 0, z0), (x1, 0, z0), (x1, 0, z1), (x0, 0, z1)], [], [(0, 1, 2, 3)])
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me); link(o); o.location = loc
    o.visible_shadow = False
    return o

for i in range(11):
    w, h = rnd.uniform(0.8, 1.8), rnd.uniform(2.2, 5.2)
    c = card("flame", -1, 1, 0, 1, flame, (DOOR_X + rnd.uniform(-1.9, 1.9), 18.4 + i * 0.22, 0.8))
    c.scale = (w, 1, h)

def blob(name, radius, mat, sub=1):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=radius)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    return me

ember_mat, ember_em = emission_material("Ember", "#ff6a1e", 6.0, use_object_alpha=False)
ember_mat.surface_render_method = 'DITHERED'
coal = blob("coal", 0.28, ember_mat)
for i in range(60):
    o = bpy.data.objects.new("coal", coal); link(o)
    a, r = rnd.uniform(0, 6.28), math.sqrt(rnd.random())
    o.location = (DOOR_X + 2.4 * r * math.cos(a), 19.5 + 1.3 * r * math.sin(a), 0.75 + 0.35 * (1 - r) * rnd.random())
    o.scale = (rnd.uniform(0.5, 1.2), rnd.uniform(0.5, 1.2), rnd.uniform(0.3, 0.7))
    o.rotation_euler = (rnd.uniform(0, 3), rnd.uniform(0, 3), rnd.uniform(0, 3))

spark = blob("spark", 0.045, ember_mat)
sparks = []
for i in range(170):
    o = bpy.data.objects.new("spark", spark); link(o); o.visible_shadow = False
    sparks.append((o, rnd.uniform(0, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(0.6, 1.5), rnd.uniform(0, 6.28)))

mote_mat, _ = emission_material("Mote", "#ffd2a0", 0.55, use_object_alpha=False)
mote_mat.surface_render_method = 'DITHERED'
mote = blob("mote", 0.012, mote_mat, sub=2)
motes = []
for i in range(420):
    o = bpy.data.objects.new("mote", mote); link(o); o.visible_shadow = False
    p = Vector((DOOR_X + rnd.uniform(-9, 9), rnd.uniform(-22, 16), rnd.uniform(0.4, 14)))
    motes.append((o, p, rnd.uniform(0, 6.28), rnd.uniform(0.5, 1.5)))

# ---------------------------------------------------------------- haze

def haze():
    m, nt = nodes_of("Haze")
    L = nt.links.new
    out = n_(nt, 'ShaderNodeOutputMaterial')
    vol = n_(nt, 'ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value = (0.8, 0.78, 0.82, 1)
    vol.inputs['Anisotropy'].default_value = 0.45
    geo = n_(nt, 'ShaderNodeNewGeometry')
    sep = n_(nt, 'ShaderNodeSeparateXYZ'); L(geo.outputs['Position'], sep.inputs[0])
    nz = n_(nt, 'ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.11; nz.inputs['Detail'].default_value = 2
    drift = n_(nt, 'ShaderNodeVectorMath', operation='ADD')
    L(geo.outputs['Position'], drift.inputs[0]); L(drift.outputs[0], nz.inputs['Vector'])
    low = math_(nt, 'POWER', 2.718, math_(nt, 'MULTIPLY', sep.outputs['Z'], -0.14))   # thicker near the floor
    puff = math_(nt, 'MAXIMUM', math_(nt, 'SUBTRACT', nz.outputs['Fac'], 0.36), 0.0)
    fx = math_(nt, 'DIVIDE', sep.outputs['X'], 55.0)
    fy = math_(nt, 'DIVIDE', math_(nt, 'SUBTRACT', sep.outputs['Y'], 4.0), 26.0)
    fall = math_(nt, 'MAXIMUM', math_(nt, 'SUBTRACT', 1.0, math_(nt, 'ADD', math_(nt, 'MULTIPLY', fx, fx), math_(nt, 'MULTIPLY', fy, fy))), 0.0)
    amount = n_(nt, 'ShaderNodeValue')
    dens = math_(nt, 'MULTIPLY', math_(nt, 'ADD', math_(nt, 'MULTIPLY', low, puff), 0.012), fall)
    L(math_(nt, 'MULTIPLY', dens, amount.outputs[0]), vol.inputs['Density'])
    L(vol.outputs[0], out.inputs['Volume'])
    o = box("haze", -55, 55, -22, 30, 0.02, 40, m, bevel=0)
    o.visible_shadow = False
    return amount.outputs[0], drift.inputs[1]
haze_amount, haze_drift = haze()

# ---------------------------------------------------------------- sky

def sky():
    nt = s.world.node_tree
    L = nt.links.new
    bg = nt.nodes["Background"]
    tc = n_(nt, 'ShaderNodeTexCoord')
    sep = n_(nt, 'ShaderNodeSeparateXYZ'); L(tc.outputs['Generated'], sep.inputs[0])
    ramp = n_(nt, 'ShaderNodeValToRGB')
    el = ramp.color_ramp.elements
    el[0].position = 0.0; el[0].color = (0.0075, 0.0078, 0.014, 1); el[1].position = 0.55; el[1].color = (0.0007, 0.0007, 0.0014, 1)
    e = ramp.color_ramp.elements.new(0.09); e.color = (0.0145, 0.0152, 0.031, 1)
    L(sep.outputs['Z'], ramp.inputs['Fac'])
    stretch = n_(nt, 'ShaderNodeMapping'); stretch.inputs['Scale'].default_value = (1.0, 1.0, 3.5)
    L(tc.outputs['Generated'], stretch.inputs['Vector'])
    cl = n_(nt, 'ShaderNodeTexNoise'); cl.inputs['Scale'].default_value = 2.6; cl.inputs['Detail'].default_value = 9
    cl.inputs['Roughness'].default_value = 0.62
    L(stretch.outputs[0], cl.inputs['Vector'])
    mr = n_(nt, 'ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = 0.38; mr.inputs['From Max'].default_value = 0.72
    mr.inputs['To Min'].default_value = 0.25; mr.inputs['To Max'].default_value = 2.6
    L(cl.outputs['Fac'], mr.inputs['Value'])
    mul = n_(nt, 'ShaderNodeVectorMath', operation='SCALE')
    L(ramp.outputs['Color'], mul.inputs[0]); L(mr.outputs['Result'], mul.inputs['Scale'])
    st = n_(nt, 'ShaderNodeTexVoronoi'); st.inputs['Scale'].default_value = 260
    L(tc.outputs['Generated'], st.inputs['Vector'])
    star = math_(nt, 'MULTIPLY', math_(nt, 'MAXIMUM', math_(nt, 'SUBTRACT', 0.03, st.outputs['Distance']), 0.0), 7.0)
    add = n_(nt, 'ShaderNodeVectorMath', operation='ADD')
    comb = n_(nt, 'ShaderNodeCombineXYZ')
    for i in range(3): L(star, comb.inputs[i])
    L(mul.outputs[0], add.inputs[0]); L(comb.outputs[0], add.inputs[1])
    L(add.outputs[0], bg.inputs['Color'])
    return bg
world_bg = sky()

# ---------------------------------------------------------------- lights

def light(name, kind, color, energy, loc=(0, 0, 0), **kw):
    ld = bpy.data.lights.new(name, kind); ld.color = color; ld.energy = energy
    for key, v in kw.items(): setattr(ld, key, v)
    o = bpy.data.objects.new(name, ld); link(o); o.location = loc
    return o

def aim(o, direction):
    o.rotation_euler = Vector(direction).normalized().to_track_quat('-Z', 'Y').to_euler()

WARM = (1.0, 0.40, 0.11)
fire_l = light("fire", 'POINT', WARM, 0, (DOOR_X, 18.8, 2.4), shadow_soft_size=0.9)
glow_l = light("glow", 'POINT', (1.0, 0.33, 0.07), 0, (DOOR_X - 1.0, 12.2, 9.0), shadow_soft_size=1.5)
mouth_l = light("mouth", 'POINT', (1.0, 0.46, 0.15), 0, (DOOR_X, 5.6, 11.0), shadow_soft_size=2.0)
# warm spill that leaves the door and falls on the steps
spill_l = light("spill", 'AREA', (1.0, 0.43, 0.13), 0, (DOOR_X, -0.6, 10.0), shape='DISK', size=5.0)
aim(spill_l, (0, -0.55, -1))
# lit window: the counter of the A
window_l = light("window", 'POINT', WARM, 0, (-11.9, 3.8, 19.8), shadow_soft_size=0.5)

moon = light("moon", 'SUN', (0.45, 0.55, 1.0), 0.0)
aim(moon, (0.70, 0.56, -0.44))            # grazing, from the left
rim = light("rim", 'SUN', (0.55, 0.62, 1.0), 0.0)
aim(rim, (-0.55, -0.45, -0.7))            # from behind and above
key = light("key", 'SUN', (0.93, 0.93, 1.0), 0.0, angle=math.radians(4))
aim(key, (0.74, 0.48, -0.47))             # reveal after the impact
flash_l = light("flash", 'POINT', (0.62, 0.69, 1.0), 0, (2.5, -6.5, 15.0), shadow_soft_size=0.6)

for o in (window_l, glow_l, mouth_l, rim, flash_l):
    o.data.use_shadow = False

key_lamp = light("key_lamp", 'SPOT', (0.58, 0.66, 1.0), 0, (24.0, -22.0, -2.0), spot_size=math.radians(48),
                 spot_blend=0.9, shadow_soft_size=2.0, use_shadow=False)
aim(key_lamp, (-14.0, 22.0, 19.0))
key_lamp.parent = key_root
# Cold light for the turned A only: a moonlight that grazes the faces from the upper right and shows the
# relief of the stone, and a rim light from behind on the top edges. Light linking keeps the first A grey.
key_moon = light("key_moon", 'SUN', (0.30, 0.46, 1.0), 0.0, angle=math.radians(2))
aim(key_moon, (-0.80, 0.28, -0.53))
key_rim = light("key_rim", 'SUN', (0.50, 0.62, 1.0), 0.0, angle=math.radians(3))
aim(key_rim, (-0.30, -0.62, -0.72))
key_rim.data.use_shadow = False
key_receivers = bpy.data.collections.new("TurnedA")
for o in key_blocks: key_receivers.objects.link(o)
for o in (key_lamp, key_moon, key_rim): o.light_linking.receiver_collection = key_receivers
# The neutral key light after the impact lights everything except the turned A.
key_excluded = bpy.data.collections.new("NotTurnedA")
for o in key_blocks: key_excluded.objects.link(o)
for entry in key_excluded.collection_objects: entry.light_linking.link_state = 'EXCLUDE'
key.light_linking.receiver_collection = key_excluded
# the lamps must not show as bright discs in the wet floor
flash_l.data.specular_factor = 0.3
fire_l.data.specular_factor = 0.4
for o in (spill_l, mouth_l, glow_l, window_l):
    o.data.specular_factor = 0.15
# The lights at the mouth of the passage are close to the camera when it leaves the passage.
# In the haze they made a bright dome at the top of the frame.
spill_l.data.volume_factor = 0.15
mouth_l.data.volume_factor = 0.25

# the lit window in the counter of the A: a small stone room lit by the hearth below (no visible flame)
z = 17.2
row = 0
while z < 27.0:
    x = -16.6 + (row % 2) * 1.2
    while x < -7.0:
        box("niche", x + GAP, x + 2.6 - GAP, 7.2 + rnd.uniform(-0.15, 0.15), 8.4, z + GAP, z + 1.45 - GAP, stone_in)
        x += 2.6
    z += 1.45; row += 1

# ---------------------------------------------------------------- impact: streak, dust, debris

def sprite_material(name, noisy=True):
    """Soft camera-facing puff. Object colour gives tint and opacity."""
    m, nt = nodes_of(name)
    m.surface_render_method = 'BLENDED'
    L = nt.links.new
    out = n_(nt, 'ShaderNodeOutputMaterial')
    tc = n_(nt, 'ShaderNodeTexCoord')
    info = n_(nt, 'ShaderNodeObjectInfo')
    d = n_(nt, 'ShaderNodeVectorMath', operation='LENGTH'); L(tc.outputs['Object'], d.inputs[0])
    fall = math_(nt, 'MAXIMUM', math_(nt, 'SUBTRACT', 1.0, d.outputs['Value']), 0.0)
    if noisy:
        off = n_(nt, 'ShaderNodeVectorMath', operation='SCALE'); off.inputs[0].default_value = (31, 57, 13)
        L(info.outputs['Random'], off.inputs['Scale'])
        co = n_(nt, 'ShaderNodeVectorMath', operation='ADD'); L(tc.outputs['Object'], co.inputs[0]); L(off.outputs[0], co.inputs[1])
        nz = n_(nt, 'ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 2.1; nz.inputs['Detail'].default_value = 5
        nz.inputs['Roughness'].default_value = 0.68
        L(co.outputs[0], nz.inputs['Vector'])
        dens = math_(nt, 'MAXIMUM', math_(nt, 'MULTIPLY', math_(nt, 'SUBTRACT', nz.outputs['Fac'], 0.38), 3.4), 0.0)
        alpha = math_(nt, 'MINIMUM', math_(nt, 'MULTIPLY', math_(nt, 'POWER', fall, 0.9), dens), 1.0)
    else:
        alpha = math_(nt, 'POWER', fall, 2.2)
    em = n_(nt, 'ShaderNodeEmission'); L(info.outputs['Color'], em.inputs['Color'])
    tr = n_(nt, 'ShaderNodeBsdfTransparent'); mix = n_(nt, 'ShaderNodeMixShader')
    L(math_(nt, 'MULTIPLY', alpha, info.outputs['Alpha']), mix.inputs['Fac'])
    L(tr.outputs[0], mix.inputs[1]); L(em.outputs[0], mix.inputs[2]); L(mix.outputs[0], out.inputs['Surface'])
    return m

puff_mat = sprite_material("Puff")
glow_mat = sprite_material("Glow", noisy=False)

def puff(mat=puff_mat):
    o = card("puff", -1, 1, -1, 1, mat, (0, 0, 0))
    o.color = (0, 0, 0, 0); o.hide_render = True
    return o

dust = []
def add_dust(count, make):
    for i in range(count):
        d = make(); d['obj'] = puff(); dust.append(d)

# ring along the ground
add_dust(110, lambda: dict(
    p=(rnd.uniform(-20, 24), rnd.uniform(-5, 6), rnd.uniform(0.2, 1.4)), t0=IMPACT + rnd.uniform(0, 3),
    v=(rnd.uniform(-1, 1), rnd.uniform(-0.45, 0.15), rnd.uniform(0.0, 0.18)), size=rnd.uniform(1.6, 4.2),
    grow=rnd.uniform(2.0, 3.2), alpha=rnd.uniform(0.28, 0.55), life=rnd.uniform(55, 100), spread=True))
# burst along the joint between the two letters (the shared diagonal)
def joint_burst():
    t = rnd.random()
    x = -6.6 + t * 15.5; z = 33.0 - t * 31.0
    nx, nz = (0.9, 0.45) if rnd.random() < 0.5 else (-0.9, -0.45)
    sp = rnd.uniform(0.25, 1.15)
    return dict(p=(x, -3.0 + rnd.uniform(-0.8, 0.8), z), t0=IMPACT + rnd.uniform(0, 2),
                v=(nx * sp, rnd.uniform(-0.25, 0.1), nz * sp + rnd.uniform(-0.1, 0.1)), size=rnd.uniform(1.0, 2.6),
                grow=rnd.uniform(1.8, 3.4), alpha=rnd.uniform(0.2, 0.45), life=rnd.uniform(30, 70), spread=False)
add_dust(95, joint_burst)
# a second, slower cloud that rolls toward the camera
add_dust(44, lambda: dict(
    p=(rnd.uniform(-22, 26), rnd.uniform(-7, -3), rnd.uniform(0.2, 1.0)), t0=IMPACT + rnd.uniform(2, 8),
    v=(rnd.uniform(-0.6, 0.6), rnd.uniform(-2.2, -0.8), rnd.uniform(0.05, 0.28)), size=rnd.uniform(3.0, 6.0),
    grow=rnd.uniform(1.6, 2.6), alpha=rnd.uniform(0.16, 0.30), life=rnd.uniform(70, 100), spread=True))
# dust shaken out of the masonry
add_dust(46, lambda: dict(
    p=(rnd.uniform(-24, 0), rnd.uniform(-1.4, -0.5), rnd.uniform(3, 31)), t0=IMPACT + rnd.uniform(2, 22),
    v=(rnd.uniform(-0.03, 0.03), 0.0, -rnd.uniform(0.12, 0.3)), size=rnd.uniform(0.4, 1.1),
    grow=rnd.uniform(1.5, 3.0), alpha=rnd.uniform(0.2, 0.4), life=rnd.uniform(35, 70), spread=False, fall=True))

debris = []
rock = blob("rock", 0.22, stone, sub=1)
for i in range(150):
    o = bpy.data.objects.new("rock", rock); link(o); o.hide_render = True
    t = rnd.random()
    p = Vector((-6.6 + t * 15.5, -2.0 + rnd.uniform(-0.5, 0.5), 33.0 - t * 31.0))
    v = Vector((rnd.uniform(-0.8, 0.8), rnd.uniform(-0.7, 0.05), rnd.uniform(-0.3, 0.8)))
    o.scale = (rnd.uniform(0.3, 1.3), rnd.uniform(0.3, 1.0), rnd.uniform(0.2, 0.9))
    debris.append((o, p, v, Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * 0.25))

streak = puff(glow_mat); streak.location = (1.5, -9.0, 15.0)
streak_core = puff(glow_mat); streak_core.location = (1.5, -9.1, 15.0)
burst = puff(glow_mat); burst.location = (1.5, -8.0, 15.0)
door_glow = puff(glow_mat); door_glow.location = (DOOR_X, 17.0, 3.2)

halo = puff(glow_mat); halo.location = (0.0, 45.0, 14.0); halo.scale = (80, 1, 44)

# ---------------------------------------------------------------- camera and end card

cam = camera(location=(DOOR_X, 7, 3), rotation=(math.pi / 2, 0, 0), lens=22)
cam.data.clip_end = 2000
cam.data.clip_start = 0.1

#        frame      x       y      z   pitch shift_y lens
KEYS = [(1,     DOOR_X,   6.6,   4.0,   7.0,  0.000, 21),
        (22,    DOOR_X,   3.8,   4.0,   7.0,  0.000, 21),
        (52,    DOOR_X,  -9.0,   4.2,   9.0,  0.010, 22),
        (84,    -11.4,  -50.0,   5.6,   4.0,  0.062, 30),
        (116,   -7.0,  -116.0,   9.0,   0.0,  0.062, 43),
        (150,    0.0,  -154.0,  12.0,   0.0, -0.012, 50),
        (176,    0.0,  -160.0,  12.0,   0.0, -0.019, 50),
        (255,    0.0,  -168.0,  12.0,   0.0, -0.019, 50)]

def spline_track(keys, col):
    """Monotone cubic interpolation, so the camera never overshoots or stops at a key."""
    xs = [k[0] for k in keys]; ys = [k[col] for k in keys]
    n = len(xs)
    d = [(ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]) for i in range(n - 1)]
    m = [0.0] * n
    for i in range(1, n - 1):
        if d[i - 1] * d[i] > 0:
            w1 = 2 * (xs[i + 1] - xs[i]) + (xs[i] - xs[i - 1]); w2 = (xs[i + 1] - xs[i]) + 2 * (xs[i] - xs[i - 1])
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    def f(x):
        if x <= xs[0]: return ys[0]
        if x >= xs[-1]: return ys[-1]
        i = max(j for j in range(n - 1) if xs[j] <= x)
        h = xs[i + 1] - xs[i]; t = (x - xs[i]) / h
        return ((2 * t**3 - 3 * t**2 + 1) * ys[i] + (t**3 - 2 * t**2 + t) * h * m[i]
                + (-2 * t**3 + 3 * t**2) * ys[i + 1] + (t**3 - t**2) * h * m[i + 1])
    return f
tracks = [spline_track(KEYS, c) for c in range(1, 7)]

# end card, fixed to the camera
CARD_D = 20.0
CARD_W = CARD_D * 36 / 50; CARD_H = CARD_W * 9 / 16
title = text("Anneraud", "Newsreader-Static.ttf", CARD_H * 0.135, (0, 0, -CARD_D), TEXT, "Title")
subtitle = text("CINÉMA SOUVERAIN", "JetBrainsMono-Static.ttf", CARD_H * 0.041, (0, 0, -CARD_D), "#c6c7d0", "Subtitle", spacing=1.7)
for o in (title, subtitle): o.parent = cam

def veil():
    """Soft dark ellipse behind the wordmark. It darkens the fire reflection on the wet floor."""
    m, nt = nodes_of("Veil")
    m.surface_render_method = 'BLENDED'
    L = nt.links.new
    out = n_(nt, 'ShaderNodeOutputMaterial')
    tc = n_(nt, 'ShaderNodeTexCoord'); info = n_(nt, 'ShaderNodeObjectInfo')
    d = n_(nt, 'ShaderNodeVectorMath', operation='LENGTH'); L(tc.outputs['Object'], d.inputs[0])
    fall = math_(nt, 'POWER', math_(nt, 'MAXIMUM', math_(nt, 'SUBTRACT', 1.0, math_(nt, 'MULTIPLY', d.outputs['Value'], d.outputs['Value'])), 0.0), 1.6)
    tr = n_(nt, 'ShaderNodeBsdfTransparent'); em = n_(nt, 'ShaderNodeEmission')
    em.inputs['Color'].default_value = (0.0, 0.0, 0.0, 1); mix = n_(nt, 'ShaderNodeMixShader')
    L(math_(nt, 'MULTIPLY', fall, info.outputs['Alpha']), mix.inputs['Fac'])
    L(tr.outputs[0], mix.inputs[1]); L(em.outputs[0], mix.inputs[2]); L(mix.outputs[0], out.inputs['Surface'])
    me = bpy.data.meshes.new("veil")
    me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(m)
    o = bpy.data.objects.new("veil", me); link(o); o.parent = cam
    o.visible_shadow = False
    return o
title_veil = veil()

# ---------------------------------------------------------------- compositor

def compositor():
    s.use_nodes = True
    t = s.node_tree; t.nodes.clear()
    L = t.links.new
    rl = t.nodes.new('CompositorNodeRLayers')
    bloom = t.nodes.new('CompositorNodeGlare')
    bloom.glare_type = 'FOG_GLOW'; bloom.quality = 'HIGH'; bloom.threshold = 1.15; bloom.size = 8; bloom.mix = -0.35
    streaks = t.nodes.new('CompositorNodeGlare')
    streaks.glare_type = 'STREAKS'; streaks.streaks = 2; streaks.angle_offset = 0.0; streaks.quality = 'MEDIUM'
    streaks.threshold = 3.2; streaks.iterations = 5; streaks.fade = 0.96; streaks.mix = -0.5; streaks.color_modulation = 0.05
    mask = t.nodes.new('CompositorNodeEllipseMask'); mask.width = 0.92; mask.height = 0.80
    blur = t.nodes.new('CompositorNodeBlur'); blur.filter_type = 'FAST_GAUSS'; blur.size_x = 340; blur.size_y = 340
    lift = t.nodes.new('CompositorNodeMapRange')
    lift.inputs['To Min'].default_value = 0.45; lift.inputs['To Max'].default_value = 1.0
    mult = t.nodes.new('CompositorNodeMixRGB'); mult.blend_type = 'MULTIPLY'
    comp = t.nodes.new('CompositorNodeComposite')
    L(rl.outputs['Image'], bloom.inputs['Image'])
    L(bloom.outputs['Image'], streaks.inputs['Image'])
    L(mask.outputs['Mask'], blur.inputs['Image'])
    L(blur.outputs['Image'], lift.inputs['Value'])
    L(streaks.outputs['Image'], mult.inputs[1])
    L(lift.outputs['Value'], mult.inputs[2])
    L(mult.outputs['Image'], comp.inputs['Image'])
    return streaks
streaks_node = compositor()

# ---------------------------------------------------------------- animation

def flicker(f, seed):
    return 1.0 + 0.16 * noise.noise((f * 0.21, seed, 0.3)) + 0.09 * noise.noise((f * 0.57, seed, 7.1))

def keystone_height(f):
    """Offset above the final position."""
    if f < 92: return 90.0
    if f < 142:                       # slow descent out of the sky
        return 90.0 - 73.0 * out_cubic(lin(f, 92, 142))
    if f < 148:                       # a held breath
        return 17.0 + 0.6 * math.sin(math.pi * lin(f, 142, 148))
    if f < IMPACT:                    # the slam
        t = lin(f, 148, IMPACT)
        return 17.0 * (1 - t ** 3.2)
    return 0.0

def update(f):
    t = (f - 1) / FPS
    after = f - IMPACT
    hit = math.exp(-max(after, 0) / 7.0) if after >= 0 else 0.0

    # camera
    x, y, z, pitch, shift, lens = [tr(f) for tr in tracks]
    shake = math.exp(-max(after, 0) / 9.0) if after >= 0 else 0.0
    rumble = 0.05 * smooth(lin(f, 92, 146)) * (1 - lin(f, IMPACT - 1, IMPACT))
    amp = 1.5 * shake + rumble
    x += amp * noise.noise((f * 0.83, 1.7, 0.2)) * 1.6
    z += amp * noise.noise((f * 0.91, 9.3, 4.2)) * 1.6
    roll = 0.012 * shake * noise.noise((f * 0.77, 3.3, 1.1)) * 2
    punch = 0.9 * math.exp(-max(after, 0) / 5.0) if after >= 0 else 0.0
    cam.location = (x, y + punch * 3.0, z)
    cam.rotation_euler = (math.pi / 2 + math.radians(pitch), roll, 0)
    cam.data.lens = lens
    cam.data.shift_y = shift

    # hearth
    ignite = smooth(lin(f, 3, 34))
    fl = ignite * flicker(f, 2.0)
    settle = 1.0 - 0.35 * smooth(lin(f, 158, 200))
    fire_l.data.energy = 9000 * fl * settle
    glow_l.data.energy = 900 * ignite * flicker(f, 5.0) * settle
    mouth_l.data.energy = 420 * ignite * flicker(f, 8.0) * settle * (0.25 + 0.75 * smooth(lin(f, 10, 45)))
    spill_l.data.energy = 2600 * fl * settle
    window_l.data.energy = 720 * ignite * flicker(f, 11.0) * settle
    flame_time.default_value = t * 3.4
    flame_gain.default_value = 1.5 * fl * settle
    ember_em.inputs['Strength'].default_value = 5.0 * fl * settle
    door_glow.hide_render = False
    door_glow.scale = (7.5, 1, 5.5)
    door_glow.color = (1.0, 0.22, 0.035, 0.30 * fl * settle)
    haze_amount.default_value = 0.07 + 0.08 * smooth(lin(f, 20, 70)) + 0.05 * smooth(lin(f, IMPACT, IMPACT + 20)) - 0.07 * smooth(lin(f, 185, 240))
    haze_drift.default_value = (t * 0.7, t * 0.25, -t * 0.5)

    for o, ph, ux, uy, sp, w in sparks:
        life = (ph + t * 0.33 * sp) % 1.0
        h = life * 13.0
        o.location = (DOOR_X + ux * (1.4 + life * 2.4) + 0.7 * math.sin(w + h * 0.9),
                      19.3 + uy * 1.4 - life * 6.0 + 0.4 * math.cos(w * 2 + h), 1.0 + h)
        k = (1 - life) * ignite
        o.scale = (k, k, k * (1.5 + sp))
        o.hide_render = k < 0.05
    for o, p, w, sp in motes:
        o.location = p + Vector((0.5 * math.sin(w + t * 0.7 * sp), 0.4 * math.cos(w * 1.3 + t * 0.5),
                                 0.35 * t * sp + 0.3 * math.sin(w * 2 + t * 0.9)))
        o.hide_render = f > 120 or (o.location - cam.location).length < 8.0

    s.view_settings.exposure = -0.75 + 0.75 * smooth(lin(f, 22, 72))

    # night light on the exterior
    reveal = smooth(lin(f, 34, 100))
    moon.data.energy = 0.10 + 0.82 * reveal
    rim.data.energy = 0.15 + 1.4 * reveal
    key.data.energy = (0.28 * smooth(lin(f, 95, 150)) + 3.2 * smooth(lin(f, IMPACT - 1, IMPACT + 3))
                       - 0.15 * smooth(lin(f, 170, 215)))
    world_bg.inputs[1].default_value = 0.35 + 0.65 * reveal + 0.9 * hit

    # keystone
    h = keystone_height(f)
    key_root.location = (0, 0, h)
    key_root.hide_render = f < 96
    for o in key_root.children: o.hide_render = f < 96
    charge = smooth(lin(f, 110, 146))
    flare = math.exp(-((f - IMPACT - 1) / 5.0) ** 2)
    key_core_em.inputs['Strength'].default_value = 0.02 + 0.13 * charge + 2.4 * flare + 0.05 * smooth(lin(f, 158, 190))
    key_bsdf.inputs['Emission Strength'].default_value = 0.05 * flare

    key_lamp.hide_render = f < 96
    key_lamp.data.energy = 6000 - 3000 * smooth(lin(f, IMPACT, IMPACT + 40))
    key_moon.data.energy = 0.0 if f < 96 else 4.0 + 2.5 * smooth(lin(f, IMPACT - 1, IMPACT + 3))
    key_rim.data.energy = 0.0 if f < 96 else 2.5

    # light in the joints
    if after >= 0:
        seam_radius.default_value = after * 2.3
        seam_power.default_value = 4.0 * math.exp(-after / 18.0)
        seam_rest.default_value = 0.45 * math.exp(-after / 20.0) + 0.012
    else:
        seam_radius.default_value = 0.0; seam_power.default_value = 0.0; seam_rest.default_value = 0.0

    # flash and anamorphic streak
    pre = math.exp(-((f - IMPACT) / 1.2) ** 2)
    flash = math.exp(-max(after, 0) / 6.0) if after >= 0 else 0.0
    flash_l.data.energy = 34000 * flash + 900 * smooth(lin(f, 160, 180))
    # the streak lasts about half a second: it must read as a hit, not as a held light
    s_a = math.exp(-max(after, 0) / 4.0) if after >= 0 else pre * 0.3
    visible = after >= -1 and after < 22
    # both fades reach zero at the last visible frame, so nothing switches off while it still shows
    end_fade = 1 - smooth(lin(after, 14, 21))
    for o, size, col, a in ((streak, (95 + 30 * lin(f, IMPACT, IMPACT + 8), 0.55), (1.0, 1.3, 3.2), 0.9),
                            (streak_core, (56, 0.12), (5.0, 5.6, 8.0), 1.0),
                            (burst, (7 + 9 * lin(f, IMPACT, IMPACT + 12), 7 + 9 * lin(f, IMPACT, IMPACT + 12)), (1.6, 1.9, 3.6), 0.5)):
        o.hide_render = not visible
        o.scale = (size[0], 1, size[1])
        fade = (s_a if o is not burst else flash) * end_fade
        o.color = (*col, a * fade)
    streaks_node.mix = -0.94 + 0.34 * s_a

    halo.hide_render = f < 100
    surge = math.exp(-max(after, 0) / 14.0) if after >= 0 else 0.0
    halo.color = (0.075, 0.095, 0.27, 0.22 * smooth(lin(f, 105, 148)) + 0.35 * smooth(lin(f, IMPACT - 1, IMPACT + 2)) + 0.35 * surge)

    # dust
    for d in dust:
        o = d['obj']
        age = f - d['t0']
        if age < 0 or age > d['life']:
            o.hide_render = True; continue
        o.hide_render = False
        drag = 11.0 * (1 - math.exp(-age / 11.0))
        px, py, pz = d['p']; vx, vy, vz = d['v']
        if d.get('fall'):
            pos = Vector((px + vx * age, py, pz + vz * age - 0.0015 * age * age))
        elif d['spread']:
            side = px / 22.0
            pos = Vector((px + (vx * 0.5 + side) * drag * 1.2, py + vy * drag * 1.8, pz + vz * drag + 0.012 * age))
        else:
            pos = Vector((px + vx * drag, py + vy * drag, pz + vz * drag - 0.0035 * age * age))
        u = age / d['life']
        size = d['size'] * (0.5 + d['grow'] * (1 - math.exp(-age / 18.0)))
        o.location = (pos.x, pos.y, max(pos.z, size * 0.25))
        o.scale = (size, 1, size * (0.62 if d['spread'] else 1.0))
        a = min(0.95, d['alpha'] * 1.6) * min(1.0, age / 2.0 + 0.3) * (1 - smooth(u))
        near = math.exp(-((pos.x - 1.5) ** 2 + (pos.z - 15) ** 2) / 260.0)
        warm = math.exp(-((pos.x - DOOR_X) ** 2 + pos.z ** 2) / 150.0)
        fi = math.exp(-max(after, 0) / 9.0)
        base = Vector((0.17, 0.162, 0.175))
        base += Vector((0.55, 0.66, 1.5)) * near * fi
        base += Vector((0.28, 0.10, 0.02)) * warm
        o.color = (base.x, base.y, base.z, a)

    for o, p, v, spin in debris:
        if after < 0 or after > 55:
            o.hide_render = True; continue
        o.hide_render = False
        pos = p + v * after * 0.9 + Vector((0, 0, -0.022 * after * after))
        if pos.z < 0.1: pos.z = 0.1
        o.location = pos
        o.rotation_euler = tuple(spin * after)

    # end card
    ta = out_cubic(lin(f, 170, 188)); sa = smooth(lin(f, 180, 196))
    cx = cam.data.shift_y * CARD_W
    title.location = (0, cx - CARD_H * (0.765 - 0.5) - 0.12 * (1 - ta), -CARD_D)
    subtitle.location = (0, cx - CARD_H * (0.878 - 0.5), -CARD_D)
    title.color = (1, 1, 1, ta); subtitle.color = (1, 1, 1, sa)
    title.hide_render = ta <= 0; subtitle.hide_render = sa <= 0
    va = smooth(lin(f, 166, 190))
    title_veil.location = (0, cx - CARD_H * (0.775 - 0.5), -CARD_D - 0.05)
    title_veil.scale = (CARD_W * 0.31, CARD_H * 0.175, 1)
    title_veil.color = (1, 1, 1, 0.75 * va)
    title_veil.hide_render = va <= 0

frames = [int(x) for x in os.environ.get("STILLS", "").split(",") if x]
span = os.environ.get("SPAN", "")
if span:
    a, b = (int(v) for v in span.split("-"))
    s.frame_start, s.frame_end = a, b
run(update, os.path.join(BUILD, "renders", "G"), frames or None)
