"""Anneraud — La Voûte de l'aube. Build the editable set and camera in Blender 4.3.
Run through scripts/render.sh. The offline renderer reads the evaluated triangle soup
and 120 Hz transform keys, so that subframes can be rendered with a real shutter.
The water, optical effects, particles, sky and metal shaders are done in aube.cpp.
"""
import sys, os, math, re, random, struct, json, bpy
from math import sin, cos, pi, sqrt
from mathutils import Vector, Matrix, Euler
from mathutils.geometry import tessellate_polygon
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lib import BUILD, FPS, MONOGRAM_SVG, reset_scene, camera, srgb

OUT=os.path.join(BUILD, 'H')
os.makedirs(OUT, exist_ok=True)
N=255
HIT=145
X=-11.79
s=reset_scene(N, view='AgX',samples=8)
s.view_settings.look='AgX - Medium High Contrast'
rng=random.Random(98)

def group(name):
    c=bpy.data.collections.new(name)
    s.collection.children.link(c)
    return c
portal=group('I · La nef')
solar=group('II · Le foyer')
first=group('III · La voûte')
last=group('IV · La clé')
controls=group('V · Chorégraphie')
def root(name):
    o=bpy.data.objects.new(name,None)
    controls.objects.link(o)
    o.empty_display_type='ARROWS'
    return o

turn=root('Clé · pivot')
materials=[]
for title,col in [('Argent','#d8d5ce'),('Lapis','#7188ec'),('Acier poli','#b3bed3'),
                  ('Laiton','#e3ae69'),('Filet lumineux','#ffdaa3'),('Émail','#23263c'),
                  ('Schiste','#262335'),('Bronze','#9a6237'),('Calcaire','#575363'),
                  ('Luciole','#ffb369'),('Astre','#ff8824'),('Fond de nef','#100e13'),
                  ('Péristyle','#464150'),('Gravure','#9eafcf')]:
    m=bpy.data.materials.new(title)
    m.diffuse_color=srgb(col)
    m.metallic=0.85 if len(materials) in (0,1,2,3,7,13) else 0.35
    materials.append(m)

def mesh(col,title,faces,par=None):
    # Faces carry their material, so each assembly can be edited as one mesh.
    vv=[]; idx={}; poly=[]; mats=[]
    for mat,verts in faces:
        ids=[]
        for v in verts:
            if col in (portal,solar): v=(v[0]-.048*v[1],v[1],v[2])
            k=tuple(round(float(e),6) for e in v)
            if k not in idx:
                idx[k]=len(vv);vv.append(k)
            ids.append(idx[k])
        if len(set(ids))==len(ids): poly.append(ids);mats.append(mat)
    me=bpy.data.meshes.new(title)
    me.from_pydata(vv,[],poly)
    for m in materials: me.materials.append(m)
    me.polygons.foreach_set('material_index', mats)
    me.update()
    o=bpy.data.objects.new(title,me)
    col.objects.link(o)
    if par: o.parent=par
    return o

# Concept G coordinates. The actual two outlines and counters come from the favicon.
def extract():
    for path in re.findall(r'<path d="([^"]+)"', MONOGRAM_SVG):
        rings=[]
        for part in path.split('Z'):
            a=list(map(float, re.findall(r'-?\d+(?:\.\d+)?',part)))
            if a:
                ring=[(x-32,48.56-z) for x,z in zip(a[::2],a[1::2])]
                if math.dist(ring[0],ring[-1])<1.e-4: ring.pop()
                rings.append(ring)
        yield rings

def inset(ring,d,hole):
    sign=1 if sum(x*b-z*a for (x,z),(a,b) in zip(ring,ring[1:]+ring[:1]))>0 else -1
    if hole: sign=-sign
    pts=list(map(Vector,ring));res=[]
    for i,p in enumerate(pts):
        u=(p-pts[i-1]).normalized();v=(pts[(i+1)%len(pts)]-p).normalized()
        n=(u+v)*(sign*d/max(.07,1+u.dot(v)))
        res.append((p.x-n.y,p.y+n.x))
    return res

