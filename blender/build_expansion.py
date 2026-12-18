"""
Builds the Full-Scale 76m x 58m VR Identity V Gothic Terminus Expansion:
- Zone D: West Freight & Coal Yard (kiting ruins, cargo crates, gantry crane, Exit Gate #2)
- Zone E: East Clocktower Courtyard & Signal House (stone loops, signal shed, Gothic clocktower)
- Zone F: North Platform 2 & Flanking Railyard (2 pedestrian rail crossings, shelter, pillars)
- Zone C: Grand Hall kiting loops & Exit Gate #1
- Interactive Props: cipher_machine.glb, rocket_chair.glb, pallet_board.glb
All static meshes auto-join into single multi-material GLBs for 90fps mobile VR!
"""
import os
import sys
import math

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gothic_core import (
    clear_scene, ensure_collection, generate_textures, build_materials,
    add_box, add_cyl, add_cone, add_sphere, add_beam_between, add_gas_lantern,
    export_collection_glb,
)

ASSETS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "app", "src", "main", "assets"))



def _add_gnarled_tree(col, prefix, x, z, mats, scale=1.0):
    """Tim Burton / Identity V twisted gnarled dead Gothic tree."""
    add_cone(col, f"{prefix}_trunk", (x, 1.5 * scale, z), 0.34 * scale, 0.14 * scale, 3.0 * scale, mats['wood_dark'], segments=7)
    for bi, (dx, dy, dz) in enumerate([(1.1, 2.8, 0.4), (-1.0, 3.1, -0.5), (0.3, 3.4, -1.0), (-0.5, 2.5, 1.1)]):
        p0 = (x, (2.1 + bi * 0.22) * scale, z)
        p1 = (x + dx * scale, (2.1 + dy * 0.55) * scale, z + dz * scale)
        p2 = (x + dx * 1.55 * scale, (2.1 + dy * 0.85) * scale, z + dz * 1.45 * scale)
        add_beam_between(col, f"{prefix}_brA_{bi}", p0, p1, 0.11 * scale, 0.11 * scale, mats['wood_dark'])
        add_beam_between(col, f"{prefix}_brB_{bi}", p1, p2, 0.055 * scale, 0.055 * scale, mats['wood_dark'])


def _add_celtic_tomb(col, prefix, x, z, mats):
    """Carved Victorian Gothic Celtic-cross gravestone."""
    add_box(col, f"{prefix}_plinth", (x, 0.16, z), (0.55, 0.32, 0.92), mats['gothic_stone'])
    add_box(col, f"{prefix}_shaft", (x, 0.95, z), (0.24, 1.35, 0.34), mats['gothic_stone'])
    add_box(col, f"{prefix}_arm", (x, 1.25, z), (0.22, 0.24, 0.88), mats['gothic_stone'])
    add_cyl(col, f"{prefix}_ring", (x, 1.25, z), 0.30, 0.16, mats['stone_trim'], segments=10, axis='X_UP')


def _add_furnace_brazier(col, prefix, x, z, mats):
    """Glowing molten coal foundry brazier with iron tripod."""
    add_cyl(col, f"{prefix}_stand", (x, 0.45, z), 0.48, 0.90, mats['iron_dark'], segments=8)
    add_cyl(col, f"{prefix}_bowl", (x, 0.98, z), 0.62, 0.32, mats['iron_mid'], segments=10)
    add_sphere(col, f"{prefix}_embers", (x, 1.12, z), 0.44, mats['gaslight'], segs=10, rings=6)

def _add_wall_loop(col, prefix, cx, cz, w, d, h, mat, trim_mat):
    add_box(col, f"{prefix}_body", (cx, h * 0.5, cz), (w, h, d), mat, uv_scale=0.35)
    add_box(col, f"{prefix}_cap", (cx, h + 0.06, cz), (w + 0.12, 0.12, d + 0.12), trim_mat, uv_scale=0.35)
    add_box(col, f"{prefix}_base", (cx, 0.14, cz), (w + 0.10, 0.28, d + 0.10), trim_mat, uv_scale=0.35)


