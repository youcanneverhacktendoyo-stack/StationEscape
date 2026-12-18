"""Shared Blender 5.3 utilities, procedural PBR textures, and Gothic architectural primitives."""

import math
import os
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler


def g2b(x: float, y_up: float, z_gltf: float) -> Vector:
    """Convert PICO Spatial / glTF Y-up coordinates to Blender Z-up coordinates.
    glTF exporter with export_yup=True maps Blender (x, y, z) -> glTF (x, z, -y).
    Therefore Blender = (x, -z_gltf, y_up).
    """
    return Vector((x, -z_gltf, y_up))


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0


def ensure_collection(name: str):
    if name in bpy.data.collections:
        col = bpy.data.collections[name]
    else:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def link_to_collection(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


# ---------------------------------------------------------------------------
# Procedural Image Textures (numpy -> bpy.data.images, packed for GLB export)
# ---------------------------------------------------------------------------

def _make_image(name: str, rgba: np.ndarray, colorspace: str = 'sRGB'):
    """Create, save to disk PNG, and pack a Blender image so glTF 2.0 embeds it cleanly."""
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    h, w, _ = rgba.shape
    tex_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "textures")
    os.makedirs(tex_dir, exist_ok=True)
    png_path = os.path.join(tex_dir, f"{name}.png")
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=True, float_buffer=False)
    img.pixels.foreach_set(np.clip(rgba, 0.0, 1.0).astype(np.float32).ravel())
    img.filepath_raw = png_path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)
    loaded = bpy.data.images.load(png_path, check_existing=False)
    loaded.name = name
    loaded.colorspace_settings.name = colorspace
    loaded.pack()
    return loaded


def _hash2d(ix: np.ndarray, iy: np.ndarray, seed: int = 0) -> np.ndarray:
    n = ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + seed * 1442695041
    n = (n ^ (n >> 13)) * 1274126177
    n = n ^ (n >> 16)
    return ((n & 0xFFFF).astype(np.float32)) / 65535.0


def _value_noise(u: np.ndarray, v: np.ndarray, freq: int, seed: int = 0) -> np.ndarray:
    x = u * freq
    y = v * freq
    ix = np.floor(x).astype(np.int64)
    iy = np.floor(y).astype(np.int64)
    fx = x - ix
    fy = y - iy
    sx = fx * fx * (3.0 - 2.0 * fx)
    sy = fy * fy * (3.0 - 2.0 * fy)
    ix0 = ix % freq
    iy0 = iy % freq
    ix1 = (ix + 1) % freq
    iy1 = (iy + 1) % freq
    c00 = _hash2d(ix0, iy0, seed)
    c10 = _hash2d(ix1, iy0, seed)
    c01 = _hash2d(ix0, iy1, seed)
    c11 = _hash2d(ix1, iy1, seed)
    return (c00 * (1 - sx) + c10 * sx) * (1 - sy) + (c01 * (1 - sx) + c11 * sx) * sy


def _fbm(u: np.ndarray, v: np.ndarray, base_freq: int = 4, octaves: int = 4, seed: int = 0) -> np.ndarray:
    total = np.zeros_like(u, dtype=np.float32)
    amp = 0.5
    norm = 0.0
    freq = base_freq
    for i in range(octaves):
        total += amp * _value_noise(u, v, freq, seed + i * 31)
        norm += amp
        amp *= 0.5
        freq *= 2
    return total / norm


