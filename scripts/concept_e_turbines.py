"""Concept E: Les Turbines. 8.5 s at 30 fps.

Two family servers, Bruxelles and Luxembourg, are built as monumental machines in the shape of the two A of the monogram.
Bruxelles stands upright. Luxembourg stands upside down, far behind it and twice as large.
From the final camera position the two machines project exactly onto the monogram, so the pullback lines them up.
"""
import sys, os, math, random, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
from mathutils import Vector, Matrix, Euler
from lib import *

FRAMES = 255
IMPACT = 180
s = reset_scene(FRAMES, view='AgX', samples=16)
try:
    s.view_settings.look = 'AgX - Punchy'
except TypeError:
    s.view_settings.look = 'Punchy'
w = s.world.node_tree.nodes["Background"]
w.inputs[0].default_value = (0.0008, 0.0008, 0.0011, 1)
ev = s.eevee
ev.use_raytracing = True
ev.ray_tracing_options.resolution_scale = '2'
ev.use_shadows = True
ev.shadow_ray_count = 1
ev.shadow_step_count = 4
s.render.use_motion_blur = True
s.render.motion_blur_shutter = 0.6
ev.motion_blur_steps = int(os.environ.get("BLUR_STEPS", "3"))
ev.motion_blur_max = 64
s.view_layers[0].use_pass_mist = True
s.world.mist_settings.start = 12
s.world.mist_settings.depth = 260
s.world.mist_settings.falloff = 'QUADRATIC'
random.seed(7)

# ---------------------------------------------------------------- geometry of the A
# The paths of the favicon are straight lines only. The turned A is the first A rotated by pi around (32, 32),
# so both machines use the same outline and the same face layout.
paths = re.findall(r'd="([^"]+)"', MONOGRAM_SVG)
def parse(d):
    loops = []
    for part in d.split('Z'):
        nums = [float(x) for x in re.findall(r'-?\d+\.?\d*', part)]
        if nums: loops.append(list(zip(nums[0::2], nums[1::2])))
    return loops
A_LOOPS = parse(paths[0])            # outer outline, counter (hole)
MONO_W = 26.0
K = MONO_W / (60.8 - 3.2)            # scene units per SVG unit
H = (48.56 - 15.44) * K              # height of one A
AX = (3.2 + 42.12) / 2               # centre of the first A in SVG units
def loc(x, y):
    """SVG point of the first A to local machine coordinates (u right, v up)."""
    return Vector(((x - AX) * K, (32 - y) * K, 0))
DEPTH = 1.4                          # half thickness of a machine body
BEVEL = 0.1
FACE = DEPTH + BEVEL                 # local z of the front face

def seg_dist(p, a, b):
    ab = b - a
    if ab.length_squared < 1e-12: return (p - a).length
    t = clamp((p - a).dot(ab) / ab.length_squared)
    return (a + ab * t - p).length
def inside(p, loops):
    c = False
    for lp in loops:
        n = len(lp)
        for i in range(n):
            a, b = lp[i], lp[(i + 1) % n]
            if (a.y > p.y) != (b.y > p.y) and p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x: c = not c
    return c
LOCAL_LOOPS = [[loc(x, y) for x, y in lp] for lp in A_LOOPS]
def edge_dist(p):
    return min(seg_dist(p, lp[i], lp[(i + 1) % len(lp)]) for lp in LOCAL_LOOPS for i in range(len(lp)))

# ---------------------------------------------------------------- materials
def principled(name, color, metallic, rough, brushed=0.0, panels=False):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs['Base Color'].default_value = color
    b.inputs['Metallic'].default_value = metallic
    b.inputs['Roughness'].default_value = rough
    if brushed or panels:
        tc = nt.nodes.new('ShaderNodeTexCoord')
        mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.5, 160, 1.5)
        nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
        nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 3.0; nz.inputs['Detail'].default_value = 6
        nt.links.new(mp.outputs['Vector'], nz.inputs['Vector'])
        rr = nt.nodes.new('ShaderNodeMapRange')
        rr.inputs['To Min'].default_value = rough - brushed; rr.inputs['To Max'].default_value = rough + brushed
        nt.links.new(nz.outputs['Fac'], rr.inputs['Value']); nt.links.new(rr.outputs['Result'], b.inputs['Roughness'])
        bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.08; bump.inputs['Distance'].default_value = 0.02
        nt.links.new(nz.outputs['Fac'], bump.inputs['Height'])
        if panels:
            # panel seams, like the joints of a building facade
            br = nt.nodes.new('ShaderNodeTexBrick')
            br.inputs['Scale'].default_value = 0.12; br.inputs['Mortar Size'].default_value = 0.012
            br.inputs['Color1'].default_value = (1, 1, 1, 1); br.inputs['Color2'].default_value = (0.9, 0.9, 0.9, 1)
            br.inputs['Mortar'].default_value = (0, 0, 0, 1)
            br.offset = 0.0
            nt.links.new(tc.outputs['Object'], br.inputs['Vector'])
            mx = nt.nodes.new('ShaderNodeMath'); mx.operation = 'ADD'
            sc = nt.nodes.new('ShaderNodeMath'); sc.operation = 'MULTIPLY'; sc.inputs[1].default_value = 0.2
            nt.links.new(nz.outputs['Fac'], sc.inputs[0])
            nt.links.new(br.outputs['Fac'], mx.inputs[0]); nt.links.new(sc.outputs[0], mx.inputs[1])
            nt.links.new(mx.outputs[0], bump.inputs['Height'])
            bump.inputs['Strength'].default_value = 0.2
        nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    return m, b