def _add_streetlamp(col, prefix, x, z, mats, h=4.2):
    add_cyl(col, f"{prefix}_base", (x, 0.28, z), 0.18, 0.56, mats['iron_dark'], segments=10)
    add_cyl(col, f"{prefix}_post", (x, h * 0.5, z), 0.065, h, mats['iron_dark'], segments=10)
    add_gas_lantern(col, f"{prefix}_lan", (x, h + 0.15, z), mats, scale=1.15)


def _add_exit_gate(col, prefix, cx, cz, rot_z_deg, mats):
    """Monumental Victorian Iron Exit Gate with illuminated keypad switchbox."""
    # For simplicity build axis-aligned: rot_z_deg == 0 faces Z, 90 faces X
    if abs(rot_z_deg) < 45:
        # Gate along X (Grand Hall South Gate)
        for sx in (-2.4, 2.4):
            add_box(col, f"{prefix}_pil_{sx:.1f}", (cx + sx, 2.4, cz), (0.65, 4.8, 0.65), mats['gothic_stone'])
            add_gas_lantern(col, f"{prefix}_lan_{sx:.1f}", (cx + sx, 4.9, cz), mats, scale=1.1)
        add_box(col, f"{prefix}_lintel", (cx, 4.55, cz), (5.6, 0.55, 0.72), mats['iron_dark'])
        for i in range(-4, 5):
            add_cyl(col, f"{prefix}_bar_{i}", (cx + i * 0.48, 2.2, cz), 0.035, 4.2, mats['iron_mid'], segments=8)
        # Glowing brass keypad box beside gate
        add_box(col, f"{prefix}_pad", (cx + 2.95, 1.35, cz - 0.35), (0.38, 0.62, 0.28), mats['brass'])
        add_box(col, f"{prefix}_lamp", (cx + 2.95, 1.78, cz - 0.35), (0.24, 0.16, 0.24), mats['signal_red'])
    else:
        # Gate along Z (West Freight Exit Gate)
        for sz in (-2.4, 2.4):
            add_box(col, f"{prefix}_pil_{sz:.1f}", (cx, 2.4, cz + sz), (0.65, 4.8, 0.65), mats['gothic_stone'])
            add_gas_lantern(col, f"{prefix}_lan_{sz:.1f}", (cx, 4.9, cz + sz), mats, scale=1.1)
        add_box(col, f"{prefix}_lintel", (cx, 4.55, cz), (0.72, 0.55, 5.6), mats['iron_dark'])
        for i in range(-4, 5):
            add_cyl(col, f"{prefix}_bar_{i}", (cx, 2.2, cz + i * 0.48), 0.035, 4.2, mats['iron_mid'], segments=8)
        add_box(col, f"{prefix}_pad", (cx + 0.35, 1.35, cz + 2.95), (0.28, 0.62, 0.38), mats['brass'])
        add_box(col, f"{prefix}_lamp", (cx + 0.35, 1.78, cz + 2.95), (0.24, 0.16, 0.24), mats['signal_red'])