def generate_textures() -> dict:
    """Generate crisp procedural PBR textures for the 19th-century Gothic station."""
    textures = {}

    # 1. Wet Slate Concourse Flagstone (Color + Roughness)
    sz = 512
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32) / sz
    cols, rows = 6, 8
    gx = xx * cols
    gy = yy * rows
    row_idx = np.floor(gy).astype(np.int64)
    gx_shift = gx + (row_idx % 2) * 0.5
    col_idx = np.floor(gx_shift).astype(np.int64)
    fx = gx_shift - col_idx
    fy = gy - row_idx
    seam = ((fx < 0.035) | (fx > 0.965) | (fy < 0.04) | (fy > 0.96)).astype(np.float32)
    stone_var = _hash2d(col_idx % cols, row_idx % rows, 11)
    grain = _fbm(xx, yy, 8, 4, 17)
    puddle = _fbm(xx, yy, 3, 3, 29)
    wet_mask = np.clip((puddle - 0.48) * 4.5, 0.0, 1.0)

    base = 0.065 + 0.045 * stone_var + 0.025 * grain
    r = base * 0.82 * (1.0 - 0.55 * seam) * (1.0 - 0.32 * wet_mask)
    g = base * 0.92 * (1.0 - 0.55 * seam) * (1.0 - 0.28 * wet_mask)
    b = base * 1.10 * (1.0 - 0.55 * seam) * (1.0 - 0.20 * wet_mask)
    rgba = np.stack([r, g, b, np.ones_like(r)], axis=-1)
    textures['slate_color'] = _make_image('tex_slate_color', rgba, 'sRGB')

    rough = 0.48 + 0.16 * grain + 0.34 * seam - 0.38 * wet_mask
    rough = np.clip(rough, 0.14, 0.92)
    rgba_r = np.stack([rough, rough, rough, np.ones_like(rough)], axis=-1)
    textures['slate_rough'] = _make_image('tex_slate_rough', rgba_r, 'Non-Color')

    # 2. Wet Platform Cobblestone (Color + Roughness)
    cols_c, rows_c = 12, 18
    cx = xx * cols_c
    cy = yy * rows_c
    r_i = np.floor(cy).astype(np.int64)
    cx_s = cx + (r_i % 2) * 0.5
    c_i = np.floor(cx_s).astype(np.int64)
    cfx = cx_s - c_i
    cfy = cy - r_i
    dist_edge = np.minimum(np.minimum(cfx, 1.0 - cfx), np.minimum(cfy, 1.0 - cfy))
    cobble_mask = np.clip((dist_edge - 0.06) * 8.0, 0.0, 1.0)
    cvar = _hash2d(c_i % cols_c, r_i % rows_c, 43)
    cwet = np.clip((_fbm(xx, yy, 4, 3, 53) - 0.42) * 3.8, 0.0, 1.0)
    cb = (0.065 + 0.055 * cvar + 0.025 * grain) * (0.38 + 0.62 * cobble_mask)
    cr = cb * (0.95 - 0.15 * cwet)
    cg = cb * (0.98 - 0.12 * cwet)
    cbl = cb * (1.08 - 0.08 * cwet)
    textures['cobble_color'] = _make_image('tex_cobble_color', np.stack([cr, cg, cbl, np.ones_like(cr)], axis=-1), 'sRGB')
    crough = np.clip(0.62 - 0.30 * cwet + 0.26 * (1.0 - cobble_mask), 0.26, 0.92)
    textures['cobble_rough'] = _make_image('tex_cobble_rough', np.stack([crough, crough, crough, np.ones_like(crough)], axis=-1), 'Non-Color')

    # 3. Soot-weathered Victorian Gothic Ashlar Stone / Brick
    bcols, brows = 8, 16
    bx = xx * bcols
    by = yy * brows
    br = np.floor(by).astype(np.int64)
    bxs = bx + (br % 2) * 0.5
    bc = np.floor(bxs).astype(np.int64)
    bfx = bxs - bc
    bfy = by - br
    bmortar = ((bfx < 0.04) | (bfx > 0.96) | (bfy < 0.07) | (bfy > 0.93)).astype(np.float32)
    bvar = _hash2d(bc % bcols, br % brows, 71)
    soot = _fbm(xx, yy, 5, 4, 83)
    sb = (0.095 + 0.055 * bvar) * (0.68 + 0.42 * soot) * (1.0 - 0.48 * bmortar)
    sr = sb * 0.94
    sg = sb * 0.96
    sbl = sb * 1.02
    textures['stone_color'] = _make_image('tex_stone_color', np.stack([sr, sg, sbl, np.ones_like(sr)], axis=-1), 'sRGB')

    # 4. Dark Victorian Mahogany Paneling
    wood_grain = _fbm(xx * 2.0, yy * 0.4, 8, 4, 101)
    plank = np.abs(np.sin(xx * math.pi * 8.0))
    groove = (plank < 0.08).astype(np.float32)
    wb = (0.085 + 0.065 * wood_grain) * (1.0 - 0.52 * groove)
    textures['mahogany_color'] = _make_image(
        'tex_mahogany_color',
        np.stack([wb * 1.45, wb * 0.62, wb * 0.34, np.ones_like(wb)], axis=-1),
        'sRGB',
    )

    # 5. Ornate Victorian Roman-Numeral Clock Face (512x512)
    csz = 512
    cyy, cxx = np.mgrid[0:csz, 0:csz].astype(np.float32)
    nx = (cxx / csz - 0.5) * 2.0
    ny = (cyy / csz - 0.5) * 2.0
    rad = np.sqrt(nx * nx + ny * ny)
    ang = np.arctan2(nx, ny)  # 0 at top (+Y), clockwise

    # Warm aged cream parchment background with radial vignette
    parch = 0.94 - 0.22 * np.clip(rad, 0.0, 1.0) ** 2 + 0.03 * _fbm(cxx / csz, cyy / csz, 6, 3, 131)
    clk_r = np.clip(parch * 1.00, 0.0, 1.0)
    clk_g = np.clip(parch * 0.90, 0.0, 1.0)
    clk_b = np.clip(parch * 0.72, 0.0, 1.0)

    # Outer & inner decorative dark-iron rings
    ring = (
        ((rad > 0.90) & (rad < 0.96))
        | ((rad > 0.82) & (rad < 0.85))
        | ((rad > 0.56) & (rad < 0.59))
        | (rad < 0.09)
    )
    # 60 minute ticks
    min_angle = (ang % (2 * math.pi / 60.0))
    min_tick = (rad > 0.85) & (rad < 0.90) & ((min_angle < 0.018) | (min_angle > (2 * math.pi / 60.0 - 0.018)))
    # 12 bold hour markers (Roman-style radial bars + Gothic diamond accents)
    hr_step = 2 * math.pi / 12.0
    hr_mod = ((ang + hr_step * 0.5) % hr_step) - hr_step * 0.5
    hr_bar = (rad > 0.62) & (rad < 0.80) & (np.abs(hr_mod) < 0.048)
    # Double-stroke for XII, III, VI, IX
    q_step = 2 * math.pi / 4.0
    q_mod = ((ang + q_step * 0.5) % q_step) - q_step * 0.5
    q_bar = (rad > 0.60) & (rad < 0.81) & (np.abs(q_mod) < 0.075)
    # Inner Gothic rosette spokes
    rosette = (rad > 0.14) & (rad < 0.54) & (np.abs(hr_mod) < 0.015)

    dark_ink = ring | min_tick | hr_bar | q_bar
    brass_ink = rosette & (~dark_ink)

    clk_r = np.where(dark_ink, 0.08, np.where(brass_ink, 0.68, clk_r))
    clk_g = np.where(dark_ink, 0.07, np.where(brass_ink, 0.52, clk_g))
    clk_b = np.where(dark_ink, 0.06, np.where(brass_ink, 0.24, clk_b))
    textures['clock_face'] = _make_image(
        'tex_clock_face',
        np.stack([clk_r, clk_g, clk_b, np.ones_like(clk_r)], axis=-1),
        'sRGB',
    )

    # 6. Ornate Victorian Gothic Leaded Stained-Glass Window (512x512)
    u_g = xx * 2.0 - 1.0
    v_g = yy * 2.0 - 1.0
    # Diamond leaded lattice + Gothic arch border
    diag1 = np.abs(np.sin((xx * 6.0 + yy * 6.0) * math.pi))
    diag2 = np.abs(np.sin((xx * 6.0 - yy * 6.0) * math.pi))
    lead = ((diag1 < 0.08) | (diag2 < 0.08) | (np.abs(u_g) > 0.88) | (np.abs(v_g) > 0.88) | (np.abs(u_g) < 0.035)).astype(np.float32)
    # Pointed arch darkening in top corners
    arch_dist = np.sqrt((np.abs(u_g) + 0.25) ** 2 + np.maximum(0.0, v_g - 0.15) ** 2)
    arch_frame = (arch_dist > 1.05).astype(np.float32)
    lead = np.maximum(lead, arch_frame)
    glow_vig = np.clip(1.05 - 0.55 * (u_g ** 2 + (v_g + 0.1) ** 2), 0.18, 1.0)
    glass_var = _fbm(xx, yy, 6, 3, 191)
    # Warm amber-gold center transitioning to gothic ruby-violet edges
    edge_t = np.clip(np.sqrt(u_g ** 2 + v_g ** 2), 0.0, 1.0)
    gr = np.where(lead > 0.5, 0.03, (0.85 * (1.0 - 0.35 * edge_t) + 0.15 * glass_var) * glow_vig)
    gg = np.where(lead > 0.5, 0.03, (0.52 * (1.0 - 0.65 * edge_t) + 0.08 * glass_var) * glow_vig)
    gb = np.where(lead > 0.5, 0.04, (0.16 + 0.22 * edge_t) * glow_vig)
    textures['stained_glass'] = _make_image('tex_stained_glass', np.stack([gr, gg, gb, np.ones_like(gr)], axis=-1), 'sRGB')

    # 7. Stormy Midnight Gothic Sky with Full Moon & Drifting Clouds (512x512)
    clouds = _fbm(xx * 2.0, yy * 2.0, 5, 4, 307)
    sky_grad = np.clip(yy * 1.4, 0.0, 1.0)
    sr_sky = (0.015 + 0.035 * clouds) * (0.6 + 0.4 * (1.0 - sky_grad))
    sg_sky = (0.025 + 0.048 * clouds) * (0.6 + 0.4 * (1.0 - sky_grad))
    sb_sky = (0.055 + 0.085 * clouds) * (0.7 + 0.3 * (1.0 - sky_grad))
    # Pale misty Gothic moon high in the sky
    md = np.sqrt((xx - 0.52) ** 2 + (yy - 0.72) ** 2)
    moon = np.clip(1.0 - md / 0.045, 0.0, 1.0) ** 0.5
    halo = np.exp(-md * 9.0) * 0.35
    sr_sky = np.clip(sr_sky + moon * 0.85 + halo * 0.45, 0.0, 1.0)
    sg_sky = np.clip(sg_sky + moon * 0.90 + halo * 0.52, 0.0, 1.0)
    sb_sky = np.clip(sb_sky + moon * 0.98 + halo * 0.68, 0.0, 1.0)
    textures['night_sky'] = _make_image('tex_night_sky', np.stack([sr_sky, sg_sky, sb_sky, np.ones_like(sr_sky)], axis=-1), 'sRGB')

    return textures


