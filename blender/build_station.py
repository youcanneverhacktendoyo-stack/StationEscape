"""Build the complete 19th-century Victorian Gothic Train Station, Steam Train, and Props in Blender 5.3."""

import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from gothic_core import (
    g2b,
    clear_scene,
    ensure_collection,
    link_to_collection,
    generate_textures,
    build_materials,
    assign_mat,
    apply_box_uv,
    add_box,
    add_cyl,
    add_cone,
    add_sphere,
    add_beam_between,
    add_gas_lantern,
    add_chandelier,
    export_collection_glb,
)

ASSETS_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "app", "src", "main", "assets"))


def _pointed_arch_point(t: float, half_span: float, spring_y: float, crown_y: float):
    """Point on a 19th-century Gothic pointed train-shed arch for t in [0, 1] (left to right)."""
    # Symmetric pointed arch: two circular/parabolic halves meeting at a subtle Gothic point at crown
    s = abs(t - 0.5) * 2.0  # 0 at crown, 1 at springline
    x = (t - 0.5) * 2.0 * half_span
    # Pointed Gothic profile: steeper rise near crown than pure semicircle
    y = spring_y + (crown_y - spring_y) * (1.0 - s ** 1.65)
    return x, y


def build_grand_hall(mats):
    col = ensure_collection("Station_Hall")
    col_glass = ensure_collection("Station_Hall_Glass")

    # 1. Wet Slate Concourse Floor (24m x 18m)
    add_box(col, "Hall_Floor", (0.0, -0.06, 0.0), (24.4, 0.12, 18.4), mats['wet_slate'], uv_scale=0.18)

    # 2. Side Gothic Stone Walls (X = ±12.0) with MASSIVE 8m-wide Open Gothic Archways to West Yard & East Courtyard!
    for side in (-1, 1):
        wx = side * 12.15
        # North & South flanking stone piers (leaving Z in [-4.2, +4.2] completely open!)
        add_box(col, f"Hall_SideWallN_{side}", (wx, 3.0, -6.7), (0.50, 6.0, 5.0), mats['gothic_stone'], uv_scale=0.22)
        add_box(col, f"Hall_SideWallS_{side}", (wx, 3.0, 6.7), (0.50, 6.0, 5.0), mats['gothic_stone'], uv_scale=0.22)
        add_box(col, f"Hall_SideLintel_{side}", (wx, 5.45, 0.0), (0.55, 1.10, 8.6), mats['stone_trim'], uv_scale=0.25)
        add_box(col, f"Hall_Cornice_{side}", (side * 11.75, 5.85, 0.0), (0.55, 0.42, 18.4), mats['stone_trim'], uv_scale=0.3)
        for pz in (-4.25, 4.25):
            add_box(col, f"Hall_SideArchPier_{side}_{pz}", (wx, 2.5, pz), (0.72, 5.0, 0.65), mats['stone_trim'])
            add_gas_lantern(col, f"Hall_SideLan_{side}_{pz}", (wx - side * 0.45, 3.2, pz), mats, scale=1.1)

    # 3. Fluted Cast-Iron Columns & Monumental Pointed-Gothic Train-Shed Arches
    bay_zs = [-8.2, -4.1, 0.0, 4.1, 8.2]
    half_span = 11.3
    spring_y = 5.4
    crown_y = 12.5
    arch_segs = 18

    for bi, bz in enumerate(bay_zs):
        # Left & right fluted cast-iron columns with stone plinths & Gothic capitals
        for side in (-1, 1):
            cx = side * half_span
            # Octagonal stone plinth
            add_cyl(col, f"ColPlinth_{bi}_{side}", (cx, 0.45, bz), 0.52, 0.90, mats['stone_trim'], segments=8)
            add_cyl(col, f"ColBase_{bi}_{side}", (cx, 1.00, bz), 0.38, 0.22, mats['iron_dark'], segments=12)
            # Column shaft
            add_cyl(col, f"ColShaft_{bi}_{side}", (cx, 3.20, bz), 0.28, 4.20, mats['iron_dark'], segments=12)
            # Decorative brass collar rings
            add_cyl(col, f"ColRing_{bi}_{side}", (cx, 5.10, bz), 0.34, 0.14, mats['brass'], segments=12)
            # Ornate Gothic capital
            add_cone(col, f"ColCap_{bi}_{side}", (cx, 5.42, bz), 0.30, 0.54, 0.52, mats['iron_mid'], segments=8)
            # Wall-mounted gas lantern on inner columns
            if bi in (1, 2, 3):
                lx = cx - side * 0.62
                add_beam_between(col, f"LanBrk_{bi}_{side}", (cx, 3.35, bz), (lx, 3.55, bz), 0.06, 0.06, mats['iron_dark'])
                add_gas_lantern(col, f"ColLan_{bi}_{side}", (lx, 3.72, bz), mats, scale=1.05)

        # Double-chord riveted pointed-Gothic iron arch truss
        for s in range(arch_segs):
            t0 = s / arch_segs
            t1 = (s + 1) / arch_segs
            x0, y0 = _pointed_arch_point(t0, half_span, spring_y, crown_y)
            x1, y1 = _pointed_arch_point(t1, half_span, spring_y, crown_y)
            # Lower chord
            add_beam_between(col, f"ArchLow_{bi}_{s}", (x0, y0, bz), (x1, y1, bz), 0.24, 0.28, mats['iron_dark'])
            # Upper chord (+0.75m higher)
            add_beam_between(col, f"ArchHigh_{bi}_{s}", (x0, y0 + 0.72, bz), (x1, y1 + 0.72, bz), 0.22, 0.22, mats['iron_dark'])
            # Diagonal lattice web
            add_beam_between(col, f"ArchWeb_{bi}_{s}", (x0, y0, bz), (x1, y1 + 0.72, bz), 0.08, 0.08, mats['iron_mid'])
            if s % 2 == 0:
                add_beam_between(col, f"ArchStrut_{bi}_{s}", (x0, y0, bz), (x0, y0 + 0.72, bz), 0.09, 0.09, mats['iron_mid'])

        # Gothic spandrel filigree rings at the haunches
        for side in (-1, 1):
            sx = side * (half_span - 1.25)
            sy = spring_y + 1.05
            add_cyl(col, f"SpandrelRing_{bi}_{side}", (sx, sy, bz), 0.55, 0.12, mats['iron_mid'], segments=12, axis='Z_GLTF')
            add_cyl(col, f"SpandrelHub_{bi}_{side}", (sx, sy, bz), 0.16, 0.16, mats['brass'], segments=10, axis='Z_GLTF')

    # 4. Longitudinal Iron Purlins & Translucent Ribbed Skylight Glass Roof
    purlin_ts = [0.06, 0.16, 0.26, 0.37, 0.50, 0.63, 0.74, 0.84, 0.94]
    for pi, pt in enumerate(purlin_ts):
        px, py = _pointed_arch_point(pt, half_span, spring_y, crown_y)
        add_box(col, f"Purlin_{pi}", (px, py + 0.76, 0.0), (0.14, 0.18, 17.8), mats['iron_dark'])

    # Ribbed skylight glass panels spanning between purlins
    for pi in range(len(purlin_ts) - 1):
        x0, y0 = _pointed_arch_point(purlin_ts[pi], half_span, spring_y + 0.82, crown_y + 0.82)
        x1, y1 = _pointed_arch_point(purlin_ts[pi + 1], half_span, spring_y + 0.82, crown_y + 0.82)
        mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        dx, dy = x1 - x0, y1 - y0
        pw = math.hypot(dx, dy) + 0.06
        ang_y = -math.atan2(dy, dx)
        add_box(col_glass, f"Skylight_{pi}", (mx, my, 0.0), (pw, 0.05, 17.6), mats['skylight_glass'], rot_euler_b=(0.0, ang_y, 0.0))

    # 5. Platform-Side End Wall (Z = -9.0) with Grand Gothic Pointed Archway (X in [-3.8, 3.8], Y in [0, 5.8])
    add_box(col, "SouthWall_Left", (-7.9, 3.2, -9.05), (8.2, 6.4, 0.55), mats['gothic_stone'], uv_scale=0.22)
    add_box(col, "SouthWall_Right", (7.9, 3.2, -9.05), (8.2, 6.4, 0.55), mats['gothic_stone'], uv_scale=0.22)
    add_box(col, "SouthWall_Top", (0.0, 6.6, -9.05), (8.4, 1.8, 0.55), mats['gothic_stone'], uv_scale=0.22)
    # Archway stone piers & pointed arch ribs
    for side in (-1, 1):
        add_box(col, f"ArchPier_{side}", (side * 3.85, 2.6, -9.0), (0.65, 5.2, 0.85), mats['stone_trim'])
        add_gas_lantern(col, f"ArchLantern_{side}", (side * 4.35, 3.3, -8.55), mats, scale=1.15)
    # Pointed arch voussoirs over platform opening
    for s in range(10):
        t0, t1 = s / 10.0, (s + 1) / 10.0
        x0, y0 = _pointed_arch_point(t0, 3.85, 4.3, 6.1)
        x1, y1 = _pointed_arch_point(t1, 3.85, 4.3, 6.1)
        add_beam_between(col, f"DoorArch_{s}", (x0, y0, -9.0), (x1, y1, -9.0), 0.45, 0.72, mats['stone_trim'])
    # Enamel & brass platform sign above archway
    add_box(col, "PlatformSign_Board", (0.0, 6.55, -8.70), (4.6, 0.68, 0.12), mats['enamel_sign'])
    add_box(col, "PlatformSign_Frame", (0.0, 6.55, -8.73), (4.76, 0.80, 0.08), mats['brass'])
    # Upper glazed lunette above Z = -9.0
    add_box(col_glass, "SouthLunette_Glass", (0.0, 9.6, -8.95), (18.0, 5.2, 0.08), mats['skylight_glass'])
    for mx in (-6.0, -3.0, 0.0, 3.0, 6.0):
        add_box(col, f"SouthLunette_Mull_{mx}", (mx, 9.6, -8.92), (0.12, 5.2, 0.14), mats['iron_dark'])

    # 6. North End Wall (Z = +9.0): Booking Office Center + Twin 5.5m Open Archways out to South Foggy Plaza!
    add_box(col, "NorthWall_Center", (0.0, 2.8, 9.10), (9.0, 5.6, 0.55), mats['gothic_stone'], uv_scale=0.22)
    add_box(col, "NorthWall_LintelL", (-8.2, 5.15, 9.10), (7.6, 1.1, 0.60), mats['stone_trim'], uv_scale=0.25)
    add_box(col, "NorthWall_LintelR", (8.2, 5.15, 9.10), (7.6, 1.1, 0.60), mats['stone_trim'], uv_scale=0.25)
    for sx in (-4.6, 4.6, -11.4, 11.4):
        add_box(col, f"NorthArchPier_{sx}", (sx, 2.5, 9.10), (0.68, 5.0, 0.72), mats['stone_trim'])
    # Huge glazed Gothic end-wall behind the clock (cool backlit night glow)
    add_box(col_glass, "NorthLunette_Glass", (0.0, 8.8, 8.95), (21.0, 7.2, 0.08), mats['skylight_glass'])
    for mx in (-8.0, -5.5, -3.0, 0.0, 3.0, 5.5, 8.0):
        add_box(col, f"NorthLunette_Mull_{mx}", (mx, 8.8, 8.90), (0.14, 7.2, 0.16), mats['iron_dark'])
    for my in (6.5, 8.2, 9.9, 11.4):
        add_box(col, f"NorthLunette_Trans_{my}", (0.0, my, 8.90), (20.8, 0.12, 0.16), mats['iron_dark'])

    # Grand Stone Staircase leading up to Booking Office (Z = 5.4 .. 8.2)
    num_steps = 8
    for i in range(num_steps):
        sy = (i + 0.5) * 0.18
        sz = 5.55 + i * 0.34
        sw = 7.6 - i * 0.14
        add_box(col, f"GrandStep_{i}", (0.0, sy, sz), (sw, 0.18, 0.36), mats['stone_trim'], uv_scale=0.35)
        # Crimson carpet runner down the center of the staircase
        add_box(col, f"CarpetStep_{i}", (0.0, sy + 0.095, sz), (2.4, 0.02, 0.36), mats['red_carpet'])
    # Top landing
    add_box(col, "GrandLanding", (0.0, 0.72, 8.50), (14.5, 1.44, 1.35), mats['stone_trim'])
    # Brass stair handrails & glowing newel lamps
    for side in (-1, 1):
        add_beam_between(col, f"StairRail_{side}", (side * 3.6, 1.05, 5.55), (side * 3.1, 2.45, 8.0), 0.08, 0.08, mats['brass'])
        add_cyl(col, f"NewelPost_{side}", (side * 3.6, 0.55, 5.55), 0.16, 1.10, mats['iron_dark'], segments=10)
        add_sphere(col, f"NewelLamp_{side}", (side * 3.6, 1.24, 5.55), 0.18, mats['gaslight'], segs=12, rings=8)

    # Ornate Mahogany & Brass Booking Office Booths (Z = 8.4)
    add_box(col, "BookingFacade", (0.0, 3.05, 8.55), (13.6, 3.4, 0.55), mats['mahogany'], uv_scale=0.35)
    add_box(col, "BookingCornice", (0.0, 4.82, 8.35), (14.2, 0.32, 0.85), mats['brass'])
    for bx in (-4.0, 0.0, 4.0):
        # Warm backlit ticket window
        add_box(col, f"TicketWinGlow_{bx}", (bx, 2.75, 8.26), (2.1, 1.55, 0.06), mats['window_warm'])
        # Brass ticket counter ledge
        add_box(col, f"TicketLedge_{bx}", (bx, 1.95, 8.05), (2.5, 0.12, 0.55), mats['brass'])
        # Vertical brass grille bars
        for g in range(-3, 4):
            add_cyl(col, f"TicketBar_{bx}_{g}", (bx + g * 0.28, 2.75, 8.20), 0.018, 1.55, mats['brass'], segments=6)

    # Monumental Gothic Clock Surround & Illuminated Roman-Numeral Dial (centered at X=0, Y=6.9, Z=8.25)
    clk_y = 6.95
    clk_z = 8.20
    # Carved Gothic pediment & flanking pinnacles
    add_box(col, "ClockPedestal", (0.0, 5.35, 8.35), (4.6, 1.15, 0.80), mats['stone_trim'])
    add_box(col, "ClockBacking", (0.0, clk_y, 8.40), (3.8, 3.8, 0.65), mats['stone_trim'])
    for side in (-1, 1):
        add_box(col, f"ClockTurret_{side}", (side * 2.15, 6.70, 8.30), (0.62, 3.9, 0.68), mats['stone_trim'])
        add_cone(col, f"ClockSpire_{side}", (side * 2.15, 9.35, 8.30), 0.38, 0.03, 1.45, mats['iron_dark'], segments=6)
        add_sphere(col, f"ClockSpireTip_{side}", (side * 2.15, 10.12, 8.30), 0.08, mats['brass'], segs=8, rings=6)
    # Central Gothic crown spire above clock
    add_cone(col, "ClockCrownSpire", (0.0, 9.75, 8.30), 0.95, 0.05, 1.95, mats['iron_dark'], segments=6)
    add_sphere(col, "ClockCrownTip", (0.0, 10.80, 8.30), 0.12, mats['brass'], segs=10, rings=8)

    # Brass outer bezel ring
    add_cyl(col, "ClockBezel", (0.0, clk_y, 7.98), 1.62, 0.26, mats['brass'], segments=32, axis='Z_GLTF')

    # Clock Dial Disc with exact [0, 1] planar UV for the Roman-numeral texture!
    bm = bmesh.new()
    segs = 32
    center_v = bm.verts.new((0.0, 0.0, 0.0))
    ring_vs = []
    for i in range(segs):
        ang = 2 * math.pi * i / segs
        # In Blender local space facing +Y (toward hall -Z in glTF, since glTF -Z = Blender +Y)
        ring_vs.append(bm.verts.new((math.cos(ang) * 1.42, 0.0, math.sin(ang) * 1.42)))
    uv_layer = bm.loops.layers.uv.verify()
    for i in range(segs):
        f = bm.faces.new((center_v, ring_vs[i], ring_vs[(i + 1) % segs]))
        for loop in f.loops:
            co = loop.vert.co
            u = 0.5 + co.x / (2.0 * 1.42)
            v = 0.5 + co.z / (2.0 * 1.42)
            loop[uv_layer].uv = (u, v)
    mesh = bpy.data.meshes.new("ClockDial")
    bm.to_mesh(mesh)
    bm.free()
    dial_obj = bpy.data.objects.new("ClockDial", mesh)
    dial_obj.location = g2b(0.0, clk_y, 7.84)
    link_to_collection(dial_obj, col)
    assign_mat(dial_obj, mats['clock_face'])

    # 3D Wrought-Iron Clock Hands (11:55 — 5 minutes to midnight!)
    add_beam_between(col, "ClockHourHand", (0.0, clk_y, 7.78), (-0.22, clk_y + 0.82, 7.78), 0.09, 0.04, mats['iron_dark'])
    add_beam_between(col, "ClockMinHand", (0.0, clk_y, 7.76), (-0.52, clk_y + 1.12, 7.76), 0.06, 0.04, mats['iron_dark'])
    add_sphere(col, "ClockCenterCap", (0.0, clk_y, 7.75), 0.12, mats['brass'], segs=10, rings=8)

    # 7. Hanging Multi-Arm Gas Chandeliers along the central axis
    add_chandelier(col, "Chandelier_A", (0.0, 12.2, -2.6), 4.0, mats)
    add_chandelier(col, "Chandelier_B", (0.0, 12.2, 2.8), 4.0, mats)

    # 8. Concourse Benches, Luggage Stacks & Side Counters
    for side in (-1, 1):
        for bz in (-4.5, 2.0):
            bx = side * 9.3
            # Victorian wooden bench with iron legs
            add_box(col, f"BenchSeat_{side}_{bz}", (bx, 0.48, bz), (0.62, 0.07, 2.2), mats['wood_dark'])
            add_box(col, f"BenchBack_{side}_{bz}", (bx + side * 0.26, 0.86, bz), (0.07, 0.68, 2.2), mats['wood_dark'])
            for lz in (-0.85, 0.85):
                add_box(col, f"BenchLeg_{side}_{bz}_{lz}", (bx, 0.24, bz + lz), (0.55, 0.48, 0.08), mats['iron_dark'])
        # Stacked leather trunks near corners
        tx = side * 9.8
        tz = -7.0
        add_box(col, f"TrunkA_{side}", (tx, 0.28, tz), (0.92, 0.56, 0.54), mats['leather'])
        add_box(col, f"TrunkB_{side}", (tx - side * 0.1, 0.76, tz + 0.08), (0.72, 0.40, 0.44), mats['wood_dark'])
        add_box(col, f"TrunkStrap_{side}", (tx, 0.28, tz), (0.94, 0.58, 0.08), mats['brass'])

    export_collection_glb("Station_Hall", os.path.join(ASSETS_ROOT, "station", "hall.glb"))
    export_collection_glb("Station_Hall_Glass", os.path.join(ASSETS_ROOT, "station", "hall_glass.glb"))


