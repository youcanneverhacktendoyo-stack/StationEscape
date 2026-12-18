import bpy
import math
import os

ASSETS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "app", "src", "main", "assets"))

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def make_mat(name, color, roughness=0.72, metallic=0.0, emission=None, emission_strength=1.0):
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

def add_box(name, loc, scale, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    o.data.materials.append(mat)
    return o

def add_cyl(name, loc, r, h, mat, segs=10, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=segs, radius=r, depth=h, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(mat)
    return o

def add_sphere(name, loc, scale, mat, segs=12, rings=8):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, radius=1.0, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    o.data.materials.append(mat)
    return o

def join_to_pivot(pivot_name, pivot_loc, objs):
    """Join all objs into a single mesh whose origin is at pivot_loc, named pivot_name."""
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    merged = bpy.context.active_object
    merged.name = pivot_name
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    # Move origin to pivot_loc
    bpy.context.scene.cursor.location = pivot_loc
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    # Crisp stylized shading
    merged.data.polygons.foreach_set("use_smooth", [False] * len(merged.data.polygons))
    merged.data.update()
    return merged

def build_button_eye_head(skin_mat, hair_mat, button_mat, thread_mat, hat_fn):
    objs = []
    # Slightly oversized Tim Burton / Identity V stitched ragdoll head (Y-forward is -Y in Blender -> +Z in glTF? Wait: existing characters face +Y or -Y; let's check: face -Y so in glTF Y-up it faces +Z!)
    # In Blender Z-up -> glTF Y-up: Blender (x, y, z) -> glTF (x, z, -y). So facing -Y in Blender faces +Z in glTF (forward!).
    head_z = 1.48
    objs.append(add_sphere("skull", (0, 0, head_z), (0.145, 0.135, 0.165), skin_mat, 14, 10))
    objs.append(add_cyl("neck", (0, 0, 1.30), 0.052, 0.12, skin_mat, 8))

    # Recessed dark eye-sockets + iconic jet-black glossy BUTTON EYES with X-stitch ivory threads!
    socket_mat = make_mat("Socket", (0.16, 0.14, 0.16), roughness=0.9)
    for side in (-1, 1):
        ex = side * 0.052
        ey = -0.124
        ez = head_z + 0.015
        objs.append(add_sphere(f"sock_{side}", (ex, ey + 0.008, ez), (0.036, 0.018, 0.036), socket_mat, 10, 6))
        objs.append(add_cyl(f"btn_{side}", (ex, ey - 0.004, ez), 0.028, 0.014, button_mat, 12, rot=(math.pi / 2, 0, 0)))
        # Ivory X-stitch across each button eye!
        objs.append(add_box(f"st1_{side}", (ex, ey - 0.013, ez), (0.030, 0.005, 0.006), thread_mat, rot=(0, math.radians(45), 0)))
        objs.append(add_box(f"st2_{side}", (ex, ey - 0.013, ez), (0.030, 0.005, 0.006), thread_mat, rot=(0, math.radians(-45), 0)))
        # Ears
        objs.append(add_sphere(f"ear_{side}", (side * 0.142, 0.0, head_z), (0.022, 0.025, 0.035), skin_mat, 8, 6))

    # Stitched ragdoll mouth seam + small vertical stitches
    objs.append(add_box("mouth_line", (0, -0.128, head_z - 0.068), (0.072, 0.008, 0.007), button_mat))
    for i in (-2, -1, 0, 1, 2):
        objs.append(add_box(f"mst_{i}", (i * 0.015, -0.130, head_z - 0.068), (0.005, 0.008, 0.018), thread_mat))
    # Small stitched ragdoll nose
    objs.append(add_box("nose", (0, -0.138, head_z - 0.022), (0.018, 0.022, 0.024), skin_mat))

    # Character-specific hair & Victorian headgear
    hat_fn(objs, head_z, hair_mat)
    return join_to_pivot("head", (0, 0, 1.32), objs)

def export_character(filename, spec):
    clear_scene()
    skin = make_mat("Skin_Porcelain", spec["skin"], roughness=0.78)
    coat = make_mat("Coat", spec["coat"], roughness=0.82)
    accent = make_mat("Accent", spec["accent"], roughness=0.70)
    trouser = make_mat("Trouser", spec["trouser"], roughness=0.85)
    boot = make_mat("Boot_Leather", (0.11, 0.08, 0.07), roughness=0.55)
    hair = make_mat("Hair", spec["hair"], roughness=0.85)
    brass = make_mat("Brass", (0.76, 0.60, 0.28), roughness=0.35, metallic=0.85)
    button = make_mat("Button_Black", (0.04, 0.04, 0.05), roughness=0.22, metallic=0.15)
    thread = make_mat("Thread_Ivory", (0.88, 0.84, 0.72), roughness=0.85)

    # 1. TORSO
    t_objs = []
    # Tapered Victorian coat/bodice + waist belt + brass buttons + stitch patch
    t_objs.append(add_box("chest", (0, 0, 1.08), (0.34, 0.21, 0.38), coat))
    t_objs.append(add_box("waist", (0, 0, 0.85), (0.28, 0.18, 0.14), coat))
    t_objs.append(add_box("belt", (0, 0, 0.84), (0.30, 0.20, 0.055), boot))
    t_objs.append(add_box("buckle", (0, -0.105, 0.84), (0.07, 0.02, 0.06), brass))
    t_objs.append(add_box("collar", (0, -0.02, 1.27), (0.24, 0.19, 0.07), accent))
    for bz in (1.16, 1.07, 0.98):
        t_objs.append(add_cyl(f"cbtn_{bz}", (0, -0.11, bz), 0.015, 0.012, brass, 8, rot=(math.pi / 2, 0, 0)))
    # Skirt or coat tails
    if spec.get("skirt"):
        t_objs.append(add_cyl("skirt", (0, 0, 0.62), 0.26, 0.44, coat, 12))
        t_objs.append(add_cyl("skirt_trim", (0, 0, 0.41), 0.27, 0.04, accent, 12))
    else:
        t_objs.append(add_box("pelvis", (0, 0, 0.74), (0.30, 0.19, 0.14), trouser))
        t_objs.append(add_box("coattail_l", (-0.09, 0.07, 0.68), (0.14, 0.06, 0.24), coat))
        t_objs.append(add_box("coattail_r", (0.09, 0.07, 0.68), (0.14, 0.06, 0.24), coat))
    if spec.get("scarf"):
        t_objs.append(add_box("scarf_neck", (0, -0.02, 1.25), (0.26, 0.22, 0.08), accent))
        t_objs.append(add_box("scarf_tail", (0.08, -0.12, 1.06), (0.08, 0.04, 0.28), accent, rot=(0.12, 0, 0.15)))
    if spec.get("satchel"):
        t_objs.append(add_box("satchel", (0.19, 0.02, 0.80), (0.08, 0.20, 0.18), boot))
        t_objs.append(add_box("strap", (0, -0.11, 1.04), (0.36, 0.02, 0.04), boot, rot=(0, math.radians(-42), 0)))
    torso = join_to_pivot("torso", (0, 0, 0.84), t_objs)

    # 2. HEAD (Iconic Identity V Button Eyes + Stitches!)
    head = build_button_eye_head(skin, hair, button, thread, spec["hat_fn"])

    # 3. ARMS (left_arm, right_arm)
    for side_name, sx in (("left_arm", -0.22), ("right_arm", 0.22)):
        a_objs = []
        a_objs.append(add_sphere(f"{side_name}_sh", (sx, 0, 1.20), (0.072, 0.072, 0.072), coat, 8, 6))
        a_objs.append(add_cyl(f"{side_name}_up", (sx, 0, 1.04), 0.052, 0.28, coat, 8))
        a_objs.append(add_cyl(f"{side_name}_lo", (sx, -0.02, 0.82), 0.044, 0.24, accent if spec.get("rolled_sleeves") else coat, 8))
        if spec.get("boxing_gloves"):
            a_objs.append(add_sphere(f"{side_name}_fist", (sx, -0.03, 0.68), (0.078, 0.082, 0.078), accent, 10, 8))
        else:
            a_objs.append(add_sphere(f"{side_name}_hand", (sx, -0.03, 0.68), (0.045, 0.045, 0.055), skin, 8, 6))
        join_to_pivot(side_name, (sx, 0, 1.20), a_objs)

    # 4. LEGS (left_leg, right_leg)
    for side_name, lx in (("left_leg", -0.095), ("right_leg", 0.095)):
        l_objs = []
        l_objs.append(add_cyl(f"{side_name}_th", (lx, 0, 0.52), 0.062, 0.36, trouser, 8))
        l_objs.append(add_cyl(f"{side_name}_sh", (lx, 0, 0.24), 0.050, 0.28, boot, 8))
        l_objs.append(add_box(f"{side_name}_ft", (lx, -0.045, 0.06), (0.095, 0.19, 0.09), boot))
        join_to_pivot(side_name, (lx, 0, 0.72), l_objs)

    out_path = os.path.join(ASSETS_DIR, "characters", filename)
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        export_materials="EXPORT",
        export_yup=True,
    )
    print(f"[IDV CHAR] Exported {out_path} ({os.path.getsize(out_path)//1024} KB)", flush=True)

def newsboy_hat(objs, hz, hair_mat):
    cap_mat = make_mat("Newsboy_Cap", (0.24, 0.21, 0.17), roughness=0.88)
    objs.append(add_sphere("hair_back", (0, 0.04, hz + 0.03), (0.148, 0.13, 0.135), hair_mat, 10, 6))
    objs.append(add_sphere("cap_crown", (0, 0.01, hz + 0.13), (0.17, 0.18, 0.085), cap_mat, 12, 6))
    objs.append(add_box("cap_visor", (0, -0.15, hz + 0.09), (0.19, 0.12, 0.025), cap_mat, rot=(0.18, 0, 0)))

def schoolmistress_hat(objs, hz, hair_mat):
    spec_brass = make_mat("Spec_Brass", (0.78, 0.64, 0.32), roughness=0.3, metallic=0.9)
    objs.append(add_sphere("hair_cap", (0, 0.03, hz + 0.05), (0.156, 0.145, 0.155), hair_mat, 12, 8))
    objs.append(add_sphere("hair_bun", (0, 0.16, hz + 0.09), (0.085, 0.08, 0.085), hair_mat, 10, 6))
    # Victorian wire spectacles framing her button eyes
    for side in (-1, 1):
        objs.append(add_cyl(f"rim_{side}", (side * 0.052, -0.136, hz + 0.015), 0.038, 0.008, spec_brass, 12, rot=(math.pi / 2, 0, 0)))
    objs.append(add_box("bridge", (0, -0.140, hz + 0.015), (0.04, 0.008, 0.008), spec_brass))

def boxer_hat(objs, hz, hair_mat):
    bowler_mat = make_mat("Bowler", (0.12, 0.11, 0.12), roughness=0.72)
    objs.append(add_cyl("bowler_brim", (0, 0, hz + 0.11), 0.195, 0.022, bowler_mat, 14))
    objs.append(add_sphere("bowler_dome", (0, 0, hz + 0.17), (0.145, 0.15, 0.105), bowler_mat, 12, 6))
    # Handlebar mustache!
    for side in (-1, 1):
        objs.append(add_box(f"stache_{side}", (side * 0.042, -0.136, hz - 0.046), (0.068, 0.018, 0.022), hair_mat, rot=(0, 0, side * -0.22)))

# Build all 3 Identity V Gothic Button-Eye Survivors!
export_character("newsboy.glb", {
    "skin": (0.82, 0.76, 0.68),
    "coat": (0.28, 0.24, 0.19),
    "accent": (0.58, 0.14, 0.12),  # Crimson scarf
    "trouser": (0.19, 0.18, 0.17),
    "hair": (0.24, 0.15, 0.09),
    "scarf": True,
    "satchel": True,
    "hat_fn": newsboy_hat,
})

export_character("schoolmistress.glb", {
    "skin": (0.86, 0.81, 0.76),
    "coat": (0.34, 0.11, 0.14),    # Burgundy-black Victorian bodice & skirt
    "accent": (0.84, 0.80, 0.72),  # Ivory lace collar
    "trouser": (0.14, 0.12, 0.14),
    "hair": (0.10, 0.08, 0.09),
    "skirt": True,
    "hat_fn": schoolmistress_hat,
})

export_character("boxer.glb", {
    "skin": (0.78, 0.69, 0.60),
    "coat": (0.20, 0.24, 0.28),    # Slate-blue Victorian vest
    "accent": (0.82, 0.75, 0.62),  # Wrapped linen bandages / boxing fists
    "trouser": (0.16, 0.14, 0.13),
    "hair": (0.16, 0.11, 0.08),
    "rolled_sleeves": True,
    "boxing_gloves": True,
    "hat_fn": boxer_hat,
})

# 4. Upgrade Hunter Weapon -> Menacing Gothic Iron Rail-Cleaver (stationmaster_punch.glb)
clear_scene()
iron = make_mat("Forged_Iron", (0.16, 0.17, 0.20), roughness=0.38, metallic=0.88)
blade_edge = make_mat("Crimson_Edge", (0.72, 0.12, 0.10), roughness=0.25, metallic=0.65, emission=(0.75, 0.10, 0.08), emission_strength=0.85)
brass = make_mat("Weapon_Brass", (0.78, 0.62, 0.28), roughness=0.32, metallic=0.88)
leather = make_mat("Grip_Leather", (0.18, 0.10, 0.07), roughness=0.78)
w_objs = [
    # Leather-wrapped handle & pommel
    add_cyl("grip", (0, 0.05, 0), 0.022, 0.22, leather, 10, rot=(math.pi / 2, 0, 0)),
    add_sphere("pommel", (0, 0.17, 0), (0.032, 0.032, 0.032), brass, 10, 8),
    # Ornate brass crossguard
    add_box("guard", (0, -0.06, 0), (0.12, 0.025, 0.065), brass),
    # Heavy curved Gothic rail-cleaver spine & blade extending forward (-Y in Blender -> +Z/fwd)
    add_box("blade_spine", (0, -0.26, 0.022), (0.018, 0.38, 0.048), iron),
    add_box("blade_body", (0, -0.28, -0.012), (0.012, 0.36, 0.072), iron),
    add_box("blade_hook", (0, -0.45, -0.035), (0.014, 0.09, 0.11), iron, rot=(0.25, 0, 0)),
    # Glowing crimson blood-stained cutting edge
    add_box("blood_edge", (0, -0.29, -0.050), (0.008, 0.36, 0.016), blade_edge),
]
join_to_pivot("HunterCleaver", (0, 0, 0), w_objs)
out_w = os.path.join(ASSETS_DIR, "props", "stationmaster_punch.glb")
bpy.ops.export_scene.gltf(filepath=out_w, export_format="GLB", export_materials="EXPORT", export_yup=True)
print(f"[IDV WEAPON] Exported {out_w} ({os.path.getsize(out_w)//1024} KB)", flush=True)

# 5. Build Sculpted Dark Weathered Gothic Vault Window (props/vault_window.glb)
clear_scene()
v_objs = []
mat_dark_stone = pbr("vw_dark_stone", (0.14, 0.145, 0.16), roughness=0.84)
mat_bevel_trim = pbr("vw_trim", (0.19, 0.185, 0.195), roughness=0.72)
mat_wrought = pbr("vw_iron", (0.05, 0.055, 0.065), metallic=0.88, roughness=0.38)
mat_brass_sill = pbr("vw_brass", (0.58, 0.42, 0.16), metallic=0.88, roughness=0.32)

# Solid dark weathered Gothic stone sill & wall base (Y: 0 .. 1.05)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.50))
o = bpy.context.active_object; o.scale = (1.76, 0.46, 1.00); apply_all(o); assign_mat(o, mat_dark_stone); v_objs.append(o)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 1.04))
o = bpy.context.active_object; o.scale = (1.90, 0.58, 0.12); apply_all(o); assign_mat(o, mat_bevel_trim); v_objs.append(o)
# Brass worn vault-bar across the sill (clear visual cue for vaulting!)
bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.04, depth=1.56, location=(0, 0, 1.12), rotation=(0, math.pi / 2, 0))
o = bpy.context.active_object; apply_all(o); assign_mat(o, mat_brass_sill); v_objs.append(o)

