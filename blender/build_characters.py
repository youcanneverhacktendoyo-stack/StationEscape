"""Build sculpted, realistic 19th-century Victorian articulated escapees for PICO Spatial.

Exports:
  app/src/main/assets/characters/newsboy.glb
  app/src/main/assets/characters/schoolmistress.glb
  app/src/main/assets/characters/boxer.glb

All three preserve exact articulation pivot names:
  left_leg, right_leg, left_arm, right_arm, head
"""

import math
import os
import sys
import bpy
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from gothic_core import (
    g2b, clear_scene, ensure_collection, link_to_collection,
    _new_mat, _set_input, generate_textures, build_materials,
    add_box, export_collection_glb,
)
from gothic_pbr import (
    generate_victorian_textures, build_victorian_materials,
    add_beveled_box, add_lathe, add_cylinder, add_uv_sphere,
)


def _make_empty(col, name, pos_gltf, parent=None):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_size = 0.08
    if parent is not None:
        obj.parent = parent
        obj.location = g2b(*pos_gltf) - parent.location
    else:
        obj.location = g2b(*pos_gltf)
    link_to_collection(obj, col)
    return obj


def _attach(obj, parent, local_pos_gltf):
    obj.parent = parent
    obj.location = g2b(*local_pos_gltf)
    return obj


def _char_mats(base_mats):
    mats = dict(base_mats)
    def solid(name, color, metallic=0.0, roughness=0.55):
        mat, _, bsdf = _new_mat(name)
        _set_input(bsdf, 'Base Color', (*color, 1.0))
        _set_input(bsdf, 'Metallic', metallic)
        _set_input(bsdf, 'Roughness', roughness)
        mats[name] = mat
    solid('skin_warm', (0.76, 0.58, 0.45), roughness=0.52)
    solid('skin_pale', (0.82, 0.68, 0.57), roughness=0.48)
    solid('skin_tan', (0.68, 0.49, 0.36), roughness=0.55)
    solid('hair_dark', (0.09, 0.06, 0.05), roughness=0.68)
    solid('hair_chestnut', (0.20, 0.10, 0.06), roughness=0.64)
    solid('eye_dark', (0.04, 0.04, 0.05), roughness=0.15)
    solid('boot_leather', (0.10, 0.07, 0.05), roughness=0.38)
    solid('linen_wrap', (0.82, 0.78, 0.70), roughness=0.84)
    return mats


def _build_head(col, prefix, head_pivot, skin_mat, hair_mat, mats, scale=1.0):
    """Sculpted smooth Victorian head with neck, chin, nose, eyes, ears, and brows."""
    # Neck
    _attach(add_lathe(col, f"{prefix}_neck", (0, 0, 0), [
        (0.058 * scale, -0.02), (0.048 * scale, 0.06 * scale), (0.052 * scale, 0.10 * scale),
    ], skin_mat, segs=14), head_pivot, (0, 0, 0))
    # Sculpted cranium + jaw profile
    _attach(add_lathe(col, f"{prefix}_skull", (0, 0, 0), [
        (0.030 * scale, 0.07 * scale),
        (0.078 * scale, 0.11 * scale),
        (0.098 * scale, 0.18 * scale),
        (0.104 * scale, 0.25 * scale),
        (0.092 * scale, 0.31 * scale),
        (0.052 * scale, 0.345 * scale),
        (0.0, 0.355 * scale),
    ], skin_mat, segs=18), head_pivot, (0, 0, 0))
    # Nose (facing +Z in character local space)
    _attach(add_beveled_box(col, f"{prefix}_nose", (0, 0, 0),
                            (0.022 * scale, 0.044 * scale, 0.032 * scale), skin_mat, bevel_width=0.008),
            head_pivot, (0.0, 0.195 * scale, 0.098 * scale))
    # Eyes & eyebrows
    for side in (-1, 1):
        _attach(add_uv_sphere(col, f"{prefix}_eye_{side}", (0, 0, 0), 0.013 * scale, mats['eye_dark'], segs=10),
                head_pivot, (side * 0.036 * scale, 0.222 * scale, 0.088 * scale))
        _attach(add_box(col, f"{prefix}_brow_{side}", (0, 0, 0),
                        (0.030 * scale, 0.009 * scale, 0.012 * scale), hair_mat),
                head_pivot, (side * 0.036 * scale, 0.244 * scale, 0.092 * scale))
        _attach(add_uv_sphere(col, f"{prefix}_ear_{side}", (0, 0, 0), 0.020 * scale, skin_mat, segs=8),
                head_pivot, (side * 0.096 * scale, 0.205 * scale, 0.0))


