"""Build high-realism 19th-century Victorian Gothic walkable 4-carriage train + interactive props.

Exact world coordinates match TrainLayout in GameConfig.kt:
  TRACK_Z = -19.2, FLOOR_Y = 0.02, HALF_W = 1.65 (Z in [-20.85, -17.55])
  Car 1 — First-Class Velvet Parlor:       X in [11.8, 19.0], platform door X = 15.4
  Car 2 — Victorian Dining & Bar Car:      X in [4.2, 11.4],  platform door X = 7.8
  Car 3 — Royal Mail & Iron Detention Car: X in [-3.8, +3.8], platform door X = 0.0
  Car 4 — 4-4-0 Steam Locomotive & Cab:    X in [-11.4, -4.2] + boiler [-19.4, -11.4], door X = -7.8
"""

import math
import os
import sys
import bpy

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from gothic_core import (
    clear_scene, ensure_collection, generate_textures, build_materials,
    add_box, add_beam_between, export_collection_glb,
)
from gothic_pbr import (
    generate_victorian_textures, build_victorian_materials,
    add_beveled_box, add_lathe, add_cylinder, add_uv_sphere, add_curved_carriage_roof,
    add_victorian_pendant_lamp, add_table_lamp, add_framed_painting,
    add_curtain_pair, add_luggage_rack,
)

TRACK_Z = -19.2
FLOOR_Y = 0.02
EAVE_Y = 2.66
ARCH_H = 0.56
HALF_W = 1.65
WALL_T = 0.14
DOOR_HALF_W = 0.85
GANGWAY_HALF_W = 0.72
GANGWAY_TOP_Y = 2.38


