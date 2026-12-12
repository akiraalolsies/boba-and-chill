# Realistic Boba & Chill hero shot, built and rendered by Blender (Cycles on the GPU).
# Usage:
#   blender -b --factory-startup --python bubble_tea_scene.py -- <desktop|mobile|social> still <frame> <out.png>
#   blender -b --factory-startup --python bubble_tea_scene.py -- <desktop|mobile|social> anim <outdir> [samples]
# The scene is built at 10x real size: the rigid-body physics behaves better and the pearls fall in "slow motion".
import bpy, bmesh, math, random, sys
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:]
KIND, MODE = argv[0], argv[1]
FPS, END = 30, 228                    # 7.6 s rendered; the last 0.6 s is cross-faded into the start for a seamless loop
CUP_H, R_TOP, R_BOT, WALL = 1.6, 0.48, 0.36, 0.015
LIQ_TOP = 1.27
rnd = random.Random(11)

def ease(t):
    t = max(0.0, min(1.0, t))
    return 4*t*t*t if t < .5 else 1 - (-2*t + 2)**3 / 2

# ---------- reset ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = FPS
sc.frame_start, sc.frame_end = 1, END

def link(obj):
    sc.collection.objects.link(obj)
    return obj

def set_in(node, name, value):
    if name in node.inputs:
        node.inputs[name].default_value = value

def principled(name, color, rough=0.1, trans=0.0, ior=1.45, sss=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    set_in(b, "Base Color", (*color, 1))
    set_in(b, "Roughness", rough)
    set_in(b, "Transmission Weight", trans)
    set_in(b, "IOR", ior)
    set_in(b, "Subsurface Weight", sss)
    set_in(b, "Coat Weight", coat)
    return m, b

def hexc(h):
    h = h.lstrip("#")
    c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)  # sRGB -> linear

def taper_mesh(name, r0, r1, z0, z1, cap_bottom=True, segs=96):
    bm = bmesh.new()
    bot = [bm.verts.new((r0*math.cos(a), r0*math.sin(a), z0)) for a in (2*math.pi*i/segs for i in range(segs))]
    top = [bm.verts.new((r1*math.cos(a), r1*math.sin(a), z1)) for a in (2*math.pi*i/segs for i in range(segs))]
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((bot[i], bot[j], top[j], top[i]))
    if cap_bottom:
        bm.faces.new(list(reversed(bot)))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    return link(bpy.data.objects.new(name, me))

def r_at(z, inset=0.0):
    return R_BOT + (R_TOP - R_BOT) * z / CUP_H - inset

# ---------- backdrop: curved studio sweep, pink -> cream -> sky blue ----------
bm = bmesh.new()
prof = [(-8, 0)] + [(2 + 3*math.sin(a), 3 - 3*math.cos(a)) for a in (i/12*math.pi/2 for i in range(13))] + [(5, 9)]
rows = []
for x in (-14, 14):
    rows.append([bm.verts.new((x, y, z)) for (y, z) in prof])
for i in range(len(prof) - 1):
    bm.faces.new((rows[0][i], rows[1][i], rows[1][i+1], rows[0][i+1]))
me = bpy.data.meshes.new("Sweep"); bm.to_mesh(me); bm.free()
for p in me.polygons: p.use_smooth = True
sweep = link(bpy.data.objects.new("Sweep", me))
mat, bsdf = principled("Backdrop", (1, 1, 1), rough=0.45)
nt = mat.node_tree
geo = nt.nodes.new("ShaderNodeNewGeometry")
sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(geo.outputs["Position"], sep.inputs[0])
mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = -5; mr.inputs["From Max"].default_value = 5
nt.links.new(sep.outputs["X"], mr.inputs["Value"])
ramp = nt.nodes.new("ShaderNodeValToRGB")
cr = ramp.color_ramp
cr.elements[0].color = (*hexc("#f7a3bf"), 1); cr.elements[1].color = (*hexc("#9fd0f2"), 1)
mid = cr.elements.new(0.5); mid.color = (*hexc("#f8efe6"), 1)
nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
sweep.data.materials.append(mat)