def band(faces,mat,a,b,close=False):
    for i in range(0 if close else 1,len(a)):
        faces.append((mat,(a[i-1],a[i],b[i],b[i-1])))

def letter(i,rings):
    # Cast, recessed and cut with a narrow polished, light-carrying fillet.
    front=-1.38 if i else 0.
    back=2.8 if i else 6.
    contour=[(.19,back,2),(.02,back-.2,2),(.02,1.4,5),(.04,1.23,3),(.035,1.16,4),
             (.04,1.06,3),(.02,.4,2),(.03,.15,2),(.075,.03,2),(.16,-.075,2),
             (.264,-.135,2),(.317,-.135,3),(.352,-.096,5),(.376,-.10,4),
             (.407,-.134,3),(.46,-.14,2),(.52,-.18,i)]
    faces=[]
    prev=None
    for d,y,mat in contour:
        pts=[[(x,y+front,z) for x,z in inset(r,d,j)] for j,r in enumerate(rings)]
        if prev:
            for a,b in zip(prev,pts):band(faces,mat,a,b,True)
        else:cap(faces,pts,5)
        prev=pts
    cap(faces,pts,i)
    if not i:
        # Keep the feet just forward of the shafts, without a collision in the nave.
        faces=[(mat,[(x,y if y<=.08 else .08+(y-.08)*(.046+.954*max(0.,min(1.,(z-3.1)/11.))),z)
                     for x,y,z in face]) for mat,face in faces]
    mesh(last if i else first,('Clé · indigo' if i else 'Voûte · argent'),faces,turn if i else None)

def cap(faces,pts,mat):
    rings=[[Vector((x,z,0)) for x,y,z in p] for p in pts]
    flat=sum(pts,[])
    for tri in tessellate_polygon(rings):
        faces.append((mat,[flat[v] for v in tri]))
for i,rings in enumerate(extract()): letter(i,rings)

# The nave. Every column, rib, coffer, ridge and brass insert is a solid,
# including when it is seen from below or in the reflected view.
def arch(r,y,a=0,b=pi,n=48):
    return [(X+r*cos(a+(b-a)*j/n),y,6.78+r*sin(a+(b-a)*j/n)) for j in range(n+1)]
def lathe(faces,x,y,profile,flute=False,n=48):
    p=None
    for z,r,m in profile:
        q=[]
        for k in range(n):
            a=2*pi*k/n
            radius=r*(.963+.037*cos(a*16) if flute else 1.)
            q.append((x+radius*cos(a),y+radius*sin(a),z))
        if p: band(faces,m,p,q,True)
        p=q
