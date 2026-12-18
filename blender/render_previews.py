"""Render 3 Cycles verification previews from the exported GLBs (exact game assets!)."""

import math
import os
import sys
import bpy
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "app", "src", "main", "assets"))
OUT_DIR = os.path.join(SCRIPT_DIR, "renders")
os.makedirs(OUT_DIR, exist_ok=True)


def g2b(x, y_up, z_gltf):
    return Vector((x, -z_gltf, y_up))


def setup_render(samples=32, w=960, h=540):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'AgX'
    world = bpy.data.worlds.new("MidnightWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.03, 0.06, 0.11, 1.0)
        bg.inputs[1].default_value = 0.65


def add_light(name, ltype, pos_gltf, energy, color, radius=0.5):
    ldata = bpy.data.lights.new(name, type=ltype)
    ldata.energy = energy
    ldata.color = color
    if ltype == 'POINT':
        ldata.shadow_soft_size = radius
    lobj = bpy.data.objects.new(name, ldata)
    lobj.location = g2b(*pos_gltf)
    bpy.context.scene.collection.objects.link(lobj)
    return lobj


def aim_camera(cam_obj, pos_gltf, target_gltf, lens=24.0):
    cam_obj.location = g2b(*pos_gltf)
    direction = g2b(*target_gltf) - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    cam_obj.data.lens = lens


def import_glb(rel_path, offset_gltf=(0.0, 0.0, 0.0)):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS_ROOT, rel_path))
    added = [o for o in bpy.data.objects if o not in before]
    roots = [o for o in added if o.parent is None]
    off = g2b(*offset_gltf)
    for r in roots:
        r.location += off
    return roots


def render_station_views():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    setup_render(samples=24, w=960, h=540)

    import_glb("station/hall.glb")
    import_glb("station/hall_glass.glb")
    import_glb("station/platform.glb")
    import_glb("station/train.glb", (0.0, 0.0, -20.0))
    import_glb("station/mail_door_left.glb", (-0.52, 1.30, -18.70))
    import_glb("station/mail_door_right.glb", (0.52, 1.30, -18.70))
    import_glb("station/steam.glb", (-14.5, 0.9, -18.2))
    for cx, cz in ((-8.2, 5.6), (8.2, 5.6), (-8.2, -5.2)):
        import_glb("props/cage.glb", (cx, 0.0, cz))
    for lx in (-12.0, -4.0, 4.0, 12.0):
        import_glb("props/signal_base.glb", (lx, 0.0, -14.4))
        import_glb("props/signal_arm.glb", (lx, 0.55, -14.4))
    # Place the 3 escapees in the Grand Hall queue!
    import_glb("characters/newsboy.glb", (-3.2, 0.0, 0.8))
    import_glb("characters/schoolmistress.glb", (0.0, 0.0, 1.4))
    import_glb("characters/boxer.glb", (3.2, 0.0, 1.0))

    # Atmospheric gaslight & moonlight
    add_light("ChandelierLightA", 'POINT', (0.0, 7.6, -2.6), 900.0, (1.0, 0.72, 0.36), 1.0)
    add_light("ChandelierLightB", 'POINT', (0.0, 7.6, 2.8), 1100.0, (1.0, 0.72, 0.36), 1.0)
    add_light("ClockFill", 'POINT', (0.0, 5.5, 5.8), 450.0, (1.0, 0.82, 0.54), 1.2)
    add_light("PlatLightA", 'POINT', (-6.0, 3.8, -14.5), 750.0, (1.0, 0.70, 0.34), 0.8)
    add_light("PlatLightB", 'POINT', (4.5, 3.8, -14.5), 750.0, (1.0, 0.70, 0.34), 0.8)
    add_light("LocoLamp", 'POINT', (-15.0, 2.2, -18.5), 950.0, (1.0, 0.86, 0.62), 0.6)
    moon = add_light("MoonSun", 'SUN', (10.0, 30.0, -25.0), 1.8, (0.45, 0.66, 0.92))
    moon.rotation_euler = (math.radians(52), math.radians(15), math.radians(-25))

    cdata = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cdata)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam

    # Shot 1: Grand Hall Hero View (from Stationmaster spawn facing Grand Clock & 3 Escapees)
    aim_camera(cam, (0.0, 1.75, -7.2), (0.0, 4.2, 8.2), lens=20.0)
    bpy.context.scene.render.filepath = os.path.join(OUT_DIR, "hall_hero.png")
    bpy.ops.render.render(write_still=True)

    # Shot 2: Platform & Arrived 19th-Century Steam Train
    aim_camera(cam, (13.5, 2.3, -12.4), (-7.0, 2.0, -19.5), lens=24.0)
    bpy.context.scene.render.filepath = os.path.join(OUT_DIR, "platform_train.png")
    bpy.ops.render.render(write_still=True)

    # Shot 3: 3-Character Lineup Close-up
    aim_camera(cam, (0.0, 1.35, -3.4), (0.0, 1.15, 1.2), lens=38.0)
    bpy.context.scene.render.filepath = os.path.join(OUT_DIR, "characters_lineup.png")
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    render_station_views()
