"""Shared helpers for the three intro concepts."""
import bpy, bmesh, math, os
from mathutils import Vector

# Repository root. Generated files go to build/, which git ignores.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build")
FONTS = os.path.join(ROOT, "fonts")
FPS = 30

def srgb(h, a=1.0):
    h = h.lstrip('#')
    c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    lin = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return (*lin, a)

BG = "#1b1b20"; SURFACE = "#26262d"; INDIGO = "#a1b1ff"; INDIGO_DEEP = "#334fb8"
TEXT = "#e3e4ea"; SUBTLE = "#9a9aa6"; PURPLE = "#AA5CC3"; BLUE = "#00A4DC"

# Easing
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def lin(f, f0, f1): return clamp((f - f0) / (f1 - f0)) if f1 != f0 else float(f >= f1)
def smooth(t): t = clamp(t); return t * t * (3 - 2 * t)
def out_cubic(t): t = clamp(t); return 1 - (1 - t) ** 3
def in_cubic(t): t = clamp(t); return t ** 3
def in_out_cubic(t):
    t = clamp(t); return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2
def spring(t, damping=6.0, freq=2.2):
    """0 -> 1 with a damped overshoot, like the site's --ease-spring."""
    t = clamp(t)
    if t >= 1: return 1.0
    return 1 - math.exp(-damping * t) * math.cos(freq * 2 * math.pi * t)

def reset_scene(frames, engine='BLENDER_EEVEE_NEXT', view='Standard', samples=32):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = engine
    s.render.resolution_x, s.render.resolution_y = 1920, 1080
    s.render.resolution_percentage = 100
    s.render.fps = FPS
    s.frame_start, s.frame_end = 1, frames
    s.view_settings.view_transform = view
    s.view_settings.look = 'None'
    s.render.image_settings.file_format = 'PNG'
    s.render.image_settings.color_mode = 'RGB'
    s.render.image_settings.compression = 15
    s.eevee.taa_render_samples = samples
    w = bpy.data.worlds.new("World"); s.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = srgb(BG)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    return s

def camera(location=(0, 0, 40), rotation=(0, 0, 0), lens=45, ortho=None):
    cd = bpy.data.cameras.new("Camera")
    cd.lens = lens; cd.sensor_width = 36; cd.clip_end = 500
    if ortho: cd.type = 'ORTHO'; cd.ortho_scale = ortho
    c = bpy.data.objects.new("Camera", cd)
    bpy.context.collection.objects.link(c)
    c.location = location; c.rotation_euler = rotation
    bpy.context.scene.camera = c
    return c

def glare(threshold=0.8, size=7, mix=0.0, strength=1.0, kind='BLOOM'):
    s = bpy.context.scene
    s.use_nodes = True
    t = s.node_tree
    for n in list(t.nodes): t.nodes.remove(n)
    rl = t.nodes.new('CompositorNodeRLayers')
    g = t.nodes.new('CompositorNodeGlare')
    g.glare_type = kind; g.quality = 'HIGH'; g.threshold = threshold; g.mix = mix; g.size = size
    if hasattr(g, "strength"): g.strength = strength
    comp = t.nodes.new('CompositorNodeComposite')
    t.links.new(rl.outputs['Image'], g.inputs['Image'])
    t.links.new(g.outputs['Image'], comp.inputs['Image'])
    return g