def _build_tapered_leg(col, prefix, pivot, hip_r, knee_r, ankle_r, length, trouser_mat, boot_mat):
    """Smooth tapered Victorian trouser leg + sculpted laced leather boot."""
    _attach(add_lathe(col, f"{prefix}_trouser", (0, 0, 0), [
        (ankle_r, -length + 0.14),
        (knee_r, -length * 0.52),
        (hip_r, -0.04),
        (hip_r * 0.85, 0.03),
    ], trouser_mat, segs=14), pivot, (0, 0, 0))
    # Leather boot shaft & sculpted toe box
    _attach(add_lathe(col, f"{prefix}_boot_sh", (0, 0, 0), [
        (ankle_r * 1.10, -length + 0.02),
        (ankle_r * 1.02, -length + 0.16),
    ], boot_mat, segs=12), pivot, (0, 0, 0))
    _attach(add_beveled_box(col, f"{prefix}_boot_ft", (0, 0, 0),
                            (ankle_r * 2.15, 0.085, 0.23), boot_mat, bevel_width=0.024, segments=3),
            pivot, (0.0, -length + 0.042, 0.055))


def _build_tapered_arm(col, prefix, pivot, sh_r, el_r, wr_r, length, sleeve_mat, hand_mat, cuff_mat=None):
    """Smooth tapered sleeved arm with cuff & sculpted hand."""
    _attach(add_uv_sphere(col, f"{prefix}_sh", (0, 0, 0), sh_r * 1.08, sleeve_mat, segs=12), pivot, (0, 0, 0))
    _attach(add_lathe(col, f"{prefix}_slv", (0, 0, 0), [
        (wr_r, -length + 0.09),
        (el_r, -length * 0.48),
        (sh_r, -0.02),
    ], sleeve_mat, segs=14), pivot, (0, 0, 0))
    if cuff_mat is not None:
        _attach(add_cylinder(col, f"{prefix}_cuff", (0, 0, 0), wr_r * 1.15, 0.055, cuff_mat, segs=12),
                pivot, (0, -length + 0.10, 0))
    _attach(add_uv_sphere(col, f"{prefix}_hand", (0, 0, 0), wr_r * 1.15, hand_mat, segs=12),
            pivot, (0, -length + 0.04, 0.01))