# ---------- cup: clear plastic ----------
cup = taper_mesh("Cup", R_BOT, R_TOP, 0, CUP_H)
sol = cup.modifiers.new("Wall", "SOLIDIFY"); sol.thickness = WALL; sol.offset = -1; sol.show_render = False  # thickness only for physics; rendered single-sided
# Thin plastic: see-through in the middle, glossy at grazing angles (no solid-glass refraction).
cmat = bpy.data.materials.new("CupPlastic"); cmat.use_nodes = True
nt = cmat.node_tree; nt.nodes.clear()
out = nt.nodes.new("ShaderNodeOutputMaterial")
lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.25
tr = nt.nodes.new("ShaderNodeBsdfTransparent"); tr.inputs["Color"].default_value = (0.97, 0.97, 0.98, 1)
gl = nt.nodes.new("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = 0.04
mx = nt.nodes.new("ShaderNodeMixShader")
nt.links.new(lw.outputs["Fresnel"], mx.inputs["Fac"]); nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(gl.outputs[0], mx.inputs[2])
nt.links.new(mx.outputs[0], out.inputs["Surface"])
cup.data.materials.append(cmat)

# ---------- liquid: Strawberry Blue Sky, a closed body that rises via a shape key ----------
INS = WALL + 0.004
Z0, ZMIN, ZMAX = 0.02, 0.04, LIQ_TOP + 0.02
liq = taper_mesh("Liquid", r_at(Z0, INS), r_at(ZMIN, INS), Z0, ZMIN)
# add the top cap
me = liq.data
bm = bmesh.new(); bm.from_mesh(me)
ring = [v for v in bm.verts if v.co.z > Z0 + 0.005]
ring.sort(key=lambda v: math.atan2(v.co.y, v.co.x))
bm.faces.new(ring); bm.normal_update(); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(me); bm.free()
for p in me.polygons: p.use_smooth = True
liq.shape_key_add(name="Basis")
full = liq.shape_key_add(name="Full", from_mix=False)
for i, v in enumerate(me.vertices):
    if v.co.z > Z0 + 0.005:
        k = r_at(ZMAX, INS) / r_at(ZMIN, INS)
        full.data[i].co = Vector((v.co.x * k, v.co.y * k, ZMAX))
lmat, lb = principled("Tea", (1, 1, 1), rough=0.05, trans=0.12, ior=1.34, sss=0.6)
nt = lmat.node_tree
geo = nt.nodes.new("ShaderNodeNewGeometry")
sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(geo.outputs["Position"], sep.inputs[0])
mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.0; mr.inputs["From Max"].default_value = LIQ_TOP
nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
ramp = nt.nodes.new("ShaderNodeValToRGB"); cr = ramp.color_ramp
cr.elements[0].color = (*hexc("#d6305f"), 1); cr.elements[1].color = (*hexc("#3fa6e6"), 1)
for pos, col in ((0.33, "#f47b9e"), (0.55, "#fff1f5"), (0.74, "#a6d7f4")):
    e = cr.elements.new(pos); e.color = (*hexc(col), 1)
nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], lb.inputs["Base Color"])
if "Subsurface Radius" in lb.inputs: lb.inputs["Subsurface Radius"].default_value = (0.35, 0.22, 0.22)
liq.data.materials.append(lmat)
def level_at(f):
    return 0.03 + ease((f - 72) / 78) * (LIQ_TOP - 0.03)

# ---------- pour stream ----------
bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.06, depth=1)
stream = bpy.context.active_object; stream.name = "Pour"
stream.data.transform(Matrix.Translation((0, 0, 0.5)))
smat, sb = principled("Milk", hexc("#fde3ec"), rough=0.08, trans=0.2, ior=1.34, sss=0.5)
stream.data.materials.append(smat)
for p in stream.data.polygons: p.use_smooth = True
STREAM_X, SKY = 0.14, 4.5

# ---------- keyframes for liquid, surface, stream ----------
for f in range(1, END + 1):
    L = level_at(f)
    full.value = max(0.0, min(1.0, (L - ZMIN) / (ZMAX - ZMIN)))
    full.keyframe_insert("value", frame=f)
    liq.hide_render = f < 72
    liq.keyframe_insert("hide_render", frame=f)
    # stream: head falls in (66-72), pours, tail drops (148-154)
    on = 66 <= f <= 154
    head = SKY - (SKY - L) * min(1, (f - 66) / 6) if f < 72 else L
    tail = SKY if f < 148 else SKY - (SKY - L) * ((f - 148) / 6) ** 2
    wob = 0.006 * math.sin(f * 0.9)
    stream.location = (STREAM_X + wob, 0, head)
    stream.scale = (1, 1, max(0.001, tail - head))
    stream.hide_render = not on or tail - head < 0.01
    stream.keyframe_insert("location", frame=f); stream.keyframe_insert("scale", frame=f); stream.keyframe_insert("hide_render", frame=f)