def _build_carriage_shell(col, prefix, x0, x1, door_x, mats,
                          open_east=True, open_west=True,
                          has_carpet=True, is_industrial=False):
    """Build a richly detailed Victorian carriage shell with curved roof, wainscoting,
    damask wallpaper, framed windows, velvet drapes, luggage racks, and brass pendant chandeliers.
    """
    cx = (x0 + x1) * 0.5
    length = x1 - x0
    z_south = TRACK_Z + HALF_W   # -17.55 (platform side)
    z_north = TRACK_Z - HALF_W   # -20.85 (far side)

    # Undercarriage iron chassis & spoked bogie wheels
    add_box(col, f"{prefix}_chassis", (cx, -0.34, TRACK_Z), (length - 0.1, 0.44, HALF_W * 2 - 0.16), mats['iron_dark'])
    add_box(col, f"{prefix}_step", (door_x, -0.10, z_south + 0.16), (DOOR_HALF_W * 2.1, 0.06, 0.34), mats['iron_mid'])
    add_box(col, f"{prefix}_step_brass", (door_x, -0.06, z_south + 0.31), (DOOR_HALF_W * 2.05, 0.025, 0.04), mats['brass'])
    for bx in (x0 + 1.35, x1 - 1.35):
        for dx in (-0.52, 0.52):
            for sz in (-0.98, 0.98):
                add_cylinder(col, f"{prefix}_whl_{bx:.1f}_{dx:.1f}_{sz:.1f}",
                             (bx + dx, -0.58, TRACK_Z + sz), 0.44, 0.13, mats['steel_rail'], segs=18, axis='Z')
                add_cylinder(col, f"{prefix}_hub_{bx:.1f}_{dx:.1f}_{sz:.1f}",
                             (bx + dx, -0.58, TRACK_Z + sz), 0.14, 0.17, mats['iron_dark'], segs=12, axis='Z')

    # Varnished oak plank floor + ornate crimson-gold damask runner carpet
    add_box(col, f"{prefix}_floor", (cx, FLOOR_Y - 0.06, TRACK_Z), (length, 0.12, HALF_W * 2), mats['oak_floor'])
    if has_carpet:
        add_box(col, f"{prefix}_carpet", (cx, FLOOR_Y + 0.008, TRACK_Z), (length - 0.18, 0.014, 1.18), mats['red_carpet'])
        for sz in (-0.61, 0.61):
            add_box(col, f"{prefix}_carp_trim_{sz:.1f}", (cx, FLOOR_Y + 0.012, TRACK_Z + sz), (length - 0.18, 0.012, 0.03), mats['brass'])

    # Curved barrel-vaulted ceiling with mahogany ribs & brass chandelier spine
    if is_industrial:
        add_curved_carriage_roof(col, prefix, x0 - 0.05, x1 + 0.05, EAVE_Y, TRACK_Z, HALF_W, ARCH_H * 0.85, mats, n_ribs=4)
    else:
        add_curved_carriage_roof(col, prefix, x0 - 0.05, x1 + 0.05, EAVE_Y, TRACK_Z, HALF_W, ARCH_H, mats, n_ribs=5)

    # Ornate Victorian pendant chandeliers along ceiling spine
    for lx in (x0 + length * 0.24, cx, x1 - length * 0.24):
        add_victorian_pendant_lamp(col, f"{prefix}_chand_{lx:.1f}", (lx, EAVE_Y + ARCH_H - 0.06, TRACK_Z), mats)

    # Helper to build a detailed wall segment (outer oxblood coach + inner wainscot/damask + framed window)
    def build_wall_segment(seg_name, sx0, sx1, z_wall, z_inward, is_door_wall=False):
        seg_l = sx1 - sx0
        if seg_l < 0.25:
            return
        scx = (sx0 + sx1) * 0.5
        lower_mat = mats['iron_riveted'] if is_industrial else mats['mahogany']
        upper_mat = mats['iron_riveted'] if is_industrial else mats['wallpaper_damask']

        # Exterior oxblood coach paneling + brass beltline
        z_ext = z_wall - z_inward * 0.055
        z_int = z_wall + z_inward * 0.045
        add_box(col, f"{seg_name}_ext_low", (scx, 0.52, z_ext), (seg_l, 1.00, 0.05), mats['coach_oxblood'])
        add_box(col, f"{seg_name}_ext_hi", (scx, 2.38, z_ext), (seg_l, 0.56, 0.05), mats['coach_oxblood'])
        add_box(col, f"{seg_name}_ext_gold", (scx, 1.04, z_ext - z_inward * 0.03), (seg_l, 0.045, 0.02), mats['brass'])

        # Interior lower wainscot + carved dado rail + baseboard
        add_beveled_box(col, f"{seg_name}_wainscot", (scx, 0.54, z_int), (seg_l, 1.02, 0.06), lower_mat, bevel_width=0.012)
        add_beveled_box(col, f"{seg_name}_dado", (scx, 1.07, z_int + z_inward * 0.025), (seg_l, 0.055, 0.07), mats['mahogany'], bevel_width=0.01)
        add_box(col, f"{seg_name}_baseboard", (scx, 0.09, z_int + z_inward * 0.02), (seg_l, 0.14, 0.05), mats['wood_dark'])
        # Upper valance header above windows
        add_beveled_box(col, f"{seg_name}_valance", (scx, 2.40, z_int), (seg_l, 0.52, 0.06), upper_mat, bevel_width=0.01)
        add_box(col, f"{seg_name}_cornice", (scx, 2.63, z_int + z_inward * 0.03), (seg_l, 0.07, 0.08), mats['brass'])

        # Framed Victorian windows along the segment (y in [1.10, 2.14])
        n_win = max(1, int(round(seg_l / 1.75)))
        win_span = seg_l / n_win
        for wi in range(n_win):
            wx = sx0 + (wi + 0.5) * win_span
            win_w = min(1.08, win_span - 0.36)
            # Mullion pillars on left & right of window
            for side in (-1, 1):
                px = wx + side * (win_w * 0.5 + 0.14)
                add_beveled_box(col, f"{seg_name}_pil_{wi}_{side}", (px, 1.62, z_wall), (0.28, 1.08, WALL_T), upper_mat, bevel_width=0.01)
                add_box(col, f"{seg_name}_mull_{wi}_{side}", (wx + side * (win_w * 0.5 + 0.02), 1.62, z_int + z_inward * 0.02),
                        (0.05, 1.04, 0.06), mats['mahogany'])
            # Window sill & arched top transom bar
            add_beveled_box(col, f"{seg_name}_sill_{wi}", (wx, 1.11, z_int + z_inward * 0.03), (win_w + 0.12, 0.05, 0.09), mats['mahogany'], bevel_width=0.008)
            add_box(col, f"{seg_name}_transom_{wi}", (wx, 1.94, z_wall), (win_w + 0.04, 0.045, 0.07), mats['mahogany'])
            add_box(col, f"{seg_name}_cent_bar_{wi}", (wx, 1.62, z_wall), (0.035, 1.00, 0.05), mats['mahogany'])
            # Tinted glass pane
            add_box(col, f"{seg_name}_glass_{wi}", (wx, 1.62, z_wall), (win_w, 1.00, 0.02), mats['skylight_glass'])
            # Pleated burgundy velvet curtains & overhead brass luggage rack (passenger cars)
            if not is_industrial:
                add_curtain_pair(col, f"{seg_name}_curt_{wi}", wx, 2.15, z_int, z_inward, win_w, 1.04, mats)
                add_luggage_rack(col, f"{seg_name}_rack_{wi}", wx, 2.34, z_int, z_inward, win_w * 0.92, mats, with_case=(wi % 2 == 0))

    # South wall (platform side) with open boarding doorway at door_x
    d0 = door_x - DOOR_HALF_W
    d1 = door_x + DOOR_HALF_W
    build_wall_segment(f"{prefix}_s_west", x0, d0, z_south, -1.0, True)
    build_wall_segment(f"{prefix}_s_east", d1, x1, z_south, -1.0, True)
    # Ornate brass & mahogany doorway frame + header
    add_beveled_box(col, f"{prefix}_door_hdr", (door_x, 2.50, z_south), (DOOR_HALF_W * 2 + 0.18, 0.34, WALL_T + 0.03), mats['mahogany'], bevel_width=0.012)
    add_box(col, f"{prefix}_door_trim", (door_x, 2.34, z_south - 0.07), (DOOR_HALF_W * 2 + 0.12, 0.045, 0.04), mats['brass_bright'])
    for side, dx in ((-1, d0), (1, d1)):
        add_beveled_box(col, f"{prefix}_jamb_{side}", (dx, 1.18, z_south), (0.10, 2.32, WALL_T + 0.04), mats['mahogany'], bevel_width=0.01)
        add_cylinder(col, f"{prefix}_grab_{side}", (dx - side * 0.04, 1.24, z_south + 0.14), 0.020, 1.12, mats['brass_bright'], segs=10, axis='Y')

    # North wall (far side) continuous detailed wall
    build_wall_segment(f"{prefix}_north", x0, x1, z_north, 1.0, False)

    # End bulkheads with arched Victorian gangway openings
    def build_end_wall(end_name, ex, is_open):
        mat_end = mats['iron_riveted'] if is_industrial else mats['mahogany']
        if not is_open:
            add_beveled_box(col, f"{end_name}_solid", (ex, 1.36, TRACK_Z), (WALL_T, EAVE_Y, HALF_W * 2), mat_end, bevel_width=0.015)
            # Decorative brass crest on solid end wall
            add_cylinder(col, f"{end_name}_crest", (ex - 0.09, 1.85, TRACK_Z), 0.28, 0.03, mats['brass'], segs=18, axis='X')
            return
        side_w = HALF_W - GANGWAY_HALF_W
        for sz_sign in (-1, 1):
            zc = TRACK_Z + sz_sign * (GANGWAY_HALF_W + side_w * 0.5)
            add_beveled_box(col, f"{end_name}_p_{sz_sign}", (ex, 1.36, zc), (WALL_T, EAVE_Y, side_w), mat_end, bevel_width=0.012)
            # Brass vertical doorframe trim
            add_box(col, f"{end_name}_b_{sz_sign}", (ex, 1.20, TRACK_Z + sz_sign * GANGWAY_HALF_W), (WALL_T + 0.04, 2.38, 0.045), mats['brass'])
        # Gangway lintel
        add_beveled_box(col, f"{end_name}_lintel", (ex, (GANGWAY_TOP_Y + EAVE_Y) * 0.5, TRACK_Z),
                        (WALL_T + 0.03, EAVE_Y - GANGWAY_TOP_Y, GANGWAY_HALF_W * 2 + 0.12), mat_end, bevel_width=0.012)
        add_box(col, f"{end_name}_lintel_br", (ex, GANGWAY_TOP_Y, TRACK_Z), (WALL_T + 0.06, 0.045, GANGWAY_HALF_W * 2 + 0.06), mats['brass_bright'])
        add_box(col, f"{end_name}_tymp", (ex, EAVE_Y + ARCH_H * 0.48, TRACK_Z), (WALL_T, ARCH_H * 0.98, HALF_W * 1.92), mat_end)

    build_end_wall(f"{prefix}_west", x0, open_west)
    build_end_wall(f"{prefix}_east", x1, open_east)


