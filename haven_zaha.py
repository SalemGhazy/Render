"""HAVEN tower renderer.
Test one shot:  blender -b -P haven_zaha.py --
Other shot:     ... -- --shot door:19   (orbit:0..71, roof|door|pool|lobby:0..19)
Everything:     ... -- --mode all --width 2160 --out /content/drive/MyDrive/haven   (re-run to resume)
"""
import bpy, math, random, sys, os, json, time, urllib.request
from mathutils import Vector
args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
def opt(n, d): return type(d)(args[args.index(n)+1]) if n in args else d
MODE, SHOT, SAMPLES, WIDTH, OUT = opt('--mode','test'), opt('--shot','orbit:0'), opt('--samples',128), opt('--width',1080), opt('--out','/content/out' if os.path.isdir('/content') else '/tmp/out')
random.seed(7); FLOORS = 12
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene

def mat(name, color, rough=.6, metal=0.0, emit=None, power=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color,1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if emit:
        b.inputs['Emission Color'].default_value = (*emit,1); b.inputs['Emission Strength'].default_value = power
    return m
def glass_mat():
    m = bpy.data.materials.new('glass'); m.use_nodes = True; t = m.node_tree; t.nodes.clear()
    out = t.nodes.new('ShaderNodeOutputMaterial'); mix = t.nodes.new('ShaderNodeMixShader')
    tr = t.nodes.new('ShaderNodeBsdfTransparent'); gl = t.nodes.new('ShaderNodeBsdfGlossy')
    tr.inputs['Color'].default_value = (.5,.64,.8,1); gl.inputs['Color'].default_value = (.52,.66,.9,1); gl.inputs['Roughness'].default_value = .02
    mix.inputs['Fac'].default_value = .6
    t.links.new(tr.outputs[0], mix.inputs[1]); t.links.new(gl.outputs[0], mix.inputs[2]); t.links.new(mix.outputs[0], out.inputs['Surface'])
    return m
STONE = mat('stone',(.045,.045,.052),.75); TRIM = mat('trim',(.012,.013,.016),.35,.6); ALU = mat('alu',(.35,.4,.47),.3,1)
SLAB = mat('slab',(.12,.13,.15),.5); DECK = mat('deck',(.32,.27,.21),.7); GLASS = glass_mat()
ROAD = mat('road',(.018,.018,.02),.42); PAVE = mat('pave',(.07,.07,.075),.45); LEAF = mat('leaf',(.02,.07,.025),.9); BARK = mat('bark',(.05,.03,.02),.9)
WOOD = mat('wood',(.12,.06,.03),.5); CLOTH = mat('cloth',(.55,.48,.4),.9); WATER = mat('water',(.02,.3,.36),.05)
LAMP = mat('lamp',(1,.8,.55),.5,0,(1,.7,.38),2.5)
WALLS = [mat('w%d'%i,(.5,.38,.25),.8,0,(1,.62,.3),p) for i,p in enumerate((1.2,.75,.4,.08,.02))]

def obj(mesh, loc, m, scale=(1,1,1)):
    o = bpy.data.objects.new('o', mesh); o.location = loc; o.scale = scale; sc.collection.objects.link(o)
    if not mesh.materials: mesh.materials.append(None)
    o.material_slots[0].link = 'OBJECT'; o.material_slots[0].material = m; return o
def proto(op, **kw):
    op(**kw); o = bpy.context.object; me = o.data; bpy.data.objects.remove(o); return me
CUBE = proto(bpy.ops.mesh.primitive_cube_add, size=1); ICO = proto(bpy.ops.mesh.primitive_ico_sphere_add, subdivisions=3, radius=1)
def box(x,y,z,w,d,h,m): return obj(CUBE,(x,y,z),m,(w,d,h))
def leaf_mesh(name, clumps, per, size, color):
    V,F = [],[]
    for c,rad in clumps:
        for _ in range(per):
            d = Vector((random.gauss(0,1),random.gauss(0,1),random.gauss(0,1))).normalized()*rad*random.uniform(.55,1.05)
            p = Vector(c)+d
            u = Vector((random.uniform(-1,1),random.uniform(-1,1),random.uniform(-.5,.5))).normalized()
            w = u.orthogonal().normalized(); n=len(V)
            V += [p+u*size, p+w*size*.45, p-u*size, p-w*size*.45]; F.append((n,n+1,n+2,n+3))
    me = bpy.data.meshes.new(name); me.from_pydata(V,[],F); me.materials.append(mat(name,color,.6)); return me
CLUMPS = [leaf_mesh('clump%d'%i,[((0,0,0),1)],420,.13,c) for i,c in enumerate(((.035,.09,.025),(.06,.12,.03),(.022,.065,.03)))]
def bush(x,y,z,r):
    o = obj(random.choice(CLUMPS),(x,y,z),mat_dummy[0],(r*1.1,)*3); o.material_slots[0].link='DATA'
    o.rotation_euler=(random.random(),random.random(),random.random()*6)
mat_dummy=[LEAF]
TREES = []
for i,c in enumerate(((.02,.06,.022),(.045,.095,.028),(.03,.08,.04))):
    cl=[((random.uniform(-.7,.7),random.uniform(-.7,.7),random.uniform(1.6,3.3)),random.uniform(.45,.8)) for _ in range(13)]
    TREES.append(leaf_mesh('tree%d'%i,cl,330,.11,c))
def tree(x,y,z,k):
    a=random.random()*6
    t=box(x,y,z+k*.9,.13*k,.13*k,1.8*k,BARK)
    o=bpy.data.objects.new('tree',random.choice(TREES)); o.location=(x,y,z); o.scale=(k,k,k*random.uniform(.85,1.35)); o.rotation_euler.z=a; sc.collection.objects.link(o)


def mesh(V,F,m,smooth=False):
    me=bpy.data.meshes.new('m'); me.from_pydata(V,[],F); me.materials.append(m)
    if smooth:
        for p in me.polygons: p.use_smooth=True
    o=bpy.data.objects.new('m',me); sc.collection.objects.link(o); return o
M=96
def outline(a,b,k=1.0,rot=0.0,wave=0.0,phase=0.0,cx=0,cy=0):
    P=[]
    for i in range(M):
        t=i*math.tau/M; c,s_=math.cos(t),math.sin(t)
        r=(1+wave*math.sin(3*t+phase))*k
        x=a*r*math.copysign(abs(c)**.8,c); y=b*r*math.copysign(abs(s_)**.8,s_)
        P.append((cx+x*math.cos(rot)-y*math.sin(rot), cy+x*math.sin(rot)+y*math.cos(rot)))
    return P
def wall(A,B,z0,z1,pick):
    return [mesh([(*A[i],z0),(*A[(i+1)%M],z0),(*B[(i+1)%M],z1),(*B[i],z1)],[(0,1,2,3)],pick(i)) for i in range(M)]
def plate(P,z,h,m):
    V=[(*p,z) for p in P]+[(*p,z+h) for p in P]
    F=[tuple(range(M-1,-1,-1)),tuple(range(M,2*M))]+[(i,(i+1)%M,(i+1)%M+M,i+M) for i in range(M)]
    return mesh(V,F,m)
def fins(A,B,z0,z1,every,m):
    for i in range(0,M,every):
        (x,y),(u,v)=A[i],B[i]; d=.018
        mesh([(x*1.004-d,y*1.004,z0),(x*1.004+d,y*1.004,z0),(u*1.004+d,v*1.004,z1),(u*1.004-d,v*1.004,z1)],[(0,1,2,3)],m)
PEARL=mat('pearl',(.62,.57,.5),.28,.35); BRONZE=mat('bronze',(.28,.19,.1),.3,.9)
LED=mat('led',(1,.75,.45),.5,0,(1,.66,.34),1.4)
DARK=mat('dark',(.015,.02,.03),.4)
def inside():
    return random.choices(WALLS+[DARK],(1,2,3,3,3,4))[0]

RW=[mat('room%d'%i,(.5,.38,.25),.8,0,(1,.64,.32),p) for i,p in enumerate((1.5,1.05,.7))]
ROOMS={}
# ---- tower: 12 twisting floors, widest a third of the way up
def floor_shape(f,extra=1.0):
    k=(1.0+.11*math.sin(math.pi*min(f/9,1))-.018*max(f-7,0))*extra
    return dict(a=3.0,b=2.15,k=k,rot=math.radians(3.4*f),wave=.045,phase=.33*f)
Z0,H=3.9,1.0
for f in range(12):
    z=Z0+f*H
    lo=outline(**floor_shape(f)); hi=outline(**floor_shape(f+1))
    wall(lo,hi,z,z+H,lambda i:GLASS)
    cols=[random.choice(RW) for _ in range(24)]
    parts=wall(outline(**floor_shape(f,.87)),outline(**floor_shape(f+1,.87)),z,z+H,lambda i:cols[i//4])
    for i in range(6): ROOMS[(f+1)*100+i+1]=parts[i*16:(i+1)*16]
    fins(lo,hi,z,z+H,4,ALU)
    plate(outline(**floor_shape(f,1.07)),z-.07,.14,PEARL)
    plate(outline(**floor_shape(f,1.045)),z-.095,.025,LED)
top=Z0+12*H
plate(outline(**floor_shape(12,1.09)),top,.2,PEARL)
ROOF=plate(outline(**floor_shape(12,.55)),top+.2,.05,WATER)
for i in range(0,M,6):
    x,y=outline(**floor_shape(12,.85))[i]; bush(x,y,top+.45,.3)
# sweeping crown: the skin rises on one side
A=outline(**floor_shape(12,1.02)); n=M//2
for i in range(n):
    j=i+1; off=M//8
    h0=2.1*math.sin(math.pi*i/n)**2; h1=2.1*math.sin(math.pi*j/n)**2
    p,q=A[(i+off)%M],A[(j+off)%M]
    mesh([(*p,top+.2),(*q,top+.2),(*q,top+.25+h1),(*p,top+.25+h0)],[(0,1,2,3)],GLASS)
    mesh([(*p,top+.25+h0),(*q,top+.25+h1),(*q,top+.33+h1),(*p,top+.33+h0)],[(0,1,2,3)],PEARL)

# ---- podium: three flowing terraces that grow out of the ground
for k,(a,b,z,cx) in enumerate(((6.6,4.4,1.45,0),(5.4,3.7,2.65,-.5),(4.2,3.0,3.72,.2))):
    z0=0 if k==0 else (1.63 if k==1 else 2.83)
    g=outline(a*.84,b*.84,wave=.05,phase=1.4*k,cx=cx)
    cols=[random.choice(WALLS[:3]) for _ in range(24)]
    wall(outline(a*.72,b*.72,wave=.05,phase=1.4*k,cx=cx),outline(a*.72,b*.72,wave=.05,phase=1.4*k,cx=cx),z0,z,lambda i:cols[i//4])
    wall(g,g,z0,z,lambda i:GLASS); fins(g,g,z0,z,3,BRONZE)
    edge=outline(a,b,wave=.085,phase=1.4*k,cx=cx)
    plate(edge,z,.18,PEARL); plate(outline(a*.985,b*.985,wave=.085,phase=1.4*k,cx=cx),z-.035,.035,LED)
    for i in range(3,M,9):
        x,y=outline(a*.93,b*.93,wave=.085,phase=1.4*k,cx=cx)[i]
        if abs(x)>2 or y>0: bush(x,y,z+.38,.24)

# ---- arrival: canopy, doors, walkway and drop-off
plate(outline(2.3,1.25,cy=-4.3),1.12,.1,PEARL); plate(outline(2.2,1.16,cy=-4.3),1.09,.03,LED)
DOOR=box(0,-3.72,.5,1.9,.05,1.0,WALLS[0])
for x in (-.95,-.48,0,.48,.95): box(x,-3.76,.5,.035,.05,1.0,BRONZE)
for x in (-1.9,1.9): box(x,-4.9,.56,.09,.09,1.12,BRONZE)
# free-standing letters on the entrance canopy, no backing
SIGNTX=mat('signtx',(.05,.03,.015),.5,0,(1,.74,.42),2.2)
SIGNEDGE=mat('signedge',(.05,.028,.012),.35,.9)
def elegant_font():
    path='/tmp/Marcellus-Regular.ttf'
    try:
        if not os.path.exists(path):
            urllib.request.urlretrieve('https://github.com/google/fonts/raw/main/ofl/marcellus/Marcellus-Regular.ttf',path)
        return bpy.data.fonts.load(path)
    except Exception as ex:
        print('font download failed, using default:',ex); return None
FONT=elegant_font()
# front face glows; a slightly wider dark bronze copy behind keeps the letters readable
for name,m,off,y in (('sign',SIGNTX,.004,-5.16),('signedge',SIGNEDGE,.022,-5.11)):
    cu=bpy.data.curves.new(name,'FONT'); cu.body='HAVEN'; cu.size=.72; cu.space_character=1.22; cu.offset=off
    cu.align_x='CENTER'; cu.align_y='BOTTOM_BASELINE'; cu.materials.append(m); cu.extrude=.025
    if FONT: cu.font=FONT
    t=bpy.data.objects.new(name,cu); sc.collection.objects.link(t)
    t.location=(0,y,1.235); t.rotation_euler=(math.pi/2,0,0)
plate(outline(9.6,7.2,wave=.04,cy=-.6),-.12,.1,PAVE)
box(0,-12.5,-.04,2.4,13,.06,PAVE)
plate(outline(3.1,1.7,cy=-7.3),-.02,.05,ROAD); plate(outline(1.2,.55,cy=-7.3),.02,.08,SOIL if 'SOIL' in globals() else LEAF)
for y in range(-18,-6,2):
    for x in (-1.35,1.35):
        # bollard: slim post, dark cap, light shining down onto the path
        box(x,y,.17,.055,.055,.34,TRIM); box(x,y,.355,.07,.07,.035,LAMP); box(x,y,.385,.13,.13,.025,TRIM)
        l=bpy.data.lights.new('b','POINT'); l.energy=5; l.color=(1,.68,.36); l.shadow_soft_size=.04
        o=bpy.data.objects.new('b',l); o.location=(x-math.copysign(.12,x),y,.32); sc.collection.objects.link(o)
# side pool, away from the entrance
plate(outline(3.0,1.9,wave=.12,cx=8.6,cy=1.0,rot=.5),-.02,.14,PEARL)
POOL=plate(outline(2.6,1.55,wave=.12,cx=8.6,cy=1.0,rot=.5),.1,.04,WATER)

# ---- forest, mountains
ROCK=mat('rock',(.055,.06,.065),.85); HILL=mat('hill',(.035,.06,.1),1); SOIL=mat('soil',(.012,.022,.012),.95)
box(0,0,-.3,300,300,.3,SOIL)
def clear(x,y): return (x/11.5)**2+((y+.6)/9)**2<1 or (abs(x)<5.5 and y<-5) or (-11<x<0 and y<-7)
n=0
while n<1400:
    x,y=random.uniform(-55,55),random.uniform(-55,55)
    cam_ring=(x/31)**2+(y/40)**2
    if clear(x,y) or (x/12.5)**2+(y/11)**2<1 or .7<cam_ring<1.3: continue
    tree(x,y,-.2,random.uniform(.35,.55) if math.hypot(x,y)<24 else random.uniform(.55,1.1)); n+=1
def hill(a,h,w):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=6,radius=1,location=(math.sin(a)*105,math.cos(a)*105,-2)); o=bpy.context.object; o.scale=(w,9,h); o.rotation_euler.z=-a
    tx=bpy.data.textures.new('n','CLOUDS'); tx.noise_scale=.55; tx.noise_depth=4
    md=o.modifiers.new('d','DISPLACE'); md.texture=tx; md.strength=.5; o.data.materials.append(HILL)
for k in range(14): hill(k*math.tau/14, random.uniform(9,19), random.uniform(27,34))

# dusk sky and light
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; t = w.node_tree
co = t.nodes.new('ShaderNodeTexCoord'); sep = t.nodes.new('ShaderNodeSeparateXYZ'); ramp = t.nodes.new('ShaderNodeValToRGB')
t.links.new(co.outputs['Generated'],sep.inputs[0]); t.links.new(sep.outputs['Z'],ramp.inputs['Fac'])
e = ramp.color_ramp.elements; e[0].position=0; e[0].color=(.72,.42,.28,1); e[1].position=.035; e[1].color=(.3,.42,.66,1)
for p,c in ((.1,(.08,.19,.45,1)),(1,(.008,.025,.1,1))): n = e.new(p); n.color = c
bg = t.nodes['Background']; nz = t.nodes.new('ShaderNodeTexNoise'); mp = t.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(1.5,1.5,6)
nz.inputs['Scale'].default_value=1.6; nz.inputs['Detail'].default_value=9; nz.inputs['Roughness'].default_value=.62
t.links.new(co.outputs['Generated'],mp.inputs['Vector']); t.links.new(mp.outputs[0],nz.inputs['Vector'])
mr = t.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value=.4; mr.inputs['From Max'].default_value=.8; mr.inputs['To Max'].default_value=1.0
t.links.new(nz.outputs['Fac'],mr.inputs['Value'])
cm = t.nodes.new('ShaderNodeMixRGB'); cm.inputs['Color2'].default_value=(.055,.085,.15,1)
t.links.new(mr.outputs[0],cm.inputs['Fac']); t.links.new(ramp.outputs[0],cm.inputs['Color1']); t.links.new(cm.outputs[0],bg.inputs['Color']); bg.inputs['Strength'].default_value = 1.25
su = bpy.data.lights.new('sun','SUN'); su.energy=1.2; su.color=(1,.55,.3); su.angle=.05
s_ = bpy.data.objects.new('sun',su); s_.rotation_euler=(math.radians(72),0,math.radians(-50)); sc.collection.objects.link(s_)

mo = bpy.data.lights.new('fill','SUN'); mo.energy=.55; mo.color=(.45,.62,1)
m_ = bpy.data.objects.new('fill',mo); m_.rotation_euler=(math.radians(48),0,math.radians(28)); sc.collection.objects.link(m_)
for x,y in ((-8,-7),(8,-7),(-9,1),(9,1),(-13,-4),(13,-4),(-7,8),(7,8)):
    l=bpy.data.lights.new('g','POINT'); l.energy=45; l.color=(1,.62,.28); l.shadow_soft_size=.3
    o=bpy.data.objects.new('g',l); o.location=(x,y,.5); sc.collection.objects.link(o)
bk=bpy.data.lights.new('back','SUN'); bk.energy=.35; bk.color=(.6,.7,1)
o_=bpy.data.objects.new('back',bk); o_.rotation_euler=(math.radians(55),0,math.radians(180)); sc.collection.objects.link(o_)

# ---- lobby interior, built far away from the tower
LX=200
MARBLE=mat('marble',(.42,.37,.3),.07); PLASTER=mat('plaster',(.3,.24,.18),.7); SOFA=mat('sofa',(.22,.07,.04),.85)
GLOW=mat('glow',(1,.8,.55),.5,0,(1,.72,.42),5)
box(LX,0,-.1,14,17,.2,MARBLE); box(LX,0,5.1,14,17,.2,PLASTER)
for x in (-7,7): box(LX+x,0,2.5,.2,17,5,PLASTER)
for y in (-8.5,8.5): box(LX,y,2.5,14,.2,5,PLASTER)
for i in range(-22,23): box(LX+i*.3,8.3,2.5,.1,.12,5,BRONZE)
box(LX,8.15,3.2,5,.1,1.3,TRIM)
cu=bpy.data.curves.new('l','FONT'); cu.body='HAVEN'; cu.size=.85; cu.align_x='CENTER'; cu.align_y='CENTER'; cu.materials.append(GLOW)
o=bpy.data.objects.new('lsign',cu); o.location=(LX,8.05,3.2); o.rotation_euler=(math.pi/2,0,0); sc.collection.objects.link(o)
plate(outline(2.3,.65,cx=LX,cy=5.4),0,1.05,TRIM); plate(outline(2.5,.8,cx=LX,cy=5.4),1.05,.1,MARBLE); plate(outline(2.36,.7,cx=LX,cy=5.4),.04,.04,LED)
for x in (-5,5):
    for y in (-3,3):
        plate(outline(.36,.36,cx=LX+x,cy=y),0,5,PEARL); plate(outline(.44,.44,cx=LX+x,cy=y),4.8,.05,LED)
for d in (-1,1):
    box(LX+d*3.4,.4,.3,1.1,2.8,.45,SOFA); box(LX+d*3.95,.4,.75,.3,2.8,.8,SOFA)
    for y in (-1,1.8): box(LX+d*3.4,y,.5,1.1,.25,.6,SOFA)
    plate(outline(.55,.55,cx=LX+d*2.1,cy=.4),.3,.08,MARBLE); box(LX+d*2.1,.4,.15,.12,.12,.3,BRONZE)
    for y in (-5,5.8): box(LX+d*5.8,y,.3,.6,.6,.6,TRIM); bush(LX+d*5.8,y,1.05,.55)
for k,(rad,z) in enumerate(((1.5,4.1),(1.05,3.75),(.6,3.4))):
    for i in range(30-k*7):
        t=i*math.tau/(30-k*7); o=obj(ICO,(LX+math.cos(t)*rad,1+math.sin(t)*rad,z),GLOW,(.055,.055,.11))
def area(x,y,z,power,size):
    l=bpy.data.lights.new('a','AREA'); l.energy=power; l.size=size; l.color=(1,.76,.52)
    o=bpy.data.objects.new('a',l); o.location=(x,y,z); sc.collection.objects.link(o)
for y in (-5,0,5): area(LX,y,4.9,120,3)

# ---- cameras and passes
cam=bpy.data.cameras.new('cam'); c=bpy.data.objects.new('cam',cam); sc.collection.objects.link(c); sc.camera=c
def orbit(i):
    a=math.radians(-24+i*5)
    return (Vector((math.sin(a)*31,-math.cos(a)*40,9)), Vector((0,0,9)), 45, .03)
PLACES={'roof':(Vector((-10,-18,31)),Vector((0,0,16.3)),55,0),
        'door':(Vector((0,-11.5,.95)),Vector((0,-3.7,.65)),45,0),
        'pool':(Vector((17,-11,8)),Vector((8.6,1,0)),50,0)}
LOBBY=((Vector((LX,-7.6,2.3)),Vector((LX,5,1.9)),22,0),(Vector((LX,-2.6,1.9)),Vector((LX,6,1.8)),24,0))
COUNT={'orbit':72,'roof':20,'door':20,'pool':20,'lobby':20}
def place_camera(kind,i):
    if kind=='orbit': pos,tgt,lens,shift=orbit(i)
    else:
        A,B=LOBBY if kind=='lobby' else (orbit(0),PLACES[kind])
        t=i/19; t=t*t*(3-2*t)
        pos=A[0].lerp(B[0],t); tgt=A[1].lerp(B[1],t); lens=A[2]+(B[2]-A[2])*t; shift=A[3]+(B[3]-A[3])*t
    c.location=pos; c.rotation_euler=(tgt-pos).to_track_quat('-Z','Y').to_euler(); cam.lens=lens; cam.shift_y=shift

sc.render.engine='CYCLES'; sc.cycles.transparent_max_bounces=16; sc.render.use_persistent_data=True
pref=bpy.context.preferences.addons['cycles'].preferences
for kind in ('OPTIX','CUDA'):
    try:
        pref.compute_device_type=kind; pref.get_devices()
        if [d for d in pref.devices if d.type==kind]:
            for d in pref.devices: d.use=d.type==kind
            sc.cycles.device='GPU'; print('GPU:',kind); break
    except Exception as ex: print(ex)
# denoise on the GPU: at 2160 px the CPU denoiser takes over two minutes per image
if sc.cycles.device=='GPU':
    try:
        if pref.compute_device_type=='OPTIX': sc.cycles.denoiser='OPTIX'
        sc.cycles.denoising_use_gpu=True
        print('GPU denoise on',flush=True)
    except Exception as ex: print('GPU denoise unavailable:',ex)
sc.render.resolution_x=WIDTH; sc.render.resolution_y=int(WIDTH*4/3)

def lights(on):
    for m in RW:
        b=m.node_tree.nodes['Principled BSDF']
        if 'p' not in m: m['p']=b.inputs['Emission Strength'].default_value
        b.inputs['Emission Strength'].default_value=m['p'] if on else 0
        b.inputs['Base Color'].default_value=(.5,.38,.25,1) if on else (.02,.025,.035,1)

def flat(name,rgb):
    m=bpy.data.materials.new(name); m.use_nodes=True; t=m.node_tree; t.nodes.clear()
    out=t.nodes.new('ShaderNodeOutputMaterial'); em=t.nodes.new('ShaderNodeEmission')
    lin=lambda v: v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
    em.inputs['Color'].default_value=(*[lin(v/255) for v in rgb],1); t.links.new(em.outputs[0],out.inputs['Surface']); return m
# unique colour per clickable thing (map pass)
COLORS={n:(20+(n//100)*18, 20+(n%100)*36, 200) for n in ROOMS}
COLORS.update({'door':(250,10,10),'pool':(10,250,10),'roof':(250,250,10)})
IDM={k:flat('id%s'%k,v) for k,v in COLORS.items()}
BLACK=flat('black',(0,0,0))
TARGETS={o:IDM[n] for n,parts in ROOMS.items() for o in parts}
TARGETS.update({DOOR:IDM['door'],POOL:IDM['pool'],ROOF:IDM['roof']})

def settings(is_map):
    v=sc.view_settings
    v.view_transform='Standard' if is_map else 'AgX'
    v.look='None' if is_map else 'AgX - Medium High Contrast'
    v.exposure=0 if is_map else opt('--exposure',.15)
    sc.cycles.samples=1 if is_map else SAMPLES; sc.cycles.use_denoising=not is_map
    sc.render.filter_size=.01 if is_map else 1.5; sc.render.dither_intensity=0 if is_map else 1
    f=sc.render.image_settings; f.file_format='PNG' if is_map else 'WEBP'; f.color_mode='RGB'
    if not is_map: f.quality=90
    w.node_tree.nodes['Background'].inputs['Strength'].default_value=0 if is_map else 1.25

def render(folder,kind,i):
    is_map=folder=='map'; ext='png' if is_map else 'webp'
    d=os.path.join(OUT,folder); os.makedirs(d,exist_ok=True)
    name='%s_%03d.%s'%(kind,i,ext); path=os.path.join(d,name)
    if MODE=='all' and os.path.exists(path): return
    settings(is_map); saved=[]
    if is_map:
        for o in sc.collection.objects:
            if not o.material_slots: continue
            if o.material_slots[0].material==GLASS: o.hide_render=True; continue
            for sl in o.material_slots:
                saved.append((sl,sl.link,sl.material)); sl.link='OBJECT'; sl.material=TARGETS.get(o,BLACK)
    else: lights(folder=='on')
    tmp=os.path.join(d,'tmp_'+name); sc.render.filepath=tmp
    bpy.ops.render.render(write_still=True); os.replace(tmp,path)
    for sl,link,m in saved:
        if link=='OBJECT': sl.material=m
        sl.link=link
    if is_map:
        for o in sc.collection.objects: o.hide_render=False
    print('done',path,flush=True)

ONLY_ON = MODE=='test' and '--only-on' in sys.argv
def shot(kind,i):
    place_camera(kind,i)
    # the lobby has no rooms, so it needs one image only
    for folder in (('on',) if kind=='lobby' or ONLY_ON else ('off','on','map')): render(folder,kind,i)

os.makedirs(OUT,exist_ok=True)
with open(os.path.join(OUT,'rooms.json'),'w') as fh:
    json.dump({'colors':{str(k):v for k,v in COLORS.items()},'frames':COUNT},fh)
if MODE=='all':
    for kind,n in COUNT.items():
        for i in range(n): shot(kind,i)
else:
    kind,i=SHOT.split(':'); t0=time.time(); shot(kind,int(i))
    total=sum(n*(1 if k=='lobby' else 3) for k,n in COUNT.items())
    mins=(time.time()-t0)*(72+20*3)*(2 if ONLY_ON else 1)/60
    print('TOTAL IMAGES:',total,'| rough time for all at this width: %.0f minutes'%mins)
