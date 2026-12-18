"""
StationEscape · Supplement Asset Builder (2026-12-17)

Fills the gap list found by rendering every shipped GLB against the acceptance
checklist in Art/Concepts-to-Game.md:

  1. Rebuilds the three survivors so their signature concept props / silhouettes
     actually exist (while preserving the six rig node names the Kotlin runtime
     rotates: head / torso / left_arm / right_arm / left_leg / right_leg):
       - newsboy      : tweed cap, old jacket + knickerbockers/stockings,
                        leather satchel + strap, folded newspaper in hand
       - schoolmistress: DEEP GREEN Victorian dress (was pink/red), real hat
                        with band + feather, brass-rim glasses, handbag
       - boxer        : waistcoat over shirt, rolled sleeves, cloth hand wraps
                        (replaces the giant pink gloves), leather suitcase
       - vault_window: the shipped mesh was geometrically exploded (floating
                        keystone + splayed lintels + hanging rods); rebuilt as a
                        clean Gothic pointed-arch vault frame.
  2. Adds two missing concept props:
       - props/paper_ticket.glb      (concept 10: ticket punch + ticket)
       - props/leather_suitcase.glb  (concept 05/11: boxer leather case)

Run with the project Blender (5.3):
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
      --python GothicStation/blender/build_supplement_assets.py

The script only depends on build_aaa_idv_assets.py helpers in the same folder.
"""

import math
import os
import sys
import traceback
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

import bpy  # noqa: E402
import build_aaa_idv_assets as aaa  # noqa: E402

# Reuse the proven primitives / materials / GLB exporter from the AAA builder.
mat = aaa.make_mat
sph = aaa.add_sphere
cone = aaa.add_cone
cyl = aaa.add_cyl
tor = aaa.add_torus
box = aaa.add_bevel_box
join_pivot = aaa.join_to_pivot
export_glb = aaa.export_glb

PI = math.pi


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def beam(name, p0, p1, w, d, material, bevel=0.008):
    """Rectangular beam whose local Z axis runs p0 -> p1 (Blender Z-up)."""
    a = Vector(p0)
    b = Vector(p1)
    mid = (a + b) * 0.5
    length = (b - a).length
    rot = (b - a).to_track_quat('Z', 'Y').to_euler()
    return box(name, mid, (w, d, length), material, rot=rot,
               bevel_width=bevel, segments=2)


def button_materials():
    button = mat("Button_Black_S", (0.03, 0.03, 0.04), roughness=0.14, metallic=0.25)
    thread = mat("Thread_Ivory_S", (0.96, 0.94, 0.88), roughness=0.65)
    return button, thread


def brass_mat(name="Brass_S", color=(0.86, 0.68, 0.30)):
    return mat(name, color, roughness=0.24, metallic=0.92)


def leather_mat(name="Leather_S", color=(0.24, 0.14, 0.08)):
    return mat(name, color, roughness=0.48, metallic=0.05)


# ---------------------------------------------------------------------------
# Shared articulated limb builders (node names MUST stay left_arm/right_arm/
# left_leg/right_leg; origins sit at shoulder / hip for X-axis swing).
# ---------------------------------------------------------------------------

def build_arm(side_name, sx, skin, sleeve, cuff, hand, extra=None,
              rolled=False, wrap=None):
    o = [
        sph(f"{side_name}_sh", (sx, 0.0, 1.22), (0.076, 0.076, 0.076), sleeve, 12, 10),
        cone(f"{side_name}_up", (sx, 0.005, 1.06), 0.050, 0.064, 0.30, sleeve, 12),
        sph(f"{side_name}_el", (sx, 0.008, 0.91), (0.048, 0.048, 0.048), sleeve, 10, 8),
    ]
    if rolled:
        # Thick rolled shirt cuff + cloth-wrapped forearm + wrapped fist.
        o += [
            tor(f"{side_name}_roll", (sx, 0.004, 0.93), 0.052, 0.021, cuff,
                maj_seg=14, min_seg=8),
            cone(f"{side_name}_wrap", (sx, -0.028, 0.79), 0.040, 0.050, 0.24, wrap, 12,
                 rot=(0.24, 0.0, 0.0)),
        ]
        for i, z in enumerate((0.735, 0.790, 0.845)):
            o.append(tor(f"{side_name}_wrapring_{i}", (sx, -0.045, z), 0.044, 0.006,
                         wrap, rot=(0.24, 0.0, 0.0), maj_seg=12, min_seg=6))
        o.append(sph(f"{side_name}_fist", (sx, -0.062, 0.65),
                     (0.048, 0.052, 0.058), hand, 12, 8))
    else:
        o += [
            cone(f"{side_name}_lo", (sx, -0.028, 0.80), 0.040, 0.050, 0.25, sleeve, 12,
                 rot=(0.24, 0.0, 0.0)),
            tor(f"{side_name}_cuff", (sx, -0.052, 0.70), 0.044, 0.013, cuff,
                maj_seg=12, min_seg=6),
            sph(f"{side_name}_hand", (sx, -0.062, 0.65), (0.042, 0.046, 0.056),
                skin, 10, 8),
        ]
    if extra:
        o.extend(extra)
    return join_pivot(side_name, (sx, 0.0, 1.22), o)