STEEL, _ = principled("Steel", (0.62, 0.63, 0.66, 1), 1.0, 0.30, brushed=0.10, panels=True)
LIP, _ = principled("Lip", (0.70, 0.71, 0.74, 1), 1.0, 0.22, brushed=0.06)
GRAPHITE, _ = principled("Graphite", (0.035, 0.036, 0.04, 1), 0.85, 0.42)
BLADE, _ = principled("Blade", (0.36, 0.37, 0.40, 1), 0.6, 0.38)
FLOOR, _ = principled("Floor", (0.012, 0.012, 0.014, 1), 0.0, 0.40, brushed=0.08)

def glow_steel(name, base, metallic=1.0):
    """Dark steel with an indigo emission and an indigo edge. Values 'face' and 'edge' are animated."""
    m, b = principled(name, base, metallic, 0.30, brushed=0.10, panels=True)
    nt = m.node_tree
    face = nt.nodes.new('ShaderNodeValue'); face.name = 'face'; face.outputs[0].default_value = 0.0
    edge = nt.nodes.new('ShaderNodeValue'); edge.name = 'edge'; edge.outputs[0].default_value = 0.0
    lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.25
    pw = nt.nodes.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 2.0
    nt.links.new(lw.outputs['Facing'], pw.inputs[0])
    me = nt.nodes.new('ShaderNodeMath'); me.operation = 'MULTIPLY'
    nt.links.new(pw.outputs[0], me.inputs[0]); nt.links.new(edge.outputs[0], me.inputs[1])
    tot = nt.nodes.new('ShaderNodeMath'); tot.operation = 'ADD'
    nt.links.new(me.outputs[0], tot.inputs[0]); nt.links.new(face.outputs[0], tot.inputs[1])
    b.inputs['Emission Color'].default_value = srgb(INDIGO)
    nt.links.new(tot.outputs[0], b.inputs['Emission Strength'])
    return m, face, edge