def build_expansion(mats):
    col = ensure_collection("TerminusExpansion")

    # 1. Full 76m x 58m Ground Slabs (West Yard, East Garden, North Platform 2 & Ballast)
    # West Freight Yard cobblestone ground: X in [-38, -11.5], Z in [-22, +12]
    add_box(col, "ground_west", (-24.8, -0.10, -5.0), (26.6, 0.20, 34.0), mats['cobblestone'], uv_scale=0.18)
    # East Clocktower Courtyard ground: X in [+11.5, +38], Z in [-22, +12]
    add_box(col, "ground_east", (24.8, -0.10, -5.0), (26.6, 0.20, 34.0), mats['wet_slate'], uv_scale=0.18)
    # North Platform 2 & Railyard ground: X in [-38, +38], Z in [-33, -21.2]
    add_box(col, "ground_north_ballast", (0.0, -0.35, -22.2), (76.0, 0.20, 3.2), mats['ballast'], uv_scale=0.25)
    add_box(col, "ground_north_plat2", (0.0, -0.06, -27.8), (76.0, 0.20, 10.6), mats['cobblestone'], uv_scale=0.18)
    # South Forecourt extension behind Hall: X in [-38, +38], Z in [+4.8, +12.5]
    add_box(col, "ground_south", (0.0, -0.10, 8.6), (76.0, 0.20, 7.8), mats['cobblestone'], uv_scale=0.18)

    # 2. Two Wooden Pedestrian Rail Crossings connecting Platform 1 <-> Platform 2!
    for cx_name, cx in (("cross_west", -14.2), ("cross_east", 22.0)):
        add_box(col, f"{cx_name}_deck", (cx, -0.02, -20.2), (3.4, 0.10, 6.2), mats['wood_dark'], uv_scale=0.3)
        for sx in (-1.55, 1.55):
            add_box(col, f"{cx_name}_curb_{sx:.1f}", (cx + sx, 0.14, -20.2), (0.14, 0.22, 6.0), mats['brass'])
        _add_streetlamp(col, f"{cx_name}_lamp", cx, -23.6, mats, h=3.8)

    # 3. Open Archway Pillars marking transitions to the 4 Outer Districts (no inner blocking walls!)
    for ax, az in ((-36.5, -6.0), (-36.5, 4.0), (36.5, -6.0), (36.5, 4.0), (-12.0, 11.5), (12.0, 11.5), (-12.0, -32.5), (12.0, -32.5)):
        add_box(col, f"arch_pil_{ax:.0f}_{az:.0f}", (ax, 2.6, az), (0.85, 5.2, 0.85), mats['gothic_stone'])
        add_gas_lantern(col, f"arch_lan_{ax:.0f}_{az:.0f}", (ax, 5.3, az), mats, scale=1.15)

    # 5. ZONE D: West Freight & Coal Yard Kiting Ruins (X in [-35, -14], Z in [-18, +9])
    # L-Wall Ruin 1 (North-West pallet loop around X=-24, Z=-12)
    _add_wall_loop(col, "wf_ruin1_a", -26.5, -12.0, 5.2, 0.55, 2.6, mats['gothic_stone'], mats['stone_trim'])
    _add_wall_loop(col, "wf_ruin1_b", -29.0, -9.2, 0.55, 5.6, 2.6, mats['gothic_stone'], mats['stone_trim'])
    # Parallel wall creating Pallet Choke #1 at (-24.0, -9.5)
    _add_wall_loop(col, "wf_ruin1_c", -21.8, -9.5, 0.55, 4.8, 2.5, mats['gothic_stone'], mats['stone_trim'])

    # Freight Warehouse U-Ruin 2 (South-West pallet loop around X=-25, Z=+2)
    _add_wall_loop(col, "wf_ruin2_a", -27.0, 3.5, 6.2, 0.55, 2.8, mats['gothic_stone'], mats['stone_trim'])
    _add_wall_loop(col, "wf_ruin2_b", -24.0, 0.5, 0.55, 5.4, 2.8, mats['gothic_stone'], mats['stone_trim'])
    # Cargo Crate Stack creating Pallet Choke #2 at (-20.5, 2.0)
    add_box(col, "wf_crate_1", (-18.2, 0.9, 2.2), (2.2, 1.8, 2.2), mats['wood_dark'])
    add_box(col, "wf_crate_2", (-18.0, 2.3, 2.0), (1.3, 1.0, 1.3), mats['burlap'])
    add_box(col, "wf_coal_pile", (-32.5, 0.65, -14.5), (3.8, 1.3, 3.2), mats['coal'])

    # Iron Gantry Crane Arch spanning the West Freight Yard!
    for gx in (-28.5, -18.5):
        add_box(col, f"wf_crane_leg_{gx:.1f}", (gx, 3.4, -3.5), (0.45, 6.8, 0.45), mats['iron_dark'])
    add_box(col, "wf_crane_beam", (-23.5, 6.6, -3.5), (11.2, 0.55, 0.65), mats['iron_mid'])
    _add_streetlamp(col, "wf_lamp_1", -24.0, -5.0, mats)
    _add_streetlamp(col, "wf_lamp_2", -31.5, 1.5, mats)
    _add_streetlamp(col, "wf_lamp_3", -17.5, -13.0, mats)

    # 6. ZONE E: East Clocktower Courtyard & Signal House (X in [+14, +35], Z in [-18, +9])
    # Signal Switching House (X=+28, Z=-12)
    add_box(col, "eg_sig_body", (28.5, 2.1, -12.0), (5.4, 4.2, 4.6), mats['gothic_stone'])
    add_cone(col, "eg_sig_roof", (28.5, 5.1, -12.0), 4.1, 0.4, 2.0, mats['iron_dark'], segments=4)
    add_box(col, "eg_sig_win", (25.75, 2.5, -12.0), (0.12, 1.4, 2.4), mats['window_warm'])
    # Tall Gothic Clocktower Landmark (X=+32, Z=+5)
    add_box(col, "eg_tower_shaft", (32.0, 6.5, 5.5), (4.6, 13.0, 4.6), mats['gothic_stone'])
    add_cone(col, "eg_tower_spire", (32.0, 15.5, 5.5), 3.4, 0.15, 5.2, mats['iron_dark'], segments=4)
    add_cyl(col, "eg_tower_clock", (29.65, 10.2, 5.5), 1.35, 0.12, mats['clock_face'], segments=18, axis='X_UP')

    # Courtyard Stone Kiting Loops (Identity V Red Church style!)
    _add_wall_loop(col, "eg_loop1_a", 21.0, -8.5, 5.6, 0.55, 2.2, mats['gothic_stone'], mats['stone_trim'])
    _add_wall_loop(col, "eg_loop1_b", 18.2, -5.5, 0.55, 5.2, 2.2, mats['gothic_stone'], mats['stone_trim'])
    # Parallel wall for Pallet Choke #3 at (22.0, -3.5)
    _add_wall_loop(col, "eg_loop1_c", 24.5, -3.5, 0.55, 4.6, 2.2, mats['gothic_stone'], mats['stone_trim'])

    # South-East Garden Gazebo & Wall Loop (Pallet Choke #4 at (24.0, +4.0))
    _add_wall_loop(col, "eg_loop2_a", 20.5, 4.0, 0.55, 5.2, 2.1, mats['gothic_stone'], mats['stone_trim'])
    _add_wall_loop(col, "eg_loop2_b", 27.0, 4.0, 0.55, 5.2, 2.1, mats['gothic_stone'], mats['stone_trim'])
    _add_streetlamp(col, "eg_lamp_1", 21.5, -13.0, mats)
    _add_streetlamp(col, "eg_lamp_2", 24.0, 0.5, mats)
    _add_streetlamp(col, "eg_lamp_3", 17.0, 6.5, mats)

    # 7. ZONE F: North Platform 2 Shelter & Railyard Pillars (Z in [-31, -24])
    # Waiting Shelter centered at X=4.0, Z=-28.5
    add_box(col, "np_roof", (4.0, 3.4, -28.5), (14.0, 0.24, 3.6), mats['iron_dark'])
    for px in (-2.4, 4.0, 10.4):
        add_cyl(col, f"np_col_{px:.1f}", (px, 1.7, -27.2), 0.12, 3.4, mats['iron_mid'], segments=10)
    _add_wall_loop(col, "np_backwall", 4.0, -30.0, 13.4, 0.45, 2.6, mats['gothic_stone'], mats['stone_trim'])
    # North-West & North-East kiting crates/walls
    _add_wall_loop(col, "np_ruin_w", -18.5, -27.2, 5.8, 0.55, 2.2, mats['gothic_stone'], mats['stone_trim'])
    _add_wall_loop(col, "np_ruin_e", 24.5, -27.2, 5.8, 0.55, 2.2, mats['gothic_stone'], mats['stone_trim'])
    _add_streetlamp(col, "np_lamp_1", -8.0, -25.5, mats)
    _add_streetlamp(col, "np_lamp_2", 16.0, -25.5, mats)

    # 8. ZONE C: Grand Hall Interior Kiting Islands (Z in [-6.5, +2.5], X in [-8, +8])
    _add_wall_loop(col, "gh_island_w", -5.2, -2.5, 0.55, 4.6, 2.2, mats['mahogany'], mats['brass'])
    _add_wall_loop(col, "gh_island_e", 5.2, -2.5, 0.55, 4.6, 2.2, mats['mahogany'], mats['brass'])
    # Low Ornate Victorian Octagonal Stone & Brass Fountain Monument (leaves Grand Clock fully visible!)
    add_cyl(col, "gh_fnt_base", (0.0, 0.14, -2.5), 1.25, 0.28, mats['stone_trim'], segments=8)
    add_cyl(col, "gh_fnt_basin", (0.0, 0.56, -2.5), 1.05, 0.56, mats['gothic_stone'], segments=8)
    add_cyl(col, "gh_fnt_rim", (0.0, 0.88, -2.5), 1.14, 0.10, mats['brass'], segments=8)
    add_cyl(col, "gh_fnt_ped", (0.0, 1.02, -2.5), 0.26, 0.85, mats['iron_mid'], segments=10)
    add_sphere(col, "gh_fnt_orb", (0.0, 1.50, -2.5), 0.18, mats['gaslight'], segs=12, rings=8)

    # 9. MASSIVE OUTER DISTRICTS EXPANSION (136m x 104m Identity V Full-Scale Map!)
    # Outer rain-slicked cobblestone grounds covering [-68..+68] x [-58..+44]
    add_box(col, "ground_far_west", (-52.0, -0.08, -6.0), (34.0, 0.16, 62.0), mats['cobblestone'], uv_scale=0.14)
    add_box(col, "ground_far_east", (52.0, -0.08, -6.0), (34.0, 0.16, 62.0), mats['cobblestone'], uv_scale=0.14)
    add_box(col, "ground_south_plaza", (0.0, -0.08, 26.5), (136.0, 0.16, 36.0), mats['wet_slate'], uv_scale=0.14)
    add_box(col, "ground_north_yard", (0.0, -0.08, -44.5), (136.0, 0.16, 28.0), mats['cobblestone'], uv_scale=0.14)

    # A. FAR-WEST VICTORIAN COAL FOUNDRY & BRICK RUINS (X in [-66, -36])
    _add_wall_loop(col, "fw_wall_n", -50.0, -14.0, 10.0, 0.65, 3.2, mats['gothic_stone'], mats['stone_trim'])
    _add_wall_loop(col, "fw_wall_w", -55.0, -9.0, 0.65, 10.0, 3.2, mats['gothic_stone'], mats['stone_trim'])
    _add_wall_loop(col, "fw_wall_s", -44.0, 3.5, 0.65, 11.0, 2.8, mats['gothic_stone'], mats['stone_trim'])
    # Twin Victorian iron coal silos + chimney stack
    for sx in (-60.5, -56.5):
        add_cyl(col, f"fw_silo_{sx:.1f}", (sx, 3.5, -20.0), 1.8, 7.0, mats['iron_dark'], segments=14)
        add_cone(col, f"fw_silo_cap_{sx:.1f}", (sx, 7.8, -20.0), 2.0, 0.3, 1.8, mats['iron_mid'], segments=14)
    add_cyl(col, "fw_chimney", (-62.0, 7.0, -12.0), 1.1, 14.0, mats['gothic_stone'], segments=12)
    for lx, lz in ((-46.0, -10.0), (-54.0, 2.0), (-42.0, 14.0)):
        _add_streetlamp(col, f"fw_lamp_{lx:.0f}_{lz:.0f}", lx, lz, mats)

    # B. FAR-EAST MOONLIT GOTHIC CEMETERY & MAUSOLEUM (X in [+36, +66])
    _add_wall_loop(col, "fe_wall_n", 49.0, -12.0, 10.0, 0.65, 3.0, mats['gothic_stone'], mats['stone_trim'])
    _add_wall_loop(col, "fe_wall_e", 54.0, -7.0, 0.65, 10.0, 3.0, mats['gothic_stone'], mats['stone_trim'])
    _add_wall_loop(col, "fe_wall_s", 44.0, 6.0, 0.65, 10.0, 2.6, mats['gothic_stone'], mats['stone_trim'])
    # Carved Gothic Stone Mausoleum with pointed roof & iron spire
    add_box(col, "fe_maus_body", (60.0, 2.6, -15.0), (5.5, 5.2, 7.0), mats['gothic_stone'], uv_scale=0.25)
    add_cone(col, "fe_maus_spire", (60.0, 7.2, -15.0), 3.6, 0.15, 4.2, mats['iron_dark'], segments=4)
    # Carved Gothic Celtic-cross tombstones, wrought-iron cemetery fence & gnarled dead trees!
    for ti, tz in enumerate((-18.0, -14.0, -10.0, -2.0, 4.0, 10.0)):
        _add_celtic_tomb(col, f"fe_tomb_{ti}", 58.5, tz, mats)
    for fz in range(-22, 16, 2):
        add_cyl(col, f"fe_fence_{fz}", (63.5, 1.15, float(fz)), 0.04, 2.3, mats['iron_dark'], segments=6)
    for tx, tz in [(48.0, -18.0), (52.0, 12.0), (32.0, -16.0)]:
        _add_gnarled_tree(col, f"fe_tree_{tx:.0f}_{tz:.0f}", tx, tz, mats, scale=1.2)
    # Molten Coal Foundry braziers in Far-West Coal Foundry!
    for bx, bz in [(-48.0, -8.5), (-56.5, -2.0), (-42.0, -12.0)]:
        _add_furnace_brazier(col, f"fw_brazier_{bx:.0f}_{bz:.0f}", bx, bz, mats)
    for lx, lz in ((46.0, -8.0), (54.0, 4.0), (42.0, 14.0)):
        _add_streetlamp(col, f"fe_lamp_{lx:.0f}_{lz:.0f}", lx, lz, mats)

    # C. SOUTH FOGGY TERMINUS PLAZA & GRAND EXIT GATEHOUSE (Z in [+11, +42])
    # Sculpted Victorian Gothic Tiered Fountain Monument at (0, 26) with iron finials & gnarled trees!
    add_cyl(col, "sp_fnt_step1", (0.0, 0.16, 26.0), 4.0, 0.32, mats['gothic_stone'], segments=8)
    add_cyl(col, "sp_fnt_basin", (0.0, 0.68, 26.0), 3.1, 0.76, mats['gothic_stone'], segments=8)
    add_cyl(col, "sp_fnt_rim", (0.0, 1.08, 26.0), 3.25, 0.14, mats['brass'], segments=8)
    add_cyl(col, "sp_fnt_ped", (0.0, 1.75, 26.0), 1.05, 1.45, mats['gothic_stone'], segments=8)
    add_cyl(col, "sp_fnt_bowl2", (0.0, 2.55, 26.0), 1.55, 0.35, mats['iron_dark'], segments=10)
    add_cyl(col, "sp_fnt_spire", (0.0, 3.85, 26.0), 0.36, 2.30, mats['iron_dark'], segments=8)
    add_gas_lantern(col, "sp_fnt_crown", (0.0, 5.35, 26.0), mats, scale=1.85)
    for fi in range(8):
        fa = fi * math.pi / 4.0
        fx, fz = math.cos(fa) * 3.15, 26.0 + math.sin(fa) * 3.15
        add_cyl(col, f"sp_fnt_post_{fi}", (fx, 1.35, fz), 0.08, 0.65, mats['iron_dark'], segments=6)
        add_sphere(col, f"sp_fnt_fin_{fi}", (fx, 1.72, fz), 0.11, mats['brass'], segs=8, rings=6)
    for tx, tz, ts in [(-19.0, 19.0, 1.25), (19.0, 19.0, 1.15), (-22.0, 34.0, 1.35), (22.0, 34.0, 1.2), (-38.0, 12.0, 1.3), (38.0, 12.0, 1.3)]:
        _add_gnarled_tree(col, f"sp_tree_{tx:.0f}_{tz:.0f}", tx, tz, mats, scale=ts)
    _add_wall_loop(col, "sp_arcade_w", -14.5, 20.5, 8.0, 0.75, 2.8, mats['gothic_stone'], mats['stone_trim'])
    _add_wall_loop(col, "sp_arcade_e", 14.5, 20.5, 8.0, 0.75, 2.8, mats['gothic_stone'], mats['stone_trim'])
    _add_exit_gate(col, "south_plaza_gate", 0.0, 41.2, 0.0, mats)
    for lx, lz in ((-16.0, 28.0), (16.0, 28.0), (-8.0, 36.0), (8.0, 36.0)):
        _add_streetlamp(col, f"sp_lamp_{lx:.0f}_{lz:.0f}", lx, lz, mats)

    # D. NORTH TWIN-TRACK RAILYARD, WATER TOWER & NORTH EXIT GATEHOUSE (Z in [-56, -31])
    _add_wall_loop(col, "ny_ruin_w", -10.0, -42.0, 8.0, 0.75, 2.8, mats['gothic_stone'], mats['stone_trim'])
    _add_wall_loop(col, "ny_ruin_e", 18.0, -42.0, 8.0, 0.75, 2.8, mats['gothic_stone'], mats['stone_trim'])
    # Victorian Brick & Iron Railway Water Tower at (-26, -46)
    add_cyl(col, "ny_wt_base", (-26.0, 3.0, -46.0), 2.4, 6.0, mats['gothic_stone'], segments=12)
    add_cyl(col, "ny_wt_tank", (-26.0, 7.6, -46.0), 2.8, 3.4, mats['iron_dark'], segments=14)
    add_cone(col, "ny_wt_roof", (-26.0, 10.6, -46.0), 3.1, 0.2, 2.6, mats['iron_mid'], segments=14)
    # Iron Signal Gantry Bridge spanning the north railyard
    for sx in (-12.0, 12.0):
        add_box(col, f"ny_gantry_leg_{sx:.0f}", (sx, 3.5, -35.0), (0.65, 7.0, 0.65), mats['iron_dark'])
    add_box(col, "ny_gantry_beam", (0.0, 6.8, -35.0), (25.0, 0.85, 0.85), mats['iron_mid'])
    _add_exit_gate(col, "north_yard_gate", 0.0, -55.2, 0.0, mats)
    for lx, lz in ((-14.0, -38.0), (14.0, -38.0), (-8.0, -50.0), (8.0, -50.0)):
        _add_streetlamp(col, f"ny_lamp_{lx:.0f}_{lz:.0f}", lx, lz, mats)

    # Outer Victorian Wrought-Iron Perimeter Walls around the 136m x 104m Terminus
    add_box(col, "perim_w", (-67.5, 2.0, -7.0), (0.8, 4.0, 102.0), mats['gothic_stone'])
    add_box(col, "perim_e", (67.5, 2.0, -7.0), (0.8, 4.0, 102.0), mats['gothic_stone'])
    add_box(col, "perim_s_w", (-36.0, 2.0, 43.0), (64.0, 4.0, 0.8), mats['gothic_stone'])
    add_box(col, "perim_s_e", (36.0, 2.0, 43.0), (64.0, 4.0, 0.8), mats['gothic_stone'])
    add_box(col, "perim_n_w", (-36.0, 2.0, -57.0), (64.0, 4.0, 0.8), mats['gothic_stone'])
    add_box(col, "perim_n_e", (36.0, 2.0, -57.0), (64.0, 4.0, 0.8), mats['gothic_stone'])

    out = os.path.join(ASSETS_DIR, "station", "expansion.glb")
    export_collection_glb("TerminusExpansion", out)


