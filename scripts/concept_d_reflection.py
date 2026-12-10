"""Concept D: "Le Reflet souverain". 8.5 s at 30 fps.

A steel A stands on a black water mirror. Its reflection glows indigo, comes out of the water,
turns half a revolution and locks against the steel A: the reflection is the turned A of the monogram.

The water is not a ray-traced mirror. Mirrored copies of the objects sit under a dark, semi-transparent
water surface. This gives full control of the reflection and keeps the render time low.
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector, Euler
from lib import *

FRAMES = 255
IMPACT = 165
s = reset_scene(FRAMES, view='AgX', samples=32)
s.view_settings.look = 'AgX - Punchy'
# Ray tracing is off: the steel reflects the world environment only, which is much faster.
s.eevee.use_raytracing = False
s.eevee.shadow_pool_size = '1024'

# ---------------------------------------------------------------- world
# Camera rays see black. Reflections see a soft studio environment with a bright horizontal band,
# so the steel has something to reflect.
w = s.world; nt = w.node_tree; nt.nodes.clear()
out = nt.nodes.new('ShaderNodeOutputWorld')
lp = nt.nodes.new('ShaderNodeLightPath')
tc = nt.nodes.new('ShaderNodeTexCoord')
sep = nt.nodes.new('ShaderNodeSeparateXYZ')
nt.links.new(tc.outputs['Generated'], sep.inputs[0])
band = nt.nodes.new('ShaderNodeMapRange')
# Generated z goes from -1 (down) to 1 (up): a band just above the horizon.
band.inputs['From Min'].default_value = 0.0; band.inputs['From Max'].default_value = 0.35
band.inputs['To Min'].default_value = 0.55; band.inputs['To Max'].default_value = 0.0
nt.links.new(sep.outputs['Z'], band.inputs['Value'])
env = nt.nodes.new('ShaderNodeBackground')
env.inputs['Color'].default_value = srgb("#6d7489")
nt.links.new(band.outputs[0], env.inputs['Strength'])
black = nt.nodes.new('ShaderNodeBackground')
black.inputs['Color'].default_value = (0, 0, 0, 1)
mixw = nt.nodes.new('ShaderNodeMixShader')
nt.links.new(lp.outputs['Is Camera Ray'], mixw.inputs['Fac'])
nt.links.new(env.outputs[0], mixw.inputs[1])
nt.links.new(black.outputs[0], mixw.inputs[2])
nt.links.new(mixw.outputs[0], out.inputs['Surface'])

# ---------------------------------------------------------------- compositor
# Soft bloom for the edges. The anamorphic streak reads the emission pass only, so the glints
# of the lights on the water do not make streaks: only the impact flash does.
s.view_layers[0].use_pass_emit = True
s.use_nodes = True
ct = s.node_tree
for n in list(ct.nodes): ct.nodes.remove(n)
rl = ct.nodes.new('CompositorNodeRLayers')
bloom = ct.nodes.new('CompositorNodeGlare')
bloom.glare_type = 'FOG_GLOW'; bloom.quality = 'MEDIUM'; bloom.threshold = 1.2; bloom.size = 8; bloom.mix = -0.75
streak = ct.nodes.new('CompositorNodeGlare')
streak.glare_type = 'STREAKS'; streak.quality = 'MEDIUM'; streak.streaks = 2; streak.angle_offset = 0.0
streak.threshold = 5.0; streak.fade = 0.985; streak.mix = 1.0
add = ct.nodes.new('CompositorNodeMixRGB'); add.blend_type = 'ADD'; add.inputs[0].default_value = 1.0
comp = ct.nodes.new('CompositorNodeComposite')
ct.links.new(rl.outputs['Image'], bloom.inputs['Image'])
ct.links.new(rl.outputs['Emit'], streak.inputs['Image'])
ct.links.new(bloom.outputs['Image'], add.inputs[1])
ct.links.new(streak.outputs['Image'], add.inputs[2])
ct.links.new(add.outputs[0], comp.inputs['Image'])

# ---------------------------------------------------------------- materials
def steel_material(name):
    """Brushed steel: metallic, with a roughness that varies along stretched noise lines."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    n = m.node_tree.nodes; l = m.node_tree.links
    b = n["Principled BSDF"]
    b.inputs['Base Color'].default_value = srgb("#c9cdd6")
    b.inputs['Metallic'].default_value = 1.0
    tcm = n.new('ShaderNodeTexCoord')
    mp = n.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.0, 1.0, 90.0)
    nz = n.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 4.0; nz.inputs['Detail'].default_value = 6.0
    rr = n.new('ShaderNodeMapRange')
    rr.inputs['To Min'].default_value = 0.16; rr.inputs['To Max'].default_value = 0.34
    l.new(tcm.outputs['Object'], mp.inputs['Vector']); l.new(mp.outputs[0], nz.inputs['Vector'])
    l.new(nz.outputs['Fac'], rr.inputs['Value']); l.new(rr.outputs[0], b.inputs['Roughness'])
    return m

