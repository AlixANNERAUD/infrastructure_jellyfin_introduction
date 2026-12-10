"""Concept B: abyss. 7 s at 30 fps, 3D with volumetric light."""
import sys, os, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
from mathutils import Vector
from lib import *

FRAMES = 210
s = reset_scene(FRAMES, view='AgX', samples=20)
s.view_settings.look = 'AgX - Punchy'
s.view_settings.exposure = 0.3
ev = s.eevee
ev.volumetric_tile_size = '8'; ev.volumetric_samples = 32; ev.volumetric_start = 1; ev.volumetric_end = 80
ev.use_volumetric_shadows = True
w = s.world.node_tree
w.nodes["Background"].inputs[0].default_value = srgb("#03050d")
vol = w.nodes.new('ShaderNodeVolumePrincipled')
vol.inputs['Color'].default_value = srgb("#3a5bb0"); vol.inputs['Density'].default_value = 0.026
vol.inputs['Anisotropy'].default_value = 0.55
w.links.new(vol.outputs[0], w.nodes["World Output"].inputs['Volume'])

cam = camera(location=(0, -24, -0.5), rotation=(math.radians(90), 0, 0), lens=40)
cam.data.dof.use_dof = True; cam.data.dof.focus_distance = 24; cam.data.dof.aperture_fstop = 2.0
glare(threshold=0.9, size=8, mix=0.0)

# light shafts from above
sun = bpy.data.lights.new("Shaft", 'SPOT'); sun.energy = 90000; sun.spot_size = math.radians(40)
sun.spot_blend = 0.6; sun.color = srgb("#7fa8ff")[:3]; sun.shadow_soft_size = 0.5
so = bpy.data.objects.new("Shaft", sun); s.collection.objects.link(so)
so.location = (5, 12, 30); so.rotation_euler = (math.radians(-12), math.radians(8), 0)
# blockers that break the light into rays
rnd = random.Random(3)
for i in range(22):
    bpy.ops.mesh.primitive_plane_add(size=1, location=(5 + rnd.uniform(-6, 6), 12 + rnd.uniform(-6, 6), 24))
    p = bpy.context.object; p.scale = (rnd.uniform(0.3, 1.6), rnd.uniform(2, 6), 1)
    p.rotation_euler.z = rnd.uniform(-0.4, 0.4); p.visible_camera = False

# marine snow
bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.022)
dot = bpy.data.meshes.new("Dot"); bm.to_mesh(dot); bm.free()
for p in dot.polygons: p.use_smooth = True
dm, _ = emission_material("DotMat", "#9fb8ff", 1.2)
dot.materials.append(dm)
snow = []
for i in range(260):
    o = bpy.data.objects.new(f"Snow{i}", dot); s.collection.objects.link(o)
    base = Vector((rnd.uniform(-22, 22), rnd.uniform(-14, 30), rnd.uniform(-14, 14)))
    o.color = (1, 1, 1, rnd.uniform(0.12, 0.45)); sc = rnd.uniform(0.8, 2.2); o.scale = (sc, sc, sc)
    snow.append((o, base, rnd.uniform(0.004, 0.012), rnd.uniform(0, 6.28)))

# three jellyfish: (name, size, start, end, period, offset, light colour)
specs = [("Big", 1.55, Vector((0.4, 2, -16)), Vector((0.2, 2, 3.4)), 38, 0.0),
         ("Left", 0.95, Vector((-9, 7, -15)), Vector((-4.8, 5, 2.0)), 31, 0.37),
         ("Right", 0.8, Vector((10, 9, -17)), Vector((4.6, 7.5, 2.8)), 29, 0.71)]
jellies = []
for name, size, p0, p1, period, off in specs:
    j = jellyfish(name, size=size, n_tentacles=12, tentacle_len=4.2, glow=3.2)
    L = bpy.data.lights.new(name + "Glow", 'POINT'); L.energy = 900 * size; L.color = srgb("#7f6cff")[:3]
    L.shadow_soft_size = 1.0
    lo = bpy.data.objects.new(name + "Glow", L); s.collection.objects.link(lo); lo.parent = j['root']
    jellies.append((j, size, p0, p1, period, off, lo))

title = text("Anneraud", "Newsreader-Static.ttf", 1.55, (0, 0, -3.3), TEXT, "Title", strength=2.0)
title.rotation_euler = (math.radians(90), 0, 0)
sub = text("anneraud.fr", "JetBrainsMono-Static.ttf", 0.4, (0, 0, -4.4), SUBTLE, "Sub", spacing=1.3, strength=1.3)
sub.rotation_euler = (math.radians(90), 0, 0)

def update(f):
    for j, size, p0, p1, period, off, lo in jellies:
        t = out_cubic(lin(f, 0, 150 + off * 30))
        pos = p0.lerp(p1, t)
        pos.x += 0.35 * math.sin(f / 37 + off * 6); pos.z += 0.25 * math.sin(f / 23 + off * 4) + 0.006 * max(0, f - 150)
        # jellyfish move in bursts on each contraction
        j['root'].location = pos
        j['root'].rotation_euler = (0.12 * math.sin(f / 41 + off), 0.15 * math.sin(f / 33 + off * 3), f / 300 + off)
        animate_jellyfish(j, f, alpha=lin(f, 0, 25) * (1 + 0.6 * math.exp(-((f - 128) / 14) ** 2)), period=period, offset=off)
        lo.data.energy = 900 * size * lin(f, 0, 25) * (1 + 1.2 * math.exp(-((f - 128) / 14) ** 2))
    for o, base, sp, ph in snow:
        o.location = base + Vector((0.3 * math.sin(f / 50 + ph), 0, f * sp))
    cam.location.z = -0.5 + 0.9 * in_out_cubic(lin(f, 0, 210))
    cam.rotation_euler.x = math.radians(90 + 1.5 * in_out_cubic(lin(f, 0, 210)))
    tt = out_cubic(lin(f, 122, 150))
    title.color = (1, 1, 1, tt); title.location.z = -3.3 - 0.3 * (1 - tt)
    st = out_cubic(lin(f, 138, 162))
    sub.color = (1, 1, 1, st)

frames = [int(x) for x in os.environ.get("STILLS", "").split(",") if x]
run(update, os.path.join(BUILD, "renders", "B"), frames or None)
