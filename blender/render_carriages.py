"""Render 2 interior Cycles previews of our 4 connected walk-through Victorian carriages."""
import math, os, bpy
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "app", "src", "main", "assets"))
OUT = os.path.join(SCRIPT_DIR, "renders")

def g2b(x, y, z): return Vector((x, -z, y))

def add_light(name, pos, energy, color):
    ld = bpy.data.lights.new(name, type='POINT')
    ld.energy = energy; ld.color = color; ld.shadow_soft_size = 0.4
    lo = bpy.data.objects.new(name, ld); lo.location = g2b(*pos)
    bpy.context.scene.collection.objects.link(lo)

def imp(rel, off=(0,0,0)):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS, rel))
    for o in bpy.data.objects:
        if o not in before and o.parent is None:
            o.location += g2b(*off)

bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.engine = 'CYCLES'; s.cycles.device = 'CPU'; s.cycles.samples = 20; s.cycles.use_denoising = True
s.render.resolution_x = 960; s.render.resolution_y = 540; s.view_settings.view_transform = 'AgX'
w = bpy.data.worlds.new("W"); s.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.03, 0.06, 0.11, 1.0)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.55

imp("station/platform.glb")
imp("station/carriages.glb")
imp("props/dining_trolley.glb", (7.8, 0.12, -19.2))
imp("props/brass_key.glb", (18.0, 1.18, -19.2))
imp("props/brass_key.glb", (9.5, 1.24, -20.15))
imp("props/brass_key.glb", (1.0, 1.24, -19.2))
imp("props/steam_valve.glb", (-10.45, 1.35, -19.2))
imp("characters/newsboy.glb", (15.2, 0.12, -19.2))
imp("characters/schoolmistress.glb", (6.5, 0.12, -19.2))
imp("characters/boxer.glb", (-8.8, 0.12, -19.2))

for lx in (-9.2, -5.8, -1.6, 1.8, 6.0, 9.6, 13.6, 17.2):
    add_light(f"L_{lx}", (lx, 2.35, -19.2), 260.0, (1.0, 0.72, 0.36))
add_light("FireboxL", (-10.0, 1.0, -19.2), 420.0, (1.0, 0.38, 0.12))

cd = bpy.data.cameras.new("C"); cam = bpy.data.objects.new("C", cd)
s.collection.objects.link(cam); s.camera = cam

def shoot(pos, tgt, fname, lens=20.0):
    cam.location = g2b(*pos)
    cam.rotation_euler = (g2b(*tgt) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cd.lens = lens
    s.render.filepath = os.path.join(OUT, fname)
    bpy.ops.render.render(write_still=True)

# Shot 1: Inside Car 1 Velvet Parlor looking straight through Dining Car & Mail Car!
shoot((17.8, 1.65, -19.2), (6.0, 1.35, -19.2), "carriage_parlor_dining.png", 18.0)
# Shot 2: Inside Car 3 Mail Car & Iron Detention Vault looking into Car 4 Locomotive Firebox!
shoot((2.6, 1.65, -18.8), (-10.5, 1.25, -19.2), "carriage_mail_loco.png", 18.0)

# Shot 3: Car 2 Dining & Bar Car close-up (Service Trolley, Linen Tables, Oil Paintings, Schoolmistress)
shoot((10.6, 1.55, -18.55), (6.5, 1.15, -19.85), "carriage_dining_closeup.png", 22.0)
