import bpy
import bmesh
import math
import os

ASSETS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "app", "src", "main", "assets"))

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def make_mat(name, color, roughness=0.68, metallic=0.0, emission=None, emission_strength=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission is not None:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return m

def add_smooth_sphere(name, loc, scale, mat, segs=16, rings=12, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, radius=1.0, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    o.data.materials.append(mat)
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    return o

def add_tapered_limb(name, loc, r_bottom, r_top, height, mat, segs=12, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cone_add(
        vertices=segs, radius1=r_bottom, radius2=r_top, depth=height,
        location=loc, rotation=rot
    )
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(mat)
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    return o

def add_subsurf_box(name, loc, scale, mat, rot=(0, 0, 0), subsurf_levels=1):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    o.data.materials.append(mat)
    if subsurf_levels > 0:
        mod = o.modifiers.new("Subsurf", "SUBSURF")
        mod.levels = subsurf_levels
        mod.render_levels = subsurf_levels
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier=mod.name)
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    return o

def add_torus_ring(name, loc, major_r, minor_r, mat, rot=(0, 0, 0), maj_seg=14, min_seg=8):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major_r, minor_radius=minor_r,
        major_segments=maj_seg, minor_segments=min_seg,
        location=loc, rotation=rot
    )
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(mat)
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    return o

def join_to_pivot(pivot_name, pivot_loc, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    merged = bpy.context.active_object
    merged.name = pivot_name
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.context.scene.cursor.location = pivot_loc
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    merged.data.polygons.foreach_set("use_smooth", [True] * len(merged.data.polygons))
    merged.data.update()
    return merged

# =============================================================================
# 1. SCULPTED ORGANIC IDENTITY V CHARACTERS (ZERO BLOCKY CUBES!)
# =============================================================================
def build_sculpted_head(skin_mat, hair_mat, button_mat, thread_mat, hat_fn):
    objs = []
    hz = 1.49
    # Sculpted Burton-style porcelain ragdoll head: fuller cranium + soft tapered chin & cheeks
    objs.append(add_smooth_sphere("cranium", (0, 0.005, hz + 0.025), (0.145, 0.138, 0.148), skin_mat, 18, 12))
    objs.append(add_smooth_sphere("jaw", (0, -0.015, hz - 0.055), (0.105, 0.105, 0.095), skin_mat, 14, 10))
    objs.append(add_tapered_limb("neck", (0, 0.005, 1.31), 0.052, 0.044, 0.14, skin_mat, 10))

    socket_mat = make_mat("Eye_Socket", (0.18, 0.15, 0.17), roughness=0.88)
    for side in (-1, 1):
        ex = side * 0.052
        ey = -0.125
        ez = hz + 0.012
        # Soft shaded eye-socket + smooth beveled glossy button eye + rounded ivory X-thread
        objs.append(add_smooth_sphere(f"sock_{side}", (ex, ey + 0.012, ez), (0.036, 0.018, 0.034), socket_mat, 12, 8))
        objs.append(add_tapered_limb(f"btn_{side}", (ex, ey - 0.002, ez), 0.027, 0.025, 0.012, button_mat, 14, rot=(math.pi / 2, 0, 0)))
        objs.append(add_torus_ring(f"btn_rim_{side}", (ex, ey - 0.007, ez), 0.024, 0.004, button_mat, rot=(math.pi / 2, 0, 0), maj_seg=12, min_seg=6))
        objs.append(add_tapered_limb(f"st1_{side}", (ex, ey - 0.012, ez), 0.0032, 0.0032, 0.028, thread_mat, 6, rot=(0, math.radians(45), 0)))
        objs.append(add_tapered_limb(f"st2_{side}", (ex, ey - 0.012, ez), 0.0032, 0.0032, 0.028, thread_mat, 6, rot=(0, math.radians(-45), 0)))
        objs.append(add_smooth_sphere(f"ear_{side}", (side * 0.138, 0.005, hz), (0.020, 0.022, 0.034), skin_mat, 10, 8))

    # Organic sculpted nose & curved stitched mouth seam
    objs.append(add_smooth_sphere("nose", (0, -0.136, hz - 0.022), (0.014, 0.018, 0.018), skin_mat, 10, 8))
    objs.append(add_tapered_limb("mouth", (0, -0.122, hz - 0.068), 0.004, 0.004, 0.066, button_mat, 8, rot=(0, 0, math.pi / 2)))
    for i in (-2, -1, 0, 1, 2):
        objs.append(add_tapered_limb(f"ms_{i}", (i * 0.014, -0.125, hz - 0.068), 0.0025, 0.0025, 0.015, thread_mat, 6))

    hat_fn(objs, hz, hair_mat)
    return join_to_pivot("head", (0, 0, 1.32), objs)

def export_organic_character(filename, spec):
    clear_scene()
    skin = make_mat("Skin_Porcelain", spec["skin"], roughness=0.72)
    coat = make_mat("Coat", spec["coat"], roughness=0.78)
    accent = make_mat("Accent", spec["accent"], roughness=0.68)
    trouser = make_mat("Trouser", spec["trouser"], roughness=0.82)
    boot = make_mat("Boot_Leather", (0.10, 0.075, 0.065), roughness=0.45)
    hair = make_mat("Hair", spec["hair"], roughness=0.82)
    brass = make_mat("Brass", (0.80, 0.64, 0.30), roughness=0.32, metallic=0.88)
    button = make_mat("Button_Black", (0.03, 0.03, 0.04), roughness=0.18, metallic=0.20)
    thread = make_mat("Thread_Ivory", (0.90, 0.86, 0.75), roughness=0.80)

    # 1. SCULPTED TORSO (Tapered Victorian Hourglass / Coat Silhouette!)
    t_objs = [
        add_tapered_limb("upper_torso", (0, 0, 1.11), 0.132, 0.168, 0.30, coat, 14),
        add_smooth_sphere("shoulders", (0, 0, 1.24), (0.195, 0.115, 0.078), coat, 14, 10),
        add_tapered_limb("waist", (0, 0, 0.89), 0.145, 0.125, 0.16, coat, 14),
        add_torus_ring("belt", (0, 0, 0.85), 0.135, 0.024, boot, maj_seg=14, min_seg=8),
        add_subsurf_box("buckle", (0, -0.148, 0.85), (0.055, 0.025, 0.050), brass, subsurf_levels=1),
        add_torus_ring("collar", (0, -0.005, 1.27), 0.095, 0.028, accent, maj_seg=14, min_seg=8),
    ]
    for bz in (1.17, 1.08, 0.99):
        t_objs.append(add_smooth_sphere(f"cbtn_{bz}", (0, -0.148, bz), (0.013, 0.009, 0.013), brass, 8, 6))

    if spec.get("skirt"):
        # Flared smooth Victorian skirt!
        t_objs.append(add_tapered_limb("skirt_main", (0, 0, 0.60), 0.30, 0.135, 0.48, coat, 16))
        t_objs.append(add_torus_ring("skirt_hem", (0, 0, 0.37), 0.30, 0.022, accent, maj_seg=16, min_seg=8))
    else:
        t_objs.append(add_smooth_sphere("pelvis", (0, 0, 0.77), (0.155, 0.115, 0.095), trouser, 14, 10))
        t_objs.append(add_tapered_limb("coattail", (0, 0.04, 0.67), 0.185, 0.145, 0.28, coat, 14))

    if spec.get("scarf"):
        t_objs.append(add_torus_ring("scarf_ring", (0, -0.005, 1.25), 0.108, 0.036, accent, maj_seg=14, min_seg=8))
        t_objs.append(add_subsurf_box("scarf_tail", (0.075, -0.145, 1.07), (0.072, 0.032, 0.26), accent, rot=(0.14, 0.08, 0.12), subsurf_levels=1))
    if spec.get("satchel"):
        t_objs.append(add_subsurf_box("satchel", (0.185, 0.02, 0.80), (0.075, 0.19, 0.17), boot, subsurf_levels=1))
    join_to_pivot("torso", (0, 0, 0.85), t_objs)

    # 2. SCULPTED BUTTON-EYE HEAD
    build_sculpted_head(skin, hair, button, thread, spec["hat_fn"])

    # 3. ORGANIC TAPERED ARMS & HANDS
    for side_name, sx in (("left_arm", -0.21), ("right_arm", 0.21)):
        a_objs = [
            add_smooth_sphere(f"{side_name}_sh", (sx, 0, 1.21), (0.068, 0.068, 0.068), coat, 12, 8),
            add_tapered_limb(f"{side_name}_up", (sx, 0, 1.05), 0.046, 0.056, 0.28, coat, 12),
            add_smooth_sphere(f"{side_name}_el", (sx, 0, 0.91), (0.044, 0.044, 0.044), coat, 10, 8),
            add_tapered_limb(f"{side_name}_lo", (sx, -0.02, 0.80), 0.036, 0.046, 0.23, accent if spec.get("rolled_sleeves") else coat, 12),
        ]
        if spec.get("boxing_gloves"):
            a_objs.append(add_smooth_sphere(f"{side_name}_fist", (sx, -0.035, 0.66), (0.074, 0.082, 0.074), accent, 12, 10))
        else:
            a_objs.append(add_smooth_sphere(f"{side_name}_hand", (sx, -0.03, 0.66), (0.038, 0.042, 0.052), skin, 10, 8))
        join_to_pivot(side_name, (sx, 0, 1.21), a_objs)

    # 4. ORGANIC TAPERED LEGS & CURVED VICTORIAN BOOTS
    for side_name, lx in (("left_leg", -0.092), ("right_leg", 0.092)):
        l_objs = [
            add_tapered_limb(f"{side_name}_th", (lx, 0, 0.54), 0.052, 0.068, 0.36, trouser, 12),
            add_smooth_sphere(f"{side_name}_kn", (lx, 0, 0.36), (0.050, 0.050, 0.050), trouser, 10, 8),
            add_tapered_limb(f"{side_name}_sh", (lx, 0, 0.22), 0.042, 0.052, 0.28, boot, 12),
            add_smooth_sphere(f"{side_name}_ft", (lx, -0.045, 0.055), (0.052, 0.105, 0.048), boot, 12, 8),
        ]
        join_to_pivot(side_name, (lx, 0, 0.72), l_objs)

    out_path = os.path.join(ASSETS_DIR, "characters", filename)
    bpy.ops.export_scene.gltf(filepath=out_path, export_format="GLB", export_materials="EXPORT", export_yup=True)
    print(f"[ORGANIC CHAR] {out_path} ({os.path.getsize(out_path)//1024} KB)", flush=True)

def newsboy_hat(objs, hz, hair_mat):
    cap_mat = make_mat("Newsboy_Cap", (0.24, 0.21, 0.17), roughness=0.85)
    objs.append(add_smooth_sphere("hair_back", (0, 0.045, hz + 0.03), (0.145, 0.128, 0.135), hair_mat, 14, 10))
    objs.append(add_smooth_sphere("cap_crown", (0, 0.01, hz + 0.135), (0.168, 0.178, 0.082), cap_mat, 16, 10))
    objs.append(add_smooth_sphere("cap_visor", (0, -0.135, hz + 0.092), (0.115, 0.082, 0.018), cap_mat, 12, 6, rot=(0.22, 0, 0)))

def schoolmistress_hat(objs, hz, hair_mat):
    spec_brass = make_mat("Spec_Brass", (0.82, 0.68, 0.34), roughness=0.28, metallic=0.92)
    objs.append(add_smooth_sphere("hair_cap", (0, 0.03, hz + 0.048), (0.156, 0.146, 0.154), hair_mat, 16, 10))
    objs.append(add_smooth_sphere("hair_bun", (0, 0.165, hz + 0.09), (0.084, 0.078, 0.084), hair_mat, 14, 10))
    for side in (-1, 1):
        objs.append(add_torus_ring(f"rim_{side}", (side * 0.052, -0.136, hz + 0.012), 0.036, 0.0045, spec_brass, rot=(math.pi / 2, 0, 0), maj_seg=14, min_seg=6))

def boxer_hat(objs, hz, hair_mat):
    bowler_mat = make_mat("Bowler", (0.11, 0.10, 0.12), roughness=0.65)
    objs.append(add_torus_ring("bowler_brim", (0, 0, hz + 0.115), 0.165, 0.026, bowler_mat, maj_seg=16, min_seg=8))
    objs.append(add_smooth_sphere("bowler_dome", (0, 0, hz + 0.165), (0.148, 0.152, 0.108), bowler_mat, 16, 10))
    for side in (-1, 1):
        objs.append(add_smooth_sphere(f"stache_{side}", (side * 0.038, -0.135, hz - 0.045), (0.044, 0.014, 0.016), hair_mat, 10, 6, rot=(0, 0, side * -0.25)))

export_organic_character("newsboy.glb", {
    "skin": (0.84, 0.78, 0.70), "coat": (0.28, 0.23, 0.18), "accent": (0.62, 0.13, 0.12),
    "trouser": (0.18, 0.17, 0.17), "hair": (0.24, 0.15, 0.09), "scarf": True, "satchel": True, "hat_fn": newsboy_hat,
})
export_organic_character("schoolmistress.glb", {
    "skin": (0.88, 0.83, 0.78), "coat": (0.36, 0.10, 0.14), "accent": (0.86, 0.82, 0.74),
    "trouser": (0.14, 0.12, 0.14), "hair": (0.09, 0.08, 0.09), "skirt": True, "hat_fn": schoolmistress_hat,
})
export_organic_character("boxer.glb", {
    "skin": (0.80, 0.71, 0.62), "coat": (0.20, 0.25, 0.30), "accent": (0.85, 0.78, 0.65),
    "trouser": (0.16, 0.14, 0.13), "hair": (0.15, 0.10, 0.08), "rolled_sleeves": True, "boxing_gloves": True, "hat_fn": boxer_hat,
})

# =============================================================================
# 2. FIRST-PERSON HUNTER LEATHER-GLOVED RIGHT HAND + GOTHIC SCYTHE-CLEAVER
# =============================================================================
def build_gloved_hand_objs(is_right, glove_mat, coat_mat, cuff_mat, brass_mat):
    sx = 1.0 if is_right else -1.0
    objs = [
        # Victorian dark coat forearm sleeve extending back toward player (+Y in Blender -> -Z/back in glTF)
        add_tapered_limb("sleeve", (0, 0.24, -0.02), 0.056, 0.044, 0.28, coat_mat, 14, rot=(math.pi / 2 + 0.12, 0, 0)),
        # Crimson-gold Victorian cuff & brass cufflink
        add_torus_ring("cuff", (0, 0.105, -0.008), 0.046, 0.011, cuff_mat, rot=(math.pi / 2, 0, 0), maj_seg=14, min_seg=8),
        add_smooth_sphere("cufflink", (sx * 0.052, 0.105, -0.008), (0.010, 0.010, 0.010), brass_mat, 8, 6),
        # Sculpted leather-gloved palm gripping the handle
        add_smooth_sphere("palm", (sx * 0.012, 0.025, -0.005), (0.042, 0.056, 0.036), glove_mat, 12, 10),
        # Thumb curled over top of grip
        add_smooth_sphere("thumb", (-sx * 0.026, 0.005, 0.022), (0.016, 0.036, 0.015), glove_mat, 10, 8, rot=(0.25, 0, sx * 0.35)),
    ]
    # 4 curled leather-gloved fingers wrapping around grip
    for fi, fy in enumerate((-0.022, 0.002, 0.026, 0.048)):
        objs.append(add_torus_ring(f"finger_{fi}", (0, fy, -0.006), 0.032, 0.0105, glove_mat, rot=(0, math.pi / 2, 0), maj_seg=10, min_seg=6))
    return objs

clear_scene()
glove = make_mat("Hunter_Glove", (0.08, 0.07, 0.08), roughness=0.42, metallic=0.08)
coat = make_mat("Hunter_Coat", (0.11, 0.09, 0.12), roughness=0.82)
cuff = make_mat("Hunter_Cuff", (0.48, 0.10, 0.10), roughness=0.60)
iron = make_mat("Forged_Iron", (0.18, 0.19, 0.22), roughness=0.32, metallic=0.90)
blade_edge = make_mat("Crimson_Edge", (0.82, 0.12, 0.10), roughness=0.22, metallic=0.65, emission=(0.85, 0.10, 0.08), emission_strength=1.1)
brass = make_mat("Weapon_Brass", (0.82, 0.66, 0.30), roughness=0.30, metallic=0.90)
leather = make_mat("Grip_Leather", (0.20, 0.11, 0.07), roughness=0.72)

r_objs = build_gloved_hand_objs(True, glove, coat, cuff, brass)
r_objs += [
    add_tapered_limb("grip", (0, 0.02, 0), 0.020, 0.022, 0.22, leather, 12, rot=(math.pi / 2, 0, 0)),
    add_smooth_sphere("pommel", (0, 0.135, 0), (0.028, 0.028, 0.028), brass, 12, 8),
    add_torus_ring("guard", (0, -0.085, 0), 0.055, 0.013, brass, rot=(math.pi / 2, 0, 0), maj_seg=14, min_seg=8),
    # Smooth curved Gothic cleaver blade (subdivided organic curve, zero blocky boxes!)
    add_subsurf_box("blade_main", (0, -0.28, 0.010), (0.016, 0.38, 0.082), iron, subsurf_levels=1),
    add_subsurf_box("blade_tip", (0, -0.45, -0.028), (0.014, 0.13, 0.105), iron, rot=(0.35, 0, 0), subsurf_levels=1),
    add_subsurf_box("blood_edge", (0, -0.29, -0.036), (0.010, 0.38, 0.022), blade_edge, subsurf_levels=1),
]
join_to_pivot("HunterRightHandCleaver", (0, 0, 0), r_objs)
out_w = os.path.join(ASSETS_DIR, "props", "stationmaster_punch.glb")
bpy.ops.export_scene.gltf(filepath=out_w, export_format="GLB", export_materials="EXPORT", export_yup=True)
print(f"[ORGANIC HAND+CLEAVER] {out_w} ({os.path.getsize(out_w)//1024} KB)", flush=True)

# =============================================================================
# 3. FIRST-PERSON HUNTER LEATHER-GLOVED LEFT HAND + GOTHIC RED STORM LANTERN
# =============================================================================
clear_scene()
glove = make_mat("Hunter_Glove_L", (0.08, 0.07, 0.08), roughness=0.42, metallic=0.08)
coat = make_mat("Hunter_Coat_L", (0.11, 0.09, 0.12), roughness=0.82)
cuff = make_mat("Hunter_Cuff_L", (0.48, 0.10, 0.10), roughness=0.60)
brass = make_mat("Lantern_Brass", (0.76, 0.58, 0.25), roughness=0.35, metallic=0.88)
w_iron = make_mat("Lantern_Iron", (0.12, 0.12, 0.14), roughness=0.42, metallic=0.85)
ruby_glow = make_mat("Ruby_Flame", (0.95, 0.22, 0.14), roughness=0.15, emission=(1.0, 0.22, 0.12), emission_strength=2.4)

l_objs = build_gloved_hand_objs(False, glove, coat, cuff, brass)
# Ornate Gothic Red Storm Lantern hanging below gloved hand (-Z in Blender -> -Y in glTF)
l_objs += [
    add_torus_ring("bail", (0, -0.03, -0.055), 0.055, 0.008, brass, rot=(0, math.pi / 2, 0), maj_seg=14, min_seg=6),
    add_tapered_limb("cap_cone", (0, -0.03, -0.12), 0.105, 0.032, 0.075, w_iron, 12),
    add_tapered_limb("glass_core", (0, -0.03, -0.22), 0.068, 0.078, 0.155, ruby_glow, 12),
    add_tapered_limb("base_foot", (0, -0.03, -0.32), 0.098, 0.078, 0.052, w_iron, 12),
    add_torus_ring("mid_ring", (0, -0.03, -0.22), 0.086, 0.008, brass, maj_seg=12, min_seg=6),
]
for ci in range(4):
    ang = ci * (math.pi / 2) + math.pi / 4
    l_objs.append(add_tapered_limb(f"bar_{ci}", (math.cos(ang) * 0.082, -0.03 + math.sin(ang) * 0.082, -0.22), 0.007, 0.007, 0.17, w_iron, 6))

join_to_pivot("HunterLeftHandLantern", (0, 0, 0), l_objs)
out_l = os.path.join(ASSETS_DIR, "props", "stationmaster_lantern.glb")
bpy.ops.export_scene.gltf(filepath=out_l, export_format="GLB", export_materials="EXPORT", export_yup=True)
print(f"[ORGANIC HAND+LANTERN] {out_l} ({os.path.getsize(out_l)//1024} KB)", flush=True)

# =============================================================================
# 4. ORGANIC BLOOD SPLATTER POOL + DROPLETS (REPLACES BLOCKY RED BRICKS!)
# =============================================================================
clear_scene()
blood_mat = make_mat("Wet_Blood", (0.48, 0.02, 0.02), roughness=0.14, metallic=0.05, emission=(0.38, 0.02, 0.02), emission_strength=0.45)
b_objs = [
    add_smooth_sphere("pool_main", (0.0, 0.0, 0.004), (0.16, 0.21, 0.006), blood_mat, 14, 6),
    add_smooth_sphere("pool_lobe1", (0.11, -0.09, 0.004), (0.09, 0.11, 0.005), blood_mat, 10, 6),
    add_smooth_sphere("pool_lobe2", (-0.10, 0.10, 0.004), (0.08, 0.12, 0.005), blood_mat, 10, 6),
    add_smooth_sphere("drop1", (0.18, 0.12, 0.004), (0.038, 0.045, 0.004), blood_mat, 8, 5),
    add_smooth_sphere("drop2", (-0.17, -0.14, 0.004), (0.032, 0.036, 0.004), blood_mat, 8, 5),
    add_smooth_sphere("drop3", (0.04, -0.24, 0.004), (0.028, 0.042, 0.004), blood_mat, 8, 5),
]
join_to_pivot("BloodSplatter", (0, 0, 0), b_objs)
out_b = os.path.join(ASSETS_DIR, "props", "blood_splatter.glb")
bpy.ops.export_scene.gltf(filepath=out_b, export_format="GLB", export_materials="EXPORT", export_yup=True)
print(f"[ORGANIC BLOOD] {out_b} ({os.path.getsize(out_b)//1024} KB)", flush=True)

# =============================================================================
# 5. CURVED GLOWING SLASH CRESCENT ARC (REPLACES BLOCKY SLASH BAR!)
# =============================================================================
clear_scene()
arc_mat = make_mat("Slash_Glow", (0.95, 0.12, 0.10), roughness=0.2, emission=(1.0, 0.15, 0.10), emission_strength=2.5)
mesh = bpy.data.meshes.new("SlashCrescentMesh")
bm = bmesh.new()
segs = 14
inner_verts, outer_verts = [], []
for i in range(segs + 1):
    t = i / segs
    ang = (t - 0.5) * math.radians(115)
    taper = math.sin(t * math.pi)
    r_in = 0.62 - taper * 0.04
    r_out = 0.62 + taper * 0.18
    inner_verts.append(bm.verts.new((math.sin(ang) * r_in, -math.cos(ang) * r_in + 0.62, 0.0)))
    outer_verts.append(bm.verts.new((math.sin(ang) * r_out, -math.cos(ang) * r_out + 0.62, 0.0)))
for i in range(segs):
    bm.faces.new((inner_verts[i], outer_verts[i], outer_verts[i + 1], inner_verts[i + 1]))
bm.to_mesh(mesh)
bm.free()
arc_obj = bpy.data.objects.new("SlashCrescent", mesh)
bpy.context.collection.objects.link(arc_obj)
arc_obj.data.materials.append(arc_mat)
arc_obj.data.polygons.foreach_set("use_smooth", [True] * len(arc_obj.data.polygons))
out_s = os.path.join(ASSETS_DIR, "props", "slash_crescent.glb")
bpy.ops.export_scene.gltf(filepath=out_s, export_format="GLB", export_materials="EXPORT", export_yup=True)
print(f"[ORGANIC SLASH] {out_s} ({os.path.getsize(out_s)//1024} KB)", flush=True)