# ---------------------------------------------------------------------------
# PBR Material Library
# ---------------------------------------------------------------------------

def _new_mat(name: str):
    if name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[name])
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return mat, nt, bsdf


def _set_input(bsdf, name: str, val):
    if name in bsdf.inputs:
        bsdf.inputs[name].default_value = val


def build_materials(textures: dict) -> dict:
    mats = {}

    def solid(name, color, metallic=0.0, roughness=0.5, emission=None, emission_strength=0.0, alpha=1.0):
        mat, _, bsdf = _new_mat(name)
        _set_input(bsdf, 'Base Color', (*color, 1.0))
        _set_input(bsdf, 'Metallic', metallic)
        _set_input(bsdf, 'Roughness', roughness)
        if emission is not None and emission_strength > 0.0:
            _set_input(bsdf, 'Emission Color', (*emission, 1.0))
            _set_input(bsdf, 'Emission Strength', emission_strength)
        if alpha < 0.999:
            _set_input(bsdf, 'Alpha', alpha)
            mat.blend_method = 'BLEND'
        mats[name] = mat
        return mat

    def textured(name, color_tex, rough_tex=None, metallic=0.0, roughness=0.5, emission_strength=0.0, uv_scale=(1.0, 1.0)):
        mat, nt, bsdf = _new_mat(name)
        tc = nt.nodes.new('ShaderNodeTexCoord')
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (uv_scale[0], uv_scale[1], 1.0)
        nt.links.new(tc.outputs['UV'], mp.inputs['Vector'])

        img_c = nt.nodes.new('ShaderNodeTexImage')
        img_c.image = color_tex
        nt.links.new(mp.outputs['Vector'], img_c.inputs['Vector'])
        nt.links.new(img_c.outputs['Color'], bsdf.inputs['Base Color'])

        if emission_strength > 0.0:
            nt.links.new(img_c.outputs['Color'], bsdf.inputs['Emission Color'])
            _set_input(bsdf, 'Emission Strength', emission_strength)

        _set_input(bsdf, 'Metallic', metallic)
        if rough_tex is not None:
            img_r = nt.nodes.new('ShaderNodeTexImage')
            img_r.image = rough_tex
            nt.links.new(mp.outputs['Vector'], img_r.inputs['Vector'])
            nt.links.new(img_r.outputs['Color'], bsdf.inputs['Roughness'])
        else:
            _set_input(bsdf, 'Roughness', roughness)

        mats[name] = mat
        return mat

    # Architectural & Metal PBR Materials
    solid('iron_dark', (0.06, 0.08, 0.10), metallic=0.86, roughness=0.38)
    solid('iron_mid', (0.11, 0.14, 0.17), metallic=0.82, roughness=0.42)
    solid('steel_rail', (0.34, 0.38, 0.42), metallic=0.92, roughness=0.26)
    solid('brass', (0.72, 0.53, 0.20), metallic=0.92, roughness=0.26)
    solid('brass_bright', (0.86, 0.68, 0.30), metallic=0.94, roughness=0.20)
    solid('stone_trim', (0.11, 0.115, 0.125), metallic=0.0, roughness=0.80)
    solid('ballast', (0.09, 0.09, 0.10), metallic=0.0, roughness=0.92)
    solid('wood_sleeper', (0.14, 0.10, 0.07), metallic=0.0, roughness=0.84)
    solid('wood_dark', (0.18, 0.11, 0.07), metallic=0.0, roughness=0.62)
    solid('leather', (0.24, 0.13, 0.08), metallic=0.0, roughness=0.52)
    solid('burlap', (0.48, 0.39, 0.27), metallic=0.0, roughness=0.88)
    solid('red_carpet', (0.34, 0.06, 0.07), metallic=0.0, roughness=0.85)
    solid('velvet_green', (0.07, 0.22, 0.14), metallic=0.0, roughness=0.78)
    solid('coach_oxblood', (0.055, 0.010, 0.012), metallic=0.15, roughness=0.42)
    solid('coal', (0.03, 0.03, 0.035), metallic=0.08, roughness=0.82)
    solid('enamel_sign', (0.07, 0.12, 0.15), metallic=0.2, roughness=0.30)

    # Emissive & Glass Materials
    solid('gaslight', (1.0, 0.80, 0.42), metallic=0.0, roughness=0.2, emission=(1.0, 0.72, 0.32), emission_strength=5.5)
    solid('headlamp', (1.0, 0.90, 0.68), metallic=0.0, roughness=0.15, emission=(1.0, 0.88, 0.62), emission_strength=7.0)
    solid('furnace_glow', (1.0, 0.38, 0.10), metallic=0.0, roughness=0.3, emission=(1.0, 0.32, 0.08), emission_strength=4.5)
    solid('red_lantern', (0.95, 0.16, 0.10), metallic=0.0, roughness=0.18, emission=(0.95, 0.16, 0.10), emission_strength=4.2)
    solid('signal_red', (0.85, 0.18, 0.12), metallic=0.0, roughness=0.25, emission=(0.85, 0.18, 0.12), emission_strength=3.0)
    solid('signal_green', (0.20, 0.78, 0.38), metallic=0.0, roughness=0.25, emission=(0.20, 0.78, 0.38), emission_strength=3.0)
    textured('window_warm', textures['stained_glass'], None, metallic=0.0, roughness=0.25, emission_strength=1.55, uv_scale=(1.0, 1.0))
    solid('skylight_glass', (0.22, 0.38, 0.52), metallic=0.05, roughness=0.14, emission=(0.12, 0.22, 0.34), emission_strength=0.45, alpha=0.34)
    solid('steam_puff', (0.76, 0.84, 0.90), metallic=0.0, roughness=0.95, emission=(0.22, 0.28, 0.34), emission_strength=0.3, alpha=0.26)
    textured('night_sky', textures['night_sky'], None, metallic=0.0, roughness=1.0, emission_strength=1.15, uv_scale=(1.0, 1.0))

    # Textured PBR Materials
    textured('wet_slate', textures['slate_color'], textures['slate_rough'], metallic=0.04, uv_scale=(4.0, 3.0))
    textured('cobblestone', textures['cobble_color'], textures['cobble_rough'], metallic=0.04, uv_scale=(8.0, 2.0))
    textured('gothic_stone', textures['stone_color'], None, metallic=0.0, roughness=0.80, uv_scale=(3.0, 2.0))
    textured('mahogany', textures['mahogany_color'], None, metallic=0.05, roughness=0.48, uv_scale=(2.0, 2.0))
    textured('clock_face', textures['clock_face'], None, metallic=0.0, roughness=0.35, emission_strength=1.45, uv_scale=(1.0, 1.0))

    return mats