def _build_gangway_bellows(col, name, x_mid, mats):
    """Flexible accordion leather/iron corridor + brass threshold plate joining two carriages."""
    add_box(col, f"{name}_plate", (x_mid, FLOOR_Y - 0.01, TRACK_Z), (0.64, 0.04, GANGWAY_HALF_W * 2), mats['iron_riveted'])
    add_box(col, f"{name}_plate_br", (x_mid, FLOOR_Y + 0.012, TRACK_Z), (0.58, 0.01, GANGWAY_HALF_W * 1.9), mats['brass'])
    for r in range(3):
        rx = x_mid + (r - 1) * 0.18
        for sz in (-GANGWAY_HALF_W - 0.05, GANGWAY_HALF_W + 0.05):
            add_beveled_box(col, f"{name}_rib_{r}_{sz:.1f}", (rx, 1.24, TRACK_Z + sz), (0.09, 2.40, 0.10), mats['iron_dark'], bevel_width=0.012)
        add_beveled_box(col, f"{name}_top_{r}", (rx, 2.44, TRACK_Z), (0.09, 0.10, GANGWAY_HALF_W * 2 + 0.18), mats['iron_dark'], bevel_width=0.012)


def _build_tufted_velvet_bench(col, prefix, x, z, z_facing_sign, length, mats):
    """Sculpted diamond-tufted emerald velvet Victorian parlor bench with carved legs & rolled armrests."""
    # 4 turned mahogany legs
    for dx in (-length * 0.42, length * 0.42):
        for dz in (-0.24, 0.24):
            add_lathe(col, f"{prefix}_leg_{dx:.1f}_{dz:.1f}", (x + dx, FLOOR_Y, z + dz), [
                (0.025, 0.0), (0.032, 0.14), (0.022, 0.24), (0.038, 0.34),
            ], mats['mahogany'], segs=10)
    # Mahogany seat apron frame
    add_beveled_box(col, f"{prefix}_apron", (x, 0.37, z), (length, 0.09, 0.62), mats['mahogany'], bevel_width=0.012)
    # Plump diamond-tufted velvet seat cushion
    add_beveled_box(col, f"{prefix}_seat", (x, 0.49, z), (length - 0.04, 0.18, 0.60), mats['velvet_green'], bevel_width=0.045, segments=3)
    # Tall diamond-tufted velvet backrest against wall
    z_back = z - z_facing_sign * 0.24
    add_beveled_box(col, f"{prefix}_back_frame", (x, 0.94, z_back - z_facing_sign * 0.06), (length + 0.04, 0.88, 0.07), mats['mahogany'], bevel_width=0.014)
    add_beveled_box(col, f"{prefix}_back", (x, 0.92, z_back + z_facing_sign * 0.02), (length - 0.06, 0.78, 0.15), mats['velvet_green'], bevel_width=0.04, segments=3)
    # Rolled armrests with mahogany scroll ends
    for side in (-1, 1):
        ax = x + side * (length * 0.5 - 0.05)
        add_cylinder(col, f"{prefix}_arm_{side}", (ax, 0.64, z), 0.075, 0.58, mats['velvet_green'], segs=12, axis='Z')
        add_beveled_box(col, f"{prefix}_arm_end_{side}", (ax + side * 0.04, 0.52, z), (0.05, 0.32, 0.60), mats['mahogany'], bevel_width=0.01)


