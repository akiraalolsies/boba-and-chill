# Extra Boba & Chill renders, run AFTER bubble_tea_scene.py in "build" mode:
#   blender -b --factory-startup --python bubble_tea_scene.py --python shots.py -- mobile build <shot> <out> [samples]
# shots:  tea | pearls | topping | shake | seal      -> PNG frames in <out>/f####.png (540x540 clips)
#         cup-pink | cup-orange | cup-taro | cup-matcha | cup-caramel | cup-sky  -> one transparent PNG
#         sprite-pearl | sprite-pop                   -> one transparent PNG
import bpy, bmesh, math, sys
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
SHOT, OUT = argv[2], argv[3]
SAMPLES = int(argv[4]) if len(argv) > 4 else 64
sc = bpy.context.scene
r, cy = sc.render, sc.cycles
cam = sc.camera; cd = cam.data
CUP_H, R_TOP = 1.6, 0.48

def hexc(h):
    h = h.lstrip("#"); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

def hide(*prefixes):
    for o in sc.objects:
        if o.name.startswith(prefixes):
            o.animation_data_clear()      # drop keyframed visibility so it stays hidden
            o.hide_render = True

def look(loc, target, lens, fstop=2.8):
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cd.lens = lens; cd.shift_x = cd.shift_y = 0
    cd.dof.focus_object = None; cd.dof.focus_distance = (Vector(target) - Vector(loc)).length; cd.dof.aperture_fstop = fstop

def mat(name, color, rough=0.2, metal=0.0, trans=0.0, ior=1.45, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    for k, v in (("Base Color", (*color, 1)), ("Roughness", rough), ("Metallic", metal), ("Transmission Weight", trans), ("IOR", ior), ("Coat Weight", coat)):
        if k in b.inputs: b.inputs[k].default_value = v
    return m

SCHEMES = {   # bottom -> top, plus (transmission, subsurface)
    "sky":     (["#d6305f", "#f47b9e", "#fff1f5", "#a6d7f4", "#3fa6e6"], .12, .6),
    "pink":    (["#d92d5b", "#ec5a7d", "#f37d98", "#f79bb0", "#fab8c7"], .22, .3),
    "orange":  (["#ec7d10", "#f4982b", "#f8b04a", "#fbc265", "#fcd283"], .22, .3),
    "taro":    (["#8a66c4", "#a083d3", "#b49bde", "#c6b1e7", "#d8c8f0"], .1, .6),
    "matcha":  (["#5f8f38", "#79a64d", "#93bb66", "#aacd83", "#c2dda2"], .1, .6),
    "caramel": (["#6e330f", "#a0602a", "#d1a272", "#ead3b6", "#f5e8d6"], .1, .6),
    "tea":     (["#7e3f0c", "#9a5617", "#b56e25", "#c98536", "#d79b4f"], .25, .3),
}
def tea(scheme):
    cols, trans, sss = SCHEMES[scheme]
    m = bpy.data.materials["Tea"]; nt = m.node_tree
    ramp = next(n for n in nt.nodes if n.type == "VALTORGB")
    for el, c in zip(ramp.color_ramp.elements, cols): el.color = (*hexc(c), 1)
    b = nt.nodes["Principled BSDF"]
    b.inputs["Transmission Weight"].default_value = trans
    b.inputs["Subsurface Weight"].default_value = sss

def lid_and_straw():
    black = mat("LidPlastic", hexc("#141110"), rough=0.12, coat=1.0)
    red = mat("Heart", hexc("#e0182f"), rough=0.25, coat=0.6)
    pink = mat("Straw", hexc("#ff6b9a"), rough=0.35, trans=0.2)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=R_TOP + 0.03)
    dome = bpy.context.active_object; dome.name = "Lid"
    bm = bmesh.new(); bm.from_mesh(dome.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.001], context="VERTS")
    bm.to_mesh(dome.data); bm.free()
    dome.scale = (1, 1, 0.42); dome.data.materials.append(black)
    bpy.ops.mesh.primitive_torus_add(major_radius=R_TOP + 0.03, minor_radius=0.035, major_segments=96, minor_segments=16)
    rim = bpy.context.active_object; rim.name = "LidRim"; rim.data.materials.append(black)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.085)
    heart = bpy.context.active_object; heart.name = "LidHeart"; heart.data.materials.append(red)
    heart.scale = (1, 1, 0.8)
    bpy.ops.object.empty_add(location=(0, 0, 0)); grp = bpy.context.active_object; grp.name = "LidGroup"
    for o in (dome, rim, heart):
        for p in o.data.polygons: p.use_smooth = True
        o.parent = grp                      # group sits at the origin, so local = world
    dome.location = (0, 0, CUP_H)
    rim.location = (0, 0, CUP_H)
    heart.location = (0, 0, CUP_H + (R_TOP + 0.03) * 0.42 + 0.04)
    dome = grp                              # callers move the whole lid via the group
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.07, depth=2.3)
    straw = bpy.context.active_object; straw.name = "XLStraw"; straw.data.materials.append(pink)
    for p in straw.data.polygons: p.use_smooth = True
    straw.rotation_euler = (0, math.radians(10), 0)
    straw.location = (0.22, 0.05, CUP_H - 0.05)
    return dome, straw