# ---------------------------------------------------------------------------
# Geometry Helpers (in glTF Y-up coordinates, automatically mapped to Blender)
# ---------------------------------------------------------------------------

def assign_mat(obj, mat):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)


def apply_box_uv(obj, scale: float = 0.25):
    """Assign clean triplanar/box-projected UVs directly in bmesh (works headless without UI)."""
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * scale, co.y * scale
            elif ax >= ay:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.z * scale
            loop[uv_layer].uv = (u, v)
    bm.to_mesh(mesh)
    bm.free()


def add_box(col, name, center_gltf, size_gltf, mat, rot_euler_b=(0.0, 0.0, 0.0), uv_scale=0.25):
    """Create a box at glTF center (x, y_up, z_gltf) with glTF dimensions (sx, sy_up, sz_gltf)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    # In Blender: X=sx, Y=sz_gltf, Z=sy_up
    mat_s = Matrix.Diagonal((size_gltf[0], size_gltf[2], size_gltf[1], 1.0))
    bmesh.ops.transform(bm, matrix=mat_s, verts=bm.verts)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = g2b(*center_gltf)
    obj.rotation_euler = Euler(rot_euler_b, 'XYZ')
    link_to_collection(obj, col)
    assign_mat(obj, mat)
    apply_box_uv(obj, uv_scale)
    return obj


def add_cyl(col, name, center_gltf, radius, height, mat, segments=16, axis='Y_UP', rot_euler_b=None):
    """Create a cylinder. axis='Y_UP' (vertical), 'X' (along X), 'Z_GLTF' (along glTF Z)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=height,
    )
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = g2b(*center_gltf)
    if rot_euler_b is not None:
        obj.rotation_euler = Euler(rot_euler_b, 'XYZ')
    elif axis == 'X':
        obj.rotation_euler = Euler((0.0, math.pi / 2.0, 0.0), 'XYZ')
    elif axis == 'Z_GLTF':
        obj.rotation_euler = Euler((math.pi / 2.0, 0.0, 0.0), 'XYZ')
    link_to_collection(obj, col)
    assign_mat(obj, mat)
    for p in mesh.polygons:
        p.use_smooth = True
    apply_box_uv(obj, 0.35)
    return obj