def build_platform_and_yard(mats):
    col = ensure_collection("Station_Platform")

    # 1. Wet Cobblestone Platform Deck (44m wide x 8.4m deep)
    add_box(col, "Platform_Deck", (0.0, -0.45, -13.1), (44.0, 0.90, 8.2), mats['cobblestone'], uv_scale=0.18)
    # Pale stone safety coping along platform edge (Z = -17.05)
    add_box(col, "Platform_EdgeCoping", (0.0, 0.01, -17.05), (44.0, 0.08, 0.36), mats['stone_trim'])

    # 2. Cantilevered Gothic Iron & Glass Platform Canopy (Z = -9.0 .. -16.6)
    for cx in (-18.0, -12.0, -6.0, 0.0, 6.0, 12.0, 18.0):
        # Fluted cast-iron canopy column at Z = -14.8
        add_cyl(col, f"PlatColPlinth_{cx}", (cx, 0.35, -14.8), 0.32, 0.70, mats['stone_trim'], segments=8)
        add_cyl(col, f"PlatColShaft_{cx}", (cx, 3.05, -14.8), 0.17, 4.90, mats['iron_dark'], segments=10)
        add_cone(col, f"PlatColCap_{cx}", (cx, 5.55, -14.8), 0.18, 0.36, 0.35, mats['iron_mid'], segments=8)
        # Transverse iron canopy truss from hall wall (-9.0) out past platform edge (-17.2)
        add_beam_between(col, f"CanopyTruss_{cx}", (cx, 6.35, -9.0), (cx, 5.55, -17.4), 0.16, 0.22, mats['iron_dark'])
        # Scrolled diagonal Gothic brackets
        add_beam_between(col, f"CanopyBrkA_{cx}", (cx, 4.35, -14.8), (cx, 5.75, -16.8), 0.08, 0.10, mats['iron_mid'])
        add_beam_between(col, f"CanopyBrkB_{cx}", (cx, 4.35, -14.8), (cx, 6.05, -12.4), 0.08, 0.10, mats['iron_mid'])

    # Longitudinal canopy valance & translucent glass canopy panels
    add_box(col, "Canopy_Valance", (0.0, 5.38, -17.35), (42.0, 0.42, 0.08), mats['iron_dark'])
    for gz in (-10.6, -13.2, -15.8):
        gy = 6.20 - ((-gz - 9.0) / 8.4) * 0.72
        add_box(col, f"CanopyGlass_{gz}", (0.0, gy + 0.08, gz), (42.0, 0.05, 2.55), mats['skylight_glass'], rot_euler_b=(0.09, 0.0, 0.0))

    # 3. Receding Row of Victorian Cast-Iron Gas Lamp Posts along the Platform
    for lx in (-18.0, -13.5, -9.0, -4.5, 0.0, 4.5, 9.0, 13.5, 18.0):
        lz = -16.1
        add_cyl(col, f"LampBase_{lx}", (lx, 0.30, lz), 0.18, 0.60, mats['iron_dark'], segments=8)
        add_cyl(col, f"LampPost_{lx}", (lx, 1.85, lz), 0.065, 2.75, mats['iron_dark'], segments=8)
        add_box(col, f"LampCrossbar_{lx}", (lx, 3.05, lz), (0.48, 0.04, 0.04), mats['iron_dark'])
        add_gas_lantern(col, f"PlatLamp_{lx}", (lx, 3.38, lz), mats, scale=0.95)

    # 4. Ballasted Rail Bed, Wooden Sleepers & Steel Rails (Track center at Z = -20.0)
    add_box(col, "Track_Ballast", (0.0, -1.02, -22.5), (90.0, 0.32, 11.5), mats['ballast'])
    # Twin steel rails (standard gauge ~1.435m)
    for rz in (-19.28, -20.72):
        add_box(col, f"SteelRail_{rz}", (0.0, -0.78, rz), (88.0, 0.14, 0.09), mats['steel_rail'])
    # Wooden sleepers every 1.1m
    for sx in range(-36, 37, 2):
        add_box(col, f"Sleeper_{sx}", (float(sx), -0.86, -20.0), (0.28, 0.12, 2.45), mats['wood_sleeper'])

    # 5. Platform Luggage Hand-Carts with Stacked Trunks
    for cart_x, cart_z in ((-8.6, -12.0), (9.2, -12.2)):
        add_box(col, f"CartDeck_{cart_x}", (cart_x, 0.56, cart_z), (1.75, 0.09, 0.96), mats['wood_dark'])
        add_box(col, f"CartRailL_{cart_x}", (cart_x - 0.85, 0.92, cart_z), (0.06, 0.65, 0.94), mats['iron_dark'])
        add_box(col, f"CartRailR_{cart_x}", (cart_x + 0.85, 0.92, cart_z), (0.06, 0.65, 0.94), mats['iron_dark'])
        for wx in (-0.60, 0.60):
            for wz in (-0.48, 0.48):
                add_cyl(col, f"CartWheel_{cart_x}_{wx}_{wz}", (cart_x + wx, 0.28, cart_z + wz), 0.28, 0.06, mats['iron_dark'], segments=12, axis='Z_GLTF')
        # Stacked leather trunks on cart
        add_box(col, f"CartTrunk1_{cart_x}", (cart_x - 0.22, 0.86, cart_z), (0.95, 0.50, 0.62), mats['leather'])
        add_box(col, f"CartTrunk2_{cart_x}", (cart_x + 0.42, 0.80, cart_z + 0.04), (0.58, 0.38, 0.52), mats['wood_dark'])
        add_box(col, f"CartTrunk3_{cart_x}", (cart_x - 0.10, 1.28, cart_z - 0.02), (0.72, 0.34, 0.46), mats['leather'])

    # 6. Distant Gothic Brick Water Tower & Illuminated Signal Box (Atmospheric Yard Landmarks)
    wt_x, wt_z = -17.5, -31.0
    # Trestle legs
    for lx in (-1.6, 1.6):
        for lz in (-1.6, 1.6):
            add_beam_between(col, f"WT_Leg_{lx}_{lz}", (wt_x + lx * 1.2, -1.0, wt_z + lz * 1.2), (wt_x + lx, 7.2, wt_z + lz), 0.28, 0.28, mats['iron_dark'])
    # Cylindrical brick tank & conical roof
    add_cyl(col, "WT_Tank", (wt_x, 9.6, wt_z), 2.8, 4.8, mats['gothic_stone'], segments=16)
    add_cone(col, "WT_Roof", (wt_x, 13.1, wt_z), 3.15, 0.15, 2.4, mats['iron_dark'], segments=16)
    # Warm glowing windows on water tower
    for ang in (0.0, 0.55, -0.55):
        wx = wt_x + math.sin(ang) * 2.82
        wz = wt_z + math.cos(ang) * 2.82
        add_box(col, f"WT_Win_{ang}", (wx, 9.8, wz), (0.62, 0.85, 0.14), mats['window_warm'])

    # Signal Box (at X = +16.5, Z = -28.5)
    sb_x, sb_z = 16.5, -28.5
    add_box(col, "SigBox_Lower", (sb_x, 1.8, sb_z), (5.2, 3.6, 3.4), mats['gothic_stone'])
    add_box(col, "SigBox_Upper", (sb_x, 4.6, sb_z), (5.4, 2.1, 3.6), mats['wood_dark'])
    add_box(col, "SigBox_Win", (sb_x, 4.65, sb_z + 1.82), (4.4, 1.25, 0.10), mats['window_warm'])
    add_cone(col, "SigBox_Roof", (sb_x, 6.45, sb_z), 4.1, 0.4, 1.6, mats['iron_dark'], segments=4)

    # Sky dome exported separately as 180m radius station/sky_dome.glb (no 62m clipping sphere here!)

    export_collection_glb("Station_Platform", os.path.join(ASSETS_ROOT, "station", "platform.glb"))