def emission_material(name, color, strength=1.0, use_object_alpha=True, use_object_color=False):
    """Unlit material. Object alpha (obj.color[3]) fades it; object colour can tint it."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.surface_render_method = 'BLENDED'
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = srgb(color)
    em.inputs['Strength'].default_value = strength
    info = nt.nodes.new('ShaderNodeObjectInfo')
    if use_object_color:
        nt.links.new(info.outputs['Color'], em.inputs['Color'])
    if use_object_alpha:
        tr = nt.nodes.new('ShaderNodeBsdfTransparent')
        mix = nt.nodes.new('ShaderNodeMixShader')
        nt.links.new(info.outputs['Alpha'], mix.inputs['Fac'])
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs['Surface'])
    else:
        nt.links.new(em.outputs[0], out.inputs['Surface'])
    return m, em

MONOGRAM_SVG = '''<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg">
<path d="M25.43 15.44L38.37 45.73L42.12 47.17L42.12 48.56L25.74 48.56L25.74 47.17L29.79 45.81L24.77 33.67L15.65 33.67L10.9 45.81L14.73 47.17L14.73 48.56L3.2 48.56L3.2 47.17L6.98 45.81L19.41 15.44L25.43 15.44ZM16.96 30.33L23.39 30.33L20.09 22.31L16.96 30.33Z"/>
<path d="M38.57 48.56L25.63 18.27L21.88 16.83L21.88 15.44L38.26 15.44L38.26 16.83L34.21 18.19L39.23 30.33L48.35 30.33L53.1 18.19L49.27 16.83L49.27 15.44L60.8 15.44L60.8 16.83L57.02 18.19L44.59 48.56L38.57 48.56ZM47.04 33.67L40.61 33.67L43.91 41.69L47.04 33.67Z"/>
</svg>'''

def import_monogram(width, center=(0, 0, 0)):
    """Imports the favicon monogram. Returns (first_a, turned_a) curve objects.
    The turned A has its origin at its own centre, so rotating it by pi shows an upright A."""
    import addon_utils
    addon_utils.enable("io_curve_svg")
    os.makedirs(BUILD, exist_ok=True)
    p = os.path.join(BUILD, "monogram.svg")
    with open(p, "w") as f: f.write(MONOGRAM_SVG)
    before = set(bpy.data.objects)
    bpy.ops.import_curve.svg(filepath=p)
    objs = [o for o in bpy.data.objects if o not in before]
    # global bbox
    def bbox(o):
        pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
        return (min(p.x for p in pts), max(p.x for p in pts), min(p.y for p in pts), max(p.y for p in pts))
    bbs = [bbox(o) for o in objs]
    x0 = min(b[0] for b in bbs); x1 = max(b[1] for b in bbs)
    y0 = min(b[2] for b in bbs); y1 = max(b[3] for b in bbs)
    k = width / (x1 - x0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    objs.sort(key=lambda o: bbox(o)[0])
    result = []
    for o in objs:
        # bake transform into points: shift so the whole monogram is centred, scaled to width
        o.data.dimensions = '2D'; o.data.fill_mode = 'BOTH'
        o.data.materials.clear()
        for sp in o.data.splines:
            for bp in sp.bezier_points:
                for attr in ('co', 'handle_left', 'handle_right'):
                    v = o.matrix_world @ getattr(bp, attr)
                    setattr(bp, attr, Vector(((v.x - cx) * k, (v.y - cy) * k, 0)))
            for pp in sp.points:
                v = o.matrix_world @ pp.co.xyz
                pp.co = (( v.x - cx) * k, (v.y - cy) * k, 0, 1)
        o.matrix_world = __import__('mathutils').Matrix.Identity(4)
        for c in o.users_collection: c.objects.unlink(o)
        bpy.context.scene.collection.objects.link(o)
        result.append(o)
    a, t = result
    # origin of each A at its own bbox centre
    for o in (a, t):
        pts = [bp.co for sp in o.data.splines for bp in sp.bezier_points] + [p.co.xyz for sp in o.data.splines for p in sp.points]
        oc = Vector(((min(p.x for p in pts) + max(p.x for p in pts)) / 2, (min(p.y for p in pts) + max(p.y for p in pts)) / 2, 0))
        for sp in o.data.splines:
            for bp in sp.bezier_points:
                bp.co -= oc; bp.handle_left -= oc; bp.handle_right -= oc
            for pp in sp.points:
                pp.co = (pp.co.x - oc.x, pp.co.y - oc.y, 0, 1)
        o.location = oc + Vector(center)
    for c in list(bpy.data.collections):
        if not c.objects: bpy.data.collections.remove(c)
    return a, t

def text(body, font_file, size, location, color, name="Text", spacing=1.0, align='CENTER', strength=1.0):
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body
    cu.font = bpy.data.fonts.load(os.path.join(FONTS, font_file), check_existing=True)
    cu.size = size; cu.align_x = align; cu.align_y = 'CENTER'
    cu.space_character = spacing
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    o.location = location
    m, _ = emission_material(name + "Mat", color, strength)
    cu.materials.append(m)
    o.color = (1, 1, 1, 0)
    return o

def jellyfish(name, size=1.0, n_tentacles=10, tentacle_len=3.2, glow=3.0, top=PURPLE, bottom=BLUE):
    """Glowing jellyfish: a translucent bell with rim glow, an inner core and wavy tentacles.
    Returns a dict with the root empty and the parts animated by animate_jellyfish."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    # bell
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=1.0)
    for v in [v for v in bm.verts if v.co.z < -0.12]: bm.verts.remove(v)
    for v in bm.verts:
        # slightly flared, scalloped rim
        r = math.hypot(v.co.x, v.co.y); ang = math.atan2(v.co.y, v.co.x)
        if v.co.z < 0.15:
            k = 1 + 0.06 * (0.15 - v.co.z) / 0.27
            v.co.x *= k; v.co.y *= k
            v.co.z += 0.03 * math.cos(ang * 12) * (0.15 - v.co.z) / 0.27
        v.co.z *= 0.8
    me = bpy.data.meshes.new(name + "Bell"); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    bell = bpy.data.objects.new(name + "Bell", me)
    bpy.context.scene.collection.objects.link(bell); bell.parent = root

    m = bpy.data.materials.new(name + "Mat"); m.use_nodes = True
    m.surface_render_method = 'BLENDED'; m.use_backface_culling = False
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    geo = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(geo.outputs['Object'], sep.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = -0.1; mr.inputs['From Max'].default_value = 0.8
    nt.links.new(sep.outputs['Z'], mr.inputs['Value']); nt.links.new(mr.outputs['Result'], ramp.inputs['Fac'])
    ramp.color_ramp.elements[0].color = srgb(bottom); ramp.color_ramp.elements[1].color = srgb(top)
    lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.35
    fr = nt.nodes.new('ShaderNodeMapRange'); fr.inputs['From Min'].default_value = 0.0; fr.inputs['From Max'].default_value = 1.0
    fr.inputs['To Min'].default_value = 0.18; fr.inputs['To Max'].default_value = 1.0
    nt.links.new(lw.outputs['Facing'], fr.inputs['Value'])
    em = nt.nodes.new('ShaderNodeEmission'); nt.links.new(ramp.outputs['Color'], em.inputs['Color'])
    info = nt.nodes.new('ShaderNodeObjectInfo')
    strength = nt.nodes.new('ShaderNodeMath'); strength.operation = 'MULTIPLY'
    strength.inputs[1].default_value = glow
    nt.links.new(info.outputs['Alpha'], strength.inputs[0])  # obj alpha drives brightness
    nt.links.new(strength.outputs[0], em.inputs['Strength'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    mix = nt.nodes.new('ShaderNodeMixShader')
    alpha = nt.nodes.new('ShaderNodeMath'); alpha.operation = 'MULTIPLY'
    nt.links.new(fr.outputs['Result'], alpha.inputs[0]); nt.links.new(info.outputs['Alpha'], alpha.inputs[1])
    nt.links.new(alpha.outputs[0], mix.inputs['Fac'])
    nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    me.materials.append(m)

    # inner core: small bright blob
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=0.45)
    me2 = bpy.data.meshes.new(name + "Core"); bm.to_mesh(me2); bm.free()
    for p in me2.polygons: p.use_smooth = True
    core = bpy.data.objects.new(name + "Core", me2); core.parent = root
    bpy.context.scene.collection.objects.link(core)
    core.location = (0, 0, 0.18); core.scale = (1, 1, 0.55)
    me2.materials.append(m)

    # tentacles as poly curves
    tents = []
    tm = bpy.data.materials.new(name + "TentMat"); tm.use_nodes = True; tm.surface_render_method = 'BLENDED'
    nt = tm.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = srgb(bottom)
    info = nt.nodes.new('ShaderNodeObjectInfo')
    sm = nt.nodes.new('ShaderNodeMath'); sm.operation = 'MULTIPLY'; sm.inputs[1].default_value = glow * 0.8
    nt.links.new(info.outputs['Alpha'], sm.inputs[0]); nt.links.new(sm.outputs[0], em.inputs['Strength'])
    # fade along length using curve "Generated" coordinate? use spline param via Attribute is not available; use object Z
    tc = nt.nodes.new('ShaderNodeTexCoord'); sx = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sx.inputs[0])
    fade = nt.nodes.new('ShaderNodeMapRange'); fade.inputs['From Min'].default_value = -tentacle_len
    fade.inputs['From Max'].default_value = 0.0; fade.inputs['To Min'].default_value = 0.0; fade.inputs['To Max'].default_value = 0.9
    nt.links.new(sx.outputs['Z'], fade.inputs['Value'])
    fa = nt.nodes.new('ShaderNodeMath'); fa.operation = 'MULTIPLY'
    nt.links.new(fade.outputs['Result'], fa.inputs[0]); nt.links.new(info.outputs['Alpha'], fa.inputs[1])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent'); mix = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(fa.outputs[0], mix.inputs['Fac']); nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], out.inputs['Surface'])
    import random
    rnd = random.Random(hash(name) & 0xffff)
    NPTS = 16
    for i in range(n_tentacles):
        ang = 2 * math.pi * i / n_tentacles + rnd.uniform(-0.15, 0.15)
        rad = rnd.uniform(0.35, 0.9)
        cu = bpy.data.curves.new(f"{name}Tent{i}", 'CURVE'); cu.dimensions = '3D'
        cu.bevel_depth = rnd.uniform(0.012, 0.028); cu.bevel_resolution = 2
        sp = cu.splines.new('POLY'); sp.points.add(NPTS - 1)
        cu.materials.append(tm)
        ob = bpy.data.objects.new(f"{name}Tent{i}", cu); ob.parent = root
        bpy.context.scene.collection.objects.link(ob)
        length = tentacle_len * rnd.uniform(0.6, 1.05)
        tents.append(dict(obj=ob, ang=ang, rad=rad, len=length, phase=rnd.uniform(0, 6.28), amp=rnd.uniform(0.08, 0.2)))
    root.scale = (size, size, size)
    return dict(root=root, bell=bell, core=core, tents=tents, npts=NPTS, parts=[bell, core] + [t['obj'] for t in tents])

def animate_jellyfish(j, frame, alpha=1.0, period=34, offset=0.0, vel=(0, 0, 0)):
    """Pulse the bell and wave the tentacles. Local frame: bell axis is +Z (opening toward -Z)."""
    ph = 2 * math.pi * (frame / period + offset)
    c = 0.5 + 0.5 * math.sin(ph)           # contraction 0..1
    j['bell'].scale = (1 - 0.12 * c, 1 - 0.12 * c, 1 + 0.10 * c)
    rim = 0.95 * (1 - 0.12 * c)
    for o in j['parts']: o.color = (1, 1, 1, alpha)
    for t in j['tents']:
        sp = t['obj'].data.splines[0]
        n = j['npts']
        bx = math.cos(t['ang']) * rim * t['rad']; by = math.sin(t['ang']) * rim * t['rad']
        for k in range(n):
            s = k / (n - 1)
            w = t['amp'] * s * math.sin(ph * 0.9 - s * 5.0 + t['phase'])
            w2 = t['amp'] * s * math.cos(ph * 0.7 - s * 4.0 + t['phase'] * 1.3)
            # trailing: tentacles bend opposite to motion
            tx = -vel[0] * s * s * 6; ty = -vel[1] * s * s * 6
            z = -0.05 - s * t['len'] * (1 - 0.08 * c)
            sp.points[k].co = (bx * (1 - 0.3 * s) + w + tx, by * (1 - 0.3 * s) + w2 + ty, z, 1)

def run(update, out_dir, frames=None):
    """Registers the per-frame update and renders the animation to PNG frames."""
    s = bpy.context.scene
    os.makedirs(out_dir, exist_ok=True)
    def handler(scene, depsgraph=None):
        update(scene.frame_current)
    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(handler)
    s.render.filepath = os.path.join(out_dir, "")
    if frames:
        for f in frames:
            s.frame_set(f); update(f)
            s.render.filepath = os.path.join(out_dir, f"still_{f:04d}.png")
            bpy.ops.render.render(write_still=True)
    else:
        bpy.ops.render.render(animation=True)