def build_identity_v_props(mats):
    # 1. Victorian Brass Telegraph Cipher Machine (密码机)
    col = ensure_collection("CipherMachine")
    add_box(col, "cm_plinth", (0, 0.12, 0), (0.95, 0.24, 0.72), mats['iron_dark'])
    add_box(col, "cm_body", (0, 0.78, 0), (0.78, 1.08, 0.56), mats['iron_mid'])
    add_box(col, "cm_panel", (0, 1.12, 0.30), (0.66, 0.36, 0.14), mats['brass'])
    add_box(col, "cm_keys", (0, 0.88, 0.34), (0.58, 0.12, 0.24), mats['mahogany'])
    add_cyl(col, "cm_mast", (0, 2.25, -0.10), 0.045, 2.30, mats['iron_dark'], segments=10)
    add_cyl(col, "cm_coil1", (0, 2.85, -0.10), 0.18, 0.08, mats['brass_bright'], segments=12)
    add_cyl(col, "cm_coil2", (0, 3.10, -0.10), 0.14, 0.08, mats['brass_bright'], segments=12)
    add_sphere(col, "cm_bulb", (0, 3.45, -0.10), 0.13, mats['gaslight'], segs=12, rings=8)
    export_collection_glb("CipherMachine", os.path.join(ASSETS_DIR, "props", "cipher_machine.glb"))

    # 2. Gothic Cast-Iron Rocket / Detention Chair (狂欢椅)
    col = ensure_collection("RocketChair")
    add_box(col, "rc_base", (0, 0.08, 0), (0.92, 0.16, 0.92), mats['iron_dark'])
    add_box(col, "rc_seat", (0, 0.52, 0.06), (0.68, 0.12, 0.62), mats['leather'])
    add_box(col, "rc_back", (0, 1.24, -0.22), (0.72, 1.38, 0.14), mats['iron_mid'])
    for sx in (-0.36, 0.36):
        add_box(col, f"rc_arm_{sx:.2f}", (sx, 0.78, 0.06), (0.10, 0.10, 0.62), mats['brass'])
        add_cyl(col, f"rc_coil_{sx:.2f}", (sx, 1.15, -0.32), 0.08, 1.05, mats['brass_bright'], segments=10)
    add_cyl(col, "rc_crown_rod", (0, 2.15, -0.22), 0.035, 0.55, mats['iron_dark'], segments=8)
    add_sphere(col, "rc_lantern", (0, 2.48, -0.22), 0.14, mats['red_lantern'], segs=12, rings=8)
    export_collection_glb("RocketChair", os.path.join(ASSETS_DIR, "props", "rocket_chair.glb"))

    # 3. Heavy Wooden Freight Pallet Barricade (可放倒板子)
    col = ensure_collection("PalletBoard")
    # Upright standing pallet (pivot at bottom Y=0 so rotating X=85deg slams it flat!)
    for ix in (-0.52, 0.0, 0.52):
        add_box(col, f"pb_rail_{ix:.2f}", (ix, 0.85, 0), (0.11, 1.70, 0.10), mats['wood_dark'])
    for iy in (0.18, 0.52, 0.86, 1.20, 1.54):
        add_box(col, f"pb_slat_{iy:.2f}", (0, iy, 0.07), (1.35, 0.22, 0.05), mats['mahogany'])
    add_box(col, "pb_iron_top", (0, 1.62, 0.08), (1.36, 0.08, 0.07), mats['iron_mid'])
    add_box(col, "pb_iron_bot", (0, 0.10, 0.08), (1.36, 0.08, 0.07), mats['iron_mid'])
    export_collection_glb("PalletBoard", os.path.join(ASSETS_DIR, "props", "pallet_board.glb"))


def main():
    clear_scene()
    textures = generate_textures()
    mats = build_materials(textures)
    build_expansion(mats)
    # Props now sculpted in build_aaa_idv_assets.py
    print("FULL 76m x 58m TERMINUS EXPANSION + IDENTITY V PROPS BUILT!")


if __name__ == "__main__":
    main()