def _populate_car1_parlor(col, mats):
    """Car 1 — First-Class Velvet Parlor: 4 tufted emerald hiding booths, tea tables, lamps, rear key pedestal."""
    # Booth privacy dividers at X = 12.9, 14.3, 16.5, 17.85
    for idx, bx in enumerate((12.9, 14.3, 16.5, 17.85)):
        # Carved wainscot privacy screen + turned mahogany post + gleaming brass finial
        add_beveled_box(col, f"c1_div_n_{idx}", (bx, 0.96, -20.28), (0.10, 1.86, 0.94), mats['mahogany'], bevel_width=0.015)
        add_box(col, f"c1_div_rail_n_{idx}", (bx, 1.91, -20.28), (0.13, 0.06, 0.98), mats['brass'])
        add_lathe(col, f"c1_post_n_{idx}", (bx, FLOOR_Y, -19.80), [
            (0.055, 0.0), (0.045, 1.88), (0.065, 1.94), (0.032, 2.02), (0.050, 2.09), (0.0, 2.15),
        ], mats['brass_bright'], segs=12)

        if abs(bx - 15.4) > 1.05:
            add_beveled_box(col, f"c1_div_s_{idx}", (bx, 0.96, -18.12), (0.10, 1.86, 0.94), mats['mahogany'], bevel_width=0.015)
            add_box(col, f"c1_div_rail_s_{idx}", (bx, 1.91, -18.12), (0.13, 0.06, 0.98), mats['brass'])
            add_lathe(col, f"c1_post_s_{idx}", (bx, FLOOR_Y, -18.60), [
                (0.055, 0.0), (0.045, 1.88), (0.065, 1.94), (0.032, 2.02), (0.050, 2.09), (0.0, 2.15),
            ], mats['brass_bright'], segs=12)

    # 4 Tufted Emerald Velvet Booths + mahogany tea tables with glowing brass lamps
    for i, bx in enumerate((13.6, 17.2)):
        _build_tufted_velvet_bench(col, f"c1_bench_n_{i}", bx, -20.38, 1.0, 1.18, mats)
        _build_tufted_velvet_bench(col, f"c1_bench_s_{i}", bx, -18.02, -1.0, 1.18, mats)
        # Small tea table with brass table lamp inside each north booth
        add_lathe(col, f"c1_tea_leg_{i}", (bx + 0.42, FLOOR_Y, -19.92), [
            (0.14, 0.0), (0.04, 0.10), (0.03, 0.64), (0.20, 0.68), (0.20, 0.72),
        ], mats['mahogany'], segs=12)
        add_table_lamp(col, f"c1_lamp_{i}", (bx + 0.42, 0.72, -19.92), mats)

    # Framed Victorian oil paintings on the booth back walls
    add_framed_painting(col, "c1_art_0", (15.4, 1.68, -20.74), 0.92, 0.62, 1.0, mats)

    # Rear ornate velvet & brass key pedestal at (18.0, 0.92, -19.2)
    add_lathe(col, "c1_ped_col", (18.0, FLOOR_Y, TRACK_Z), [
        (0.28, 0.0), (0.24, 0.08), (0.14, 0.18), (0.12, 0.72), (0.22, 0.80), (0.25, 0.85),
    ], mats['mahogany'], segs=16)
    add_beveled_box(col, "c1_ped_pillow", (18.0, 0.89, TRACK_Z), (0.42, 0.08, 0.42), mats['velvet_green'], bevel_width=0.025)
    add_box(col, "c1_ped_brass", (18.0, 0.84, TRACK_Z), (0.48, 0.03, 0.48), mats['brass_bright'])


def _populate_car2_dining(col, mats):
    """Car 2 — Victorian Dining & Bar Car: linen tables, brass lamps, wine/goblets, mahogany bar & mirror."""
    for i, tx in enumerate((5.35, 6.95, 9.75)):
        # Turned table pedestal & linen-draped tabletop
        add_lathe(col, f"c2_tleg_{i}", (tx, FLOOR_Y, -20.22), [
            (0.20, 0.0), (0.05, 0.10), (0.04, 0.72), (0.14, 0.76),
        ], mats['mahogany'], segs=12)
        add_beveled_box(col, f"c2_ttop_{i}", (tx, 0.78, -20.22), (0.86, 0.07, 0.72), mats['linen_cloth'], bevel_width=0.02)
        # Linen drape skirt
        add_beveled_box(col, f"c2_tskirt_{i}", (tx, 0.68, -20.22), (0.84, 0.16, 0.70), mats['linen_cloth'], bevel_width=0.015)
        # Glowing Victorian brass table lamp
        add_table_lamp(col, f"c2_lamp_{i}", (tx - 0.18, 0.82, -20.32), mats)
        # Wine bottle & twin silver goblets
        add_lathe(col, f"c2_wine_{i}", (tx + 0.18, 0.82, -20.14), [
            (0.036, 0.0), (0.036, 0.17), (0.014, 0.24), (0.014, 0.30),
        ], mats['wine_glass'], segs=10)
        for gx in (-0.05, 0.12):
            add_lathe(col, f"c2_gob_{i}_{gx:.2f}", (tx + gx, 0.82, -20.02), [
                (0.026, 0.0), (0.008, 0.02), (0.008, 0.09), (0.032, 0.14), (0.028, 0.17),
            ], mats['silver_plate'], segs=10)
        # Flanking tufted emerald dining chairs
        for side in (-1, 1):
            cx = tx + side * 0.56
            add_beveled_box(col, f"c2_chr_s_{i}_{side}", (cx, 0.46, -20.22), (0.36, 0.09, 0.42), mats['velvet_green'], bevel_width=0.02)
            add_beveled_box(col, f"c2_chr_b_{i}_{side}", (cx + side * 0.15, 0.80, -20.22), (0.08, 0.66, 0.42), mats['mahogany'], bevel_width=0.012)
            for lx in (-0.14, 0.14):
                for lz in (-0.16, 0.16):
                    add_cylinder(col, f"c2_chr_l_{i}_{side}_{lx:.1f}_{lz:.1f}", (cx + lx, 0.22, -20.22 + lz), 0.018, 0.42, mats['mahogany'], segs=6)

    # Framed Victorian oil paintings between windows
    # Paintings kept clear of window glass

    # South-side Ornate Victorian Brass & Mahogany Bar Counter (Key #1 spawns at 9.5, 1.02, -20.15)
    # Place rich bar counter on north side at X=9.5, Z=-20.15 (keeping Key #1 exact)
    add_beveled_box(col, "c2_bar_body", (9.5, 0.50, -20.15), (1.75, 0.94, 0.66), mats['mahogany'], bevel_width=0.018)
    add_beveled_box(col, "c2_bar_top", (9.5, 0.99, -20.15), (1.84, 0.06, 0.74), mats['brass'], bevel_width=0.012)
    add_cylinder(col, "c2_bar_footrail", (9.5, 0.16, -19.74), 0.022, 1.72, mats['brass_bright'], segs=10, axis='X')
    # Mirrored back-bar shelf with wine bottles
    add_beveled_box(col, "c2_mirror_frame", (9.5, 1.62, -20.72), (1.50, 0.96, 0.06), mats['mahogany'], bevel_width=0.015)
    add_box(col, "c2_mirror", (9.5, 1.62, -20.68), (1.32, 0.78, 0.02), mats['mirror_glass'])
    for bi in range(5):
        bx = 8.95 + bi * 0.26
        add_lathe(col, f"c2_bar_btl_{bi}", (bx, 1.02, -20.42), [
            (0.038, 0.0), (0.038, 0.19), (0.015, 0.26), (0.015, 0.32),
        ], mats['wine_glass'], segs=10)