# ---------- tapioca pearls (rigid-body physics) ----------
bpy.ops.rigidbody.world_add()
rbw = sc.rigidbody_world
rbw.point_cache.frame_start, rbw.point_cache.frame_end = 1, END
rbw.time_scale = 0.6
for attr, v in (("substeps_per_frame", 30), ("solver_iterations", 30)):
    if hasattr(rbw, attr): setattr(rbw, attr, v)

bpy.context.view_layer.objects.active = cup; cup.select_set(True)
bpy.ops.rigidbody.object_add()
cup.rigid_body.type = "PASSIVE"; cup.rigid_body.collision_shape = "MESH"
cup.rigid_body.mesh_source = "FINAL"; cup.rigid_body.collision_margin = 0.002; cup.rigid_body.friction = 0.6
cup.select_set(False)

pmat, pb = principled("Tapioca", hexc("#3b1a0d"), rough=0.15, trans=0.0, ior=1.5, sss=0.25, coat=1.0)
if "Subsurface Radius" in pb.inputs: pb.inputs["Subsurface Radius"].default_value = (0.03, 0.012, 0.006)
if "Coat Roughness" in pb.inputs: pb.inputs["Coat Roughness"].default_value = 0.05
bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1)
proto = bpy.context.active_object; proto.data.materials.append(pmat)
for p in proto.data.polygons: p.use_smooth = True
proto_me = proto.data; bpy.data.objects.remove(proto)

placed = []
while len(placed) < 72:
    rad = 0.052 + rnd.random() * 0.008
    a, d = rnd.random() * 2 * math.pi, math.sqrt(rnd.random()) * 0.26
    p = Vector((d * math.cos(a), d * math.sin(a), 2.0 + rnd.random() * 4.2))
    if all((p - q).length > rad + qr + 0.01 for q, qr in placed):
        placed.append((p, rad))
for i, (p, rad) in enumerate(placed):
    o = link(bpy.data.objects.new(f"Pearl{i:02d}", proto_me))
    o.location = p; o.scale = (rad, rad, rad)
    o.rotation_euler = (rnd.random() * 6, rnd.random() * 6, rnd.random() * 6)
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    bpy.ops.rigidbody.object_add()
    rb = o.rigid_body
    rb.collision_shape = "SPHERE"; rb.mass = 0.02; rb.friction = 0.7; rb.restitution = 0.35
    rb.collision_margin = 0.001; rb.linear_damping = 0.1; rb.angular_damping = 0.3
    o.select_set(False)

# ---------- popping boba + the big burst ----------
popmat, popb = principled("PoppingBoba", hexc("#ff2f62"), rough=0.04, trans=0.85, ior=1.38)
bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1)
bproto = bpy.context.active_object; bproto.data.materials.append(popmat)
for p in bproto.data.polygons: p.use_smooth = True
bme = bproto.data; bpy.data.objects.remove(bproto)

floaters = []
for i in range(7):
    a = i / 7 * 2 * math.pi + 0.3
    o = link(bpy.data.objects.new(f"Pop{i}", bme))
    floaters.append((o, Vector((0.25 * math.cos(a), 0.25 * math.sin(a), 0)), 152 + i * 1.3))
HERO = floaters[0][0]
BURST_F, JUMP_F = 182, 170
peak = Vector((-0.05, -0.25, CUP_H + 0.38))
for f in range(1, END + 1):
    L = level_at(f)
    for i, (o, off, f0) in enumerate(floaters):
        r = 0.062
        if f < f0:
            z = SKY; vis = False
        else:
            z = max(L + 0.035 + 0.008 * math.sin(f * 0.25 + i), SKY - 0.5 * 9.81 * ((f - f0) / FPS / 0.6) ** 2 * 4)
            vis = True
        loc = Vector((off.x, off.y, z))
        if o is HERO and f >= JUMP_F:
            k = ease((f - JUMP_F) / (BURST_F - JUMP_F))
            k2 = 1 - (1 - min(1, (f - JUMP_F) / (BURST_F - JUMP_F))) ** 3
            loc = Vector((off.x, off.y, L + 0.035)).lerp(peak, k2)
            r = 0.062 * (1 + 0.9 * k)
            vis = f < BURST_F
        o.location = loc; o.scale = (r, r, r * (0.9 if o is HERO and BURST_F - 2 <= f < BURST_F else 1))
        o.hide_render = not vis
        o.keyframe_insert("location", frame=f); o.keyframe_insert("scale", frame=f); o.keyframe_insert("hide_render", frame=f)

