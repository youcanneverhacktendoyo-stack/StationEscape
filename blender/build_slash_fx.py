"""
StationEscape · Slash VFX rebuild (2026-12-17)

The previous slash_crescent.glb was built as an OPAQUE emissive ribbon in the
Blender XY plane (z=0). After glTF Y-up export that collapsed into a HORIZONTAL
red sheet; the game then placed it 0.95m in front of the eye at scale 1.65 and
spun it about Z for 0.28s -> the player saw "a red shard spin in my face".

This rebuild authors the arc directly in the Blender X-Z plane (y=0), so after
export_yup it lands in the glTF X-Y plane = a VERTICAL camera-facing slash
ribbon. It is a tapered double-layer energy crescent (soft outer glow + hot
core), alpha-blended emissive and double-sided.

Run:
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
      --python GothicStation/blender/build_slash_fx.py
"""
import bpy
import bmesh
import math
import os

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "app", "src", "main", "assets"))
OUT = os.path.join(ASSETS_DIR, "props", "slash_crescent.glb")

bpy.ops.wm.read_factory_settings(use_empty=True)


def glow_mat(name, color, emit, strength, alpha):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.22
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*emit, 1.0)
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = strength
    try:
        m.surface_render_method = 'BLENDED'
    except Exception:
        pass
    try:
        m.use_backface_culling = False
    except Exception:
        pass
    return m


mat_outer = glow_mat("SlashOuterGlow", (0.85, 0.05, 0.04), (1.0, 0.10, 0.04), 5.0, 0.50)
mat_core = glow_mat("SlashHotCore", (1.0, 0.42, 0.18), (1.0, 0.55, 0.24), 9.0, 0.95)

mesh = bpy.data.meshes.new("SlashCrescentMesh")
bm = bmesh.new()

SEGS = 32
SPAN = math.radians(106.0)
RADIUS = 0.46


def build_ribbon(width_max, taper_power):
    inner, outer, faces = [], [], []
    for i in range(SEGS + 1):
        t = i / SEGS
        a = (t - 0.5) * SPAN
        taper = math.sin(t * math.pi) ** taper_power
        w = 0.006 + width_max * taper
        r_in = RADIUS - w * 0.5
        r_out = RADIUS + w * 0.5
        # Blender X-Z plane (y=0): x = sin(a)*r, z = cos(a)*r  -> vertical arc
        inner.append(bm.verts.new((math.sin(a) * r_in, 0.0, math.cos(a) * r_in)))
        outer.append(bm.verts.new((math.sin(a) * r_out, 0.0, math.cos(a) * r_out)))
    for i in range(SEGS):
        faces.append(bm.faces.new((inner[i], outer[i], outer[i + 1], inner[i + 1])))
    return faces


outer_faces = build_ribbon(width_max=0.22, taper_power=0.65)
core_faces = build_ribbon(width_max=0.060, taper_power=1.15)
for f in outer_faces:
    f.material_index = 0
    f.smooth = True
for f in core_faces:
    f.material_index = 1
    f.smooth = True

bm.normal_update()
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("SlashCrescent", mesh)
bpy.context.collection.objects.link(obj)
obj.data.materials.append(mat_outer)  # slot 0
obj.data.materials.append(mat_core)   # slot 1

os.makedirs(os.path.dirname(OUT), exist_ok=True)
bpy.ops.export_scene.gltf(
    filepath=OUT,
    export_format="GLB",
    export_materials="EXPORT",
    export_yup=True,
)
print(f"[SLASH FX] rebuilt {OUT} ({os.path.getsize(OUT)} bytes)", flush=True)