def _populate_car3_mail_vault(col, mats):
    """Car 3 — Royal Mail Sorting Island (parcels, pigeonholes, scale) + Built-in Riveted Iron Detention Vault."""
    # Central Mail Sorting Counter (Key #2 spawns at 1.0, 1.04, -19.2)
    add_beveled_box(col, "c3_sort_base", (1.0, 0.48, TRACK_Z), (2.35, 0.90, 0.94), mats['mahogany'], bevel_width=0.016)
    add_beveled_box(col, "c3_sort_top", (1.0, 0.96, TRACK_Z), (2.52, 0.08, 1.06), mats['oak_floor'], bevel_width=0.014)
    # Drawer brass pulls along both sides of the sorting table
    for side in (-1, 1):
        for dx in (0.25, 1.0, 1.75):
            add_box(col, f"c3_pull_{side}_{dx:.1f}", (dx, 0.70, TRACK_Z + side * 0.49), (0.16, 0.035, 0.03), mats['brass_bright'])
    # Wax-sealed parcels & parchment letters on the sorting table
    add_beveled_box(col, "c3_parcel_0", (0.15, 1.12, TRACK_Z - 0.16), (0.38, 0.24, 0.30), mats['parchment'], bevel_width=0.01)
    add_cylinder(col, "c3_seal_0", (0.15, 1.25, TRACK_Z - 0.16), 0.035, 0.012, mats['wax_seal'], segs=10)
    add_beveled_box(col, "c3_parcel_1", (1.82, 1.09, TRACK_Z + 0.14), (0.32, 0.18, 0.26), mats['burlap'], bevel_width=0.01)
    # Brass postal scale
    add_lathe(col, "c3_scale_base", (1.68, 1.00, TRACK_Z - 0.22), [
        (0.09, 0.0), (0.04, 0.04), (0.018, 0.24), (0.03, 0.26),
    ], mats['brass_bright'], segs=12)
    add_box(col, "c3_scale_beam", (1.68, 1.24, TRACK_Z - 0.22), (0.28, 0.02, 0.02), mats['brass_bright'])
    # Pigeonhole mail sorting rack against the north wall
    add_beveled_box(col, "c3_rack_back", (1.4, 1.12, -20.52), (2.20, 1.76, 0.34), mats['mahogany'], bevel_width=0.015)
    for shelf_y in (0.65, 1.10, 1.55):
        add_box(col, f"c3_shelf_{shelf_y:.1f}", (1.4, shelf_y, -20.44), (2.14, 0.04, 0.38), mats['wood_dark'])
    for bx in (0.55, 1.10, 1.65, 2.20):
        add_beveled_box(col, f"c3_mail_pkt_{bx:.1f}", (bx, 1.24, -20.40), (0.28, 0.20, 0.22), mats['parchment'], bevel_width=0.008)
    # Bulging burlap mail sacks on the floor
    for sx, sz in ((2.85, -20.18), (3.15, -19.95), (2.92, -18.25)):
        add_lathe(col, f"c3_sack_{sx:.1f}_{sz:.1f}", (sx, FLOOR_Y, sz), [
            (0.22, 0.0), (0.27, 0.22), (0.24, 0.46), (0.11, 0.62), (0.16, 0.70),
        ], mats['burlap'], segs=12)
        add_cylinder(col, f"c3_sack_tie_{sx:.1f}_{sz:.1f}", (sx, FLOOR_Y + 0.60, sz), 0.12, 0.035, mats['leather'], segs=10)

    # Built-in Riveted Cast-Iron Detention Vault at (-2.45, -19.92)
    vx0, vx1 = -3.45, -1.45
    vz_front = -19.22
    vz_back = -20.66
    # Riveted iron base plinth & heavy header frame
    add_beveled_box(col, "c3_vault_plinth", (-2.45, 0.08, -19.94), (2.06, 0.14, 1.48), mats['iron_riveted'], bevel_width=0.015)
    add_beveled_box(col, "c3_vault_hdr", (-2.45, 2.42, vz_front), (2.08, 0.22, 0.16), mats['iron_riveted'], bevel_width=0.015)
    add_beveled_box(col, "c3_vault_side_w", (vx0, 1.24, -19.94), (0.12, 2.40, 1.48), mats['iron_riveted'], bevel_width=0.012)
    add_beveled_box(col, "c3_vault_side_e", (vx1, 1.24, -19.94), (0.12, 2.40, 1.48), mats['iron_riveted'], bevel_width=0.012)
    # Heavy vertical iron bars + horizontal locking crossbar + brass padlock plate
    for i in range(9):
        bx = vx0 + 0.16 + i * ((vx1 - vx0 - 0.32) / 8.0)
        add_cylinder(col, f"c3_vbar_{i}", (bx, 1.24, vz_front), 0.026, 2.28, mats['iron_dark'], segs=10)
    add_box(col, "c3_vbar_mid", (-2.45, 1.20, vz_front), (2.00, 0.07, 0.07), mats['iron_riveted'])
    add_beveled_box(col, "c3_vault_lock", (-1.82, 1.20, vz_front + 0.05), (0.22, 0.28, 0.07), mats['brass'], bevel_width=0.01)
    # Detainee wooden bench inside vault + red detention warning lantern above header
    add_beveled_box(col, "c3_vault_bench", (-2.45, 0.45, vz_back + 0.22), (1.76, 0.08, 0.38), mats['wood_dark'], bevel_width=0.01)
    add_uv_sphere(col, "c3_vault_warn", (-2.45, 2.42, vz_front + 0.14), 0.08, mats['red_lantern'], segs=12)


