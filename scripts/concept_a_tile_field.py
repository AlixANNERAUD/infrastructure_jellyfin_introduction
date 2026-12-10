"""Concept A: the tile field. 6 s at 30 fps."""
import sys, os, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from lib import *

FRAMES = 180
s = reset_scene(FRAMES, view='Standard', samples=24)
camera(location=(0, 0, 40), lens=45)
glare(threshold=0.97, size=8, mix=0.0)

PITCH = 0.5; NX, NY = 64, 36
MONO_W = 12.0; MONO_C = Vector((0, 1.3, 0))

# monogram (vector), used for the mosaic shape and for the final crisp logo
a1, a2 = import_monogram(MONO_W, center=MONO_C)
a1.location.z = 0.6; a2.location.z = 0.62
m1, _ = emission_material("A1", TEXT, 1.0); m2, em2 = emission_material("A2", INDIGO, 1.0)
a1.data.materials.append(m1); a2.data.materials.append(m2)

# mosaic: which tiles fall inside "AA" (second A upright)
def polys_for(o, rot):
    c, sn = math.cos(rot), math.sin(rot)
    out = []
    for sp in o.data.splines:
        pts = [bp.co for bp in sp.bezier_points] or [p.co.xyz for p in sp.points]
        out.append([(o.location.x + c * p.x - sn * p.y, o.location.y + sn * p.x + c * p.y) for p in pts])
    return out
POLYS = polys_for(a1, 0.0) + polys_for(a2, math.pi)
def pip(x, y, poly):
    inside = False; n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside
def inside(x, y):
    for dx, dy in ((0, 0), (0.1, 0.1), (-0.1, -0.1), (0.1, -0.1), (-0.1, 0.1)):
        # even-odd over all contours of one letter, then union of the two letters
        for letter in (polys_for(a1, 0.0), polys_for(a2, math.pi)):
            if sum(pip(x + dx, y + dy, pl) for pl in letter) % 2 == 1:
                return True
    return False
a2.rotation_euler.z = math.pi

# tile mesh: rounded square
bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=PITCH * 0.42)
bmesh.ops.bevel(bm, geom=bm.verts[:], offset=PITCH * 0.12, segments=5, affect='VERTICES')
tile_mesh = bpy.data.meshes.new("Tile"); bm.to_mesh(tile_mesh); bm.free()
tm = bpy.data.materials.new("TileMat"); tm.use_nodes = True; tm.surface_render_method = 'BLENDED'
nt = tm.node_tree; nt.nodes.clear()
out = nt.nodes.new('ShaderNodeOutputMaterial'); info = nt.nodes.new('ShaderNodeObjectInfo')
em = nt.nodes.new('ShaderNodeEmission'); nt.links.new(info.outputs['Color'], em.inputs['Color'])
tr = nt.nodes.new('ShaderNodeBsdfTransparent'); mx = nt.nodes.new('ShaderNodeMixShader')
nt.links.new(info.outputs['Alpha'], mx.inputs['Fac']); nt.links.new(tr.outputs[0], mx.inputs[1])
nt.links.new(em.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs['Surface'])
tile_mesh.materials.append(tm)

rnd = random.Random(7)
tiles = []
for i in range(NX):
    for j in range(NY):
        x = (i - (NX - 1) / 2) * PITCH; y = (j - (NY - 1) / 2) * PITCH
        o = bpy.data.objects.new(f"T{i}_{j}", tile_mesh)
        s.collection.objects.link(o)
        o.location = (x, y, 0)
        tiles.append(dict(o=o, x=x, y=y, d=math.hypot(x, y), mono=inside(x, y), r=rnd.random()))
print("mono tiles", sum(t['mono'] for t in tiles))

# jellyfish
J = jellyfish("Jelly", size=1.5, n_tentacles=9, tentacle_len=3.0, glow=2.2)
J['root'].rotation_euler = (-math.pi / 2, 0, 0)

title = text("Anneraud", "Newsreader-Static.ttf", 2.1, (0, -4.15, 0.6), TEXT, "Title")
sub = text("anneraud.fr", "JetBrainsMono-Static.ttf", 0.55, (0, -5.9, 0.6), SUBTLE, "Sub", spacing=1.25)

C_SURF = Vector(srgb(SURFACE)[:3]); C_IND = Vector(srgb(INDIGO)[:3]); C_BG = Vector(srgb(BG)[:3])
C_TEXT = Vector(srgb(TEXT)[:3]); C_BLUE = Vector(srgb(BLUE)[:3])

def jelly_pos(f):
    t = in_out_cubic(lin(f, 6, 104))
    return Vector((0.6 * math.sin(f / 40), -11 + t * (11 + MONO_C.y - 1.4), 1.5))

def update(f):
    jp = jelly_pos(f)
    absorb = smooth(lin(f, 98, 116))            # jellyfish dissolves into the monogram
    J['root'].location = jp + Vector((0, 0.9 * absorb, 0))
    sc = 1.5 * (1 - 0.85 * absorb)
    J['root'].scale = (sc, sc, sc)
    animate_jellyfish(J, f, alpha=lin(f, 4, 20) * (1 - absorb) + 1.8 * absorb * (1 - lin(f, 112, 118)))
    mono_on = 0.0
    for t in tiles:
        o = t['o']
        appear = out_cubic(lin(f, 2 + t['d'] * 0.9, 16 + t['d'] * 0.9))   # ripple in from the centre
        d = (Vector((t['x'], t['y'], 0)) - Vector((jp.x, jp.y + 0.6, 0))).length
        prox = math.exp(-(d / 2.6) ** 2) * (1 - absorb) * lin(f, 6, 24)
        dm = math.hypot(t['x'] - MONO_C.x, t['y'] - MONO_C.y)
        if t['mono']:
            m = out_cubic(lin(f, 100 + dm * 1.2 + t['r'] * 4, 110 + dm * 1.2 + t['r'] * 4))
            fade = 1 - smooth(lin(f, 118 + t['r'] * 6, 130 + t['r'] * 6))
        else:
            m = 0.0
            fade = 1 - smooth(lin(f, 104 + (30 - min(t['d'], 30)) * 0.4 + t['r'] * 6, 122 + (30 - min(t['d'], 30)) * 0.4 + t['r'] * 6))
        g = max(prox * 0.75, m)
        col = C_SURF.lerp(C_IND * (1.0 + 0.3 * m), min(1, g))
        a = appear * fade
        o.color = (col.x, col.y, col.z, a)
        sc = appear * (0.92 + 0.08 * g) * (1 - 0.25 * (1 - fade))
        o.scale = (sc, sc, 1)
        o.location.z = 0.4 * m * fade
    # crisp monogram
    va = smooth(lin(f, 116, 130))
    a1.color = (1, 1, 1, va); a2.color = (1, 1, 1, va)
    turn = spring(lin(f, 124, 150), damping=5.5, freq=1.6)
    a2.rotation_euler.z = math.pi * (1 - turn)
    em2.inputs['Strength'].default_value = 1.0 + 0.35 * math.exp(-((f - 138) / 6) ** 2)
    tt = out_cubic(lin(f, 136, 156))
    title.color = (1, 1, 1, tt); title.location.y = -4.15 - 0.5 * (1 - tt)
    st = out_cubic(lin(f, 146, 164))
    sub.color = (1, 1, 1, st); sub.location.y = -5.9 - 0.3 * (1 - st)

frames = [int(x) for x in os.environ.get("STILLS", "").split(",") if x]
run(update, os.path.join(BUILD, "renders", "A"), frames or None)