def build_leg(side_name, lx, hip, thigh, knee, calf, boot, trim,
              knicker=False):
    o = [sph(f"{side_name}_hip", (lx, 0.0, 0.72), (0.072, 0.072, 0.072), hip, 10, 8)]
    if knicker:
        # Puffy Victorian knickerbocker + knee band + long stocking.
        o += [
            cone(f"{side_name}_breeches", (lx, 0.0, 0.57), 0.080, 0.088, 0.30, thigh, 12),
            tor(f"{side_name}_kneeband", (lx, 0.0, 0.43), 0.063, 0.014, knee,
                maj_seg=12, min_seg=6),
            cone(f"{side_name}_stocking", (lx, 0.0, 0.27), 0.040, 0.052, 0.30, calf, 12),
        ]
    else:
        o += [
            cone(f"{side_name}_thigh", (lx, 0.0, 0.54), 0.056, 0.074, 0.38, thigh, 12),
            sph(f"{side_name}_knee", (lx, -0.008, 0.36), (0.054, 0.054, 0.054), thigh, 10, 8),
            cone(f"{side_name}_shin", (lx, 0.0, 0.21), 0.046, 0.058, 0.30, calf, 12),
            tor(f"{side_name}_bootrim", (lx, 0.0, 0.34), 0.056, 0.012, trim,
                maj_seg=12, min_seg=6),
        ]
    o.append(sph(f"{side_name}_foot", (lx, -0.052, 0.056),
                 (0.056, 0.118, 0.052), boot, 12, 8))
    return join_pivot(side_name, (lx, 0.0, 0.72), o)


# ---------------------------------------------------------------------------
# Reusable props
# ---------------------------------------------------------------------------

def suitcase_parts(prefix, cx, cy, z_body, w, h, d, leather, dark, brass):
    """Victorian leather suitcase; z_body is the body centre."""
    top = z_body + h * 0.5
    o = [
        box(f"{prefix}_body", (cx, cy, z_body), (w, d, h), leather,
            bevel_width=0.028, segments=3),
        # lid seam around the upper quarter
        box(f"{prefix}_seam_f", (cx, cy - d * 0.5 - 0.004, z_body + h * 0.20),
            (w * 0.96, 0.012, 0.020), dark, bevel_width=0.004),
        box(f"{prefix}_seam_b", (cx, cy + d * 0.5 + 0.004, z_body + h * 0.20),
            (w * 0.96, 0.012, 0.020), dark, bevel_width=0.004),
        # centre carry handle
        tor(f"{prefix}_handle", (cx, cy, top + 0.058), w * 0.135, 0.012, dark,
            rot=(PI / 2, 0.0, 0.0), maj_seg=14, min_seg=7),
    ]
    # two brass latch plates
    for sx in (-w * 0.24, w * 0.24):
        o.append(box(f"{prefix}_latch_{sx:.2f}",
                     (cx + sx, cy - d * 0.5 - 0.014, top - 0.055),
                     (0.052, 0.020, 0.075), brass, bevel_width=0.008))
    # handle mounts
    for sx in (-w * 0.135, w * 0.135):
        o.append(cyl(f"{prefix}_hmount_{sx:.2f}", (cx + sx, cy, top + 0.014),
                     0.015, 0.032, brass, 10))
    # four brass corner guards on the lid
    for sx in (-w * 0.5 + 0.035, w * 0.5 - 0.035):
        for sy in (-d * 0.5 + 0.03, d * 0.5 - 0.03):
            o.append(box(f"{prefix}_corner_{sx:.2f}_{sy:.2f}",
                         (cx + sx, cy + sy, top - 0.012),
                         (0.055, 0.050, 0.045), brass, bevel_width=0.008))
    return o