def _populate_car4_locomotive(col, mats):
    """Car 4 — 4-4-0 Steam Locomotive Cab: riveted boiler backhead, glowing coal firebox,
    twin brass PSI pressure gauges, copper steam pipes, coal bunker, and exterior boiler/funnel.
    """
    # Riveted cast-iron boiler backhead at X = -10.75
    add_cylinder(col, "c4_backhead", (-11.10, 1.48, TRACK_Z), 1.28, 0.72, mats['iron_riveted'], segs=24, axis='X')
    add_cylinder(col, "c4_back_ring", (-10.72, 1.48, TRACK_Z), 1.30, 0.08, mats['brass'], segs=24, axis='X')

    # Recessed Firebox Hearth with blazing coal ember bed & iron grate bars
    add_beveled_box(col, "c4_firebox_frame", (-10.68, 0.76, TRACK_Z), (0.22, 0.88, 1.06), mats['iron_riveted'], bevel_width=0.02)
    add_box(col, "c4_ember_bed", (-10.74, 0.74, TRACK_Z), (0.14, 0.66, 0.82), mats['ember_bed'])
    # Glowing coal lumps inside firebox
    for ci, cz in enumerate((-0.26, -0.10, 0.06, 0.22)):
        add_uv_sphere(col, f"c4_ember_{ci}", (-10.66, 0.56 + (ci % 2) * 0.05, TRACK_Z + cz), 0.09, mats['ember_bed'], segs=8)
    # Hinged iron firebox doors swung partly open
    for side in (-1, 1):
        add_beveled_box(col, f"c4_fdoor_{side}", (-10.52, 0.76, TRACK_Z + side * 0.58), (0.26, 0.72, 0.06), mats['iron_dark'], bevel_width=0.01)

    # Twin Brass Boiler Pressure Gauges (0 - 100 PSI) above the valve
    for gi, gz in enumerate((-0.44, 0.44)):
        add_cylinder(col, f"c4_gauge_rim_{gi}", (-10.66, 1.98, TRACK_Z + gz), 0.18, 0.08, mats['brass_bright'], segs=18, axis='X')
        add_cylinder(col, f"c4_gauge_dial_{gi}", (-10.61, 1.98, TRACK_Z + gz), 0.145, 0.02, mats['gauge_face'], segs=18, axis='X')

    # Copper steam manifold pipes snaking across the boiler backhead
    for py, pz in ((1.68, -0.62), (1.68, 0.62), (2.22, 0.0)):
        add_cylinder(col, f"c4_pipe_v_{py:.1f}_{pz:.1f}", (-10.64, py, TRACK_Z + pz), 0.042, 0.92, mats['copper_pipe'], segs=12, axis='Y')
    add_cylinder(col, "c4_pipe_h", (-10.64, 2.26, TRACK_Z), 0.048, 1.48, mats['copper_pipe'], segs=12, axis='Z')

    # Engineer's brass throttle lever quadrant on the south side of cab
    add_beveled_box(col, "c4_quad", (-9.85, 0.85, -18.18), (0.52, 0.65, 0.14), mats['iron_riveted'], bevel_width=0.015)
    add_beam_between(col, "c4_throttle", (-9.85, 1.02, -18.18), (-9.60, 1.62, -18.18), 0.032, 0.032, mats['brass_bright'])
    add_uv_sphere(col, "c4_throttle_knob", (-9.60, 1.64, -18.18), 0.055, mats['brass_bright'], segs=10)

    # Coal bunker pile in the east corner of cab
    add_beveled_box(col, "c4_coal_box", (-5.4, 0.48, -20.15), (1.65, 0.92, 0.95), mats['iron_riveted'], bevel_width=0.015)
    for i, (cx, cy, cz, r) in enumerate((
        (-5.7, 0.96, -20.2, 0.34), (-5.2, 1.02, -20.1, 0.38), (-4.8, 0.92, -20.25, 0.30),
    )):
        add_uv_sphere(col, f"c4_coal_{i}", (cx, cy, cz), r, mats['coal'], segs=10)

    # Exterior 4-4-0 Steam Locomotive Boiler, Brass Bands, Steam Dome, Smokestack, Cowcatcher & Headlamp
    add_cylinder(col, "c4_boiler_ext", (-15.1, 1.52, TRACK_Z), 1.24, 7.6, mats['iron_riveted'], segs=24, axis='X')
    for bx in (-12.2, -14.2, -16.2, -18.2):
        add_cylinder(col, f"c4_band_{bx:.1f}", (bx, 1.52, TRACK_Z), 1.27, 0.12, mats['brass'], segs=24, axis='X')
    # Brass Steam Dome & Flared Smokestack
    add_lathe(col, "c4_dome", (-14.2, 2.55, TRACK_Z), [
        (0.54, 0.0), (0.50, 0.42), (0.44, 0.64), (0.28, 0.78), (0.0, 0.84),
    ], mats['brass'], segs=18)
    add_lathe(col, "c4_stack", (-17.5, 2.55, TRACK_Z), [
        (0.36, 0.0), (0.28, 0.25), (0.30, 1.25), (0.52, 1.62), (0.54, 1.72), (0.44, 1.72),
    ], mats['iron_dark'], segs=18)
    # Bright Victorian Headlamp & Cowcatcher
    add_cylinder(col, "c4_lamp_case", (-18.95, 2.38, TRACK_Z), 0.30, 0.42, mats['brass'], segs=16, axis='X')
    add_cylinder(col, "c4_lamp_lens", (-19.16, 2.38, TRACK_Z), 0.24, 0.06, mats['headlamp'], segs=16, axis='X')
    add_beveled_box(col, "c4_pilot", (-19.1, -0.22, TRACK_Z), (1.35, 0.72, 2.75), mats['iron_dark'], bevel_width=0.04)
    # Huge 4-4-0 Crimson-rimmed Driving Wheels
    for wx in (-12.9, -15.4):
        for sz in (-1.06, 1.06):
            add_cylinder(col, f"c4_drv_{wx:.1f}_{sz:.1f}", (wx, 0.04, TRACK_Z + sz), 0.96, 0.16, mats['steel_rail'], segs=24, axis='Z')
            add_cylinder(col, f"c4_drv_c_{wx:.1f}_{sz:.1f}", (wx, 0.04, TRACK_Z + sz), 0.78, 0.18, mats['coach_oxblood'], segs=20, axis='Z')
            add_cylinder(col, f"c4_drv_h_{wx:.1f}_{sz:.1f}", (wx, 0.04, TRACK_Z + sz), 0.22, 0.22, mats['brass'], segs=12, axis='Z')