def build_newsboy(mats, out_path):
    """Agile Victorian Newsboy (1.58m): layered tweed jacket, crimson scarf, newsboy flat cap, leather satchel."""
    col = ensure_collection("Newsboy")
    root = _make_empty(col, "newsboy_root", (0, 0, 0))

    # Sculpted layered tweed torso (waisted jacket + shirt collar + brass buttons)
    _attach(add_lathe(col, "nb_torso", (0, 0, 0), [
        (0.155, 0.72), (0.140, 0.84), (0.165, 1.04), (0.175, 1.18), (0.120, 1.25),
    ], mats['tweed_brown'], segs=18), root, (0, 0, 0))
    # Burgundy wool scarf wrapped around collar & trailing in front
    _attach(add_lathe(col, "nb_scarf", (0, 0, 0), [
        (0.115, 1.21), (0.105, 1.28), (0.080, 1.31),
    ], mats['tweed_burgundy'], segs=16), root, (0, 0, 0))
    _attach(add_beveled_box(col, "nb_scarf_tail", (0, 0, 0), (0.08, 0.26, 0.04), mats['tweed_burgundy'], bevel_width=0.012),
            root, (0.05, 1.10, 0.16))
    # Cross-body leather newsboy satchel
    _attach(add_beveled_box(col, "nb_satchel", (0, 0, 0), (0.09, 0.24, 0.26), mats['leather'], bevel_width=0.02),
            root, (-0.18, 0.84, -0.02))
    _attach(add_box(col, "nb_satchel_clasp", (0, 0, 0), (0.03, 0.05, 0.05), mats['brass_bright']),
            root, (-0.23, 0.86, -0.02))
    for by in (0.92, 1.03, 1.14):
        _attach(add_uv_sphere(col, f"nb_btn_{by:.2f}", (0, 0, 0), 0.013, mats['brass'], segs=8),
                root, (0.0, by, 0.165))

    # Legs (exact pivot names)
    l_leg = _make_empty(col, "left_leg", (-0.095, 0.74, 0.0), root)
    r_leg = _make_empty(col, "right_leg", (0.095, 0.74, 0.0), root)
    _build_tapered_leg(col, "nb_ll", l_leg, 0.072, 0.058, 0.048, 0.74, mats['tweed_charcoal'], mats['boot_leather'])
    _build_tapered_leg(col, "nb_rl", r_leg, 0.072, 0.058, 0.048, 0.74, mats['tweed_charcoal'], mats['boot_leather'])

    # Arms
    l_arm = _make_empty(col, "left_arm", (-0.205, 1.18, 0.0), root)
    r_arm = _make_empty(col, "right_arm", (0.205, 1.18, 0.0), root)
    _build_tapered_arm(col, "nb_la", l_arm, 0.062, 0.050, 0.040, 0.50, mats['tweed_brown'], mats['skin_warm'], mats['wool_cream'])
    _build_tapered_arm(col, "nb_ra", r_arm, 0.062, 0.050, 0.040, 0.50, mats['tweed_brown'], mats['skin_warm'], mats['wool_cream'])

    # Head + classic 19th-century puffy Newsboy Flat Cap
    head = _make_empty(col, "head", (0.0, 1.24, 0.0), root)
    _build_head(col, "nb", head, mats['skin_warm'], mats['hair_chestnut'], mats, scale=0.94)
    _attach(add_lathe(col, "nb_cap", (0, 0, 0), [
        (0.098, 0.255), (0.132, 0.295), (0.124, 0.345), (0.055, 0.370), (0.0, 0.375),
    ], mats['tweed_charcoal'], segs=18), head, (0, 0, -0.01))
    _attach(add_beveled_box(col, "nb_visor", (0, 0, 0), (0.16, 0.022, 0.11), mats['boot_leather'], bevel_width=0.008),
            head, (0.0, 0.268, 0.105))

    export_collection_glb("Newsboy", out_path)