# ---------------------------------------------------------------------------
# 1. NEWSBOY — cap, old tweed jacket, knickerbockers, satchel, newspaper
# ---------------------------------------------------------------------------

def build_newsboy():
    aaa.clear_scene()
    skin = mat("Nb_Skin", (0.90, 0.86, 0.82), roughness=0.66)
    coat = mat("Nb_Coat", (0.10, 0.13, 0.21), roughness=0.80,
               normal_tex="tex_tweed_normal.png", normal_strength=0.8)
    coat_d = mat("Nb_CoatDark", (0.065, 0.085, 0.145), roughness=0.82,
                 normal_tex="tex_tweed_normal.png", normal_strength=0.7)
    shirt = mat("Nb_Shirt", (0.86, 0.82, 0.72), roughness=0.72,
                normal_tex="tex_linen_normal.png", normal_strength=0.5)
    scarf = mat("Nb_Scarf", (0.72, 0.09, 0.09), roughness=0.60,
                normal_tex="tex_velvet_normal.png", normal_strength=0.55)
    breeches = mat("Nb_Breeches", (0.15, 0.16, 0.21), roughness=0.82,
                   normal_tex="tex_tweed_normal.png", normal_strength=0.7)
    stocking = mat("Nb_Stocking", (0.09, 0.09, 0.12), roughness=0.88)
    boot = leather_mat("Nb_Boot", (0.13, 0.085, 0.06))
    bag = leather_mat("Nb_Satchel", (0.30, 0.18, 0.10))
    brass = brass_mat("Nb_Brass")
    paper = mat("Nb_Paper", (0.93, 0.89, 0.78), roughness=0.92)
    ink = mat("Nb_Ink", (0.22, 0.20, 0.17), roughness=0.9)
    hair = mat("Nb_Hair", (0.18, 0.12, 0.08), roughness=0.80)
    btn, thread = button_materials()

    aaa.build_burton_head(skin, hair, btn, thread, aaa.newsboy_hat)

    # --- Tailored jacket torso (hip-length, NOT a dress) ---
    t = [
        cone("upper_torso", (0, 0, 1.12), 0.130, 0.185, 0.32, coat, 16),
        sph("shoulders", (0, 0, 1.25), (0.218, 0.120, 0.084), coat, 16, 10),
        cone("shirt_front", (0, -0.115, 1.17), 0.025, 0.092, 0.18, shirt, 4,
             rot=(0.14, 0, PI / 4)),
        box("lapel_L", (-0.082, -0.132, 1.18), (0.058, 0.025, 0.165), coat_d,
            rot=(0.12, 0.35, 0.25), bevel_width=0.008),
        box("lapel_R", (0.082, -0.132, 1.18), (0.058, 0.025, 0.165), coat_d,
            rot=(0.12, -0.35, -0.25), bevel_width=0.008),
        cone("waist", (0, 0, 0.90), 0.148, 0.124, 0.18, coat, 16),
        tor("belt", (0, 0, 0.86), 0.138, 0.024, boot, maj_seg=16, min_seg=8),
        box("buckle", (0, -0.152, 0.86), (0.062, 0.030, 0.054), brass, bevel_width=0.008),
        # red neckerchief: wrapped collar + knot + two tails
        tor("scarf_collar", (0, -0.005, 1.292), 0.101, 0.030, scarf, maj_seg=16, min_seg=8),
        sph("scarf_knot", (0, -0.128, 1.245), (0.036, 0.028, 0.030), scarf, 12, 8),
        box("scarf_tail_L", (-0.022, -0.150, 1.145), (0.042, 0.020, 0.150), scarf,
            rot=(0.10, 0.0, 0.10), bevel_width=0.010),
        box("scarf_tail_R", (0.026, -0.148, 1.150), (0.042, 0.020, 0.135), scarf,
            rot=(0.10, 0.0, -0.16), bevel_width=0.010),
    ]
    for i, bz in enumerate((1.18, 1.09, 1.00)):
        t.append(sph(f"cbtn_{i}", (0, -0.154, bz), (0.014, 0.010, 0.014), brass, 8, 6))
    # short jacket skirt ending at the hip
    t.append(cone("jacket_skirt", (0, 0, 0.755), 0.188, 0.148, 0.20, coat, 16))
    t.append(tor("jacket_hem", (0, 0, 0.660), 0.182, 0.014, coat_d, maj_seg=18, min_seg=6))
    # leather satchel at the right hip + cross-body strap
    t += [
        beam("satchel_strap", (-0.155, -0.150, 1.255), (0.185, -0.120, 0.855),
             0.046, 0.014, bag, bevel=0.006),
        box("satchel", (0.205, -0.005, 0.735), (0.092, 0.205, 0.175), bag,
            bevel_width=0.020, segments=3),
        box("satchel_flap", (0.205, -0.108, 0.775), (0.098, 0.022, 0.095), bag,
            bevel_width=0.012),
        box("satchel_clasp", (0.205, -0.123, 0.745), (0.026, 0.014, 0.036), brass,
            bevel_width=0.005),
    ]
    join_pivot("torso", (0, 0, 0.85), t)

    # Folded newspaper carried in the LEFT hand (swings with the arm pivot).
    news = [
        box("news_paper", (-0.235, -0.078, 0.565), (0.158, 0.052, 0.218), paper,
            rot=(0.05, 0.0, -0.07), bevel_width=0.006),
        box("news_fold", (-0.235, -0.107, 0.565), (0.010, 0.006, 0.190), ink,
            rot=(0.05, 0.0, -0.07), bevel_width=0.002),
    ]
    for i, z in enumerate((0.625, 0.588, 0.551, 0.514)):
        news.append(box(f"news_line_{i}", (-0.235, -0.108, z),
                        (0.112, 0.005, 0.010), ink,
                        rot=(0.05, 0.0, -0.07), bevel_width=0.002))

    build_arm("left_arm", -0.205, skin, coat, coat_d, skin, extra=news)
    build_arm("right_arm", 0.205, skin, coat, coat_d, skin)
    build_leg("left_leg", -0.095, breeches, breeches, coat_d, stocking, boot, boot,
              knicker=True)
    build_leg("right_leg", 0.095, breeches, breeches, coat_d, stocking, boot, boot,
              knicker=True)

    export_glb("characters/newsboy.glb")
    print("[SUPP] newsboy rebuilt", flush=True)