def led_material(name):
    """Emission driven by per-vertex attributes: 'order' (cascade threshold), 'kind' (1 = disk activity), 'phase'.
    Node values: 'progress' (0 to 1 cascade), 'time' (frame), 'gain'."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    def attr(n):
        a = nt.nodes.new('ShaderNodeAttribute'); a.attribute_name = n; a.attribute_type = 'GEOMETRY'; return a.outputs['Fac']
    def val(n, v):
        x = nt.nodes.new('ShaderNodeValue'); x.name = n; x.outputs[0].default_value = v; return x.outputs[0]
    def op(o, a, b):
        x = nt.nodes.new('ShaderNodeMath'); x.operation = o
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)): x.inputs[i].default_value = v
            else: nt.links.new(v, x.inputs[i])
        return x.outputs[0]
    order, kind, phase = attr('order'), attr('kind'), attr('phase')
    prog, time, gain = val('progress', 0.0), val('time', 0.0), val('gain', 1.0)
    lit = op('MULTIPLY', op('SUBTRACT', prog, order), 30.0)
    lit = op('MINIMUM', op('MAXIMUM', lit, 0.0), 1.0)
    # disk activity: irregular blinking from two sines with a per-LED phase
    sa = op('SINE', op('ADD', op('MULTIPLY', time, op('ADD', op('MULTIPLY', phase, 0.9), 0.5)), op('MULTIPLY', phase, 40.0)), 0)
    sb = op('SINE', op('ADD', op('MULTIPLY', time, 1.7), op('MULTIPLY', phase, 91.0)), 0)
    blink = op('GREATER_THAN', op('ADD', sa, sb), 0.4)
    blinkfac = op('ADD', op('MULTIPLY', kind, op('SUBTRACT', blink, 1.0)), 1.0)
    strength = op('MULTIPLY', op('MULTIPLY', lit, blinkfac), gain)
    nt.links.new(strength, em.inputs['Strength'])
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    nt.links.new(kind, mix.inputs['Factor'])
    mix.inputs['A'].default_value = srgb(INDIGO); mix.inputs['B'].default_value = srgb(TEXT)
    nt.links.new(mix.outputs['Result'], em.inputs['Color'])
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    return m, nt.nodes

def additive(name, color, kind='SPHERICAL', power=4.0):
    """Additive glow card. Node value 'gain' sets the brightness."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    m.surface_render_method = 'BLENDED'
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Location'].default_value = (-1, -1, 0); mp.inputs['Scale'].default_value = (2, 2, 1)
    nt.links.new(tc.outputs['UV'], mp.inputs['Vector'])
    gr = nt.nodes.new('ShaderNodeTexGradient'); gr.gradient_type = kind
    nt.links.new(mp.outputs['Vector'], gr.inputs['Vector'])
    pw = nt.nodes.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = power
    nt.links.new(gr.outputs['Fac'], pw.inputs[0])
    g = nt.nodes.new('ShaderNodeValue'); g.name = 'gain'; g.outputs[0].default_value = 0.0
    ml = nt.nodes.new('ShaderNodeMath'); ml.operation = 'MULTIPLY'
    nt.links.new(pw.outputs[0], ml.inputs[0]); nt.links.new(g.outputs[0], ml.inputs[1])
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = srgb(color)
    nt.links.new(ml.outputs[0], em.inputs['Strength'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    ad = nt.nodes.new('ShaderNodeAddShader')
    nt.links.new(em.outputs[0], ad.inputs[0]); nt.links.new(tr.outputs[0], ad.inputs[1])
    nt.links.new(ad.outputs[0], out.inputs['Surface'])
    return m, g

# ---------------------------------------------------------------- mesh helpers
def link(name, me, parent=None, mat=None):
    o = bpy.data.objects.new(name, me); s.collection.objects.link(o)
    if mat: me.materials.append(mat)
    if parent: o.parent = parent
    return o

def lathe(name, prof, seg=72, smooth=True):
    bm = bmesh.new(); rings = []
    for j in range(seg):
        a = 2 * math.pi * j / seg
        rings.append([bm.verts.new((r * math.cos(a), r * math.sin(a), z)) for r, z in prof])
    for j in range(seg):
        r0, r1 = rings[j], rings[(j + 1) % seg]
        for i in range(len(prof) - 1):
            bm.faces.new((r0[i], r1[i], r1[i + 1], r0[i + 1]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = smooth
    return me

def rotor_mesh(name, r_hub, r_tip, n=11):
    """Twisted, swept blades like the first stage of a jet engine."""
    bm = bmesh.new(); st, ch, th = 8, 5, 0.025
    for bl in range(n):
        base = 2 * math.pi * bl / n
        top, bot = [], []
        for i in range(st):
            t = i / (st - 1); r = r_hub + (r_tip - r_hub) * t
            pitch = math.radians(58 - 30 * t); chord = (r_tip - r_hub) * (0.42 + 0.12 * t)
            phi = base + 0.30 * t * t
            rt, rb = [], []
            for j in range(ch):
                q = j / (ch - 1) - 0.5
                a = phi + q * chord * math.cos(pitch) / r
                z = q * chord * math.sin(pitch)
                rt.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z + th)))
                rb.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z - th)))
            top.append(rt); bot.append(rb)
        for i in range(st - 1):
            for j in range(ch - 1):
                bm.faces.new((top[i][j], top[i + 1][j], top[i + 1][j + 1], top[i][j + 1]))
                bm.faces.new((bot[i][j + 1], bot[i + 1][j + 1], bot[i + 1][j], bot[i][j]))
            for j in (0, ch - 1):
                bm.faces.new((top[i][j], bot[i][j], bot[i + 1][j], top[i + 1][j]))
        for j in range(ch - 1):
            bm.faces.new((top[-1][j], top[-1][j + 1], bot[-1][j + 1], bot[-1][j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    return me

def box(bm, c, sx, sy, sz, attrs=None, layers=None):
    vs = []
    for dx, dy, dz in [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]:
        v = bm.verts.new((c.x + dx * sx / 2, c.y + dy * sy / 2, c.z + dz * sz / 2)); vs.append(v)
        if attrs:
            for k_, val in attrs.items(): v[layers[k_]] = val
    for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
        bm.faces.new([vs[i] for i in f])

# ---------------------------------------------------------------- machine
# Fan centres on the thick leg, in SVG units of the first A.
def thick_centre(y):
    r = 25.43 + (y - 15.44) * 0.4272
    l = 20.09 + (y - 22.31) * 0.4125
    return ((r + l) / 2, y)
FAN_SVG = [thick_centre(y) for y in (43.5, 37.1, 30.7, 24.3)]
FAN_R = 1.45                         # outer radius of the intake lip
FAN_IN = 1.08                        # inner radius of the intake

STEEL_BODY = None
def body_mesh():
    cu = bpy.data.curves.new("Body", 'CURVE'); cu.dimensions = '2D'; cu.fill_mode = 'BOTH'
    cu.extrude = DEPTH; cu.bevel_depth = BEVEL; cu.bevel_resolution = 3; cu.offset = 0.0
    for lp in LOCAL_LOOPS:
        sp = cu.splines.new('POLY'); sp.points.add(len(lp) - 1)
        for i, p in enumerate(lp): sp.points[i].co = (p.x, p.y, 0, 1)
        sp.use_cyclic_u = True
    tmp = bpy.data.objects.new("BodyTmp", cu); s.collection.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp); bpy.data.curves.remove(cu)
    for p in me.polygons: p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(40))
    return me

def machine(name, body_mat, led_mat, plate_text):
    root = bpy.data.objects.new(name, None); s.collection.objects.link(root)
    link(name + "Body", body_mesh(), root, body_mat)
    rotors = []
    lip = lathe(name + "LipMesh", [(FAN_IN, 0.0), (FAN_IN, 0.42), (FAN_IN + 0.04, 0.5), (FAN_IN + 0.12, 0.54),
                                   (FAN_IN + 0.24, 0.5), (FAN_IN + 0.32, 0.38), (FAN_R, 0.0)])
    well = lathe(name + "WellMesh", [(0.001, 0.02), (FAN_IN, 0.02)], smooth=False)
    hub = lathe(name + "HubMesh", [(0.001, 0.36), (0.12, 0.34), (0.26, 0.26), (0.33, 0.12), (0.34, -0.12)])
    ring = lathe(name + "RingMesh", [(0.345, 0.0), (0.345, 0.05)])
    rotor = rotor_mesh(name + "RotorMesh", 0.3, FAN_IN - 0.03)
    ringmat, ringem = emission_material(name + "HubRing", INDIGO, 0.0, use_object_alpha=False)
    for i, (x, y) in enumerate(FAN_SVG):
        c = loc(x, y); c.z = FACE
        f = bpy.data.objects.new(f"{name}Fan{i}", None); s.collection.objects.link(f); f.parent = root; f.location = c
        link(f"{name}Lip{i}", lip, f, LIP if i == 0 else None)
        link(f"{name}Well{i}", well, f, GRAPHITE if i == 0 else None)
        # four stator struts behind the blades
        for a in range(4):
            bm = bmesh.new(); box(bm, Vector(((FAN_IN + 0.3) / 2, 0, 0.1)), FAN_IN - 0.3, 0.07, 0.08)
            me = bpy.data.meshes.new(f"{name}Strut{i}{a}"); bm.to_mesh(me); bm.free()
            so = link(f"{name}Strut{i}{a}", me, f, GRAPHITE); so.rotation_euler.z = a * math.pi / 2 + math.pi / 4
        r = bpy.data.objects.new(f"{name}Rotor{i}", None); s.collection.objects.link(r); r.parent = f; r.location.z = 0.24
        link(f"{name}Blades{i}", rotor, r, BLADE if i == 0 else None)
        link(f"{name}Hub{i}", hub, r, LIP if i == 0 else None)
        rg = link(f"{name}Ring{i}", ring, r, ringmat if i == 0 else None); rg.location.z = 0.1
        rotors.append(r)

    # LED bays on the face: a grid of small graphite plates, each with one LED, like lit windows at night
    bm = bmesh.new(); bml = bmesh.new()
    lay = {k_: bml.verts.layers.float.new(k_) for k_ in ('order', 'kind', 'phase')}
    fans = [loc(x, y) for x, y in FAN_SVG]
    du, dv = 0.5, 0.34
    u0, u1 = min(p.x for p in LOCAL_LOOPS[0]), max(p.x for p in LOCAL_LOOPS[0])
    v0, v1 = -H / 2, H / 2
    n_led = 0
    v = v0 + 0.95
    while v < v1 - 0.4:
        u = u0 + 0.3 + (0.22 if int((v - v0) / dv) % 2 else 0.0)
        while u < u1:
            p = Vector((u, v, 0))
            if inside(p, LOCAL_LOOPS) and edge_dist(p) > 0.26 and all((p - c).length > FAN_R + 0.2 for c in fans):
                box(bm, Vector((u, v, FACE + 0.015)), 0.32, 0.14, 0.03)
                order = (v - v0) / H * 0.85 + random.uniform(0, 0.12)
                kind = 1.0 if random.random() < 0.3 else 0.0
                box(bml, Vector((u + 0.1, v, FACE + 0.035)), 0.1, 0.04, 0.012,
                    {'order': order, 'kind': kind, 'phase': random.random()}, lay)
                n_led += 1
            u += du
        v += dv
    me = bpy.data.meshes.new(name + "Bays"); bm.to_mesh(me); bm.free()
    link(name + "Bays", me, root, GRAPHITE)
    me = bpy.data.meshes.new(name + "Leds"); bml.to_mesh(me); bml.free()
    link(name + "Leds", me, root, led_mat)

    # name plate on the foot of the thick leg, and the power LED
    t = text(plate_text, "JetBrainsMono-Static.ttf", 0.30, (0, 0, 0), TEXT, name + "Plate", spacing=1.25)
    t.data.materials.clear(); t.data.materials.append(LIP); t.data.extrude = 0.012
    t.parent = root; t.location = loc(35.2, 47.86); t.location.z = FACE + 0.012
    pl = bmesh.new(); box(pl, loc(35.2, 47.86) + Vector((0, 0, FACE + 0.004)), 4.0, 0.46, 0.01)
    me = bpy.data.meshes.new(name + "PlateBack"); pl.to_mesh(me); pl.free()
    link(name + "PlateBack", me, root, GRAPHITE)
    pw_mat, pw_em = emission_material(name + "Power", INDIGO, 0.0, use_object_alpha=False)
    led = lathe(name + "PowerMesh", [(0.001, 0.05), (0.04, 0.045), (0.06, 0.02), (0.065, 0.0)])
    pwr = link(name + "Power", led, root, pw_mat); pwr.location = loc(27.9, 47.86); pwr.location.z = FACE + 0.005
    pl = bpy.data.lights.new(name + "PowerLight", 'POINT'); pl.color = srgb(INDIGO)[:3]; pl.energy = 0
    pl.shadow_soft_size = 0.03
    plo = bpy.data.objects.new(name + "PowerLight", pl); s.collection.objects.link(plo); plo.parent = root
    plo.location = pwr.location + Vector((0, 0, 0.3))
    print(name, "LEDs:", n_led)
    return dict(root=root, rotors=rotors, ring=ringem, power=pw_em, power_light=pl)

ledA, ledA_nodes = led_material("LedA")
ledB, ledB_nodes = led_material("LedB")
glowB, glowB_face, glowB_edge = glow_steel("SteelB", (0.10, 0.105, 0.13, 1))
glowA, glowA_face, glowA_edge = glow_steel("SteelA", (0.50, 0.51, 0.54, 1), 0.92)
MA = machine("Bruxelles", glowA, ledA, "BRUXELLES")
MB = machine("Luxembourg", glowB, ledB, "LUXEMBOURG")

# Bruxelles stands on the floor. Its front face is at world y = -FACE.
CA = Vector(((AX - 32) * K, 0, H / 2))
MA['root'].location = CA
MA['root'].rotation_euler = (math.pi / 2, 0, 0)
# Final camera position. Luxembourg is the turned A of the monogram, scaled by SB around this point.
CAM_END = Vector((0, -FACE - 110.5, 0.6))
SB = 2.0
virtual = Vector(((64 - AX - 32) * K, 0, H / 2))
MB['root'].location = CAM_END + (virtual - CAM_END) * SB
MB['root'].rotation_euler = (math.pi / 2, math.pi, 0)
MB['root'].scale = (SB, SB, SB)
# The joint: the centre of the monogram, where the two thick legs overlap.
JOINT = Vector((0, -FACE, H / 2))
P1 = CAM_END + (JOINT - CAM_END) * ((FACE - CAM_END.y) / (JOINT.y - CAM_END.y))   # exit point on the back of Bruxelles
P2 = CAM_END + (JOINT - CAM_END) * SB                                              # front face of Luxembourg

# ---------------------------------------------------------------- floor
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=400)
me = bpy.data.meshes.new("Floor"); bm.to_mesh(me); bm.free()
floor = link("Floor", me, None, FLOOR)

