"""Render a professional 19th-century Victorian Gothic Steam Train & Brass Lantern VR App Icon
(both full composited launcher icon and PICO Spatial 3D parallax layers) using Blender 5.3 Cycles.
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
    g2b, clear_scene, ensure_collection, generate_textures, build_materials,
    add_box, add_beam_between,
)
from gothic_pbr import (
    generate_victorian_textures, build_victorian_materials,
    add_beveled_box, add_lathe, add_cylinder, add_uv_sphere,
)

RES_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "app", "src", "main", "res"))


def build_icon_scene():
    clear_scene()
    base_tex = generate_textures()
    vic_tex = generate_victorian_textures()
    mats = build_victorian_materials(build_materials(base_tex), vic_tex)

    col_bg = ensure_collection("IconBack")
    col_fg = ensure_collection("IconFront")

    # ---- BACK LAYER: Midnight Gothic Cathedral Station Arch + Moon + Steel Rails ----
    # Deep midnight arched backdrop plate
    add_box(col_bg, "bg_sky", (0.0, 0.0, -4.6), (9.0, 9.0, 0.2), mats['night_sky'])
    # Glowing full Victorian moon behind the Gothic arch
    add_cylinder(col_bg, "bg_moon", (0.0, 1.35, -4.2), 1.35, 0.06, mats['gaslight'], segs=36, axis='Z')
    # Gothic pointed iron-and-stone arch framing the icon
    n_arch = 16
    for side in (-1, 1):
        pts = []
        for i in range(n_arch + 1):
            t = i / n_arch
            # Pointed Gothic arch curve
            ang = t * (math.pi * 0.48)
            x = side * (2.55 - 2.55 * (1.0 - math.cos(ang)))
            y = -0.35 + math.sin(ang) * 3.05
            pts.append((x, y, -2.5))
        for i in range(len(pts) - 1):
            add_beam_between(col_bg, f"arch_{side}_{i}", pts[i], pts[i + 1], 0.34, 0.38, mats['iron_riveted'])
            add_beam_between(col_bg, f"arch_br_{side}_{i}",
                             (pts[i][0] * 0.92, pts[i][1] - 0.04, -2.35),
                             (pts[i + 1][0] * 0.92, pts[i + 1][1] - 0.04, -2.35),
                             0.09, 0.12, mats['brass_bright'])
        # Vertical Gothic side pillars
        add_beveled_box(col_bg, f"pillar_{side}", (side * 2.55, -1.6, -2.5), (0.46, 2.8, 0.46), mats['iron_riveted'], bevel_width=0.03)
    # Perspective steel rails & wet cobble ballast floor
    add_box(col_bg, "bg_floor", (0.0, -2.55, -1.2), (8.0, 0.25, 8.0), mats['cobblestone'])
    for sx in (-0.95, 0.95):
        add_box(col_bg, f"rail_{sx:.1f}", (sx, -2.38, -1.0), (0.14, 0.14, 7.5), mats['steel_rail'])

    # ---- FRONT LAYER: Hero 4-4-0 Victorian Steam Locomotive Front + Blazing Headlamp + Brass Emblem ----
    # Riveted cast-iron cylindrical smokebox facing camera (+Z)
    add_cylinder(col_fg, "loco_boiler", (0.0, -0.32, -0.5), 1.32, 2.8, mats['iron_riveted'], segs=32, axis='Z')
    # Gleaming brass smokebox door ring + center lock wheel
    add_cylinder(col_fg, "loco_ring", (0.0, -0.32, 0.92), 1.36, 0.12, mats['brass_bright'], segs=32, axis='Z')
    add_cylinder(col_fg, "loco_door", (0.0, -0.32, 0.96), 1.04, 0.12, mats['iron_dark'], segs=28, axis='Z')
    add_cylinder(col_fg, "loco_door_br", (0.0, -0.32, 1.02), 1.06, 0.04, mats['brass'], segs=28, axis='Z')
    add_uv_sphere(col_fg, "loco_center_boss", (0.0, -0.32, 1.08), 0.16, mats['brass_bright'], segs=16)
    # Crossed Victorian brass lock handles on smokebox door
    add_beam_between(col_fg, "loco_h1", (-0.38, -0.32, 1.12), (0.38, -0.32, 1.12), 0.055, 0.055, mats['brass_bright'])
    add_beam_between(col_fg, "loco_h2", (0.0, -0.70, 1.12), (0.0, 0.06, 1.12), 0.055, 0.055, mats['brass_bright'])

    # Flared Victorian Smokestack rising above smokebox
    add_lathe(col_fg, "loco_stack", (0.0, 0.85, 0.15), [
        (0.42, 0.0), (0.32, 0.25), (0.34, 0.95), (0.58, 1.28), (0.60, 1.38), (0.48, 1.38),
    ], mats['iron_dark'], segs=24)
    add_cylinder(col_fg, "loco_stack_band", (0.0, 2.08, 0.15), 0.56, 0.09, mats['brass_bright'], segs=24)

    # Blazing Golden Victorian Headlamp mounted atop smokebox
    add_cylinder(col_fg, "lamp_body", (0.0, 1.18, 0.85), 0.38, 0.52, mats['brass'], segs=24, axis='Z')
    add_cylinder(col_fg, "lamp_lens", (0.0, 1.18, 1.13), 0.31, 0.08, mats['headlamp'], segs=24, axis='Z')

    # Twin Crimson-Glowing Brass Signal Lanterns on front buffer beam!
    add_beveled_box(col_fg, "buffer_beam", (0.0, -1.58, 0.98), (3.10, 0.42, 0.34), mats['coach_oxblood'], bevel_width=0.04)
    add_box(col_fg, "buffer_trim", (0.0, -1.39, 1.15), (3.06, 0.06, 0.04), mats['brass_bright'])
    for side in (-1, 1):
        # Brass iron buffers
        add_cylinder(col_fg, f"buf_{side}", (side * 1.12, -1.58, 1.28), 0.24, 0.28, mats['steel_rail'], segs=18, axis='Z')
        # Glowing Crimson Stationmaster Storm Lanterns!
        add_lathe(col_fg, f"lan_cap_{side}", (side * 1.28, -1.32, 1.02), [
            (0.18, 0.0), (0.16, 0.08), (0.14, 0.10),
        ], mats['brass_bright'], segs=16)
        add_cylinder(col_fg, f"lan_glow_{side}", (side * 1.28, -1.04, 1.02), 0.15, 0.38, mats['red_lantern'], segs=16)
        add_lathe(col_fg, f"lan_top_{side}", (side * 1.28, -0.85, 1.02), [
            (0.20, 0.0), (0.15, 0.10), (0.06, 0.20), (0.0, 0.24),
        ], mats['brass_bright'], segs=16)

    # Slanted Iron Cowcatcher (Pilot) grille below buffer beam
    for i in range(-4, 5):
        bx = i * 0.28
        add_beam_between(col_fg, f"pilot_{i}", (bx, -1.78, 0.92), (bx * 1.15, -2.35, 1.48), 0.07, 0.07, mats['iron_dark'])
    add_beam_between(col_fg, "pilot_bot", (-1.38, -2.35, 1.48), (1.38, -2.35, 1.48), 0.11, 0.11, mats['brass'])

    # Setup Cycles camera & dramatic lighting
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.cycles.device = 'CPU'
    s.cycles.samples = 28
    s.cycles.use_denoising = True
    s.render.resolution_x = 1024
    s.render.resolution_y = 1024
    s.view_settings.view_transform = 'AgX'
    s.render.image_settings.file_format = 'PNG'
    s.render.image_settings.color_mode = 'RGBA'

    w = bpy.data.worlds.new("IconWorld")
    s.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.05, 0.10, 1.0)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.65

    def add_light(name, pos, energy, color, size=0.6):
        ld = bpy.data.lights.new(name, type='POINT')
        ld.energy = energy
        ld.color = color
        ld.shadow_soft_size = size
        lo = bpy.data.objects.new(name, ld)
        lo.location = g2b(*pos)
        s.collection.objects.link(lo)

    add_light("KeyGold", (0.0, 2.2, 3.8), 1400.0, (1.0, 0.78, 0.42), 0.9)
    add_light("RimMoon", (-2.6, 2.8, -1.8), 1200.0, (0.48, 0.72, 1.0), 1.0)
    add_light("CrimsonL", (-2.2, -1.0, 2.6), 480.0, (1.0, 0.20, 0.12), 0.5)
    add_light("CrimsonR", (2.2, -1.0, 2.6), 480.0, (1.0, 0.20, 0.12), 0.5)

    cd = bpy.data.cameras.new("IconCam")
    cam = bpy.data.objects.new("IconCam", cd)
    s.collection.objects.link(cam)
    s.camera = cam
    cam.location = g2b(0.0, -0.05, 6.2)
    cam.rotation_euler = (g2b(0.0, -0.10, 0.0) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cd.lens = 42.0

    # 1. Full composited launcher icon (1024x1024)
    s.render.film_transparent = False
    col_bg.hide_render = False
    col_fg.hide_render = False
    out_launcher = os.path.join(RES_DIR, "mipmap-xxxhdpi", "ic_spatial_launcher.png")
    s.render.filepath = out_launcher
    bpy.ops.render.render(write_still=True)

    # 2. Adaptive foreground icon (slightly zoomed out so safe zone frames locomotive cleanly)
    cd.lens = 35.0
    out_fg_adapt = os.path.join(RES_DIR, "drawable", "ic_launcher_foreground.png")
    s.render.filepath = out_fg_adapt
    bpy.ops.render.render(write_still=True)

    # 3. PICO Spatial 3D Icon Back Layer (icon_3d_layer_1.png)
    cd.lens = 42.0
    col_bg.hide_render = False
    col_fg.hide_render = True
    s.render.filepath = os.path.join(RES_DIR, "drawable", "icon_3d_layer_1.png")
    bpy.ops.render.render(write_still=True)

    # 4. PICO Spatial 3D Icon Front Floating Layer (icon_3d_layer_0.png, transparent BG)
    s.render.film_transparent = True
    col_bg.hide_render = True
    col_fg.hide_render = False
    s.render.filepath = os.path.join(RES_DIR, "drawable", "icon_3d_layer_0.png")
    bpy.ops.render.render(write_still=True)
    print("[ICON] All 4 Victorian Gothic VR app icons rendered!")


if __name__ == "__main__":
    build_icon_scene()