# ---------------------------------------------------------------------------
# 2. SCHOOLMISTRESS — deep green dress, hat, glasses, handbag
# ---------------------------------------------------------------------------

def school_hat(objs, hz, hair):
    brass = brass_mat("Sch_Brass")
    hat_green = mat("Sch_HatGreen", (0.030, 0.120, 0.075), roughness=0.72,
                    normal_tex="tex_velvet_normal.png", normal_strength=0.5)
    band = mat("Sch_HatBand", (0.34, 0.06, 0.09), roughness=0.55)
    objs += [
        sph("hair_cap", (0, 0.032, hz + 0.050), (0.166, 0.156, 0.164), hair, 16, 10),
        sph("hair_bun", (0, 0.175, hz + 0.092), (0.092, 0.084, 0.092), hair, 14, 10),
        cyl("hat_brim", (0, 0.005, hz + 0.118), 0.208, 0.026, hat_green, 28),
        sph("hat_crown", (0, 0.012, hz + 0.182), (0.148, 0.138, 0.106), hat_green, 18, 12),
        tor("hat_band", (0, 0.010, hz + 0.148), 0.140, 0.013, band, maj_seg=20, min_seg=7),
        # A small fanned plume of flattened leaf-shaped feathers (not spikes)
        sph("plume_0", (0.112, 0.020, hz + 0.232), (0.030, 0.012, 0.105), band, 12, 8,
            rot=(0.05, 0.0, 0.32)),
        sph("plume_1", (0.148, 0.022, hz + 0.214), (0.024, 0.010, 0.088), hat_green, 12, 8,
            rot=(0.10, 0.0, 0.66)),
        sph("plume_2", (0.074, 0.028, hz + 0.216), (0.022, 0.010, 0.082), hat_green, 12, 8,
            rot=(0.0, 0.05, -0.10)),
        sph("hat_pin", (0.020, -0.128, hz + 0.150), (0.012, 0.012, 0.012), brass, 8, 6),
    ]
    for side in (-1, 1):
        objs.append(tor(f"spec_rim_{side}", (side * 0.056, -0.148, hz + 0.012),
                        0.040, 0.005, brass, rot=(PI / 2, 0, 0), maj_seg=14, min_seg=6))