def add_cone(col, name, center_gltf, r1, r2, height, mat, segments=16, axis='Y_UP', rot_euler_b=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=r1,
        radius2=r2,
        depth=height,
    )
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = g2b(*center_gltf)
    if rot_euler_b is not None:
        obj.rotation_euler = Euler(rot_euler_b, 'XYZ')
    elif axis == 'X':
        obj.rotation_euler = Euler((0.0, math.pi / 2.0, 0.0), 'XYZ')
    elif axis == 'Z_GLTF':
        obj.rotation_euler = Euler((math.pi / 2.0, 0.0, 0.0), 'XYZ')
    link_to_collection(obj, col)
    assign_mat(obj, mat)
    for p in mesh.polygons:
        p.use_smooth = True
    apply_box_uv(obj, 0.35)
    return obj


def add_sphere(col, name, center_gltf, radius, mat, scale_gltf=(1.0, 1.0, 1.0), segs=16, rings=10):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=radius)
    mat_s = Matrix.Diagonal((scale_gltf[0], scale_gltf[2], scale_gltf[1], 1.0))
    bmesh.ops.transform(bm, matrix=mat_s, verts=bm.verts)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = g2b(*center_gltf)
    link_to_collection(obj, col)
    assign_mat(obj, mat)
    for p in mesh.polygons:
        p.use_smooth = True
    apply_box_uv(obj, 0.5)
    return obj