def build_train_and_doors(mats):
    """Build 4-4-0 Steam Locomotive + Tender + Walk-in Mail Car + 2 Passenger Coaches.
    Mail Car is centered at X=0 so when train root is at (0, 0, -20), the exit doors face (0, 0, -16.25).
    Track rail top is at Y = -0.71.
    """
    col = ensure_collection("Station_Train")
    rail_y = -0.71

    # --- A. 4-4-0 STEAM LOCOMOTIVE (X in [-16.6, -7.8]) ---
    # Chassis frame
    add_box(col, "Loco_Frame", (-12.2, rail_y + 0.85, 0.0), (8.4, 0.45, 2.35), mats['iron_dark'])
    # Cylindrical riveted boiler
    add_cyl(col, "Loco_Boiler", (-12.9, rail_y + 2.15, 0.0), 0.96, 5.8, mats['iron_dark'], segments=20, axis='X')
    # Brass boiler bands
    for bx in (-15.2, -13.6, -12.0, -10.5):
        add_cyl(col, f"Loco_Band_{bx}", (bx, rail_y + 2.15, 0.0), 0.99, 0.11, mats['brass'], segments=20, axis='X')
    # Smokebox door & glowing brass headlamp
    add_cyl(col, "Loco_Smokebox", (-15.85, rail_y + 2.15, 0.0), 0.92, 0.32, mats['iron_mid'], segments=18, axis='X')
    add_cyl(col, "Loco_LampCase", (-16.10, rail_y + 2.55, 0.0), 0.30, 0.42, mats['brass'], segments=14, axis='X')
    add_cyl(col, "Loco_LampGlow", (-16.32, rail_y + 2.55, 0.0), 0.25, 0.06, mats['headlamp'], segments=14, axis='X')
    # Tall flared Victorian smokestack & brass steam dome
    add_cone(col, "Loco_Stack", (-15.1, rail_y + 3.65, 0.0), 0.24, 0.34, 1.55, mats['iron_dark'], segments=14)
    add_cyl(col, "Loco_StackLip", (-15.1, rail_y + 4.42, 0.0), 0.36, 0.12, mats['brass'], segments=14)
    add_cyl(col, "Loco_SteamDome", (-12.6, rail_y + 3.30, 0.0), 0.42, 0.72, mats['brass'], segments=16)
    add_sphere(col, "Loco_SteamDomeTop", (-12.6, rail_y + 3.66, 0.0), 0.42, mats['brass'], segs=16, rings=10)
    # Cowcatcher (pilot)
    add_cone(col, "Loco_Cowcatcher", (-16.75, rail_y + 0.55, 0.0), 1.15, 0.25, 1.35, mats['iron_dark'], segments=4, axis='X')
    # Locomotive Cab with warm glowing furnace interior
    add_box(col, "Loco_CabBack", (-8.85, rail_y + 2.45, 0.0), (2.2, 2.7, 2.55), mats['iron_dark'])
    add_box(col, "Loco_CabRoof", (-8.85, rail_y + 3.90, 0.0), (2.65, 0.16, 2.85), mats['iron_mid'])
    add_box(col, "Loco_CabGlow", (-8.85, rail_y + 2.50, 1.29), (1.35, 1.05, 0.06), mats['furnace_glow'])
    # 4-4-0 Wheels & side connecting rods
    for side in (-1, 1):
        wz = side * 1.12
        # 2 large driving wheels per side
        for wx in (-10.1, -12.1):
            add_cyl(col, f"Loco_DriveW_{side}_{wx}", (wx, rail_y + 0.85, wz), 0.85, 0.14, mats['iron_mid'], segments=18, axis='Z_GLTF')
            add_cyl(col, f"Loco_DriveHub_{side}_{wx}", (wx, rail_y + 0.85, wz + side * 0.08), 0.22, 0.08, mats['brass'], segments=12, axis='Z_GLTF')
        # Connecting rod linking the driving wheels
        add_box(col, f"Loco_Rod_{side}", (-11.1, rail_y + 0.65, wz + side * 0.10), (2.35, 0.12, 0.07), mats['steel_rail'])
        # 2 smaller leading bogie wheels per side
        for wx in (-14.2, -15.4):
            add_cyl(col, f"Loco_LeadW_{side}_{wx}", (wx, rail_y + 0.48, wz), 0.48, 0.12, mats['iron_mid'], segments=14, axis='Z_GLTF')

    # --- B. COAL TENDER (X in [-7.4, -3.8]) ---
    add_box(col, "Tender_Body", (-5.6, rail_y + 1.55, 0.0), (3.5, 1.85, 2.45), mats['iron_dark'])
    add_box(col, "Tender_Trim", (-5.6, rail_y + 2.50, 0.0), (3.62, 0.10, 2.55), mats['brass'])
    add_sphere(col, "Tender_Coal", (-5.6, rail_y + 2.55, 0.0), 1.15, mats['coal'], (1.35, 0.42, 0.92), segs=12, rings=8)
    for side in (-1, 1):
        for wx in (-6.6, -4.6):
            add_cyl(col, f"Tender_W_{side}_{wx}", (wx, rail_y + 0.48, side * 1.10), 0.48, 0.12, mats['iron_mid'], segments=14, axis='Z_GLTF')

    # --- C. VICTORIAN POSTAL MAIL CAR (EXIT OBJECTIVE, centered at X = 0.0, X in [-3.4, +3.4]) ---
    mc_y0 = rail_y + 0.95  # Floor level ~ 0.24m (flush with platform!)
    # Floor & Roof
    add_box(col, "Mail_Floor", (0.0, mc_y0 - 0.10, 0.0), (6.8, 0.20, 2.70), mats['mahogany'])
    add_box(col, "Mail_Roof", (0.0, mc_y0 + 2.65, 0.0), (7.1, 0.24, 2.95), mats['iron_dark'])
    add_box(col, "Mail_Clerestory", (0.0, mc_y0 + 2.92, 0.0), (6.0, 0.34, 1.55), mats['iron_mid'])
    # Back wall (Z = -1.30) & End walls (X = ±3.35)
    add_box(col, "Mail_BackWall", (0.0, mc_y0 + 1.32, -1.30), (6.8, 2.64, 0.14), mats['mahogany'])
    add_box(col, "Mail_EndL", (-3.35, mc_y0 + 1.32, 0.0), (0.14, 2.64, 2.70), mats['mahogany'])
    add_box(col, "Mail_EndR", (3.35, mc_y0 + 1.32, 0.0), (0.14, 2.64, 2.70), mats['mahogany'])
    # Platform-facing wall (Z = +1.30) with wide central exit doorway (X in [-1.05, +1.05])
    add_box(col, "Mail_FrontL", (-2.22, mc_y0 + 1.32, 1.30), (2.35, 2.64, 0.14), mats['coach_oxblood'])
    add_box(col, "Mail_FrontR", (2.22, mc_y0 + 1.32, 1.30), (2.35, 2.64, 0.14), mats['coach_oxblood'])
    add_box(col, "Mail_FrontTop", (0.0, mc_y0 + 2.40, 1.30), (2.20, 0.48, 0.16), mats['coach_oxblood'])
    # Brass doorway frame & boarding step
    add_box(col, "Mail_Step", (0.0, mc_y0 - 0.18, 1.48), (2.25, 0.10, 0.32), mats['iron_mid'])
    for side in (-1, 1):
        add_cyl(col, f"Mail_GrabRail_{side}", (side * 1.15, mc_y0 + 1.20, 1.44), 0.025, 1.45, mats['brass'], segments=8)
        # Side windows on mail car
        add_box(col, f"Mail_Win_{side}", (side * 2.25, mc_y0 + 1.55, 1.38), (1.15, 0.92, 0.04), mats['window_warm'])
    # Mail Car Interior: Sorting table, pigeonhole rack, burlap mail sacks, warm ceiling oil lamps!
    add_box(col, "Mail_SortTable", (0.0, mc_y0 + 0.82, -0.78), (4.8, 0.08, 0.85), mats['wood_dark'])
    add_box(col, "Mail_PigeonRack", (0.0, mc_y0 + 1.55, -1.06), (4.6, 1.25, 0.32), mats['mahogany'])
    for sx in (-2.4, -1.9, 1.9, 2.4):
        add_sphere(col, f"Mail_Sack_{sx}", (sx, mc_y0 + 0.34, -0.35), 0.36, mats['burlap'], (0.85, 1.15, 0.78), segs=10, rings=8)
    for lx in (-1.3, 1.3):
        add_gas_lantern(col, f"Mail_Lamp_{lx}", (lx, mc_y0 + 2.22, 0.0), mats, scale=0.80)
    # Mail car wheels
    for side in (-1, 1):
        for wx in (-2.5, -1.7, 1.7, 2.5):
            add_cyl(col, f"Mail_W_{side}_{wx}", (wx, rail_y + 0.46, side * 1.10), 0.46, 0.12, mats['iron_mid'], segments=14, axis='Z_GLTF')

    # --- D. TWO VICTORIAN PASSENGER COACHES (X in [+3.8, +11.4] and [+11.8, +19.4]) ---
    for ci, cx in enumerate((7.6, 15.6)):
        add_box(col, f"Coach_Body_{ci}", (cx, mc_y0 + 1.32, 0.0), (7.4, 2.60, 2.70), mats['coach_oxblood'])
        add_box(col, f"Coach_BrassStripe_{ci}", (cx, mc_y0 + 0.95, 1.36), (7.42, 0.09, 0.04), mats['brass'])
        add_box(col, f"Coach_Roof_{ci}", (cx, mc_y0 + 2.66, 0.0), (7.7, 0.24, 2.95), mats['iron_dark'])
        add_box(col, f"Coach_Clere_{ci}", (cx, mc_y0 + 2.92, 0.0), (6.6, 0.32, 1.50), mats['iron_mid'])
        # 5 glowing warm Victorian carriage windows per side
        for wi in range(-2, 3):
            wx = cx + wi * 1.35
            add_box(col, f"Coach_WinF_{ci}_{wi}", (wx, mc_y0 + 1.58, 1.37), (0.88, 0.92, 0.04), mats['window_warm'])
            add_box(col, f"Coach_WinB_{ci}_{wi}", (wx, mc_y0 + 1.58, -1.37), (0.88, 0.92, 0.04), mats['window_warm'])
        for side in (-1, 1):
            for wx in (cx - 2.6, cx - 1.8, cx + 1.8, cx + 2.6):
                add_cyl(col, f"Coach_W_{ci}_{side}_{wx}", (wx, rail_y + 0.46, side * 1.10), 0.46, 0.12, mats['iron_mid'], segments=14, axis='Z_GLTF')

    export_collection_glb("Station_Train", os.path.join(ASSETS_ROOT, "station", "train.glb"))

    # --- E. SLIDING MAIL CAR EXIT DOORS (local origin at door center) ---
    for side_name in ("left", "right"):
        dcol = ensure_collection(f"MailDoor_{side_name}")
        add_box(dcol, f"DoorPanel_{side_name}", (0.0, 0.0, 0.0), (1.04, 2.12, 0.10), mats['mahogany'])
        add_box(dcol, f"DoorTrim_{side_name}", (0.0, 0.0, 0.04), (1.06, 2.14, 0.04), mats['brass'])
        add_box(dcol, f"DoorGlass_{side_name}", (0.0, 0.42, 0.05), (0.68, 0.82, 0.05), mats['window_warm'])
        handle_x = 0.36 if side_name == "left" else -0.36
        add_cyl(dcol, f"DoorHandle_{side_name}", (handle_x, -0.08, 0.09), 0.025, 0.28, mats['brass_bright'], segments=8)
        export_collection_glb(f"MailDoor_{side_name}", os.path.join(ASSETS_ROOT, "station", f"mail_door_{side_name}.glb"))

    # --- F. LOCOMOTIVE STEAM PUFF CLUSTER ---
    scol = ensure_collection("Steam_Puff")
    add_sphere(scol, "SteamCore", (0.0, 0.0, 0.0), 0.55, mats['steam_puff'], (1.2, 0.85, 1.1), segs=12, rings=8)
    add_sphere(scol, "SteamLobeA", (0.38, 0.16, 0.14), 0.40, mats['steam_puff'], (1.1, 0.9, 1.0), segs=10, rings=7)
    add_sphere(scol, "SteamLobeB", (-0.34, 0.12, -0.18), 0.44, mats['steam_puff'], (1.0, 0.85, 1.15), segs=10, rings=7)
    export_collection_glb("Steam_Puff", os.path.join(ASSETS_ROOT, "station", "steam.glb"))