def build_schoolmistress():
    aaa.clear_scene()
    skin = mat("Sm_Skin", (0.92, 0.88, 0.85), roughness=0.66)
    dress = mat("Sm_Dress", (0.040, 0.155, 0.095), roughness=0.78,
                normal_tex="tex_velvet_normal.png", normal_strength=0.22)
    dress_d = mat("Sm_DressDark", (0.026, 0.098, 0.062), roughness=0.82,
                  normal_tex="tex_velvet_normal.png", normal_strength=0.20)
    # Plain skirt material: stretched cone UVs made the velvet normal look like dents.
    skirt = mat("Sm_Skirt", (0.038, 0.148, 0.092), roughness=0.82)
    ivory = mat("Sm_Ivory", (0.93, 0.91, 0.85), roughness=0.62,
                normal_tex="tex_linen_normal.png", normal_strength=0.4)
    boot = leather_mat("Sm_Boot", (0.12, 0.08, 0.06))
    bag = leather_mat("Sm_Bag", (0.22, 0.12, 0.07))
    brass = brass_mat("Sm_Brass")
    hair = mat("Sm_Hair", (0.08, 0.07, 0.08), roughness=0.80)
    stocking = mat("Sm_Stocking", (0.10, 0.09, 0.11), roughness=0.88)
    btn, thread = button_materials()

    aaa.build_burton_head(skin, hair, btn, thread, school_hat)

    t = [
        cone("upper_bodice", (0, 0, 1.12), 0.130, 0.185, 0.32, dress, 16),
        sph("shoulders", (0, 0, 1.25), (0.218, 0.120, 0.084), dress, 16, 10),
        cone("chemisette", (0, -0.118, 1.19), 0.022, 0.082, 0.17, ivory, 4,
             rot=(0.14, 0, PI / 4)),
        tor("high_collar", (0, -0.005, 1.300), 0.099, 0.030, ivory, maj_seg=16, min_seg=8),
        sph("collar_bow_L", (-0.028, -0.135, 1.272), (0.030, 0.016, 0.022), ivory, 10, 8,
            rot=(0, 0, 0.3)),
        sph("collar_bow_R", (0.028, -0.135, 1.272), (0.030, 0.016, 0.022), ivory, 10, 8,
            rot=(0, 0, -0.3)),
        sph("collar_knot", (0, -0.142, 1.268), (0.016, 0.014, 0.016), ivory, 10, 8),
        box("lapel_L", (-0.082, -0.132, 1.17), (0.058, 0.025, 0.160), dress_d,
            rot=(0.12, 0.35, 0.25), bevel_width=0.008),
        box("lapel_R", (0.082, -0.132, 1.17), (0.058, 0.025, 0.160), dress_d,
            rot=(0.12, -0.35, -0.25), bevel_width=0.008),
        cone("waist", (0, 0, 0.90), 0.148, 0.124, 0.18, dress, 16),
        tor("belt", (0, 0, 0.86), 0.138, 0.022, boot, maj_seg=16, min_seg=8),
        box("buckle", (0, -0.152, 0.86), (0.060, 0.028, 0.050), brass, bevel_width=0.008),
        # Full Victorian skirt to the ankle + darker hem + front overskirt + bustle
        cone("long_skirt", (0, 0, 0.47), 0.420, 0.150, 0.74, skirt, 22),
        tor("skirt_hem", (0, 0, 0.125), 0.402, 0.024, dress_d, maj_seg=22, min_seg=8),
        cone("overskirt", (0, -0.045, 0.50), 0.255, 0.115, 0.60, dress_d, 16),
        sph("bustle", (0, 0.105, 0.80), (0.190, 0.105, 0.150), dress, 16, 10),
    ]
    for i, bz in enumerate((1.18, 1.09, 1.00)):
        t.append(sph(f"cbtn_{i}", (0, -0.154, bz), (0.013, 0.009, 0.013), brass, 8, 6))
    join_pivot("torso", (0, 0, 0.85), t)

    # Handbag carried in the LEFT hand.
    handbag = [
        box("bag_body", (-0.240, -0.030, 0.495), (0.232, 0.118, 0.185), bag,
            bevel_width=0.028, segments=3),
        box("bag_frame", (-0.240, -0.030, 0.592), (0.236, 0.122, 0.020), brass,
            bevel_width=0.006),
        box("bag_clasp", (-0.240, -0.096, 0.560), (0.040, 0.020, 0.050), brass,
            bevel_width=0.008),
        tor("bag_handle", (-0.240, -0.030, 0.642), 0.066, 0.010, brass,
            rot=(PI / 2, 0.0, 0.0), maj_seg=14, min_seg=7),
    ]

    build_arm("left_arm", -0.205, skin, dress, ivory, skin, extra=handbag)
    build_arm("right_arm", 0.205, skin, dress, ivory, skin)
    build_leg("left_leg", -0.095, stocking, stocking, stocking, boot, boot, boot)
    build_leg("right_leg", 0.095, stocking, stocking, stocking, boot, boot, boot)

    export_glb("characters/schoolmistress.glb")
    print("[SUPP] schoolmistress rebuilt", flush=True)