def build_props(mats, assets_dir):
    """Export ornate interactive props: Brass Steam Key, 3-tier Dining Service Trolley, Spoked Steam Valve."""
    # 1. Ornate Gothic Brass Steam Key (centered at origin)
    col_key = ensure_collection("BrassKey")
    # Trefoil Gothic bow
    for ang_deg in (0, 120, 240):
        a = math.radians(ang_deg)
        add_cylinder(col_key, f"key_bow_{ang_deg}", (math.cos(a) * 0.065, 0.16 + math.sin(a) * 0.065, 0.0),
                     0.058, 0.022, mats['brass_bright'], segs=16, axis='Z')
    add_uv_sphere(col_key, "key_gem", (0.0, 0.16, 0.0), 0.042, mats['gaslight'], segs=12)
    # Turned key barrel & collar
    add_lathe(col_key, "key_shaft", (0.0, -0.20, 0.0), [
        (0.022, 0.0), (0.018, 0.24), (0.036, 0.27), (0.020, 0.30), (0.020, 0.34),
    ], mats['brass_bright'], segs=12)
    # Intricate toothed key bit
    add_beveled_box(col_key, "key_bit_0", (0.055, -0.14, 0.0), (0.09, 0.036, 0.020), mats['brass_bright'], bevel_width=0.004)
    add_beveled_box(col_key, "key_bit_1", (0.045, -0.07, 0.0), (0.07, 0.028, 0.020), mats['brass_bright'], bevel_width=0.004)
    export_collection_glb("BrassKey", os.path.join(assets_dir, "props", "brass_key.glb"))

    # 2. 3-Tier Victorian Dining Service Trolley with silver cloche dome & tea service
    col_tr = ensure_collection("DiningTrolley")
    # 4 spoked brass caster wheels
    for dx in (-0.36, 0.36):
        for dz in (-0.42, 0.42):
            add_cylinder(col_tr, f"tr_whl_{dx:.1f}_{dz:.1f}", (dx, 0.11, dz), 0.11, 0.035, mats['brass'], segs=14, axis='X')
            add_lathe(col_tr, f"tr_post_{dx:.1f}_{dz:.1f}", (dx, 0.16, dz), [
                (0.024, 0.0), (0.020, 0.80), (0.034, 0.86), (0.0, 0.90),
            ], mats['mahogany'], segs=10)
    # 2 mahogany trays + ivory linen runner + brass gallery rails
    for ty in (0.34, 0.86):
        add_beveled_box(col_tr, f"tr_tray_{ty:.1f}", (0.0, ty, 0.0), (0.82, 0.055, 1.02), mats['mahogany'], bevel_width=0.012)
    add_beveled_box(col_tr, "tr_linen", (0.0, 0.895, 0.0), (0.72, 0.018, 0.92), mats['linen_cloth'], bevel_width=0.005)
    for dz in (-0.49, 0.49):
        add_cylinder(col_tr, f"tr_rail_x_{dz:.1f}", (0.0, 0.96, dz), 0.012, 0.82, mats['brass_bright'], segs=8, axis='X')
    for dx in (-0.40, 0.40):
        add_cylinder(col_tr, f"tr_rail_z_{dx:.1f}", (dx, 0.96, 0.0), 0.012, 1.00, mats['brass_bright'], segs=8, axis='Z')
    # Polished silver serving cloche dome + brass teapot + wine bottle
    add_lathe(col_tr, "tr_cloche", (0.0, 0.91, -0.14), [
        (0.24, 0.0), (0.22, 0.04), (0.20, 0.14), (0.13, 0.22), (0.04, 0.26), (0.03, 0.30), (0.0, 0.32),
    ], mats['silver_plate'], segs=18)
    add_lathe(col_tr, "tr_teapot", (0.14, 0.91, 0.26), [
        (0.07, 0.0), (0.10, 0.08), (0.08, 0.16), (0.05, 0.20), (0.02, 0.23),
    ], mats['brass_bright'], segs=14)
    add_lathe(col_tr, "tr_wine", (-0.18, 0.91, 0.26), [
        (0.04, 0.0), (0.04, 0.19), (0.015, 0.26), (0.015, 0.33),
    ], mats['wine_glass'], segs=12)
    export_collection_glb("DiningTrolley", os.path.join(assets_dir, "props", "dining_trolley.glb"))

    # 3. Heavy Spoked Brass Steam Pressure Valve Wheel (rotates around X axis)
    col_vlv = ensure_collection("SteamValve")
    # Mounting flange & turned brass valve stem
    add_lathe(col_vlv, "vlv_stem", (-0.12, 0.0, 0.0), [
        (0.11, 0.0), (0.11, 0.04), (0.055, 0.06), (0.048, 0.18), (0.068, 0.21), (0.035, 0.24),
    ], mats['brass_bright'], segs=16, axis='X')
    # 16-segment heavy brass wheel rim (in YZ plane)
    rim_r = 0.26
    n_seg = 16
    for i in range(n_seg):
        a0 = 2.0 * math.pi * i / n_seg
        a1 = 2.0 * math.pi * (i + 1) / n_seg
        p0 = (0.08, math.sin(a0) * rim_r, math.cos(a0) * rim_r)
        p1 = (0.08, math.sin(a1) * rim_r, math.cos(a1) * rim_r)
        add_beam_between(col_vlv, f"vlv_rim_{i}", p0, p1, 0.036, 0.036, mats['brass_bright'])
    # 6 spokes
    for i in range(6):
        a = 2.0 * math.pi * i / 6.0
        add_beam_between(col_vlv, f"vlv_sp_{i}", (0.08, 0.0, 0.0),
                         (0.08, math.sin(a) * rim_r, math.cos(a) * rim_r), 0.024, 0.024, mats['brass'])
    # Red grip knob on rim for clear spin readability
    add_uv_sphere(col_vlv, "vlv_knob", (0.13, rim_r, 0.0), 0.036, mats['red_lantern'], segs=10)
    export_collection_glb("SteamValve", os.path.join(assets_dir, "props", "steam_valve.glb"))