def reflection_material(name):
    """Steel that turns into glowing indigo metal. Object colour red channel = glow amount."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    n = m.node_tree.nodes; l = m.node_tree.links
    b = n["Principled BSDF"]
    b.inputs['Metallic'].default_value = 1.0
    b.inputs['Roughness'].default_value = 0.22
    info = n.new('ShaderNodeObjectInfo')
    sp = n.new('ShaderNodeSeparateColor')
    l.new(info.outputs['Color'], sp.inputs[0])
    mix = n.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    mix.inputs['A'].default_value = srgb("#c9cdd6"); mix.inputs['B'].default_value = srgb("#6f82e8")
    l.new(sp.outputs['Red'], mix.inputs['Factor'])
    l.new(mix.outputs['Result'], b.inputs['Base Color'])
    b.inputs['Emission Color'].default_value = srgb(INDIGO)
    gain = n.new('ShaderNodeMath'); gain.operation = 'MULTIPLY'; gain.inputs[1].default_value = 0.6
    # green channel = emission strength
    l.new(sp.outputs['Green'], gain.inputs[0])
    l.new(gain.outputs[0], b.inputs['Emission Strength'])
    return m

STEEL = steel_material("Steel")
GLOW = reflection_material("Reflection")

# ---------------------------------------------------------------- monogram
W = 10.0
a1, a2 = import_monogram(W)
H = (48.56 - 15.44) / (60.8 - 3.2) * W          # height of one A
for o in (a1, a2):
    o.data.extrude = 0.32
    o.data.bevel_depth = 0.035; o.data.bevel_resolution = 2
    o.data.resolution_u = 12
a1.data.materials.append(STEEL)
a2.data.materials.append(GLOW)
A1_LOC = a1.location.copy(); A2_LOC = a2.location.copy()

# The curves lie in the XY plane. The parent stands them up: local y becomes world z.
mono = bpy.data.objects.new("Monogram", None); s.collection.objects.link(mono)
mono.rotation_euler = (math.pi / 2, 0, 0); mono.location = (0, 0, H / 2)
for o in (a1, a2): o.parent = mono

# Mirror world: the same tree, flipped across the water plane (z = 0).
mirror = bpy.data.objects.new("MonogramMirror", None); s.collection.objects.link(mirror)
mirror.rotation_euler = (math.pi / 2, 0, 0); mirror.location = (0, 0, -H / 2); mirror.scale = (1, -1, 1)
a1r = bpy.data.objects.new("A1Mirror", a1.data); s.collection.objects.link(a1r)
a1r.parent = mirror; a1r.location = A1_LOC
a2r = bpy.data.objects.new("A2Mirror", a2.data); s.collection.objects.link(a2r)
a2r.parent = mirror

# Start pose of the turned A: exactly the reflection of A1 (rotated half a turn around the vertical axis).
WATER_Y = -H / 2                                  # water level in the local space of the parent
START = Vector((A1_LOC.x, 2 * WATER_Y - A1_LOC.y, 0))

# ---------------------------------------------------------------- water
bpy.ops.mesh.primitive_plane_add(size=600, location=(0, 0, 0))
water = bpy.context.object; water.name = "Water"
wm = bpy.data.materials.new("Water"); wm.use_nodes = True; wm.surface_render_method = 'BLENDED'
n = wm.node_tree.nodes; l = wm.node_tree.links
wb = n["Principled BSDF"]
wb.inputs['Base Color'].default_value = srgb("#020204")
wb.inputs['Specular IOR Level'].default_value = 0.1
wb.inputs['Roughness'].default_value = 0.06
wb.inputs['IOR'].default_value = 1.33
wb.inputs['Alpha'].default_value = 0.7
wtc = n.new('ShaderNodeTexCoord')
wn = n.new('ShaderNodeTexNoise'); wn.noise_dimensions = '4D'; wn.inputs['Scale'].default_value = 0.35; wn.inputs['Detail'].default_value = 3.0
wmp = n.new('ShaderNodeMapping'); wmp.inputs['Scale'].default_value = (1.0, 3.0, 1.0)
l.new(wtc.outputs['Object'], wmp.inputs['Vector']); l.new(wmp.outputs[0], wn.inputs['Vector'])
bump = n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.12; bump.inputs['Distance'].default_value = 0.4
l.new(wn.outputs['Fac'], bump.inputs['Height']); l.new(bump.outputs[0], wb.inputs['Normal'])
water.data.materials.append(wm)
water.visible_shadow = False
WATER_TIME = wn.inputs['W']
WATER_ALPHA = wb.inputs['Alpha']
WATER_BUMP = bump.inputs['Strength']

# ---------------------------------------------------------------- backdrop
# A far horizon glow behind the monogram, symmetric across the water, so the silhouette reads.
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 140, 0), rotation=(math.pi / 2, 0, 0))
sky = bpy.context.object; sky.name = "Horizon"; sky.scale = (600, 120, 1)
sm = bpy.data.materials.new("Horizon"); sm.use_nodes = True
n = sm.node_tree.nodes; l = sm.node_tree.links; n.clear()
so = n.new('ShaderNodeOutputMaterial'); se = n.new('ShaderNodeEmission')
se.inputs['Color'].default_value = srgb("#3a4270")
stc = n.new('ShaderNodeTexCoord'); ssep = n.new('ShaderNodeSeparateXYZ')
l.new(stc.outputs['Generated'], ssep.inputs[0])
# Generated y goes from 0 to 1 across the plane height; the horizon is at 0.5.
d = n.new('ShaderNodeMath'); d.operation = 'SUBTRACT'; d.inputs[1].default_value = 0.5
a = n.new('ShaderNodeMath'); a.operation = 'ABSOLUTE'
e = n.new('ShaderNodeMath'); e.operation = 'MULTIPLY'; e.inputs[1].default_value = -60.0
x = n.new('ShaderNodeMath'); x.operation = 'EXPONENT'
k = n.new('ShaderNodeMath'); k.operation = 'MULTIPLY'; k.inputs[1].default_value = 0.0
l.new(ssep.outputs['Y'], d.inputs[0]); l.new(d.outputs[0], a.inputs[0]); l.new(a.outputs[0], e.inputs[0])
l.new(e.outputs[0], x.inputs[0]); l.new(x.outputs[0], k.inputs[0]); l.new(k.outputs[0], se.inputs['Strength'])
l.new(se.outputs[0], so.inputs['Surface'])
sky.data.materials.append(sm)
SKY_GAIN = k.inputs[1]

# ---------------------------------------------------------------- lights
def area(name, loc, rot, size, power, color="#ffffff", shape='RECTANGLE', size_y=None):
    ld = bpy.data.lights.new(name, 'AREA'); ld.shape = shape; ld.size = size
    if size_y: ld.size_y = size_y
    ld.energy = power; ld.color = srgb(color)[:3]
    o = bpy.data.objects.new(name, ld); s.collection.objects.link(o)
    o.location = loc; o.rotation_euler = rot
    return o

def aim(o, target):
    o.rotation_euler = (Vector(target) - o.location).to_track_quat('-Z', 'Y').to_euler()

key = area("Key", (14, -4, 1.2), (0, 0, 0), 1.0, 2500, "#dfe6ff", size_y=10.0)
key.data.specular_factor = 0.6
rim = area("Rim", (-6, 14, 6), (0, 0, 0), 6.0, 3000, "#c4ccff")
top = area("Top", (0, -2, 16), (0, 0, 0), 4.0, 400, "#ffffff")
for o in (rim, top): aim(o, (A1_LOC.x, 0, H / 2))
# Bright point at the joint for the impact flash.
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.06, location=(0, -0.45, H * 0.52))
flash = bpy.context.object; flash.name = "Flash"
flash_mat, FLASH_EM = emission_material("Flash", "#e8ecff", 0.0, use_object_alpha=False)
# Blended surfaces are not written to the render passes: the flash must be opaque to reach the emission pass.
flash_mat.surface_render_method = 'DITHERED'
flash.data.materials.append(flash_mat)
flash_light = bpy.data.lights.new("FlashLight", 'POINT'); flash_light.energy = 0; flash_light.use_shadow = False; flash_light.color = srgb(INDIGO)[:3]
fl = bpy.data.objects.new("FlashLight", flash_light); s.collection.objects.link(fl); fl.location = (0, -1.2, H * 0.52)

# ---------------------------------------------------------------- camera and titles
cam = camera(lens=28)
cam.data.clip_start = 0.05
title = text("Anneraud", "Newsreader-Static.ttf", 0.62, (0, -2.05, -10), TEXT, "Title", strength=2.6)
sub = text("CINÉMA SOUVERAIN", "JetBrainsMono-Static.ttf", 0.2, (0, -2.75, -10), SUBTLE, "Subtitle", spacing=1.9, strength=3.0)
for o in (title, sub): o.parent = cam

def camera_pose(f):
    """Glide low over the water towards A1, rise in an arc, then settle in front of the whole monogram."""
    t_glide = in_out_cubic(lin(f, 1, 110))
    t_arc = in_out_cubic(lin(f, 70, 175))
    t_end = out_cubic(lin(f, 165, 255))
    # low glide
    p_start = Vector((A1_LOC.x - 9.0, -30.0, 0.35))
    p_glide = Vector((A1_LOC.x - 4.5, -15.0, 0.55))
    p_arc = Vector((1.5, -18.5, 4.2))
    p_final = Vector((0.0, -25.0, 2.6))
    p = p_start.lerp(p_glide, t_glide)
    # the arc: rise and swing, the side offset follows a sine so the path curves
    arc = p.lerp(p_arc, t_arc) + Vector((0, 0, 2.2 * math.sin(math.pi * t_arc)))
    p = arc.lerp(p_final, t_end)
    look_a1 = Vector((A1_LOC.x, 0, H * 0.62))
    look_mono = Vector((0, 0, H * 0.18))
    look = look_a1.lerp(look_mono, in_out_cubic(lin(f, 95, 190)))
    return p, look

# ---------------------------------------------------------------- animation
def update(f):
    p, look = camera_pose(f)
    cam.location = p
    cam.rotation_euler = (look - p).to_track_quat('-Z', 'Y').to_euler()

    WATER_TIME.default_value = f * 0.012
    # The water gets darker for the end card, so the reflection stays under the titles.
    WATER_ALPHA.default_value = 0.7 + 0.18 * smooth(lin(f, 175, 215))
    # The surface trembles when the reflection breaks out of it.
    WATER_BUMP.default_value = 0.12 + 0.25 * math.exp(-((f - 150) / 14) ** 2)
    SKY_GAIN.default_value = 1.4 * smooth(lin(f, 1, 40)) + 0.5 * math.exp(-((f - IMPACT) / 10) ** 2)

    # The key light sweeps across the faces during the arc: it starts behind and ends at the side.
    sweep = in_out_cubic(lin(f, 40, 150))
    ang = math.radians(150 - 115 * sweep)
    key.location = (math.cos(ang) * 16 + A1_LOC.x, math.sin(ang) * 16, 1.2 + 3.0 * sweep)
    aim(key, (A1_LOC.x, 0, H * 0.5))
    # The key light dims for the end card, so its glint on the water does not compete with the titles.
    key.data.energy = 2500 * smooth(lin(f, 20, 60)) * (1 - 0.65 * smooth(lin(f, 175, 215)))

    # Glow of the reflection: steel -> indigo, under the water, before it comes out.
    glow = smooth(lin(f, 104, 132))
    rise = in_out_cubic(lin(f, 126, IMPACT))
    lock = spring(lin(f, IMPACT - 6, IMPACT + 24), damping=7.0, freq=1.2)
    pos = START.lerp(A2_LOC, rise)
    a2.location = pos
    a2.rotation_euler = (0, math.pi * (1 - rise), 0)
    pulse = math.exp(-((f - IMPACT) / 4.0) ** 2)
    a2.color = (glow, 0.35 * glow + 3.0 * pulse + 0.25 * lock * glow, 0, 1)

    # Mirror copy of A2, only once it is above the water.
    a2r.location = pos; a2r.rotation_euler = a2.rotation_euler
    a2r.hide_render = rise < 0.55
    a2r.color = a2.color

    # Impact flash.
    FLASH_EM.inputs['Strength'].default_value = 900.0 * math.exp(-((f - IMPACT) / 2.2) ** 2)
    flash_light.energy = 2500.0 * math.exp(-((f - IMPACT) / 5.0) ** 2)

    # Titles.
    tt = out_cubic(lin(f, 182, 208)); st = out_cubic(lin(f, 196, 222))
    title.color = (1, 1, 1, tt); title.location.y = -2.05 - 0.12 * (1 - tt)
    sub.color = (1, 1, 1, st)

frames = [int(x) for x in os.environ.get("STILLS", "").split(",") if x]
run(update, os.path.join(BUILD, "renders", "D"), frames or None)