def add_beam_between(col, name, p0_gltf, p1_gltf, width, depth, mat):
    """Create a structural beam connecting two glTF points."""
    a = g2b(*p0_gltf)
    b = g2b(*p1_gltf)
    vec = b - a
    length = vec.length
    if length < 1e-4:
        return None
    mid = (a + b) * 0.5
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.transform(bm, matrix=Matrix.Diagonal((width, depth, length, 1.0)), verts=bm.verts)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = mid
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = vec.to_track_quat('Z', 'Y')
    link_to_collection(obj, col)
    assign_mat(obj, mat)
    apply_box_uv(obj, 0.3)
    return obj


def add_gas_lantern(col, prefix, pos_gltf, mats, scale=1.0):
    """Victorian hexagonal brass-and-iron gas lantern with glowing amber glass."""
    x, y, z = pos_gltf
    s = scale
    # Top iron hood + finial
    add_cone(col, f"{prefix}_hood", (x, y + 0.24 * s, z), 0.19 * s, 0.04 * s, 0.16 * s, mats['iron_dark'], segments=6)
    add_sphere(col, f"{prefix}_finial", (x, y + 0.34 * s, z), 0.035 * s, mats['brass'], segs=8, rings=6)
    # Glowing amber lantern glass
    add_cone(col, f"{prefix}_glass", (x, y + 0.02 * s, z), 0.11 * s, 0.16 * s, 0.28 * s, mats['gaslight'], segments=6)
    # Bottom brass cup + drop finial
    add_cone(col, f"{prefix}_base", (x, y - 0.16 * s, z), 0.03 * s, 0.12 * s, 0.10 * s, mats['brass'], segments=6)
    # 4 corner iron ribs
    for k in range(4):
        ang = k * math.pi * 0.5 + math.pi * 0.25
        rx = math.cos(ang) * 0.145 * s
        rz = math.sin(ang) * 0.145 * s
        add_box(col, f"{prefix}_rib_{k}", (x + rx, y + 0.02 * s, z + rz), (0.018 * s, 0.30 * s, 0.018 * s), mats['iron_dark'])