def build_schoolmistress(mats, out_path):
    """Victorian Schoolmistress (1.68m): tailored emerald tweed bodice, lace collar, full flared skirt, chignon bun & brass spectacles."""
    col = ensure_collection("Schoolmistress")
    root = _make_empty(col, "schoolmistress_root", (0, 0, 0))

    # Tailored Victorian hourglass bodice + flared Victorian skirt (stops above ankle so legs visibly stride!)
    _attach(add_lathe(col, "sm_bodice", (0, 0, 0), [
        (0.28, 0.32), (0.24, 0.54), (0.19, 0.74), (0.125, 0.88),
        (0.155, 1.06), (0.175, 1.22), (0.115, 1.32),
    ], mats['tweed_olive'], segs=22), root, (0, 0, 0))
    # Crisp Victorian cream lace collar & brooch
    _attach(add_lathe(col, "sm_collar", (0, 0, 0), [
        (0.135, 1.24), (0.105, 1.32), (0.062, 1.36),
    ], mats['wool_cream'], segs=16), root, (0, 0, 0))
    _attach(add_uv_sphere(col, "sm_brooch", (0, 0, 0), 0.024, mats['brass_bright'], segs=10),
            root, (0.0, 1.27, 0.122))
    # Leather waist belt with brass buckle
    _attach(add_cylinder(col, "sm_belt", (0, 0, 0), 0.132, 0.045, mats['leather'], segs=18),
            root, (0, 0.88, 0))
    _attach(add_box(col, "sm_buckle", (0, 0, 0), (0.05, 0.05, 0.025), mats['brass_bright']),
            root, (0.0, 0.88, 0.135))

    # Legs (visible striding beneath skirt hem)
    l_leg = _make_empty(col, "left_leg", (-0.095, 0.76, 0.0), root)
    r_leg = _make_empty(col, "right_leg", (0.095, 0.76, 0.0), root)
    _build_tapered_leg(col, "sm_ll", l_leg, 0.068, 0.055, 0.044, 0.76, mats['tweed_charcoal'], mats['boot_leather'])
    _build_tapered_leg(col, "sm_rl", r_leg, 0.068, 0.055, 0.044, 0.76, mats['tweed_charcoal'], mats['boot_leather'])

    # Puffed-shoulder Victorian sleeves
    l_arm = _make_empty(col, "left_arm", (-0.195, 1.24, 0.0), root)
    r_arm = _make_empty(col, "right_arm", (0.195, 1.24, 0.0), root)
    _build_tapered_arm(col, "sm_la", l_arm, 0.072, 0.048, 0.036, 0.54, mats['tweed_olive'], mats['skin_pale'], mats['wool_cream'])
    _build_tapered_arm(col, "sm_ra", r_arm, 0.072, 0.048, 0.036, 0.54, mats['tweed_olive'], mats['skin_pale'], mats['wool_cream'])

    # Head + sculpted dark Victorian chignon hair bun + brass spectacles
    head = _make_empty(col, "head", (0.0, 1.32, 0.0), root)
    _build_head(col, "sm", head, mats['skin_pale'], mats['hair_dark'], mats, scale=0.96)
    _attach(add_lathe(col, "sm_hair", (0, 0, 0), [
        (0.104, 0.21), (0.114, 0.27), (0.102, 0.33), (0.055, 0.36), (0.0, 0.365),
    ], mats['hair_dark'], segs=18), head, (0, 0, -0.015))
    _attach(add_uv_sphere(col, "sm_bun", (0, 0, 0), 0.068, mats['hair_dark'], segs=14),
            head, (0.0, 0.24, -0.115))
    # Brass spectacles frames
    for side in (-1, 1):
        _attach(add_cylinder(col, f"sm_spec_{side}", (0, 0, 0), 0.026, 0.008, mats['brass_bright'], segs=14, axis='Z'),
                head, (side * 0.038, 0.218, 0.098))

    export_collection_glb("Schoolmistress", out_path)