# ---------------------------------------------------------------------------
# 3. BOXER — waistcoat, rolled sleeves, hand wraps, leather suitcase
# ---------------------------------------------------------------------------

def build_boxer():
    aaa.clear_scene()
    skin = mat("Bx_Skin", (0.88, 0.80, 0.72), roughness=0.66)
    shirt = mat("Bx_Shirt", (0.87, 0.84, 0.75), roughness=0.74,
                normal_tex="tex_linen_normal.png", normal_strength=0.55)
    vest = mat("Bx_Vest", (0.135, 0.082, 0.052), roughness=0.68,
               normal_tex="tex_tweed_normal.png", normal_strength=0.45)
    vest_l = mat("Bx_VestLapel", (0.225, 0.140, 0.082), roughness=0.62)
    trouser = mat("Bx_Trouser", (0.15, 0.14, 0.15), roughness=0.82,
                  normal_tex="tex_tweed_normal.png", normal_strength=0.6)
    wrap = mat("Bx_Wrap", (0.93, 0.90, 0.83), roughness=0.92,
               normal_tex="tex_linen_normal.png", normal_strength=0.45)
    boot = leather_mat("Bx_Boot", (0.12, 0.08, 0.06))
    case = leather_mat("Bx_Case", (0.32, 0.19, 0.10))
    case_d = leather_mat("Bx_CaseDark", (0.21, 0.12, 0.06))
    brass = brass_mat("Bx_Brass")
    bow = mat("Bx_Bow", (0.45, 0.08, 0.10), roughness=0.55)
    hair = mat("Bx_Hair", (0.12, 0.08, 0.06), roughness=0.80)
    btn, thread = button_materials()

    aaa.build_burton_head(skin, hair, btn, thread, aaa.boxer_hat)

    t = [
        cone("upper_shirt", (0, 0, 1.12), 0.130, 0.185, 0.32, shirt, 16),
        sph("shoulders", (0, 0, 1.25), (0.218, 0.120, 0.084), shirt, 16, 10),
        # Dark tailored waistcoat (fitted at the waist) with a broad shirt-front V
        cone("vest_body", (0, -0.004, 1.105), 0.132, 0.186, 0.32, vest, 16),
        cone("vest_shirt_front", (0, -0.130, 1.185), 0.030, 0.082, 0.205, shirt, 4,
             rot=(0.14, 0.0, PI / 4)),
        box("vest_lapel_L", (-0.088, -0.146, 1.175), (0.074, 0.026, 0.195), vest_l,
            rot=(0.12, 0.42, 0.30), bevel_width=0.009),
        box("vest_lapel_R", (0.088, -0.146, 1.175), (0.074, 0.026, 0.195), vest_l,
            rot=(0.12, -0.42, -0.30), bevel_width=0.009),
        tor("shirt_collar", (0, -0.005, 1.292), 0.101, 0.026, shirt, maj_seg=16, min_seg=8),
        # small burgundy bow tie
        sph("bow_L", (-0.034, -0.150, 1.272), (0.034, 0.016, 0.024), bow, 10, 8,
            rot=(0, 0, 0.35)),
        sph("bow_R", (0.034, -0.150, 1.272), (0.034, 0.016, 0.024), bow, 10, 8,
            rot=(0, 0, -0.35)),
        sph("bow_knot", (0, -0.158, 1.270), (0.017, 0.014, 0.017), bow, 10, 8),
        cone("waist_shirt", (0, 0, 0.90), 0.148, 0.124, 0.18, shirt, 16),
        sph("pelvis", (0, 0, 0.77), (0.160, 0.122, 0.102), trouser, 14, 10),
        tor("belt", (0, 0, 0.86), 0.140, 0.024, boot, maj_seg=16, min_seg=8),
        box("buckle", (0, -0.154, 0.86), (0.064, 0.030, 0.054), brass, bevel_width=0.008),
    ]
    for i, bz in enumerate((1.205, 1.125, 1.045)):
        t.append(sph(f"vest_btn_{i}", (0, -0.164, bz), (0.013, 0.009, 0.013), brass, 8, 6))
    # watch chain across the waistcoat
    for i in range(5):
        t.append(sph(f"chain_{i}", (0.045 + i * 0.028, -0.158, 1.005 - i * 0.012),
                     (0.008, 0.006, 0.008), brass, 8, 6))
    join_pivot("torso", (0, 0, 0.85), t)

    # Right fist carries the leather suitcase, held forward/outward off the leg.
    case_parts = suitcase_parts("bx_case", 0.250, -0.095, 0.430,
                                0.400, 0.255, 0.160, case, case_d, brass)

    build_arm("left_arm", -0.205, skin, shirt, shirt, wrap, rolled=True, wrap=wrap)
    build_arm("right_arm", 0.205, skin, shirt, shirt, wrap,
              extra=case_parts, rolled=True, wrap=wrap)
    build_leg("left_leg", -0.095, trouser, trouser, trouser, boot, boot, boot)
    build_leg("right_leg", 0.095, trouser, trouser, trouser, boot, boot, boot)

    export_glb("characters/boxer.glb")
    print("[SUPP] boxer rebuilt", flush=True)


