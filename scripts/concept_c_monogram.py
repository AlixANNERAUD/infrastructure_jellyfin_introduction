"""Concept C: monogram only. 4 s at 30 fps."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
from lib import *

FRAMES = 120
s = reset_scene(FRAMES, view='Standard', samples=32)
camera(location=(0, 0, 40), lens=45)
glare(threshold=0.97, size=8, mix=0.0)

C = Vector((0, 1.0, 0))
a1, a2 = import_monogram(13.0, center=C)
a1.location.z = 0.0; a2.location.z = 0.02
m1, em1 = emission_material("A1", TEXT, 1.0); m2, em2 = emission_material("A2", INDIGO, 1.0)
a1.data.materials.append(m1); a2.data.materials.append(m2)

def stroke_copy(o, mat, name):
    """Open poly splines (first point repeated) so bevel_factor_end can draw the outline progressively."""
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'
    cu.bevel_depth = 0.045; cu.bevel_resolution = 2
    cu.bevel_factor_mapping_end = 'SPLINE'; cu.bevel_factor_end = 0.0
    for sp in o.data.splines:
        pts = [bp.co.copy() for bp in sp.bezier_points]
        pts.append(pts[0])
        ns = cu.splines.new('POLY'); ns.points.add(len(pts) - 1)
        for i, p in enumerate(pts): ns.points[i].co = (p.x, p.y, 0, 1)
        ns.use_cyclic_u = False
    cu.materials.append(mat)
    so = bpy.data.objects.new(name, cu); s.collection.objects.link(so)
    so.location = o.location.copy(); so.location.z += 0.05
    return so
s1 = stroke_copy(a1, emission_material("S1", TEXT, 1.0)[0], "Stroke1")
s2m, s2e = emission_material("S2", INDIGO, 1.0)
s2 = stroke_copy(a2, s2m, "Stroke2")

title = text("Anneraud", "Newsreader-Static.ttf", 1.7, (0, -5.0, 0), TEXT, "Title")

def update(f):
    d1 = in_out_cubic(lin(f, 2, 36)); d2 = in_out_cubic(lin(f, 10, 44))
    s1.data.bevel_factor_end = d1; s2.data.bevel_factor_end = d2
    so = 1 - smooth(lin(f, 46, 58))
    s1.color = (1, 1, 1, so * min(1, d1 * 4)); s2.color = (1, 1, 1, so * min(1, d2 * 4))
    fill = smooth(lin(f, 36, 54))
    a1.color = (1, 1, 1, fill); a2.color = (1, 1, 1, fill)
    turn = spring(lin(f, 52, 82), damping=5.5, freq=1.6)
    rot = math.pi * (1 - turn)
    a2.rotation_euler.z = rot; s2.rotation_euler.z = rot
    pulse = math.exp(-((f - 74) / 5) ** 2)
    em2.inputs['Strength'].default_value = 1.0 + 0.2 * pulse
    tt = out_cubic(lin(f, 76, 98))
    title.color = (1, 1, 1, tt); title.location.y = -5.0 - 0.4 * (1 - tt)

frames = [int(x) for x in os.environ.get("STILLS", "").split(",") if x]
run(update, os.path.join(BUILD, "renders", "C"), frames or None)