def build_interactive_props(mats):
    # 1. Signal Lever Base (world origin at ground center)
    col_sb = ensure_collection("Prop_SignalBase")
    add_box(col_sb, "Sig_Plinth", (0.0, 0.12, 0.0), (0.82, 0.24, 0.95), mats['stone_trim'])
    add_box(col_sb, "Sig_FrameL", (-0.18, 0.52, 0.0), (0.09, 0.72, 0.72), mats['iron_dark'])
    add_box(col_sb, "Sig_FrameR", (0.18, 0.52, 0.0), (0.09, 0.72, 0.72), mats['iron_dark'])
    # Ratchet quadrant arc
    add_cyl(col_sb, "Sig_Quadrant", (0.0, 0.55, 0.0), 0.46, 0.08, mats['iron_mid'], segments=16, axis='X')
    add_cyl(col_sb, "Sig_Axle", (0.0, 0.55, 0.0), 0.07, 0.50, mats['brass'], segments=12, axis='X')
    add_box(col_sb, "Sig_Plate", (0.0, 0.34, 0.38), (0.34, 0.16, 0.04), mats['brass'])
    export_collection_glb("Prop_SignalBase", os.path.join(ASSETS_ROOT, "props", "signal_base.glb"))

    # 2. Signal Lever Arm (origin at exact pivot axle (0, 0, 0), extends upward +Y!)
    col_sa = ensure_collection("Prop_SignalArm")
    add_cyl(col_sa, "Arm_Hub", (0.0, 0.0, 0.0), 0.10, 0.16, mats['iron_dark'], segments=12, axis='X')
    add_box(col_sa, "Arm_Shaft", (0.0, 0.62, 0.0), (0.08, 1.24, 0.08), mats['iron_dark'])
    # Counterweight ball at lower extension
    add_sphere(col_sa, "Arm_Counterweight", (0.0, -0.22, 0.12), 0.15, mats['iron_mid'], segs=12, rings=8)
    # Brass grip & pull-ring at top
    add_cyl(col_sa, "Arm_Grip", (0.0, 1.32, 0.0), 0.045, 0.24, mats['brass_bright'], segments=12)
    add_sphere(col_sa, "Arm_Knob", (0.0, 1.48, 0.0), 0.08, mats['brass_bright'], segs=12, rings=8)
    export_collection_glb("Prop_SignalArm", os.path.join(ASSETS_ROOT, "props", "signal_arm.glb"))

    # 3. Gothic Wrought-Iron Luggage / Detention Cage (1.6m x 2.2m x 1.6m, origin at floor center)
    col_cg = ensure_collection("Prop_Cage")
    add_box(col_cg, "Cage_Floor", (0.0, 0.06, 0.0), (1.62, 0.12, 1.62), mats['wood_dark'])
    add_box(col_cg, "Cage_TopFrame", (0.0, 2.12, 0.0), (1.66, 0.10, 1.66), mats['iron_dark'])
    add_box(col_cg, "Cage_MidBand", (0.0, 1.10, 0.0), (1.64, 0.07, 1.64), mats['iron_mid'])
    # 4 heavy corner posts with Gothic brass spear-finials
    for sx in (-0.78, 0.78):
        for sz in (-0.78, 0.78):
            add_box(col_cg, f"Cage_Post_{sx}_{sz}", (sx, 1.10, sz), (0.09, 2.16, 0.09), mats['iron_dark'])
            add_cone(col_cg, f"Cage_Finial_{sx}_{sz}", (sx, 2.30, sz), 0.06, 0.01, 0.24, mats['brass'], segments=6)
    # Vertical iron bars on back, left, right sides + partial front bars
    for i in (-0.52, -0.26, 0.0, 0.26, 0.52):
        add_cyl(col_cg, f"Cage_BarB_{i}", (i, 1.10, 0.78), 0.022, 2.02, mats['iron_dark'], segments=8)
        add_cyl(col_cg, f"Cage_BarL_{i}", (-0.78, 1.10, i), 0.022, 2.02, mats['iron_dark'], segments=8)
        add_cyl(col_cg, f"Cage_BarR_{i}", (0.78, 1.10, i), 0.022, 2.02, mats['iron_dark'], segments=8)
    for i in (-0.52, 0.52):
        add_cyl(col_cg, f"Cage_BarF_{i}", (i, 1.10, -0.78), 0.022, 2.02, mats['iron_dark'], segments=8)
    # Brass padlock & hasp on front
    add_box(col_cg, "Cage_Padlock", (0.42, 1.08, -0.82), (0.14, 0.18, 0.08), mats['brass_bright'])
    export_collection_glb("Prop_Cage", os.path.join(ASSETS_ROOT, "props", "cage.glb"))

    # 4. First-Person Stationmaster Brass Ticket Punch (right hand)
    col_tp = ensure_collection("Prop_TicketPunch")
    add_box(col_tp, "Punch_Body", (0.0, 0.0, -0.06), (0.042, 0.055, 0.14), mats['brass'])
    add_box(col_tp, "Punch_JawTop", (0.0, 0.022, -0.15), (0.036, 0.022, 0.075), mats['brass_bright'])
    add_box(col_tp, "Punch_JawBot", (0.0, -0.018, -0.15), (0.036, 0.020, 0.075), mats['brass'])
    add_cyl(col_tp, "Punch_Pin", (0.0, 0.0, -0.16), 0.008, 0.045, mats['steel_rail'], segments=8)
    add_beam_between(col_tp, "Punch_GripA", (0.0, 0.015, 0.0), (0.0, 0.045, 0.11), 0.022, 0.024, mats['iron_dark'])
    add_beam_between(col_tp, "Punch_GripB", (0.0, -0.015, 0.0), (0.0, -0.048, 0.11), 0.022, 0.024, mats['iron_dark'])
    export_collection_glb("Prop_TicketPunch", os.path.join(ASSETS_ROOT, "props", "stationmaster_punch.glb"))

    # 5. First-Person Stationmaster Brass & Red-Glass Railway Lantern (left hand)
    col_ln = ensure_collection("Prop_RedLantern")
    add_cyl(col_ln, "Lan_Base", (0.0, -0.15, 0.0), 0.095, 0.07, mats['brass'], segments=16)
    add_cyl(col_ln, "Lan_Glass", (0.0, -0.02, 0.0), 0.072, 0.19, mats['red_lantern'], segments=16)
    add_cone(col_ln, "Lan_Cap", (0.0, 0.11, 0.0), 0.10, 0.045, 0.08, mats['brass'], segments=16)
    add_cyl(col_ln, "Lan_Chimney", (0.0, 0.17, 0.0), 0.042, 0.05, mats['iron_dark'], segments=12)
    for k in range(4):
        ang = k * math.pi * 0.5 + math.pi * 0.25
        add_cyl(col_ln, f"Lan_Guard_{k}", (math.cos(ang) * 0.085, -0.02, math.sin(ang) * 0.085), 0.007, 0.21, mats['brass_bright'], segments=6)
    export_collection_glb("Prop_RedLantern", os.path.join(ASSETS_ROOT, "props", "stationmaster_lantern.glb"))


def main():
    clear_scene()
    textures = generate_textures()
    mats = build_materials(textures)
    build_grand_hall(mats)
    build_platform_and_yard(mats)
    build_train_and_doors(mats)
    build_interactive_props(mats)

    blend_path = os.path.join(SCRIPT_DIR, "GothicStation_Master.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[BLEND] Saved master station file -> {blend_path}")


if __name__ == "__main__":
    main()