# ---------------------------------------------------------------- thread of light between the two machines
cu = bpy.data.curves.new("Thread", 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.035; cu.bevel_resolution = 2
sp = cu.splines.new('POLY'); sp.points.add(1)
sp.points[0].co = (*P1, 1); sp.points[1].co = (*P2, 1)
thread_mat, thread_em = emission_material("ThreadMat", INDIGO, 0.0, use_object_alpha=False)
cu.materials.append(thread_mat)
thread = bpy.data.objects.new("Thread", cu); s.collection.objects.link(thread)
cu.bevel_factor_start = 0.0; cu.bevel_factor_end = 0.0
head_mat, head_gain = additive("HeadMat", INDIGO)
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1.0)
me = bpy.data.meshes.new("Card"); bm.to_mesh(me); bm.free()
me.uv_layers.new(name="UVMap")
for i, l in enumerate(me.loops):
    co = me.vertices[l.vertex_index].co
    me.uv_layers[0].data[i].uv = (co.x + 0.5, co.y + 0.5)
# separate mesh copies so each card has its own material
def card_obj(name, mat, size):
    m2 = me.copy(); m2.materials.append(mat)
    o = bpy.data.objects.new(name, m2); s.collection.objects.link(o); o.scale = size
    return o
head = card_obj("ThreadHead", head_mat, (1.6, 1.6, 1))