def main():
    clear_scene()
    base_tex = generate_textures()
    vic_tex = generate_victorian_textures()
    base_mats = build_materials(base_tex)
    mats = build_victorian_materials(base_mats, vic_tex)

    col = ensure_collection("GothicCarriages")
    # Build all 4 connected walkable Victorian carriages
    _build_carriage_shell(col, "car1_parlor", 11.8, 19.0, 15.4, mats, open_east=False, open_west=True, has_carpet=True)
    _build_carriage_shell(col, "car2_dining", 4.2, 11.4, 7.8, mats, open_east=True, open_west=True, has_carpet=True)
    _build_carriage_shell(col, "car3_mail", -3.8, 3.8, 0.0, mats, open_east=True, open_west=True, has_carpet=False)
    _build_carriage_shell(col, "car4_loco", -11.4, -4.2, -7.8, mats, open_east=True, open_west=False, has_carpet=False, is_industrial=True)

    # Gangway bellows linking Cars 1-2, 2-3, 3-4
    _build_gangway_bellows(col, "gangway_12", 11.6, mats)
    _build_gangway_bellows(col, "gangway_23", 4.0, mats)
    _build_gangway_bellows(col, "gangway_34", -4.0, mats)

    # Populate rich Victorian interiors
    _populate_car1_parlor(col, mats)
    _populate_car2_dining(col, mats)
    _populate_car3_mail_vault(col, mats)
    _populate_car4_locomotive(col, mats)

    assets_dir = os.path.join(SCRIPT_DIR, "..", "app", "src", "main", "assets")
    export_collection_glb("GothicCarriages", os.path.join(assets_dir, "station", "carriages.glb"))
    build_props(mats, assets_dir)

    blend_path = os.path.join(SCRIPT_DIR, "GothicCarriages.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[BLEND] Saved {blend_path}")


if __name__ == "__main__":
    main()