# ---------------------------------------------------------------------------
# 4. GOTHIC VAULT WINDOW — clean pointed-arch frame (replaces exploded mesh)
#    Footprint ~2.1m wide x 0.55m deep x 3.3m high, origin at ground centre.
# ---------------------------------------------------------------------------

def build_vault_window():
    aaa.clear_scene()
    brick = mat("Vw_Brick", (0.125, 0.115, 0.125), roughness=0.92)
    stone = mat("Vw_Stone", (0.44, 0.44, 0.49), roughness=0.82)
    brass = brass_mat("Vw_Brass", (0.80, 0.60, 0.24))
    o = []

    # Lower waist wall + projecting sill
    o += [
        box("waist_wall", (0, 0, 0.42), (2.06, 0.44, 0.84), brick, bevel_width=0.012),
        box("sill", (0, 0, 0.88), (2.24, 0.60, 0.14), stone, bevel_width=0.022),
    ]
    # Twin brick jambs with plinths + cap stones
    for sx in (-0.86, 0.86):
        o += [
            box(f"jamb_{sx:.2f}", (sx, 0, 1.62), (0.34, 0.50, 1.48), brick,
                bevel_width=0.012),
            box(f"plinth_{sx:.2f}", (sx, 0, 0.16), (0.47, 0.58, 0.32), stone,
                bevel_width=0.020),
            box(f"cap_{sx:.2f}", (sx, 0, 2.40), (0.47, 0.58, 0.16), stone,
                bevel_width=0.020),
        ]
    # Two diagonal ribs meeting HIGH at the apex (Gothic pointed arch ~3.30m)
    o += [
        beam("arch_rib_R", (0.86, 0.0, 2.40), (0.0, 0.0, 3.30), 0.26, 0.50, brick, 0.015),
        beam("arch_rib_L", (-0.86, 0.0, 2.40), (0.0, 0.0, 3.30), 0.26, 0.50, brick, 0.015),
        box("keystone", (0, -0.01, 3.255), (0.23, 0.56, 0.30), stone,
            bevel_width=0.022),
        # Proud brass arch trim on the front face
        beam("arch_trim_R", (0.80, -0.262, 2.45), (0.0, -0.262, 3.255),
             0.060, 0.030, brass, 0.008),
        beam("arch_trim_L", (-0.80, -0.262, 2.45), (0.0, -0.262, 3.255),
             0.060, 0.030, brass, 0.008),
    ]
    # Brass grab bar across the opening (the vault grip) with finials
    o += [
        cyl("grab_bar", (0, 0, 1.04), 0.035, 1.50, brass, 16, rot=(0, PI / 2, 0)),
        sph("grab_fin_L", (-0.75, 0, 1.04), (0.060, 0.060, 0.060), brass, 12, 8),
        sph("grab_fin_R", (0.75, 0, 1.04), (0.060, 0.060, 0.060), brass, 12, 8),
    ]
    join_pivot("VaultWindow", (0, 0, 0), o)
    export_glb("props/vault_window.glb")
    print("[SUPP] vault_window rebuilt", flush=True)