# ---------------------------------------------------------------- impact flash at the joint
flash_mat, flash_gain = additive("FlashMat", "#dfe4ff", power=9.0)
flash = card_obj("Flash", flash_mat, (16, 16, 1))
streak_mat, streak_gain = additive("StreakMat", INDIGO, power=3.0)
streak = card_obj("Streak", streak_mat, (90, 1.1, 1))
flash_light = bpy.data.lights.new("FlashLight", 'POINT'); flash_light.color = srgb("#c8d0ff")[:3]; flash_light.energy = 0
flash_light.shadow_soft_size = 1.0
flo = bpy.data.objects.new("FlashLight", flash_light); s.collection.objects.link(flo)
flo.location = JOINT + Vector((0, -5, 0))
for o in (flash, streak):
    o.location = JOINT + Vector((0, -2.4, 0)); o.rotation_euler = (math.pi / 2, 0, 0)

# ---------------------------------------------------------------- lights
def spot(name, loc_, target, energy, size_deg, blend=0.6, color="#dfe3ee", radius=0.3):
    L = bpy.data.lights.new(name, 'SPOT'); L.energy = energy; L.spot_size = math.radians(size_deg); L.spot_blend = blend
    L.color = srgb(color)[:3]; L.shadow_soft_size = radius
    o = bpy.data.objects.new(name, L); s.collection.objects.link(o); o.location = loc_
    d = Vector(target) - Vector(loc_); o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return L