# burst droplets: ballistic, keyed per frame
for j in range(22):
    th = rnd.random() * 2 * math.pi; ph = rnd.uniform(-0.6, 1.1)
    sp = rnd.uniform(1.4, 2.4)
    v = Vector((math.cos(th) * math.cos(ph), math.sin(th) * math.cos(ph) * 0.7, math.sin(ph))) * sp
    rr = rnd.uniform(0.018, 0.045)
    o = link(bpy.data.objects.new(f"Juice{j}", bme))
    for f in range(1, END + 1):
        t = (f - BURST_F) / FPS * 0.6
        vis = 0 <= f - BURST_F <= 30
        p = peak + v * max(t, 0) + Vector((0, 0, -0.5 * 9.81 * max(t, 0) ** 2))
        o.location = p; s = rr * (1 - 0.5 * max(0, f - BURST_F) / 30); o.scale = (s, s, s)
        o.hide_render = not vis
        o.keyframe_insert("location", frame=f); o.keyframe_insert("scale", frame=f); o.keyframe_insert("hide_render", frame=f)

# ---------- lights ----------
def area(name, loc, size, power, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, "AREA"); ld.size = size; ld.energy = power; ld.color = color
    o = link(bpy.data.objects.new(name, ld)); o.location = loc
    d = Vector((0, 0, 0.8)) - Vector(loc)
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return o
area("Key", (-4.5, -5, 4), 4, 650, (1, .97, .95))
area("Rim", (3.5, 3.5, 2.5), 2.5, 600, (.9, .95, 1))
area("RimL", (-3.5, 3.0, 2.0), 2.0, 350, (1, .9, .94))
area("Top", (0, -1, 7), 4, 200)
world = bpy.data.worlds.new("World"); sc.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (*hexc("#fbefe9"), 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.35

# ---------- camera ----------
cd = bpy.data.cameras.new("Cam")
cam = link(bpy.data.objects.new("Cam", cd)); sc.camera = cam
cd.lens = 78
cam.location = (0, -8.6, 1.55)
cam.rotation_euler = (Vector((0, 0, 1.02)) - cam.location).to_track_quat("-Z", "Y").to_euler()
cd.dof.use_dof = True; cd.dof.focus_object = cup; cd.dof.aperture_fstop = 2.2
r = sc.render
if KIND == "desktop":
    r.resolution_x, r.resolution_y = 1280, 720; cd.shift_x = -0.17
elif KIND == "mobile":
    r.resolution_x, r.resolution_y = 720, 1280; cd.shift_y = -0.08; cd.lens = 80
else:
    r.resolution_x, r.resolution_y = 1080, 1920; cd.shift_y = -0.2; cd.lens = 58
r.resolution_percentage = 100

# ---------- render settings ----------
r.engine = "CYCLES"
cy = sc.cycles
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"; prefs.get_devices()
for d in prefs.devices: d.use = d.type == "OPTIX"
cy.device = "GPU"
cy.samples = int(argv[4]) if MODE == "anim" and len(argv) > 4 else 96
cy.use_denoising = True
try: cy.denoiser = "OPTIX"
except Exception: pass
cy.max_bounces = 16; cy.transmission_bounces = 16; cy.transparent_max_bounces = 24; cy.glossy_bounces = 8
cy.caustics_reflective = False; cy.caustics_refractive = False
r.use_motion_blur = True; r.motion_blur_shutter = 0.2
try:
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
except Exception as e:
    print("look:", e)
r.image_settings.file_format = "PNG"

# ---------- simulate + render ----------
# MODE "build": only build the scene; shots.py (run after this script) renders step clips, cups and sprites.
target = 0 if MODE == "build" else (int(argv[2]) if MODE == "still" else END)
for f in range(1, target + 1):
    sc.frame_set(f)
if MODE == "build":
    pass
elif MODE == "debug":
    pz = sorted(round(o.matrix_world.translation.z, 2) for o in sc.objects if o.name.startswith("Pearl"))
    print("DBG frame", target, "pearl z:", pz)
    for n in ("Pour", "Liquid", "Pop0"):
        o = sc.objects.get(n)
        if o: print("DBG", n, "hide", o.hide_render, "loc", tuple(round(v, 2) for v in o.location), "scale", tuple(round(v, 2) for v in o.scale))
elif MODE == "still":
    r.filepath = argv[3]
    bpy.ops.render.render(write_still=True)
else:
    r.filepath = argv[2].rstrip("/\\") + "/f####"
    bpy.ops.render.render(animation=True)
print("DONE")