def build_boxer(mats, out_path):
    """Broad-shouldered Victorian Dockyard Boxer (1.80m): navy wool waistcoat, rolled cream sleeves, taped fists, mustache & flat cap."""
    col = ensure_collection("Boxer")
    root = _make_empty(col, "boxer_root", (0, 0, 0))

    # Broad V-tapered muscular torso in Victorian waistcoat + brass pocket-watch chain
    _attach(add_lathe(col, "bx_torso", (0, 0, 0), [
        (0.180, 0.80), (0.175, 0.94), (0.215, 1.18), (0.235, 1.34), (0.150, 1.44),
    ], mats['tweed_navy'], segs=20), root, (0, 0, 0))
    # Cream shirt collar & open neck
    _attach(add_lathe(col, "bx_shirt", (0, 0, 0), [
        (0.135, 1.38), (0.105, 1.45), (0.075, 1.48),
    ], mats['wool_cream'], segs=14), root, (0, 0, 0))
    # Gold pocket-watch chain across waistcoat
    for i in range(5):
        t = i / 4.0
        cx = -0.02 + t * 0.14
        cy = 1.00 - math.sin(t * math.pi) * 0.045
        _attach(add_uv_sphere(col, f"bx_chain_{i}", (0, 0, 0), 0.011, mats['brass_bright'], segs=8),
                root, (cx, cy, 0.195))

    # Heavy work trousers & hobnail boots
    l_leg = _make_empty(col, "left_leg", (-0.12, 0.84, 0.0), root)
    r_leg = _make_empty(col, "right_leg", (0.12, 0.84, 0.0), root)
    _build_tapered_leg(col, "bx_ll", l_leg, 0.094, 0.076, 0.062, 0.84, mats['tweed_charcoal'], mats['boot_leather'])
    _build_tapered_leg(col, "bx_rl", r_leg, 0.094, 0.076, 0.062, 0.84, mats['tweed_charcoal'], mats['boot_leather'])

    # Muscular arms with rolled cream shirtsleeves & linen-wrapped boxer fists
    l_arm = _make_empty(col, "left_arm", (-0.265, 1.34, 0.0), root)
    r_arm = _make_empty(col, "right_arm", (0.265, 1.34, 0.0), root)
    for side_name, piv in (("la", l_arm), ("ra", r_arm)):
        _attach(add_uv_sphere(col, f"bx_{side_name}_sh", (0, 0, 0), 0.088, mats['wool_cream'], segs=12), piv, (0, 0, 0))
        _attach(add_lathe(col, f"bx_{side_name}_up", (0, 0, 0), [
            (0.072, -0.26), (0.082, -0.04),
        ], mats['wool_cream'], segs=14), piv, (0, 0, 0))
        _attach(add_lathe(col, f"bx_{side_name}_fore", (0, 0, 0), [
            (0.056, -0.52), (0.068, -0.26),
        ], mats['skin_tan'], segs=14), piv, (0, 0, 0))
        # Linen-wrapped boxer fist
        _attach(add_beveled_box(col, f"bx_{side_name}_fist", (0, 0, 0),
                                (0.095, 0.11, 0.105), mats['linen_wrap'], bevel_width=0.025, segments=3),
                piv, (0, -0.57, 0.015))

    # Head + Victorian handlebar mustache + tweed flat cap
    head = _make_empty(col, "head", (0.0, 1.43, 0.0), root)
    _build_head(col, "bx", head, mats['skin_tan'], mats['hair_dark'], mats, scale=1.06)
    # Handlebar mustache
    for side in (-1, 1):
        _attach(add_beveled_box(col, f"bx_stache_{side}", (0, 0, 0),
                                (0.052, 0.022, 0.024), mats['hair_dark'], bevel_width=0.008),
                head, (side * 0.028, 0.165, 0.104))
    # Tweed cap
    _attach(add_lathe(col, "bx_cap", (0, 0, 0), [
        (0.112, 0.29), (0.140, 0.33), (0.132, 0.38), (0.055, 0.405), (0.0, 0.41),
    ], mats['tweed_navy'], segs=18), head, (0, 0, -0.01))
    _attach(add_beveled_box(col, "bx_visor", (0, 0, 0), (0.17, 0.022, 0.11), mats['boot_leather'], bevel_width=0.008),
            head, (0.0, 0.30, 0.115))

    export_collection_glb("Boxer", out_path)


def main():
    clear_scene()
    base_tex = generate_textures()
    vic_tex = generate_victorian_textures()
    base_mats = build_materials(base_tex)
    mats = _char_mats(build_victorian_materials(base_mats, vic_tex))

    out_dir = os.path.join(SCRIPT_DIR, "..", "app", "src", "main", "assets", "characters")
    os.makedirs(out_dir, exist_ok=True)
    build_newsboy(mats, os.path.join(out_dir, "newsboy.glb"))
    build_schoolmistress(mats, os.path.join(out_dir, "schoolmistress.glb"))
    build_boxer(mats, os.path.join(out_dir, "boxer.glb"))


if __name__ == "__main__":
    main()