# grazing uplight from the low right: it rakes across the face of Bruxelles
KEY = spot("Key", (16, -3.4, 0.4), (-6, -1.2, 9), 60000, 70, 0.7, radius=0.15)
# small grazing light for the close-up on the foot and the first fan
MACRO = spot("Macro", (3.5, -4.0, 3.0), (-0.8, -1.6, 0.9), 600, 40, 0.8, radius=0.05)
# soft light high in front: its reflection draws a gradient on the steel when the camera looks up
SKY = bpy.data.lights.new("Sky", 'AREA'); SKY.shape = 'RECTANGLE'; SKY.size = 14; SKY.size_y = 8; SKY.energy = 0
SKY.color = srgb("#d8def0")[:3]
sko = bpy.data.objects.new("Sky", SKY); s.collection.objects.link(sko)
sko.location = (-2, -12, 30); sko.rotation_euler = (Vector((-2, -1.5, 8)) - Vector(sko.location)).to_track_quat('-Z', 'Y').to_euler()
# cool rim from behind and above, it draws the outline of the bevels
RIM = spot("Rim", (-8, 14, 30), (0, 0, 6), 90000, 40, 0.5, color="#c9d2ff", radius=1.0)
# grazing light on Luxembourg, scaled with its distance
KEYB = spot("KeyB", MB['root'].location + Vector((-40, -12, 30)), MB['root'].location + Vector((10, 0, -5)), 0, 60, 0.7, radius=0.5)
# broad soft light behind the final camera: a sheen on the steel for the end card
SHEEN = bpy.data.lights.new("Sheen", 'AREA'); SHEEN.shape = 'RECTANGLE'; SHEEN.size = 60; SHEEN.size_y = 6
SHEEN.energy = 0; SHEEN.color = srgb("#e8ebf5")[:3]
sho = bpy.data.objects.new("Sheen", SHEEN); s.collection.objects.link(sho)
sho.location = (0, -60, 25); sho.rotation_euler = (Vector((0, 0, 9)) - Vector(sho.location)).to_track_quat('-Z', 'Y').to_euler()

# ---------------------------------------------------------------- camera path
cam = camera(location=(0, 0, 0), lens=50)
cam.data.clip_start = 0.05; cam.data.clip_end = 600
cam.data.dof.use_dof = True
KEYS = [  # frame, position, look-at point, lens, focus distance, f-stop
    (1,   (-2.55, -3.2, 0.45), (-1.4, -1.55, 0.45), 28, 2.0, 2.4),
    (45,  (-2.2, -3.45, 0.6), (-1.1, -1.55, 0.75), 28, 2.05, 2.8),
    (82,  (2.6, -5.6, 0.9), (-3.4, -1.5, 8.5), 20, 5.0, 5.6),
    (116, (0.2, -7.0, 8.5), (-4.4, -1.5, 16.5), 22, 8.0, 8.0),
    (140, (9.0, -14.0, 12.0), (4.0, 60, 12.0), 28, 60, 11),
    (160, (14.0, -22.0, 9.0), (3.0, 110, 12.0), 32, 110, 11),
]
FINAL_LENS, FINAL_SHIFT = 60, 0.0306
def piecewise(f, idx):
    for (fa, *a), (fb, *b) in zip(KEYS, KEYS[1:]):
        if fa <= f <= fb:
            t = (f - fa) / (fb - fa)
            va, vb = a[idx], b[idx]
            if isinstance(va, tuple): return Vector(va).lerp(Vector(vb), t)
            return va + (vb - va) * t
    last = KEYS[-1]; prev = KEYS[-2]
    va, vb = prev[idx + 1], last[idx + 1]
    t = (f - prev[0]) / (last[0] - prev[0])
    if isinstance(va, tuple): return Vector(va).lerp(Vector(vb), t)
    return va + (vb - va) * t
def smoothed(idx, sigma=9.0, f_end=160):
    raw = {f: piecewise(f, idx) for f in range(-40, f_end + 40)}
    for f in range(-40, 1): raw[f] = piecewise(1, idx)
    out = {}
    for f in range(1, f_end + 1):
        acc = None; wsum = 0
        for g in range(f - 27, f + 28):
            wgt = math.exp(-((g - f) / sigma) ** 2 / 2)
            v = raw[g] * wgt
            acc = v if acc is None else acc + v; wsum += wgt
        out[f] = acc / wsum
    return out
def direction(f):
    return (piecewise(f, 1) - piecewise(f, 0)).normalized()
POS = smoothed(0)
TGT_DIR = {}
raw_dir = {f: (piecewise(max(f, 1), 1) - piecewise(max(f, 1), 0)).normalized() for f in range(-40, 200)}
for f in range(1, 161):
    acc = Vector();
    for g in range(f - 27, f + 28):
        acc += raw_dir[g] * math.exp(-((g - f) / 9.0) ** 2 / 2)
    TGT_DIR[f] = acc.normalized()
LENS = smoothed(2); FOCUS = smoothed(3); FSTOP = smoothed(4)

# Pullback: a fast start, then a long deceleration that ends exactly at the impact frame.
def pull_profile():
    n = 400; vel = []
    for i in range(n + 1):
        t = i / n
        vel.append(t / 0.22 if t < 0.22 else ((1 - t) / 0.78) ** 2)
    cum = [0.0]
    for i in range(n): cum.append(cum[-1] + (vel[i] + vel[i + 1]) / 2)
    return [c / cum[-1] for c in cum]
PULL = pull_profile()
def pull(t): return PULL[int(round(clamp(t) * (len(PULL) - 1)))]