# ---------------------------------------------------------------------------
# 5. PAPER TICKET (concept 10) — a small fan of Victorian cardboard tickets
# ---------------------------------------------------------------------------

def build_paper_ticket():
    aaa.clear_scene()
    cream = mat("Tk_Cream", (0.93, 0.88, 0.74), roughness=0.9)
    pink = mat("Tk_Pink", (0.86, 0.55, 0.52), roughness=0.88)
    red = mat("Tk_Red", (0.55, 0.10, 0.10), roughness=0.7)
    ink = mat("Tk_Ink", (0.18, 0.16, 0.14), roughness=0.9)
    o = []
    # rear pink ticket, slightly fanned
    o += [
        box("ticket_b", (0.018, 0.010, -0.004), (0.170, 0.005, 0.092), pink,
            rot=(0, 0, 0.16), bevel_width=0.006),
        box("ticket_b_stripe", (0.018, 0.006, 0.020), (0.150, 0.006, 0.014), red,
            rot=(0, 0, 0.16), bevel_width=0.002),
    ]
    # front cream ticket
    o += [
        box("ticket_a", (0, -0.004, 0.004), (0.182, 0.006, 0.100), cream,
            rot=(0, 0, -0.05), bevel_width=0.007),
        box("ticket_a_stripe", (0, -0.008, 0.030), (0.160, 0.007, 0.016), red,
            rot=(0, 0, -0.05), bevel_width=0.002),
    ]
    for i, z in enumerate((0.006, -0.012, -0.030)):
        o.append(box(f"ticket_line_{i}", (0.012, -0.008, z),
                     (0.105, 0.005, 0.008), ink, rot=(0, 0, -0.05),
                     bevel_width=0.0015))
    # punched hole (dark inset disc through the card face, axis along Y)
    o.append(cyl("ticket_hole", (-0.072, -0.008, 0.006), 0.010, 0.008, ink, 14,
                 rot=(PI / 2, 0.0, 0.0)))
    join_pivot("PaperTicket", (0, 0, 0), o)
    export_glb("props/paper_ticket.glb")
    print("[SUPP] paper_ticket built", flush=True)


# ---------------------------------------------------------------------------
# 6. LEATHER SUITCASE (concept 05/11) — standalone world prop
# ---------------------------------------------------------------------------

def build_leather_suitcase():
    aaa.clear_scene()
    case = leather_mat("Lc_Leather", (0.30, 0.175, 0.095))
    dark = leather_mat("Lc_Dark", (0.20, 0.11, 0.055))
    brass = brass_mat("Lc_Brass")
    parts = suitcase_parts("lc", 0.0, 0.0, 0.27, 0.48, 0.34, 0.20, case, dark, brass)
    # two vertical leather straps with buckles
    for sx in (-0.13, 0.13):
        parts.append(box(f"lc_strap_{sx:.2f}", (sx, 0, 0.27),
                         (0.052, 0.208, 0.345), dark, bevel_width=0.010))
        parts.append(box(f"lc_buckle_{sx:.2f}", (sx, -0.108, 0.30),
                         (0.066, 0.020, 0.052), brass, bevel_width=0.008))
    join_pivot("LeatherSuitcase", (0, 0, 0), parts)
    export_glb("props/leather_suitcase.glb")
    print("[SUPP] leather_suitcase built", flush=True)


def main():
    jobs = [
        ("newsboy", build_newsboy),
        ("schoolmistress", build_schoolmistress),
        ("boxer", build_boxer),
        ("vault_window", build_vault_window),
        ("paper_ticket", build_paper_ticket),
        ("leather_suitcase", build_leather_suitcase),
    ]
    only = os.environ.get("ONLY", "").strip()
    if only:
        wanted = {s.strip() for s in only.split(",") if s.strip()}
        jobs = [(n, f) for n, f in jobs if n in wanted]
    failed = []
    for name, fn in jobs:
        try:
            fn()
        except Exception as e:  # keep building the rest
            failed.append(name)
            print(f"[SUPP][FAIL] {name}: {e}", flush=True)
            traceback.print_exc()
    if failed:
        print("[SUPP] DONE WITH FAILURES:", ", ".join(failed), flush=True)
        raise SystemExit(1)
    print("[SUPP] ALL SUPPLEMENT ASSETS EXPORTED", flush=True)


if __name__ == "__main__":
    main()