def add_chandelier(col, prefix, anchor_gltf, drop_height, mats):
    """Ornate multi-arm wrought-iron and brass Victorian gas chandelier."""
    x, top_y, z = anchor_gltf
    ring_y = top_y - drop_height
    # Suspension chain rod
    add_cyl(col, f"{prefix}_rod", (x, top_y - drop_height * 0.5, z), 0.035, drop_height, mats['iron_dark'], segments=8)
    # Brass decorative collars
    add_sphere(col, f"{prefix}_hub", (x, ring_y, z), 0.20, mats['brass'], (1.0, 0.65, 1.0))
    # Outer wrought-iron ring (12 segments)
    ring_r = 1.05
    segs = 12
    for i in range(segs):
        a0 = 2 * math.pi * i / segs
        a1 = 2 * math.pi * (i + 1) / segs
        p0 = (x + math.cos(a0) * ring_r, ring_y, z + math.sin(a0) * ring_r)
        p1 = (x + math.cos(a1) * ring_r, ring_y, z + math.sin(a1) * ring_r)
        add_beam_between(col, f"{prefix}_ring_{i}", p0, p1, 0.055, 0.08, mats['iron_dark'])
    # 6 curved arms with glowing gas lanterns
    for i in range(6):
        ang = 2 * math.pi * i / 6.0
        lx = x + math.cos(ang) * (ring_r + 0.15)
        lz = z + math.sin(ang) * (ring_r + 0.15)
        add_beam_between(col, f"{prefix}_arm_{i}", (x, ring_y + 0.12, z), (lx, ring_y + 0.02, lz), 0.04, 0.04, mats['brass'])
        add_gas_lantern(col, f"{prefix}_lan_{i}", (lx, ring_y + 0.20, lz), mats, scale=0.85)


def export_collection_glb(col_name: str, out_path: str):
    """Export all objects in a collection as a single draw-call-optimized GLB.
    Static collections (no parented animation pivots) are joined into a single multi-material mesh
    for locked 72/90 FPS mobile VR performance!
    """
    col = bpy.data.collections.get(col_name)
    if col is None or len(col.objects) == 0:
        raise RuntimeError(f"Collection '{col_name}' is empty or missing")

    has_rig = any(o.type == 'EMPTY' or o.parent is not None for o in col.objects)
    mesh_objs = [o for o in list(col.objects) if o.type == 'MESH']
    if not has_rig and len(mesh_objs) > 1:
        bpy.ops.object.select_all(action='DESELECT')
        for obj in mesh_objs:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = mesh_objs[0]
        bpy.ops.object.join()
        print(f"[OPT] Joined {len(mesh_objs)} static meshes in {col_name} -> 1 multi-material mesh")

    bpy.ops.object.select_all(action='DESELECT')
    for obj in col.objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = col.objects[0]

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format='GLB',
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials='EXPORT',
        export_image_format='AUTO',
    )
    size_kb = os.path.getsize(out_path) / 1024.0
    print(f"[GLB] Exported {col_name} -> {out_path} ({size_kb:.1f} KB)")