def cam_state(f):
    """Position, view direction, lens, focus distance, f-stop, shift for frame f (may be fractional)."""
    f0 = 160
    if f <= f0:
        fi = max(1, min(f0, int(round(f))))
        return POS[fi], TGT_DIR[fi], LENS[fi], FOCUS[fi], FSTOP[fi], 0.0
    t = (f - f0) / (IMPACT - f0)
    e = pull(t)
    if t >= 1:
        e = 1.0
    p = POS[f0].lerp(CAM_END, e)
    d = TGT_DIR[f0].lerp(Vector((0, 1, 0)), smooth(clamp(e * 1.15))).normalized()
    lens = LENS[f0] + (FINAL_LENS - LENS[f0]) * e
    focus = 110.0; fstop = 11 + 53 * e
    shift = FINAL_SHIFT * smooth(e)
    if f > IMPACT:
        lens = FINAL_LENS * (1 + 0.035 * smooth(lin(f, IMPACT, FRAMES)))
    return p, d, lens, focus, fstop, shift

prev = None
for f in range(1, FRAMES + 1):
    p, d, lens, focus, fstop, shift = cam_state(f)
    q = d.to_track_quat('-Z', 'Y')
    e = q.to_euler('XYZ', prev) if prev else q.to_euler('XYZ')
    # impact shake: rotation only, so the alignment of the two machines holds
    if f >= IMPACT:
        amp = math.exp(-(f - IMPACT) / 4.0) * 0.004
        e.x += amp * math.sin(f * 2.9); e.z += amp * math.cos(f * 3.7)
    prev = e.copy()
    cam.location = p; cam.rotation_euler = e
    cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_euler", frame=f)
    cd = cam.data
    cd.lens = lens; cd.shift_y = shift; cd.dof.focus_distance = focus; cd.dof.aperture_fstop = fstop
    for path in ("lens", "shift_y", "dof.focus_distance", "dof.aperture_fstop"):
        cd.keyframe_insert(path, frame=f)

# ---------------------------------------------------------------- fan rotation
def omega(f, start, full, top):
    """Angular speed in radians per frame. The fans stop dead at the impact."""
    if f >= IMPACT: return 0.0
    t = lin(f, start, full)
    return top * (t * t * (1.6 - 0.6 * t))
ANG = {}
for key, start, full, top in (("A", 46, 118, 1.15), ("B", 124, 160, 1.3)):
    a = 0.0; out = {}
    for f in range(1, FRAMES + 1):
        a += omega(f, start, full, top); out[f] = a
    ANG[key] = out
for key, M in (("A", MA), ("B", MB)):
    for i, r in enumerate(M['rotors']):
        off = i * 0.37
        for f in range(1, FRAMES + 1):
            r.rotation_euler.z = -(ANG[key][f] * (1 + 0.03 * i) + off)
            r.keyframe_insert("rotation_euler", index=2, frame=f)

for o in bpy.data.objects:
    for data in (o, o.data):
        ad = getattr(data, "animation_data", None)
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'

# ---------------------------------------------------------------- end card
def cam_text(body, font, size, row, color, spacing=1.0, strength=1.0):
    # The text sits 1.5 units in front of the lens, so the floor never hides it.
    dist = 1.5
    t = text(body, font, size * dist / 10, (0, 0, 0), color, body[:8], spacing=spacing, strength=strength)
    t.parent = cam
    width = dist * 36 / FINAL_LENS; height = width * 9 / 16
    t.location = (0, FINAL_SHIFT * width + (0.5 - row) * height, -dist)
    return t
title = cam_text("Anneraud", "Newsreader-Static.ttf", 0.36, 0.695, TEXT, strength=1.7)
subtitle = cam_text("CINÉMA SOUVERAIN", "JetBrainsMono-Static.ttf", 0.085, 0.775, SUBTLE, spacing=1.9, strength=1.4)

# ---------------------------------------------------------------- compositor
s.use_nodes = True
nt = s.node_tree
for n in list(nt.nodes): nt.nodes.remove(n)
rl = nt.nodes.new('CompositorNodeRLayers')
fog = nt.nodes.new('CompositorNodeGlare'); fog.glare_type = 'FOG_GLOW'; fog.quality = 'HIGH'; fog.threshold = 1.4; fog.size = 8; fog.mix = -0.55
stk = nt.nodes.new('CompositorNodeGlare'); stk.glare_type = 'STREAKS'; stk.quality = 'HIGH'; stk.threshold = 25.0
stk.streaks = 2; stk.angle_offset = 0.0; stk.fade = 0.93; stk.mix = -0.6
nt.links.new(rl.outputs['Image'], fog.inputs['Image'])
nt.links.new(fog.outputs['Image'], stk.inputs['Image'])
# haze: far things fade toward the background colour
haze = nt.nodes.new('CompositorNodeMixRGB'); haze.blend_type = 'MIX'
haze.inputs[2].default_value = (0.0045, 0.0047, 0.0062, 1)
hz_amt = nt.nodes.new('CompositorNodeMath'); hz_amt.operation = 'MULTIPLY'; hz_amt.inputs[1].default_value = 0.75
nt.links.new(rl.outputs['Mist'], hz_amt.inputs[0]); nt.links.new(hz_amt.outputs[0], haze.inputs[0])
nt.links.new(stk.outputs['Image'], haze.inputs[1])
expo = nt.nodes.new('CompositorNodeExposure')
nt.links.new(haze.outputs['Image'], expo.inputs['Image'])
# vignette
ell = nt.nodes.new('CompositorNodeEllipseMask'); ell.width = 1.05; ell.height = 0.95
blur = nt.nodes.new('CompositorNodeBlur'); blur.filter_type = 'FAST_GAUSS'; blur.size_x = 300; blur.size_y = 300
nt.links.new(ell.outputs['Mask'], blur.inputs['Image'])
vmap = nt.nodes.new('CompositorNodeMapRange'); vmap.inputs['To Min'].default_value = 0.55; vmap.inputs['To Max'].default_value = 1.0
nt.links.new(blur.outputs['Image'], vmap.inputs['Value'])
vig = nt.nodes.new('CompositorNodeMixRGB'); vig.blend_type = 'MULTIPLY'; vig.inputs[0].default_value = 1.0
nt.links.new(expo.outputs['Image'], vig.inputs[1]); nt.links.new(vmap.outputs['Value'], vig.inputs[2])
comp = nt.nodes.new('CompositorNodeComposite')
nt.links.new(vig.outputs['Image'], comp.inputs['Image'])