def clip(f0, f1):
    sc.frame_start, sc.frame_end = f0, f1
    r.resolution_x = r.resolution_y = 540
    for f in range(1, f1 + 1): sc.frame_set(f)       # simulate the physics for the whole range first (render reads the cache)
    r.filepath = OUT.rstrip("/\\") + "/f####"
    bpy.ops.render.render(animation=True)

def still(frame, w, h, transparent=True):
    for f in range(1, frame + 1): sc.frame_set(f)
    r.resolution_x, r.resolution_y = w, h
    r.film_transparent = transparent
    r.use_motion_blur = False
    r.filepath = OUT
    bpy.ops.render.render(write_still=True)

cy.samples = SAMPLES
r.resolution_percentage = 100

if SHOT == "pearls":           # tapioca pearls dropping into the empty cup
    hide("Pour", "Liquid", "Pop", "Juice")
    look((0, -6.2, 1.25), (0, 0, 0.55), 85, 2.0)
    clip(1, 75)

elif SHOT == "tea":            # freshly brewed tea pouring in
    tea("tea")
    milk = bpy.data.materials["Milk"].node_tree.nodes["Principled BSDF"]      # the stream is tea, not milk
    milk.inputs["Base Color"].default_value = (*hexc("#b56e25"), 1)
    milk.inputs["Subsurface Weight"].default_value = 0.1
    milk.inputs["Transmission Weight"].default_value = 0.45
    hide("Pearl", "Pop", "Juice")
    look((0, -6.4, 1.3), (0, 0, 0.75), 80, 2.4)
    clip(62, 150)

elif SHOT == "topping":        # popping boba drop in, one jumps and bursts
    hide("Pour")
    look((0, -5.2, 2.1), (0, 0, 1.45), 90, 2.4)
    clip(148, 215)

elif SHOT == "seal":           # lid comes down, XL straw goes in
    hide("Pour", "Pop", "Juice")
    tea("sky")
    dome, straw = lid_and_straw()
    for f in range(140, 229):
        k = max(0.0, min(1.0, (f - 152) / 14))
        drop = (1 - k) ** 2 * 1.4 + (0.05 * math.sin((f - 166) * 0.9) * math.exp(-(f - 166) * 0.25) if f >= 166 else 0)
        dome.location = (0, 0, max(0.0, drop)); dome.keyframe_insert("location", frame=f)
        s = max(0.0, min(1.0, (f - 176) / 18)); s = 1 - (1 - s) ** 3
        straw.location = (0.22, 0.05, CUP_H - 0.05 + (1 - s) * 3.0); straw.keyframe_insert("location", frame=f)
    look((0, -6.6, 2.0), (0, 0, 1.15), 72, 2.8)
    clip(146, 214)

elif SHOT == "shake":          # metal shaker shaking (loops seamlessly: whole cycles)
    hide("Cup", "Liquid", "Pearl", "Pour", "Pop", "Juice")
    steel = mat("Steel", hexc("#d9d9de"), rough=0.16, metal=1.0)
    bpy.ops.object.empty_add(location=(0, 0, 0.9)); piv = bpy.context.active_object
    bpy.ops.mesh.primitive_cone_add(vertices=96, radius1=0.34, radius2=0.42, depth=1.3, location=(0, 0, -0.1))
    body = bpy.context.active_object
    bpy.ops.mesh.primitive_cone_add(vertices=96, radius1=0.43, radius2=0.2, depth=0.42, location=(0, 0, 0.76))
    cap = bpy.context.active_object
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.17, depth=0.16, location=(0, 0, 1.03))
    top = bpy.context.active_object
    for o in (body, cap, top):
        o.data.materials.append(steel); o.parent = piv
        for p in o.data.polygons: p.use_smooth = True
    for f in range(1, 61):
        ph = (f - 1) / 60 * 2 * math.pi * 4            # 4 shakes in 2 s
        piv.rotation_euler = (0, math.radians(22) * math.sin(ph), 0)
        piv.location = (0.18 * math.sin(ph), 0, 0.95 + 0.1 * abs(math.sin(ph)))
        piv.keyframe_insert("rotation_euler", frame=f); piv.keyframe_insert("location", frame=f)
    r.motion_blur_shutter = 0.5
    look((0, -6.4, 1.4), (0, 0, 1.0), 70, 2.8)
    clip(1, 60)

elif SHOT.startswith("cup-"):  # product cup, transparent background, for the menu tiles
    hide("Pour", "Pop", "Juice")
    sc.objects["Sweep"].visible_camera = False      # still bounces light, but the background stays transparent
    sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.55
    tea(SHOT[4:])
    lid_and_straw()
    look((0, -9.0, 2.3), (0, 0, 1.3), 100, 8)
    still(228, 480, 640)

elif SHOT.startswith("sprite-"): # single pearl / popping boba for decoration
    hide("Pour", "Liquid", "Cup", "Juice", "Sweep", "Pop", "Pearl")
    name = "Pearl00" if SHOT == "sprite-pearl" else "Pop1"
    o = sc.objects[name]
    o.animation_data_clear(); o.rigid_body and setattr(o.rigid_body, "enabled", False)
    o.hide_render = False; o.location = (0, 0, 1); o.scale = (0.3, 0.3, 0.3)
    look((0, -3, 1.3), (0, 0, 1), 85, 16)
    still(1, 256, 256)
print("SHOT DONE", SHOT)
