import bpy
import bmesh
import math
import os

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "app", "src", "main", "assets"))
TEX_DIR = os.path.join(SCRIPT_DIR, "textures")

# =============================================================================
# COORDINATE CONVENTION (Blender -> glTF export_yup=True):
#   Blender +X -> glTF +X (Right)
#   Blender +Y -> glTF -Z (FORWARD away from viewer)
#   Blender -Y -> glTF +Z (BACKWARD toward viewer)
#   Blender +Z -> glTF +Y (UP)
# =============================================================================

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def make_mat(name, color, roughness=0.62, metallic=0.0, emission=None, emission_strength=1.0, normal_tex=None, normal_strength=0.8):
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
    if normal_tex is not None:
        tex_path = os.path.join(TEX_DIR, normal_tex)
        if os.path.exists(tex_path):
            img = bpy.data.images.load(tex_path, check_existing=True)
            img.colorspace_settings.name = 'Non-Color'
            tex_node = nt.nodes.new("ShaderNodeTexImage")
            tex_node.image = img
            nmap = nt.nodes.new("ShaderNodeNormalMap")
            nmap.inputs["Strength"].default_value = normal_strength
            nt.links.new(tex_node.outputs["Color"], nmap.inputs["Color"])
            nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return m

def set_smooth(obj):
    obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))