def rect(faces,mat,x0,x1,y0,y1,z0,z1):
    v=[(x,y,z) for x in (x0,x1) for y in (y0,y1) for z in (z0,z1)]
    for h in [(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]:
        faces.append((mat,[v[k] for k in h]))
def rib(j,y,lim=7.4):
    faces=[]
    # Splayed archivolt with three nested mouldings.
    pr=[(lim,1.38,6),(5.12,1.38,6),(5.02,1.17,7),(5.00,.60,8),(5.02,.47,3),
        (5.06,.43,9),(5.08,.32,7),(5.06,.12,8),(5.14,.01,3),(5.25,-.05,7),
        (5.32,-.03,3),(5.38,.17,7),(5.46,.17,6),(5.53,.04,7),(5.58,.04,3),
        (5.67,.16,8),(6.43,.19,6),(6.54,.04,7),(6.63,-.04,3),
        (6.7,.0,7),(6.77,.2,8),(lim,.2,6),(lim,1.38,8)]
    p=None
    for r,dy,mat in pr:
        q=arch(r,y+dy,n=80)
        if p: band(faces,mat,p,q)
        p=q
    for k in range(29):
        a=(k+.037)*pi/29;b=(k+.963)*pi/29
        p=None
        for r,dy,m in [(5.68,.19,6),(5.71,.097,8),(5.79,.035,7),(6.37,.035,8),(6.43,.1,7),(6.46,.19,6)]:
            q=arch(r,y+dy,a,b,4)
            if p: band(faces,m if k!=14 else 7,p,q)
            p=q
        if k%2==0:
            a0=(a+b)/2
            faces.append((3,[(X+r*cos(a0+th),y+.03,6.78+r*sin(a0+th)) for r,th in [(6.31,0),(6.07,.021),(5.83,0),(6.07,-.021)]]))
    mesh(portal,'Archivolte %02d'%j,faces)
    for h in (-1,1):
        x=X+6.04*h; cy=y+.68
        faces=[]
        rect(faces,6,x-1.22,x+1.22,y-.24,y+1.7,-.2,.42)
        lathe(faces,x,cy,[(.41,1.17,6),(.51,1.17,7),(.54,1.06,3),(.64,1.06,8),(.73,.95,7),(.82,.9,3),
                        (.85,.95,3),(.91,.96,7),(.98,.88,7),(1.14,.83,6),(1.2,.87,3),(1.24,.86,9)],n=48)
        lathe(faces,x,cy,[(1.21,.86,7),(1.41,.8,7),(2.7,.78,12),(5.83,.717,12),(5.92,.8,7)],True,64)
        lathe(faces,x,cy,[(5.77,.8,6),(5.85,.85,7),(5.93,.85,3),(6.06,.86,6),(6.09,.91,3),
                        (6.15,.93,7),(6.4,1.12,7),(6.41,1.14,3),(6.48,1.16,6),(6.59,1.17,7)])
        rect(faces,8,x-1.22,x+1.22,y-.25,y+1.73,6.58,6.79)
        rect(faces,3,x-1.24,x+1.24,y-.27,y+1.74,6.58,6.625)
        mesh(portal,'Colonne %02d'%j,faces)

for j,y in enumerate([.65,7.45,14.25,21.05,27.85,34.65,41.45,48.25,55.05,61.85]):
    rib(j,y)
    faces=[]
    for side in (-1,1):
        a=X+side*7.35;b=a+.5
        rect(faces,11,a,b,y,y+6.81,-.2,7.)
        for dy in (2.15, 4.1, 6.05):
            x=X+side*7.08
            rect(faces,7,x-.13,x+.13,y+dy-.12,y+dy+.12,0,7.)
            rect(faces,9,x-.135,x+.135,y+dy-.018,y+dy+.018,1.35,5.37)
    for k in range(20):
        a=k*pi/20;b=(k+1)*pi/20
        p=arch(7.21,y,a,b,3);q=arch(7.21,y+6.81,a,b,3)
        band(faces,6 if k%2 else 12,p,q)
        band(faces,7,arch(7.15,y,a,a+.024,1),arch(7.15,y+6.81,a,a+.024,1))
    mesh(portal,'Caissons %02d'%j,faces)
faces=[]
rect(faces,11,X-8,X+8,68,69,-.1,14.8)
mesh(solar,'Fond',faces)

# The spandrels close the gap between the curved arch and the straight A.
faces=[]
for side in (-1,1):
    for k in range(8):
        z=k*.87
        rect(faces,6,*sorted([X+side*6.49,X+side*(11.2-.35*z)]),1.32,2.4,z,z+.863)
    for k in range(36):
        a,b=k*pi/72,(k+1)*pi/72
        p=[(X+side*6.68*cos(u),1.56,6.78+6.68*sin(u)) for u in (a,b)]
        q=[(X+side*9.5*cos(u),1.56,min(16.,6.78+10.5*sin(u))) for u in (a,b)]
        band(faces,6,p,q)
mesh(portal,'Écoinçons · pierre',faces)

# Vault of the sun. The hearth is a small stellar furnace at the far end.
def sun(r,y,a=0,b=2*pi,n=120):
    return [(X+r*cos(a+(b-a)*k/n),y,4.3+r*sin(a+(b-a)*k/n)) for k in range(n+1)]
faces=[]
for radius,width,mat,y in [(1.4,.03,9,64.1),(1.54,.055,3,64.2),(1.67,.112,7,64.3),
                         (2.06,.07,7,64.5),(2.16,.024,9,64.6),(2.74,.075,3,64.7),
                         (2.94,.12,7,64.9),(3.25,.02,9,65.2),(3.31,.05,3,65.2),
                         (3.92,.13,7,65.5),(4.08,.025,3,65.6),(4.19,.05,7,65.6)]:
    p=None
    for dr,dy,m in [(-1,1,7),(-1,0,7),(-.65,-.42,3),(.65,-.42,mat),(1,0,7),(1,1,7)]:
        q=sun(radius+dr*width,y+dy*width)
        if p: band(faces,m,p,q)
        p=q
for i in range(120):
    a=2*pi*i/120
    r=3.92 if not i%5 else (3.68 if i%2 else 3.51)
    def diamond(r1,r2,w,y,mat):
        faces.append((mat,[(X+d*cos(a+b),y,4.3+d*sin(a+b)) for d,b in [(r1,0),(r1*.3+r2*.7,-w),(r2,0),(r1*.3+r2*.7,w)]]))
    diamond(2.95,r,.009,65.01,3 if not i%5 else 7)
    diamond(1.72,2.06,.011,64.32,3)
    if not i%5: diamond(2.19,2.72,.045,64.65,7)
mesh(solar,'Orfèvrerie · astrolabe',faces)

cam=camera(lens=28)
cam.data.clip_end=1000
# frame · x,y,z · pitch,yaw,roll [deg] · lens · lens shift
keys=[
(1, X+.48,52.1,2.43,7.5,-2.1,-3.6,34,0.),
(17,X+.28,48.5,2.27,7.3,-1.,-2.8,31,0.),
(38,X-.42,29,2.16,7.2,.7,-.6,24,0.),
(56,X-.63,4,2.7,8.1,1.35,.75,21,0.),
(68,X-1.4,-14,3.50,8.4,2.35,1.15,22,.012),
(79,X-3.8,-36,4.70,8.6,4.67,1.,27,.032),
(94,-17.2,-71,6.65,5.35,6.4,.46,34.2,.029),
(113,-10.2,-115,9.8,2.55,4.95,.1,40.8,.021),
(132,-1.9,-148,11.2,.4,.73,0.,45.1,.009),
(145,0,-158.5,10.8,0,0,0.,46.4,.0),
(168,0,-168,9.04,0,0,0.,46.7,-.018),
(205,0,-175,8.6,0,0,0.,46.7,-.023),
(255,0,-178,8.4,0,0,0.,46.7,-.024)]
# Position of keystone relative to docking, rotation around vertical and depth.
# All offsets and both rotations reach exactly zero together.
fall=[
(1,19,4.5,82,24,-8),(82,19,4.5,82,24,-8),(98,17.5,3.1,48,22,-7),
(105,14.4,2.4,29,18,-5.2),(116,10,1.1,13.5,11,-2.25),
(128,6.5,.25,7.45,4.9,-.9),(134,5.2,0.,7.1,2.6,-.52),
(145,0,0,0,0,0),(255,0,0,0,0,0)]

# Shape-preserving Hermite interpolation as in concept G.
def track(k,f,j):
    if f<=k[0][0]:return k[0][j]
    if f>=k[-1][0]:return k[-1][j]
    i=max(m for m,p in enumerate(k) if p[0]<=f)
    def slope(n):return (k[n+1][j]-k[n][j])/(k[n+1][0]-k[n][0])
    def tangent(n):
        if n==0 or n==len(k)-1:return 0
        a=slope(n-1);b=slope(n)
        return 2*a*b/(a+b) if a*b>0 else 0.
    h=k[i+1][0]-k[i][0]; u=(f-k[i][0])/h
    return k[i][j]+(k[i+1][j]-k[i][j])*u*u*(3-2*u)+u*(1-u)*h*((1-u)*tangent(i)-u*tangent(i+1))

def choreography(f):
    x,y,z,pitch,yaw,roll,lens,shift=[track(keys,f,i) for i in range(1,9)]
    x-=.048*max(y,0.)
    yaw-=2.75*(1.-max(0.,min(1.,(f-57.)/26.))**2*(3.-2*max(0.,min(1.,(f-57.)/26.))))
    a=max(0,f-HIT)
    kick=math.exp(-a/5.3)
    z+=kick*.39*sin(a*1.27)
    y+=kick*1.6*sin(a*.7)
    roll+=kick*.20*sin(a*1.46)
    cam.location=x,y,z
    rad=pi/180.
    mat=Matrix.Rotation(-yaw*rad,3,'Z')@Matrix.Rotation(pi/2+pitch*rad,3,'X')@Matrix.Rotation(roll*rad,3,'Z')
    cam.rotation_euler=mat.to_euler()
    cam.data.shift_y=shift;cam.data.lens=lens
    dx,dy,dz,ry,rr=[track(fall,f,i) for i in range(1,6)]
    if 134<=f<145:
        t=(f-134)/11.
        dx=5.2*(1-.19*t-.81*t**2.75)
        dz=7.1*(1-t**2.65)
        ry=2.6*(1-t);rr=-.52*(1-t)
    pivot=Vector((9.34,0,16.56))
    mr=Matrix.Rotation(ry*rad,3,'Z')@Matrix.Rotation(rr*rad,3,'Y')
    turn.rotation_euler=mr.to_euler()
    turn.location=pivot-mr@pivot+Vector((dx,dy,dz))
    if f==int(f):
        for ob in (cam,turn):
            ob.keyframe_insert('location',frame=f);ob.keyframe_insert('rotation_euler',frame=f)
        cam.data.keyframe_insert('lens',frame=f);cam.data.keyframe_insert('shift_y',frame=f)
    return [*cam.location, *mat.col[0],*mat.col[1],*(-mat.col[2]),lens,shift,
            *turn.location,*mr.col[0],*mr.col[1],*mr.col[2]]

def export_triangles():
    # Blender's mesh tessellation is authoritative, including both counters.
    with open(os.path.join(OUT,'decor.bin'),'wb') as fh:
        for collection in (portal,solar,first,last):
            for o in collection.objects:
                me=o.data
                me.calc_loop_triangles()
                pts=[tuple(v.co) for v in me.vertices]
                for tri in me.loop_triangles:
                    v0,v1,v2=[pts[k] for k in tri.vertices]
                    fh.write(struct.pack('<9fii',*v0,*v1,*v2,tri.material_index,int(o.parent==turn)))
export_triangles()
with open(os.path.join(OUT,'mouvement.bin'),'wb') as fh:
    for sub in range(4*N+1):
        fh.write(struct.pack('<26f',*choreography(1+sub*.25)))
for f,label in [(1,'Le foyer'),(56,'La nef'),(90,'Le premier A'),(130,'Suspension'),(145,'La clé'),(162,'Anneraud'),(182,'Cinéma souverain'),(238,'Fondu'),(255,'Noir')]:
    s.timeline_markers.new(label,frame=f)
s.frame_set(200)
s.world.color=(.01,.02,.05)
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        area.spaces.active.region_3d.view_perspective='CAMERA'
        area.spaces.active.shading.color_type='MATERIAL'
        area.spaces.active.overlay.show_overlays=False
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,'La_voute_de_l_aube.blend'),compress=True)