# ---------------------------------------------------------------- animation of lights and materials
def setv(nodes, name, v): nodes[name].outputs[0].default_value = v
def pulse(f, at, rise, fall):
    if f < at: return math.exp(-((at - f) / rise) ** 2)
    return math.exp(-(f - at) / fall)

def update(f):
    # 0 - 1.5 s: the power LED of Bruxelles lights (relay click at frame 14)
    on = smooth(lin(f, 14, 17))
    MA['power'].inputs['Strength'].default_value = 80 * on
    MA['power_light'].energy = 6 * on * (1 - smooth(lin(f, 90, 120)))
    MACRO.energy = 600 * smooth(lin(f, 2, 30)) * (1 - smooth(lin(f, 70, 100)))
    KEY.energy = 60000 * smooth(lin(f, 30, 75))
    SKY.energy = 6000 * smooth(lin(f, 40, 80)) * (1 - smooth(lin(f, IMPACT - 4, IMPACT)))
    RIM.energy = 90000 * smooth(lin(f, 60, 110))
    # spin-up: hub rings and the LED cascade of Bruxelles
    MA['ring'].inputs['Strength'].default_value = 6 * smooth(lin(f, 50, 90))
    setv(ledA_nodes, 'progress', 1.1 * smooth(lin(f, 58, 116)))
    setv(ledA_nodes, 'time', f * 0.9)
    gainA = 18 * (1 - 0.6 * smooth(lin(f, IMPACT, IMPACT + 12)))
    setv(ledA_nodes, 'gain', gainA)
    # 4 - 5.5 s: Luxembourg answers
    MB['power'].inputs['Strength'].default_value = 60 * smooth(lin(f, 120, 123))
    MB['power_light'].energy = 0
    KEYB.energy = 900000 * smooth(lin(f, 118, 150))
    MB['ring'].inputs['Strength'].default_value = 8 * smooth(lin(f, 126, 150))
    setv(ledB_nodes, 'progress', 1.1 * smooth(lin(f, 124, 152)))
    setv(ledB_nodes, 'time', f * 1.1)
    setv(ledB_nodes, 'gain', 25 * (1 - 0.6 * smooth(lin(f, IMPACT, IMPACT + 12))))
    # the thread of light: it leaves Bruxelles at frame 140 and reaches Luxembourg at frame 156
    tr = in_out_cubic(lin(f, 140, 156))
    thread.data.bevel_factor_end = tr
    thread_em.inputs['Strength'].default_value = 60 * smooth(lin(f, 140, 143)) * (1 - smooth(lin(f, IMPACT, IMPACT + 6)))
    head.location = P1.lerp(P2, tr)
    head.rotation_euler = (-cam_state(f)[1]).to_track_quat('Z', 'Y').to_euler()
    head_gain.outputs[0].default_value = 400 * smooth(lin(f, 140, 143)) * (1 - smooth(lin(f, 156, 166)))
    # impact
    pk = pulse(f, IMPACT, 1.2, 5.0) if f >= IMPACT - 3 else 0.0
    flash_gain.outputs[0].default_value = 40 * pk
    streak_gain.outputs[0].default_value = 40 * pk
    flash_light.energy = 25000 * pk
    expo.inputs['Exposure'].default_value = 0.35 * pk
    # end card: the turned A glows indigo, steel sheen on the first A
    after = smooth(lin(f, IMPACT, IMPACT + 18))
    glowB_face.outputs[0].default_value = 2.2 * after
    glowB_edge.outputs[0].default_value = 8.0 * after
    glowA_edge.outputs[0].default_value = 1.0 * after
    SHEEN.energy = 40000 * after
    title.color = (1, 1, 1, out_cubic(lin(f, IMPACT + 4, IMPACT + 18)))
    subtitle.color = (1, 1, 1, out_cubic(lin(f, IMPACT + 8, IMPACT + 22)))

frames = [int(x) for x in os.environ.get("STILLS", "").split(",") if x]
run(update, os.path.join(BUILD, "renders", "E"), frames or None)