def add_sphere(name, loc, scale, mat, segs=16, rings=12, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, radius=1.0, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    o.data.materials.append(mat)
    set_smooth(o)
    return o

def add_cone(name, loc, r_bottom, r_top, height, mat, segs=14, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cone_add(vertices=segs, radius1=r_bottom, radius2=r_top, depth=height, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(mat)
    set_smooth(o)
    return o

def add_cyl(name, loc, radius, height, mat, segs=14, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=segs, radius=radius, depth=height, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(mat)
    set_smooth(o)
    return o

def add_torus(name, loc, major_r, minor_r, mat, rot=(0, 0, 0), maj_seg=16, min_seg=8):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major_r, minor_radius=minor_r,
        major_segments=maj_seg, minor_segments=min_seg,
        location=loc, rotation=rot
    )
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(mat)
    set_smooth(o)
    return o

def add_bevel_box(name, loc, size, mat, rot=(0, 0, 0), bevel_width=0.025, segments=2):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    mod = o.modifiers.new("Bevel", "BEVEL")
    mod.width = bevel_width
    mod.segments = segments
    mod.limit_method = 'ANGLE'
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=mod.name)
    o.data.materials.append(mat)
    set_smooth(o)
    return o

def add_subsurf_box(name, loc, scale, mat, rot=(0, 0, 0), levels=1):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    mod = o.modifiers.new("Subsurf", "SUBSURF")
    mod.levels = levels
    mod.render_levels = levels
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=mod.name)
    o.data.materials.append(mat)
    set_smooth(o)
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
    set_smooth(merged)
    merged.data.update()
    return merged

def export_glb(rel_path):
    out_path = os.path.join(ASSETS_DIR, rel_path)
    bpy.ops.export_scene.gltf(filepath=out_path, export_format="GLB", export_materials="EXPORT", export_yup=True)
    print(f"[AAA GLB] {rel_path} ({os.path.getsize(out_path)//1024} KB)", flush=True)


# =============================================================================
# 1. FIRST-PERSON HUNTER LEATHER-GLOVED RIGHT HAND + SLEEK GOTHIC REAPER BLADE
#    Origin (0, 0, 0) = center of sculpted black-leather gloved fist!
#    BOTH gloved fingers, knuckles, crimson-gold Victorian cuff AND blade are clearly visible!
# =============================================================================
def build_articulated_gloved_hand(is_right, glove_mat, coat_mat, cuff_mat, brass_mat):
    sx = 1.0 if is_right else -1.0
    objs = [
        # Tailored Victorian charcoal-burgundy coat forearm sleeve extending back (-Y) and slightly down
        add_cone("sleeve", (sx * 0.075, -0.175, -0.055), 0.038, 0.052, 0.26, coat_mat, 14,
                 rot=(math.pi / 2 + 0.20, 0, sx * 0.30)),
        # Ornate crimson velvet cuff + double gold braid rings + brass cufflink
        add_torus("cuff_velvet", (sx * 0.012, -0.068, -0.016), 0.042, 0.013, cuff_mat,
                  rot=(math.pi / 2 + 0.14, 0, sx * -0.08), maj_seg=16, min_seg=8),
        add_torus("cuff_gold_a", (sx * 0.010, -0.056, -0.013), 0.043, 0.0045, brass_mat,
                  rot=(math.pi / 2 + 0.14, 0, sx * -0.08), maj_seg=16, min_seg=6),
        add_torus("cuff_gold_b", (sx * 0.015, -0.080, -0.019), 0.044, 0.0040, brass_mat,
                  rot=(math.pi / 2 + 0.14, 0, sx * -0.08), maj_seg=16, min_seg=6),
        add_sphere("cufflink", (sx * 0.054, -0.068, -0.014), (0.010, 0.010, 0.010), brass_mat, 10, 8),
        # Sculpted leather-gloved wrist & back of hand
        add_sphere("wrist", (sx * 0.008, -0.032, -0.008), (0.036, 0.036, 0.030), glove_mat, 12, 8),
        add_sphere("palm", (sx * 0.014, 0.006, 0.000), (0.040, 0.048, 0.034), glove_mat, 14, 10),
        # Prominent gloved thumb gripping over top-inner hilt
        add_sphere("thumb_mc", (-sx * 0.022, 0.002, 0.016), (0.018, 0.026, 0.016), glove_mat, 10, 8),
        add_sphere("thumb_px", (-sx * 0.026, 0.026, 0.026), (0.014, 0.022, 0.014), glove_mat, 10, 8, rot=(0.25, 0, -sx * 0.3)),
        add_sphere("thumb_tip", (-sx * 0.014, 0.044, 0.028), (0.012, 0.016, 0.012), glove_mat, 10, 8),
    ]
    # 4 individually articulated gloved fingers with knuckle bumps wrapping around the grip!
    for fi, fy in enumerate((-0.020, 0.002, 0.024, 0.044)):
        r = 0.030 - abs(fi - 1.5) * 0.002
        objs.append(add_sphere(f"knuckle_{fi}", (sx * 0.038, fy, 0.014), (0.014, 0.012, 0.014), glove_mat, 10, 8))
        objs.append(add_torus(f"finger_{fi}", (0.0, fy, -0.004), r, 0.0105, glove_mat,
                              rot=(0, math.pi / 2, 0), maj_seg=12, min_seg=6))
    return objs

def build_hunter_right_hand_cleaver():
    clear_scene()
    glove = make_mat("Hunter_Glove", (0.08, 0.065, 0.07), roughness=0.38, metallic=0.12, normal_tex="tex_tweed_normal.png", normal_strength=0.45)
    coat = make_mat("Hunter_Coat", (0.11, 0.055, 0.075), roughness=0.84)
    cuff = make_mat("Hunter_Cuff", (0.56, 0.08, 0.10), roughness=0.55)
    brass = make_mat("Weapon_Brass", (0.82, 0.64, 0.26), roughness=0.26, metallic=0.92)
    steel = make_mat("Forged_Steel", (0.36, 0.39, 0.44), roughness=0.24, metallic=0.94, normal_tex="tex_iron_riveted_normal.png", normal_strength=0.35)
    ebony = make_mat("Hilt_Ebony", (0.09, 0.055, 0.04), roughness=0.55)
    crimson_edge = make_mat("Crimson_Edge", (0.95, 0.12, 0.10), roughness=0.18, metallic=0.50,
                            emission=(0.95, 0.10, 0.08), emission_strength=1.8)

    objs = build_articulated_gloved_hand(True, glove, coat, cuff, brass)

    # Compact ribbed ebony grip held firmly inside the gloved hand
    objs += [
        add_cyl("grip", (0, 0.012, 0.01), 0.016, 0.16, ebony, 12, rot=(-0.32, 0, 0)),
        add_sphere("pommel", (0, -0.018, -0.075), (0.022, 0.022, 0.026), brass, 12, 8),
        # Ornate Victorian Gothic filigree crossguard + knuckle bow
        add_bevel_box("crossguard", (0, 0.048, 0.095), (0.032, 0.115, 0.018), brass, rot=(-0.32, 0, 0), bevel_width=0.005),
        add_torus("guard_scroll", (0, 0.052, 0.10), 0.028, 0.0055, brass, rot=(0, math.pi / 2, 0), maj_seg=14, min_seg=6),
    ]

    # Sleek, wickedly curved Gothic Executioner Reaper Blade (refined proportions, NOT a fat cartoon banana!)
    mesh = bpy.data.meshes.new("GothicReaperBlade")
    bm = bmesh.new()
    spine = [
        (0.045, 0.10), (0.095, 0.18), (0.155, 0.25), (0.225, 0.30), (0.305, 0.31), (0.365, 0.26)
    ]
    edge = [
        (0.078, 0.085), (0.135, 0.148), (0.198, 0.205), (0.262, 0.242), (0.318, 0.248), (0.365, 0.26)
    ]
    half_t = 0.0085
    n = len(spine)
    sL, sR, eM = [], [], []
    for i in range(n):
        t = half_t * (1.0 - 0.72 * (i / (n - 1)))
        sy, sz = spine[i]
        ey, ez = edge[i]
        sL.append(bm.verts.new((-t, sy, sz)))
        sR.append(bm.verts.new((t, sy, sz)))
        eM.append(bm.verts.new((0.0, ey, ez)))
    for i in range(n - 1):
        bm.faces.new((sL[i], sL[i + 1], sR[i + 1], sR[i]))
        bm.faces.new((sL[i], eM[i], eM[i + 1], sL[i + 1]))
        bm.faces.new((sR[i], sR[i + 1], eM[i + 1], eM[i]))
    bm.faces.new((sL[0], sR[0], eM[0]))
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    blade_obj = bpy.data.objects.new("ReaperBlade", mesh)
    bpy.context.collection.objects.link(blade_obj)
    blade_obj.data.materials.append(steel)
    set_smooth(blade_obj)
    objs.append(blade_obj)

    # Thin razor-sharp glowing crimson blood-edge along the inner curve
    for i in range(n - 1):
        y0, z0 = edge[i]
        y1, z1 = edge[i + 1]
        my, mz = (y0 + y1) * 0.5, (z0 + z1) * 0.5
        seg_len = math.hypot(y1 - y0, z1 - z0)
        ang = math.atan2(y1 - y0, z1 - z0)
        objs.append(add_cyl(f"edge_glow_{i}", (0, my, mz), 0.0032, seg_len * 1.04, crimson_edge, 8, rot=(-ang, 0, 0)))

    for ry, rz in ((0.11, 0.165), (0.175, 0.23), (0.245, 0.275)):
        objs.append(add_sphere(f"rivet_{ry:.2f}", (0, ry, rz), (0.009, 0.007, 0.007), brass, 8, 6))

    join_to_pivot("HunterRightHandCleaver", (0, 0, 0), objs)
    export_glb("props/stationmaster_punch.glb")


# =============================================================================
# 2. FIRST-PERSON HUNTER LEATHER-GLOVED LEFT HAND + COMPACT GOTHIC STORM LANTERN
# =============================================================================
def build_hunter_left_hand_lantern():
    clear_scene()
    glove = make_mat("Hunter_Glove_L", (0.08, 0.065, 0.07), roughness=0.38, metallic=0.12, normal_tex="tex_tweed_normal.png", normal_strength=0.45)
    coat = make_mat("Hunter_Coat_L", (0.11, 0.055, 0.075), roughness=0.84)
    cuff = make_mat("Hunter_Cuff_L", (0.56, 0.08, 0.10), roughness=0.55)
    brass = make_mat("Lantern_Brass", (0.82, 0.64, 0.26), roughness=0.26, metallic=0.92)
    iron = make_mat("Lantern_Iron", (0.14, 0.15, 0.18), roughness=0.38, metallic=0.88)
    ruby_glass = make_mat("Ruby_Glass", (0.95, 0.14, 0.10), roughness=0.12,
                          emission=(1.0, 0.16, 0.08), emission_strength=3.6)
    flame_core = make_mat("Flame_Core", (1.0, 0.85, 0.45), roughness=0.10,
                          emission=(1.0, 0.80, 0.35), emission_strength=5.0)

    objs = build_articulated_gloved_hand(False, glove, coat, cuff, brass)

    # Compact, finely proportioned Gothic Storm Lantern held forward (+Y=0.07) right below gloved fist!
    ly = 0.072
    objs += [
        add_torus("bail", (0, 0.036, -0.022), 0.038, 0.006, brass, rot=(0.45, math.pi / 2, 0), maj_seg=14, min_seg=6),
        add_cone("spire_top", (0, ly, -0.044), 0.022, 0.006, 0.032, brass, 10),
        add_cone("cap_roof", (0, ly, -0.074), 0.068, 0.022, 0.042, iron, 8),
        add_torus("top_ring", (0, ly, -0.095), 0.062, 0.0065, brass, maj_seg=14, min_seg=6),
        add_cone("glass_body", (0, ly, -0.142), 0.042, 0.050, 0.092, ruby_glass, 14),
        add_sphere("inner_flame", (0, ly, -0.140), (0.018, 0.018, 0.032), flame_core, 10, 8),
        add_torus("bot_ring", (0, ly, -0.188), 0.054, 0.007, brass, maj_seg=14, min_seg=6),
        add_cone("base_foot", (0, ly, -0.208), 0.064, 0.048, 0.032, iron, 8),
    ]
    for i in range(4):
        ang = i * (math.pi / 2) + math.pi / 4
        rx = math.cos(ang) * 0.054
        ry = ly + math.sin(ang) * 0.054
        objs.append(add_cyl(f"rib_{i}", (rx, ry, -0.142), 0.0055, 0.098, iron, 6))

    join_to_pivot("HunterLeftHandLantern", (0, 0, 0), objs)
    export_glb("props/stationmaster_lantern.glb")


# =============================================================================
# 3. HIGH-CRAFT IDENTITY V TIM BURTON RAGDOLL CHARACTERS (NORMAL-MAPPED FABRIC!)
# =============================================================================
def build_burton_head(skin_mat, hair_mat, button_mat, thread_mat, hat_fn):
    objs = []
    hz = 1.52
    # Slightly larger expressive Tim Burton ragdoll head with cheekbones & tapered chin
    objs.append(add_sphere("cranium", (0, 0.006, hz + 0.028), (0.156, 0.146, 0.158), skin_mat, 18, 14))
    objs.append(add_sphere("jaw", (0, -0.022, hz - 0.058), (0.108, 0.108, 0.096), skin_mat, 16, 12))
    objs.append(add_cone("neck", (0, 0.005, 1.36), 0.058, 0.048, 0.24, skin_mat, 12))

    # Tousled Gothic hair bangs framing the forehead & temples (eliminates bald egg look!)
    for bx, by, bz, rz in (
        (-0.08, -0.115, hz + 0.105, 0.45),
        (-0.025, -0.128, hz + 0.118, 0.15),
        (0.035, -0.126, hz + 0.115, -0.20),
        (0.085, -0.112, hz + 0.102, -0.48),
        (-0.135, -0.04, hz + 0.04, 0.25),
        (0.135, -0.04, hz + 0.04, -0.25),
    ):
        objs.append(add_cone(f"bang_{bx:.2f}", (bx, by, bz), 0.034, 0.006, 0.095, hair_mat, 8, rot=(0.45, rz, 0)))

    socket_mat = make_mat("Eye_Socket", (0.16, 0.13, 0.16), roughness=0.88)
    rim_ivory = make_mat("Btn_Rim", (0.88, 0.84, 0.76), roughness=0.40)

    for side in (-1, 1):
        ex = side * 0.056
        ey = -0.134
        ez = hz + 0.012
        # Deep Burtonesque eye shadows + large glossy black button eyes + crisp ivory X-thread
        objs.append(add_sphere(f"sock_{side}", (ex, ey + 0.014, ez), (0.044, 0.020, 0.042), socket_mat, 12, 8))
        objs.append(add_cyl(f"btn_{side}", (ex, ey - 0.004, ez), 0.035, 0.014, button_mat, 16, rot=(math.pi / 2, 0, 0)))
        objs.append(add_torus(f"btn_rim_{side}", (ex, ey - 0.009, ez), 0.033, 0.0055, rim_ivory, rot=(math.pi / 2, 0, 0), maj_seg=14, min_seg=6))
        objs.append(add_cyl(f"st1_{side}", (ex, ey - 0.015, ez), 0.0046, 0.038, thread_mat, 6, rot=(0, math.radians(45), 0)))
        objs.append(add_cyl(f"st2_{side}", (ex, ey - 0.015, ez), 0.0046, 0.038, thread_mat, 6, rot=(0, math.radians(-45), 0)))
        objs.append(add_sphere(f"ear_{side}", (side * 0.148, 0.005, hz), (0.022, 0.024, 0.036), skin_mat, 10, 8))

    # Sculpted nose & stitched Burtonesque ragdoll grin
    objs.append(add_sphere("nose", (0, -0.148, hz - 0.024), (0.014, 0.018, 0.018), skin_mat, 10, 8))
    objs.append(add_cyl("mouth", (0, -0.132, hz - 0.070), 0.0048, 0.076, button_mat, 8, rot=(0, 0.08, math.pi / 2)))
    for i in (-2, -1, 0, 1, 2):
        objs.append(add_cyl(f"ms_{i}", (i * 0.016, -0.135, hz - 0.070 + i * 0.0015), 0.003, 0.018, thread_mat, 6))

    hat_fn(objs, hz, hair_mat)
    return join_to_pivot("head", (0, 0, 1.32), objs)

def export_burton_character(filename, spec):
    clear_scene()
    skin = make_mat("Skin_Porcelain", spec["skin"], roughness=0.66)
    coat = make_mat("Coat", spec["coat"], roughness=0.76, normal_tex="tex_tweed_normal.png", normal_strength=0.75)
    vest = make_mat("Vest", spec["vest"], roughness=0.70, normal_tex="tex_linen_normal.png", normal_strength=0.55)
    accent = make_mat("Accent", spec["accent"], roughness=0.62, normal_tex="tex_velvet_normal.png", normal_strength=0.65)
    trouser = make_mat("Trouser", spec["trouser"], roughness=0.80, normal_tex="tex_tweed_normal.png", normal_strength=0.6)
    boot = make_mat("Boot_Leather", (0.14, 0.095, 0.075), roughness=0.40)
    hair = make_mat("Hair", spec["hair"], roughness=0.80)
    brass = make_mat("Brass", (0.86, 0.68, 0.30), roughness=0.26, metallic=0.90)
    button = make_mat("Button_Black", (0.03, 0.03, 0.04), roughness=0.14, metallic=0.25)
    thread = make_mat("Thread_Ivory", (0.96, 0.94, 0.88), roughness=0.65)

    # 1. TAILORED VICTORIAN HOURGLASS TORSO + SCULPTED LAPELS & FLARED COATTAIL/SKIRT
    t_objs = [
        add_cone("upper_torso", (0, 0, 1.12), 0.130, 0.185, 0.32, coat, 16),
        add_cone("chest_vest", (0, -0.115, 1.17), 0.025, 0.095, 0.20, vest, 4, rot=(0.14, 0, math.pi / 4)),
        add_sphere("shoulders", (0, 0, 1.25), (0.218, 0.120, 0.084), coat, 16, 10),
        # Sculpted V-shaped Victorian coat lapels!
        add_bevel_box("lapel_L", (-0.082, -0.132, 1.18), (0.058, 0.025, 0.165), coat, rot=(0.12, 0.35, 0.25), bevel_width=0.008),
        add_bevel_box("lapel_R", (0.082, -0.132, 1.18), (0.058, 0.025, 0.165), coat, rot=(0.12, -0.35, -0.25), bevel_width=0.008),
        add_cone("waist", (0, 0, 0.90), 0.148, 0.124, 0.18, coat, 16),
        add_torus("belt", (0, 0, 0.86), 0.138, 0.024, boot, maj_seg=16, min_seg=8),
        add_bevel_box("buckle", (0, -0.152, 0.86), (0.062, 0.030, 0.054), brass, bevel_width=0.008),
        add_torus("collar", (0, -0.005, 1.29), 0.100, 0.030, accent, maj_seg=16, min_seg=8),
    ]
    for bz in (1.18, 1.09, 1.00):
        t_objs.append(add_sphere(f"cbtn_{bz}", (0, -0.154, bz), (0.014, 0.010, 0.014), brass, 8, 6))

    if spec.get("skirt"):
        t_objs.append(add_cone("skirt_main", (0, 0, 0.57), 0.38, 0.142, 0.56, coat, 20))
        t_objs.append(add_torus("skirt_hem", (0, 0, 0.30), 0.38, 0.026, accent, maj_seg=20, min_seg=8))
        # Victorian ivory apron panel in front
        t_objs.append(add_cone("apron", (0, -0.06, 0.62), 0.24, 0.11, 0.44, vest, 14))
    else:
        t_objs.append(add_sphere("pelvis", (0, 0, 0.77), (0.160, 0.122, 0.102), trouser, 14, 10))
        t_objs.append(add_cone("coattail", (0, 0.045, 0.65), 0.235, 0.145, 0.36, coat, 16))

    if spec.get("scarf"):
        t_objs.append(add_torus("scarf_ring", (0, -0.005, 1.27), 0.118, 0.044, accent, maj_seg=16, min_seg=8))
        t_objs.append(add_subsurf_box("scarf_tail", (0.075, -0.158, 1.05), (0.088, 0.038, 0.30), accent, rot=(0.16, 0.10, 0.14), levels=1))
    if spec.get("satchel"):
        t_objs.append(add_bevel_box("satchel", (0.195, 0.02, 0.79), (0.085, 0.22, 0.19), boot, bevel_width=0.018))
        t_objs.append(add_bevel_box("satchel_clasp", (0.240, 0.02, 0.80), (0.02, 0.06, 0.05), brass, bevel_width=0.004))
    join_to_pivot("torso", (0, 0, 0.85), t_objs)

    # 2. SCULPTED BUTTON-EYE HEAD WITH TOUSLED HAIR
    build_burton_head(skin, hair, button, thread, spec["hat_fn"])

    # 3. OVERLAPPING ORGANIC ARMS WITH SLIGHT NATURAL ELBOW BEND
    for side_name, sx in (("left_arm", -0.205), ("right_arm", 0.205)):
        sleeve_mat = vest if spec.get("rolled_sleeves") else coat
        a_objs = [
            add_sphere(f"{side_name}_sh", (sx, 0, 1.22), (0.076, 0.076, 0.076), coat, 12, 10),
            add_cone(f"{side_name}_up", (sx, 0.005, 1.06), 0.050, 0.064, 0.30, coat, 12),
            add_sphere(f"{side_name}_el", (sx, 0.008, 0.91), (0.048, 0.048, 0.048), sleeve_mat, 10, 8),
            add_cone(f"{side_name}_lo", (sx, -0.028, 0.80), 0.040, 0.050, 0.25, sleeve_mat, 12, rot=(0.24, 0, 0)),
            add_torus(f"{side_name}_cuff", (sx, -0.052, 0.70), 0.044, 0.013, accent, maj_seg=12, min_seg=6),
        ]
        if spec.get("boxing_gloves"):
            a_objs.append(add_sphere(f"{side_name}_fist", (sx, -0.068, 0.65), (0.084, 0.090, 0.082), accent, 14, 10))
        else:
            a_objs.append(add_sphere(f"{side_name}_hand", (sx, -0.062, 0.65), (0.042, 0.046, 0.056), skin, 10, 8))
        join_to_pivot(side_name, (sx, 0, 1.22), a_objs)

    # 4. OVERLAPPING ORGANIC LEGS & LACED VICTORIAN BOOTS
    for side_name, lx in (("left_leg", -0.095), ("right_leg", 0.095)):
        l_objs = [
            add_sphere(f"{side_name}_hip", (lx, 0, 0.72), (0.072, 0.072, 0.072), trouser, 10, 8),
            add_cone(f"{side_name}_th", (lx, 0, 0.54), 0.056, 0.074, 0.38, trouser, 12),
            add_sphere(f"{side_name}_kn", (lx, -0.008, 0.36), (0.054, 0.054, 0.054), trouser, 10, 8),
            add_cone(f"{side_name}_sh", (lx, 0, 0.21), 0.046, 0.058, 0.30, boot, 12),
            add_torus(f"{side_name}_bootrim", (lx, 0, 0.34), 0.056, 0.012, accent, maj_seg=12, min_seg=6),
            add_sphere(f"{side_name}_ft", (lx, -0.052, 0.056), (0.056, 0.118, 0.052), boot, 12, 8),
        ]
        join_to_pivot(side_name, (lx, 0, 0.72), l_objs)

    export_glb(f"characters/{filename}")

def newsboy_hat(objs, hz, hair_mat):
    cap_mat = make_mat("Newsboy_Cap", (0.14, 0.17, 0.24), roughness=0.80, normal_tex="tex_tweed_normal.png", normal_strength=0.65)
    objs.append(add_sphere("hair_back", (0, 0.048, hz + 0.03), (0.156, 0.136, 0.144), hair_mat, 14, 10))
    objs.append(add_sphere("cap_crown", (0, 0.01, hz + 0.142), (0.180, 0.192, 0.090), cap_mat, 16, 10))
    objs.append(add_sphere("cap_visor", (0, -0.145, hz + 0.096), (0.125, 0.088, 0.020), cap_mat, 12, 6, rot=(0.22, 0, 0)))

def schoolmistress_hat(objs, hz, hair_mat):
    spec_brass = make_mat("Spec_Brass", (0.90, 0.74, 0.34), roughness=0.25, metallic=0.92)
    objs.append(add_sphere("hair_cap", (0, 0.032, hz + 0.050), (0.166, 0.156, 0.164), hair_mat, 16, 10))
    objs.append(add_sphere("hair_bun", (0, 0.175, hz + 0.092), (0.092, 0.084, 0.092), hair_mat, 14, 10))
    for side in (-1, 1):
        objs.append(add_torus(f"rim_{side}", (side * 0.056, -0.148, hz + 0.012), 0.040, 0.005, spec_brass, rot=(math.pi / 2, 0, 0), maj_seg=14, min_seg=6))

def boxer_hat(objs, hz, hair_mat):
    bowler_mat = make_mat("Bowler", (0.16, 0.15, 0.18), roughness=0.58)
    band_mat = make_mat("Bowler_Band", (0.72, 0.14, 0.14), roughness=0.52)
    objs.append(add_torus("bowler_brim", (0, 0, hz + 0.120), 0.176, 0.028, bowler_mat, maj_seg=16, min_seg=8))
    objs.append(add_sphere("bowler_dome", (0, 0, hz + 0.172), (0.158, 0.162, 0.114), bowler_mat, 16, 10))
    objs.append(add_torus("bowler_band", (0, 0, hz + 0.142), 0.156, 0.012, band_mat, maj_seg=16, min_seg=6))
    for side in (-1, 1):
        objs.append(add_sphere(f"stache_{side}", (side * 0.042, -0.148, hz - 0.045), (0.050, 0.016, 0.018), hair_mat, 10, 6, rot=(0, 0, side * -0.25)))


if __name__ == "__main__":
    build_hunter_right_hand_cleaver()
    build_hunter_left_hand_lantern()
    export_burton_character("newsboy.glb", {
        "skin": (0.90, 0.86, 0.82), "coat": (0.13, 0.16, 0.24), "vest": (0.86, 0.82, 0.72),
        "accent": (0.84, 0.10, 0.10), "trouser": (0.12, 0.13, 0.16), "hair": (0.18, 0.12, 0.08),
        "scarf": True, "satchel": True, "hat_fn": newsboy_hat,
    })
    export_burton_character("schoolmistress.glb", {
        "skin": (0.92, 0.88, 0.85), "coat": (0.44, 0.08, 0.14), "vest": (0.92, 0.89, 0.82),
        "accent": (0.94, 0.91, 0.85), "trouser": (0.14, 0.10, 0.14), "hair": (0.08, 0.07, 0.08),
        "skirt": True, "hat_fn": schoolmistress_hat,
    })
    export_burton_character("boxer.glb", {
        "skin": (0.88, 0.80, 0.72), "coat": (0.12, 0.26, 0.28), "vest": (0.90, 0.87, 0.78),
        "accent": (0.85, 0.12, 0.12), "trouser": (0.15, 0.14, 0.14), "hair": (0.12, 0.08, 0.06),
        "rolled_sleeves": True, "boxing_gloves": True, "hat_fn": boxer_hat,
    })
    print("=== UPGRADED FPS HANDS + TEXTURED IDENTITY V CHARACTERS EXPORTED ===")