# Fluted dark Gothic stone side jambs + capital blocks
for sx in (-0.86, 0.86):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(sx, 0, 1.85))
    o = bpy.context.active_object; o.scale = (0.28, 0.48, 1.65); apply_all(o); assign_mat(o, mat_dark_stone); v_objs.append(o)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(sx, 0, 2.66))
    o = bpy.context.active_object; o.scale = (0.36, 0.56, 0.16); apply_all(o); assign_mat(o, mat_bevel_trim); v_objs.append(o)

# Pointed Gothic Arch lintel (left & right angled stone voussoirs)
for sx, ang in ((-0.46, 0.46), (0.46, -0.46)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(sx, 0, 2.94), rotation=(0, ang, 0))
    o = bpy.context.active_object; o.scale = (1.06, 0.48, 0.24); apply_all(o); assign_mat(o, mat_dark_stone); v_objs.append(o)
# Keystone crest
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 3.16))
o = bpy.context.active_object; o.scale = (0.26, 0.54, 0.30); apply_all(o); assign_mat(o, mat_bevel_trim); v_objs.append(o)

# Broken wrought-iron Gothic spear finials hanging from upper arch
for bx in (-0.42, 0.0, 0.42):
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.022, depth=0.44, location=(bx, 0, 2.62))
    o = bpy.context.active_object; apply_all(o); assign_mat(o, mat_wrought); v_objs.append(o)

join_to_pivot("VaultWindow", (0, 0, 0), v_objs)
out_v = os.path.join(ASSETS_DIR, "props", "vault_window.glb")
bpy.ops.export_scene.gltf(filepath=out_v, export_format='GLB', use_selection=True)
print(f"[GLB] Exported Sculpted Gothic VaultWindow -> {out_v}")
