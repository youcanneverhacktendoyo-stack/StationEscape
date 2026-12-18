"""High-realism 19th-century Victorian Gothic procedural PBR textures (Color + Normal + Roughness)
and sculpted architectural/furniture primitives for Blender 5.3 -> glTF 2.0 (PICO Spatial).
"""

import math
import os
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler
from gothic_core import (
    g2b, link_to_collection, _make_image, _fbm, _hash2d, _new_mat, _set_input,
    add_box, add_cyl, add_sphere, add_beam_between,
)



def add_cylinder(col, name, center_gltf, radius, height, mat, segs=16, axis="Y"):
    ax = "Y_UP" if axis == "Y" else ("Z_GLTF" if axis == "Z" else axis)
    return add_cyl(col, name, center_gltf, radius, height, mat, segments=segs, axis=ax)

def add_uv_sphere(col, name, center_gltf, radius, mat, segs=16):
    return add_sphere(col, name, center_gltf, radius, mat, segs=segs, rings=max(8, segs // 2 + 2))

def _height_to_normal(height: np.ndarray, strength: float = 2.5) -> np.ndarray:
    """Convert a [0..1] tileable 2D height field into an OpenGL tangent-space Normal RGBA array."""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx = -dx
    ny = -dy
    nz = np.ones_like(height, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    r = nx * inv_len * 0.5 + 0.5
    g = ny * inv_len * 0.5 + 0.5
    b = nz * inv_len * 0.5 + 0.5
    return np.stack([r, g, b, np.ones_like(r)], axis=-1)


def _gray_rgba(arr: np.ndarray) -> np.ndarray:
    c = np.clip(arr, 0.0, 1.0)
    return np.stack([c, c, c, np.ones_like(c)], axis=-1)


def generate_victorian_textures() -> dict:
    """Synthesize rich 512x512 Color + Normal + Roughness PBR maps for Victorian carriages & characters."""
    tex = {}
    sz = 512
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32) / sz

    # 1. Carved Varnished Victorian Mahogany Wainscoting (Color + Normal + Roughness)
    grain_fine = _fbm(xx * 3.0, yy * 0.6, 12, 4, 201)
    grain_streak = np.sin((xx * 26.0 + grain_fine * 3.5) * math.pi) * 0.5 + 0.5
    # Recessed rectangular wainscot panels (2 columns x 2 rows)
    px = (xx * 2.0) % 1.0
    py = (yy * 2.0) % 1.0
    edge_x = np.minimum(px, 1.0 - px)
    edge_y = np.minimum(py, 1.0 - py)
    d_edge = np.minimum(edge_x, edge_y)
    # Bevel frame: raised outer rail (d < 0.09), beveled recess (0.09..0.15), inner raised panel (> 0.15)
    bevel = np.where(
        d_edge < 0.08, 1.0,
        np.where(d_edge < 0.13, 1.0 - (d_edge - 0.08) / 0.05 * 0.72,
                 np.where(d_edge < 0.17, 0.28 + (d_edge - 0.13) / 0.04 * 0.52, 0.80))
    ).astype(np.float32)
    h_wood = bevel * 0.82 + grain_fine * 0.12 + grain_streak * 0.06
    shade = 0.62 + 0.38 * bevel
    base_w = (0.11 + 0.09 * grain_fine + 0.03 * grain_streak) * shade
    tex['wainscot_color'] = _make_image(
        'tex_wainscot_color',
        np.stack([base_w * 1.48, base_w * 0.64, base_w * 0.34, np.ones_like(base_w)], axis=-1),
        'sRGB',
    )
    tex['wainscot_normal'] = _make_image('tex_wainscot_normal', _height_to_normal(h_wood, 4.2), 'Non-Color')
    tex['wainscot_rough'] = _make_image('tex_wainscot_rough', _gray_rgba(0.28 + 0.24 * (1.0 - bevel) + 0.10 * grain_fine), 'Non-Color')

    # 2. Victorian Crimson & Antique Gold Damask Persian Runner Carpet (Color + Normal + Roughness)
    weave_u = np.sin(xx * math.pi * 160.0) * 0.5 + 0.5
    weave_v = np.sin(yy * math.pi * 160.0) * 0.5 + 0.5
    weave = 0.5 * (weave_u + weave_v)
    fiber = _fbm(xx, yy, 16, 3, 223)
    # Ornate border bands along X edges (carpet runs along X or Y; make border symmetric on edges)
    bx = np.minimum(xx, 1.0 - xx)
    gold_stripe = ((bx > 0.06) & (bx < 0.095)) | ((bx > 0.12) & (bx < 0.145))
    # Central damask medallion lattice
    du = ((xx - 0.5) * 4.0) % 1.0 - 0.5
    dv = ((yy * 4.0) % 1.0) - 0.5
    dr = np.sqrt(du * du + dv * dv)
    diamond = np.abs(du) + np.abs(dv)
    medallion = ((diamond < 0.34) & (diamond > 0.26)) | ((dr < 0.14) & (dr > 0.08)) | (
        (np.abs(np.sin(xx * math.pi * 16.0) * np.sin(yy * math.pi * 16.0)) > 0.72) & (bx > 0.16)
    )
    is_gold = gold_stripe | (medallion & (bx > 0.15))
    # Deep royal crimson velvet base with subtle dark wear in center
    wear = 0.88 + 0.12 * fiber
    cr = np.where(is_gold, 0.62, 0.30) * wear * (0.90 + 0.10 * weave)
    cg = np.where(is_gold, 0.44, 0.045) * wear * (0.90 + 0.10 * weave)
    cb = np.where(is_gold, 0.14, 0.055) * wear * (0.90 + 0.10 * weave)
    tex['carpet_color'] = _make_image('tex_carpet_color', np.stack([cr, cg, cb, np.ones_like(cr)], axis=-1), 'sRGB')
    h_carpet = weave * 0.45 + fiber * 0.35 + is_gold.astype(np.float32) * 0.20
    tex['carpet_normal'] = _make_image('tex_carpet_normal', _height_to_normal(h_carpet, 2.2), 'Non-Color')
    tex['carpet_rough'] = _make_image('tex_carpet_rough', _gray_rgba(0.84 - 0.16 * is_gold.astype(np.float32) + 0.08 * fiber), 'Non-Color')

    # 3. Diamond-Tufted Emerald Velvet Upholstery (Color + Normal + Roughness)
    tu = (xx * 6.0) % 1.0 - 0.5
    tv = (yy * 6.0) % 1.0 - 0.5
    # Staggered diamond grid
    d1 = np.sqrt(tu * tu + tv * tv)
    tu2 = ((xx * 6.0 + 0.5) % 1.0) - 0.5
    tv2 = ((yy * 6.0 + 0.5) % 1.0) - 0.5
    d2 = np.sqrt(tu2 * tu2 + tv2 * tv2)
    d_btn = np.minimum(d1, d2)
    # Puffy diamond cushion with sharp pinch at button & crease lines
    crease = np.abs(np.abs(tu) - np.abs(tv))
    puff = np.clip(1.0 - np.exp(-d_btn * 5.2), 0.0, 1.0) * (0.86 + 0.14 * np.clip(crease * 5.0, 0.0, 1.0))
    btn = (d_btn < 0.065).astype(np.float32)
    h_velvet = puff * (1.0 - 0.45 * btn) + 0.04 * _fbm(xx, yy, 24, 3, 251)
    v_ao = 0.42 + 0.58 * puff
    vr = np.where(btn > 0.5, 0.32, 0.045 * v_ao)
    vg = np.where(btn > 0.5, 0.24, 0.205 * v_ao)
    vb = np.where(btn > 0.5, 0.09, 0.125 * v_ao)
    tex['velvet_color'] = _make_image('tex_velvet_color', np.stack([vr, vg, vb, np.ones_like(vr)], axis=-1), 'sRGB')
    tex['velvet_normal'] = _make_image('tex_velvet_normal', _height_to_normal(h_velvet, 5.2), 'Non-Color')
    tex['velvet_rough'] = _make_image('tex_velvet_rough', _gray_rgba(0.76 - 0.20 * puff - 0.35 * btn), 'Non-Color')

    # 4. Victorian Embossed Cream & Gold Damask Wallpaper (Upper carriage walls)
    wu = ((xx * 8.0) % 1.0) - 0.5
    wv = ((yy * 8.0) % 1.0) - 0.5
    wr = np.sqrt(wu * wu + wv * wv)
    wang = np.arctan2(wv, wu)
    fleur = np.clip(1.0 - wr * (2.6 + 0.65 * np.cos(wang * 4.0)), 0.0, 1.0)
    stripe = (np.abs(np.sin(xx * math.pi * 16.0)) > 0.88).astype(np.float32)
    emboss = np.clip(fleur * 0.85 + stripe * 0.35, 0.0, 1.0)
    paper_n = _fbm(xx, yy, 10, 3, 277)
    wpr = (0.34 + 0.16 * emboss) * (0.90 + 0.10 * paper_n)
    wpg = (0.27 + 0.13 * emboss) * (0.90 + 0.10 * paper_n)
    wpb = (0.18 + 0.07 * emboss) * (0.90 + 0.10 * paper_n)
    tex['wallpaper_color'] = _make_image('tex_wallpaper_color', np.stack([wpr, wpg, wpb, np.ones_like(wpr)], axis=-1), 'sRGB')
    tex['wallpaper_normal'] = _make_image('tex_wallpaper_normal', _height_to_normal(emboss, 2.4), 'Non-Color')
    tex['wallpaper_rough'] = _make_image('tex_wallpaper_rough', _gray_rgba(0.68 - 0.24 * emboss), 'Non-Color')

    # 5. Varnished Victorian Oak Plank Flooring (Color + Normal + Roughness)
    planks = 10
    py_p = yy * planks
    p_row = np.floor(py_p).astype(np.int64)
    px_p = xx * 3.0 + (p_row % 3) * 0.37
    p_col = np.floor(px_p).astype(np.int64)
    pfy = py_p - p_row
    pfx = px_p - p_col
    seam_p = ((pfy < 0.04) | (pfy > 0.96) | (pfx < 0.015) | (pfx > 0.985)).astype(np.float32)
    p_var = _hash2d(p_col % 9, p_row % planks, 307)
    ograin = _fbm(xx * 0.8, yy * 4.0, 10, 4, 313)
    ob = (0.15 + 0.08 * p_var + 0.06 * ograin) * (1.0 - 0.55 * seam_p)
    tex['oak_color'] = _make_image('tex_oak_color', np.stack([ob * 1.38, ob * 0.86, ob * 0.48, np.ones_like(ob)], axis=-1), 'sRGB')
    tex['oak_normal'] = _make_image('tex_oak_normal', _height_to_normal((1.0 - seam_p) * 0.75 + ograin * 0.25, 3.0), 'Non-Color')
    tex['oak_rough'] = _make_image('tex_oak_rough', _gray_rgba(0.32 + 0.22 * ograin + 0.35 * seam_p), 'Non-Color')

    # 6. Riveted Victorian Cast Iron (Locomotive Boiler & Mail Detention Vault)
    ir_n = _fbm(xx, yy, 8, 4, 331)
    # 2x2 iron plates with rivet rows near plate edges
    ipx = (xx * 2.0) % 1.0
    ipy = (yy * 2.0) % 1.0
    plate_seam = ((ipx < 0.018) | (ipx > 0.982) | (ipy < 0.018) | (ipy > 0.982)).astype(np.float32)
    rivet_grid = np.zeros_like(xx)
    for rpos in (0.065, 0.935):
        # Horizontal rivet rows
        rx = ((ipx * 8.0) % 1.0) - 0.5
        ry = (ipy - rpos) * 8.0
        rivet_grid = np.maximum(rivet_grid, np.clip(1.0 - np.sqrt(rx * rx + ry * ry) * 3.8, 0.0, 1.0))
        # Vertical rivet rows
        vx = (ipx - rpos) * 8.0
        vy = ((ipy * 8.0) % 1.0) - 0.5
        rivet_grid = np.maximum(rivet_grid, np.clip(1.0 - np.sqrt(vx * vx + vy * vy) * 3.8, 0.0, 1.0))
    h_iron = (1.0 - plate_seam) * 0.5 + rivet_grid * 0.45 + ir_n * 0.12
    ib = (0.065 + 0.045 * ir_n + 0.04 * rivet_grid) * (1.0 - 0.45 * plate_seam)
    tex['iron_riveted_color'] = _make_image('tex_iron_riveted_color', np.stack([ib * 0.92, ib * 0.98, ib * 1.08, np.ones_like(ib)], axis=-1), 'sRGB')
    tex['iron_riveted_normal'] = _make_image('tex_iron_riveted_normal', _height_to_normal(h_iron, 4.5), 'Non-Color')
    tex['iron_riveted_rough'] = _make_image('tex_iron_riveted_rough', _gray_rgba(0.34 + 0.28 * ir_n - 0.14 * rivet_grid), 'Non-Color')

    # 7. Brushed Antique Victorian Brass
    brush = _fbm(xx * 1.5, yy * 14.0, 12, 3, 353)
    patina = _fbm(xx, yy, 5, 3, 367)
    br_val = 0.78 + 0.18 * brush - 0.16 * patina
    tex['brass_color'] = _make_image('tex_brass_color', np.stack([br_val * 0.88, br_val * 0.66, br_val * 0.25, np.ones_like(br_val)], axis=-1), 'sRGB')
    tex['brass_rough'] = _make_image('tex_brass_rough', _gray_rgba(0.18 + 0.24 * patina + 0.08 * brush), 'Non-Color')

    # 8. Crisp Ivory Linen Tablecloth
    ln_w = 0.5 * (np.sin(xx * math.pi * 180.0) + np.sin(yy * math.pi * 180.0)) * 0.5 + 0.5
    ln_f = _fbm(xx, yy, 6, 3, 389)
    lb = 0.84 + 0.06 * ln_f + 0.03 * ln_w
    tex['linen_color'] = _make_image('tex_linen_color', np.stack([lb, lb * 0.96, lb * 0.88, np.ones_like(lb)], axis=-1), 'sRGB')
    tex['linen_normal'] = _make_image('tex_linen_normal', _height_to_normal(ln_w * 0.4 + ln_f * 0.6, 1.4), 'Non-Color')

    # 9. Steam Boiler Pressure Gauge Dial (0 - 100 PSI)
    gsz = 256
    gyy, gxx = np.mgrid[0:gsz, 0:gsz].astype(np.float32)
    gnx = (gxx / gsz - 0.5) * 2.0
    gny = (gyy / gsz - 0.5) * 2.0
    grad = np.sqrt(gnx * gnx + gny * gny)
    gang = np.arctan2(gnx, gny)
    face = 0.92 - 0.18 * np.clip(grad, 0.0, 1.0) ** 2
    gr = face * 1.0
    gg = face * 0.93
    gb = face * 0.78
    # Red danger zone arc (right upper quadrant)
    danger = (grad > 0.68) & (grad < 0.84) & (gang > 0.6) & (gang < 2.1)
    tick_step = 2.0 * math.pi / 24.0
    tick_m = ((gang + tick_step * 0.5) % tick_step) - tick_step * 0.5
    ticks = (grad > 0.64) & (grad < 0.86) & (np.abs(tick_m) < 0.035)
    rim = (grad > 0.88) | (grad < 0.11)
    needle = (grad < 0.72) & (np.abs(gang - 0.85) < 0.055)
    gr = np.where(danger, 0.78, np.where(ticks | rim, 0.08, np.where(needle, 0.75, gr)))
    gg = np.where(danger, 0.14, np.where(ticks | rim, 0.07, np.where(needle, 0.10, gg)))
    gb = np.where(danger, 0.10, np.where(ticks | rim, 0.06, np.where(needle, 0.08, gb)))
    tex['gauge_face'] = _make_image('tex_gauge_face', np.stack([gr, gg, gb, np.ones_like(gr)], axis=-1), 'sRGB')

    # 10. Moody 19th-Century Victorian Nocturnal Landscape Painting
    psz = 256
    pyy, pxx = np.mgrid[0:psz, 0:psz].astype(np.float32) / psz
    sky_grad = np.clip(1.0 - pyy * 1.2, 0.0, 1.0)
    clouds = _fbm(pxx, pyy, 5, 4, 419)
    hill = (pyy < (0.34 + 0.10 * np.sin(pxx * 5.0) + 0.06 * clouds)).astype(np.float32)
    moon = np.exp(-(((pxx - 0.68) ** 2 + (pyy - 0.72) ** 2) * 95.0))
    pr = (0.14 + 0.24 * sky_grad + 0.14 * clouds) * (1.0 - 0.72 * hill) + moon * 0.85
    pg = (0.16 + 0.20 * sky_grad + 0.10 * clouds) * (1.0 - 0.68 * hill) + moon * 0.76
    pb = (0.20 + 0.24 * sky_grad + 0.08 * clouds) * (1.0 - 0.62 * hill) + moon * 0.52
    tex['painting_oil'] = _make_image('tex_painting_oil', np.stack([pr, pg, pb, np.ones_like(pr)], axis=-1), 'sRGB')

    # 11. Fine Wool Herringbone Tweed Normal (for Victorian characters)
    zig = np.sin((xx * 40.0 + np.abs((yy * 14.0) % 2.0 - 1.0) * 6.0) * math.pi) * 0.5 + 0.5
    wf = _fbm(xx, yy, 20, 3, 443)
    tex['tweed_normal'] = _make_image('tex_tweed_normal', _height_to_normal(zig * 0.65 + wf * 0.35, 1.6), 'Non-Color')

    return tex


def build_victorian_materials(base_mats: dict, tex: dict) -> dict:
    """Upgrade base materials with full Normal + Roughness PBR maps and add Victorian interior shaders."""
    mats = dict(base_mats)

    def pbr_tex(name, color_tex, normal_tex=None, rough_tex=None, metallic=0.0, roughness=0.5,
                normal_strength=1.0, uv_scale=(1.0, 1.0), emission_strength=0.0, tint=None):
        mat, nt, bsdf = _new_mat(name)
        tc = nt.nodes.new('ShaderNodeTexCoord')
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (uv_scale[0], uv_scale[1], 1.0)
        nt.links.new(tc.outputs['UV'], mp.inputs['Vector'])

        if color_tex is not None:
            img_c = nt.nodes.new('ShaderNodeTexImage')
            img_c.image = color_tex
            nt.links.new(mp.outputs['Vector'], img_c.inputs['Vector'])
            nt.links.new(img_c.outputs['Color'], bsdf.inputs['Base Color'])
            if emission_strength > 0.0:
                nt.links.new(img_c.outputs['Color'], bsdf.inputs['Emission Color'])
                _set_input(bsdf, 'Emission Strength', emission_strength)
        elif tint is not None:
            _set_input(bsdf, 'Base Color', (*tint, 1.0))

        _set_input(bsdf, 'Metallic', metallic)
        if rough_tex is not None:
            img_r = nt.nodes.new('ShaderNodeTexImage')
            img_r.image = rough_tex
            nt.links.new(mp.outputs['Vector'], img_r.inputs['Vector'])
            nt.links.new(img_r.outputs['Color'], bsdf.inputs['Roughness'])
        else:
            _set_input(bsdf, 'Roughness', roughness)

        if normal_tex is not None:
            img_n = nt.nodes.new('ShaderNodeTexImage')
            img_n.image = normal_tex
            nt.links.new(mp.outputs['Vector'], img_n.inputs['Vector'])
            nmap = nt.nodes.new('ShaderNodeNormalMap')
            nmap.inputs['Strength'].default_value = normal_strength
            nt.links.new(img_n.outputs['Color'], nmap.inputs['Color'])
            nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])

        mats[name] = mat
        return mat

    # Upgrade core materials with full Normal + Roughness PBR
    pbr_tex('mahogany', tex['wainscot_color'], tex['wainscot_normal'], tex['wainscot_rough'],
            metallic=0.04, normal_strength=0.95, uv_scale=(1.5, 1.5))
    pbr_tex('red_carpet', tex['carpet_color'], tex['carpet_normal'], tex['carpet_rough'],
            metallic=0.02, normal_strength=0.75, uv_scale=(1.0, 2.5))
    pbr_tex('velvet_green', tex['velvet_color'], tex['velvet_normal'], tex['velvet_rough'],
            metallic=0.0, normal_strength=1.15, uv_scale=(1.2, 1.2))
    pbr_tex('wallpaper_damask', tex['wallpaper_color'], tex['wallpaper_normal'], tex['wallpaper_rough'],
            metallic=0.06, normal_strength=0.70, uv_scale=(2.0, 1.4))
    pbr_tex('oak_floor', tex['oak_color'], tex['oak_normal'], tex['oak_rough'],
            metallic=0.02, normal_strength=0.80, uv_scale=(2.2, 1.8))
    pbr_tex('iron_riveted', tex['iron_riveted_color'], tex['iron_riveted_normal'], tex['iron_riveted_rough'],
            metallic=0.88, normal_strength=1.15, uv_scale=(2.0, 1.5))
    pbr_tex('brass', tex['brass_color'], None, tex['brass_rough'], metallic=0.92, uv_scale=(2.0, 2.0))
    pbr_tex('brass_bright', tex['brass_color'], None, tex['brass_rough'], metallic=0.95, uv_scale=(1.5, 1.5))
    pbr_tex('linen_cloth', tex['linen_color'], tex['linen_normal'], None,
            metallic=0.0, roughness=0.78, normal_strength=0.55, uv_scale=(2.0, 2.0))
    pbr_tex('gauge_face', tex['gauge_face'], None, None,
            metallic=0.05, roughness=0.22, emission_strength=0.85, uv_scale=(1.0, 1.0))
    pbr_tex('painting_oil', tex['painting_oil'], None, None,
            metallic=0.0, roughness=0.38, uv_scale=(1.0, 1.0))

    # Rich solid accents (glass, wine, silver cloche, velvet drapes, glowing embers)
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

    solid('copper_pipe', (0.76, 0.40, 0.22), metallic=0.94, roughness=0.26)
    solid('silver_plate', (0.86, 0.88, 0.90), metallic=0.96, roughness=0.14)
    solid('wine_glass', (0.10, 0.24, 0.12), metallic=0.08, roughness=0.10)
    solid('curtain_burgundy', (0.075, 0.010, 0.014), metallic=0.0, roughness=0.82)
    solid('ceiling_cream', (0.58, 0.50, 0.38), metallic=0.0, roughness=0.72)
    solid('lamp_shade', (1.0, 0.84, 0.52), metallic=0.0, roughness=0.35, emission=(1.0, 0.74, 0.34), emission_strength=3.8)
    solid('ember_bed', (1.0, 0.32, 0.05), metallic=0.0, roughness=0.45, emission=(1.0, 0.28, 0.04), emission_strength=7.5)
    solid('wax_seal', (0.62, 0.08, 0.08), metallic=0.0, roughness=0.35)
    solid('parchment', (0.76, 0.66, 0.48), metallic=0.0, roughness=0.84)
    solid('mirror_glass', (0.62, 0.68, 0.72), metallic=0.95, roughness=0.06)

    # Character tweed fabric shaders with herringbone normal map
    def tweed(name, tint, roughness=0.76):
        pbr_tex(name, None, tex['tweed_normal'], None, metallic=0.0, roughness=roughness,
                normal_strength=0.16, uv_scale=(2.0, 2.0), tint=tint)

    tweed('tweed_brown', (0.26, 0.17, 0.11))
    tweed('tweed_olive', (0.14, 0.22, 0.16))
    tweed('tweed_navy', (0.10, 0.14, 0.22))
    tweed('tweed_charcoal', (0.13, 0.13, 0.15))
    tweed('tweed_burgundy', (0.34, 0.10, 0.12))
    tweed('wool_cream', (0.76, 0.70, 0.58), roughness=0.82)

    return mats


# ---------------------------------------------------------------------------
# Sculpted Victorian Carriage & Prop Primitives
# ---------------------------------------------------------------------------

def add_beveled_box(col, name, center_gltf, size_gltf, mat, bevel_width=0.015, segments=2):
    """Box with crisp beveled edges and box-projected UVs so light catches Victorian moldings."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size_gltf[0], size_gltf[2], size_gltf[1]
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    bw = min(bevel_width, sx * 0.22, sy * 0.22, sz * 0.22)
    if bw > 0.001:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bw, segments=segments, affect='EDGES', clamp_overlap=True)
    uv_layer = bm.loops.layers.uv.new('UVMap')
    for f in bm.faces:
        f.smooth = True
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                loop[uv_layer].uv = (co.x * 0.5 + 0.5, co.y * 0.5 + 0.5)
            elif ax >= ay:
                loop[uv_layer].uv = (co.y * 0.5 + 0.5, co.z * 0.5 + 0.5)
            else:
                loop[uv_layer].uv = (co.x * 0.5 + 0.5, co.z * 0.5 + 0.5)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = g2b(*center_gltf)
    if mat is not None:
        obj.data.materials.append(mat)
    link_to_collection(obj, col)
    return obj


def add_lathe(col, name, center_gltf, profile_ry, mat, segs=18, axis='Y'):
    """Create a smooth-shaded lathed object from (radius, y_offset) pairs in glTF Y-up space."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    rings = []
    for r, y_off in profile_ry:
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            px = math.cos(a) * r
            pz = math.sin(a) * r
            if axis == 'Y':
                v = bm.verts.new((px, -pz, y_off))
            elif axis == 'X':
                v = bm.verts.new((y_off, -pz, px))
            else:
                v = bm.verts.new((px, -y_off, pz))
            ring.append(v)
        rings.append(ring)

    uv_layer = bm.loops.layers.uv.new('UVMap')
    n_rings = len(rings)
    for i in range(n_rings - 1):
        r0, r1 = rings[i], rings[i + 1]
        v0 = i / max(1, n_rings - 1)
        v1 = (i + 1) / max(1, n_rings - 1)
        for s in range(segs):
            sn = (s + 1) % segs
            try:
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                f.smooth = True
                u0 = s / segs
                u1 = (s + 1) / segs
                f.loops[0][uv_layer].uv = (u0, v0)
                f.loops[1][uv_layer].uv = (u1, v0)
                f.loops[2][uv_layer].uv = (u1, v1)
                f.loops[3][uv_layer].uv = (u0, v1)
            except ValueError:
                pass
    # Cap ends if radius > 0.002
    if profile_ry[0][0] > 0.002:
        try:
            bm.faces.new(list(reversed(rings[0])))
        except ValueError:
            pass
    if profile_ry[-1][0] > 0.002:
        try:
            bm.faces.new(rings[-1])
        except ValueError:
            pass

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = g2b(*center_gltf)
    if mat is not None:
        obj.data.materials.append(mat)
    link_to_collection(obj, col)
    return obj


def add_curved_carriage_roof(col, prefix, x0, x1, y_eave, z_center, half_w, arch_h, mats, n_ribs=5):
    """Build a realistic curved Victorian barrel-vaulted carriage ceiling with mahogany arch ribs & clerestory."""
    mesh = bpy.data.meshes.new(f"{prefix}_vault")
    bm = bmesh.new()
    segs = 12
    # Inner cream ceiling shell + outer dark iron roof shell
    inner_0, inner_1 = [], []
    outer_0, outer_1 = [], []
    for i in range(segs + 1):
        t = i / segs
        ang = math.pi * t  # 0 to pi
        dz = math.cos(ang) * half_w
        dy = math.sin(ang) * arch_h
        inner_0.append(bm.verts.new(g2b(x0, y_eave + dy, z_center + dz)))
        inner_1.append(bm.verts.new(g2b(x1, y_eave + dy, z_center + dz)))
        outer_0.append(bm.verts.new(g2b(x0, y_eave + dy + 0.11, z_center + dz * 1.03)))
        outer_1.append(bm.verts.new(g2b(x1, y_eave + dy + 0.11, z_center + dz * 1.03)))

    uv_layer = bm.loops.layers.uv.new('UVMap')
    for i in range(segs):
        # Inner ceiling face (facing down into carriage)
        f_in = bm.faces.new((inner_0[i], inner_1[i], inner_1[i + 1], inner_0[i + 1]))
        f_in.smooth = True
        f_in.material_index = 0
        for lp in f_in.loops:
            lp[uv_layer].uv = (lp.vert.co.x * 0.25, lp.vert.co.y * 0.4)
        # Outer roof face
        f_out = bm.faces.new((outer_0[i], outer_0[i + 1], outer_1[i + 1], outer_1[i]))
        f_out.smooth = True
        f_out.material_index = 1
        for lp in f_out.loops:
            lp[uv_layer].uv = (lp.vert.co.x * 0.25, lp.vert.co.y * 0.4)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(f"{prefix}_vault", mesh)
    obj.data.materials.append(mats['ceiling_cream'])
    obj.data.materials.append(mats['iron_dark'])
    link_to_collection(obj, col)

    # Arched mahogany ribs + brass center spine inside the vault
    for r in range(n_ribs):
        rx = x0 + (x1 - x0) * (r + 0.5) / n_ribs
        pts = []
        for i in range(9):
            ang = math.pi * i / 8.0
            pts.append((rx, y_eave + math.sin(ang) * (arch_h - 0.03), z_center + math.cos(ang) * (half_w - 0.05)))
        for i in range(len(pts) - 1):
            add_beam_between(col, f"{prefix}_rib_{r}_{i}", pts[i], pts[i + 1], 0.07, 0.06, mats['mahogany'])
    # Brass central chandelier rail running the length of the vault
    add_cylinder(col, f"{prefix}_spine", ((x0 + x1) * 0.5, y_eave + arch_h - 0.04, z_center),
                 0.025, x1 - x0 - 0.2, mats['brass'], segs=10, axis='X')


def add_victorian_pendant_lamp(col, prefix, pos_gltf, mats):
    """Ornate Victorian brass carriage pendant chandelier with glowing glass globe."""
    x, y, z = pos_gltf
    # Ceiling rosette & stem
    add_lathe(col, f"{prefix}_brass", (x, y, z), [
        (0.11, 0.0), (0.09, -0.04), (0.022, -0.07), (0.022, -0.22),
        (0.08, -0.25), (0.14, -0.29), (0.13, -0.32), (0.09, -0.34),
    ], mats['brass_bright'], segs=14)
    # Frosted warm glowing glass globe
    add_lathe(col, f"{prefix}_globe", (x, y - 0.34, z), [
        (0.07, 0.0), (0.105, -0.05), (0.115, -0.11), (0.085, -0.18), (0.035, -0.22), (0.0, -0.23),
    ], mats['gaslight'], segs=14)
    # Bottom brass finial
    add_uv_sphere(col, f"{prefix}_finial", (x, y - 0.58, z), 0.024, mats['brass_bright'], segs=10)


def add_table_lamp(col, prefix, pos_gltf, mats):
    """Victorian dining/parlor brass table lamp with glowing pleated shade."""
    x, y, z = pos_gltf
    add_lathe(col, f"{prefix}_base", (x, y, z), [
        (0.075, 0.0), (0.065, 0.02), (0.022, 0.06), (0.018, 0.19), (0.035, 0.21), (0.016, 0.23),
    ], mats['brass_bright'], segs=12)
    add_lathe(col, f"{prefix}_shade", (x, y + 0.21, z), [
        (0.115, 0.0), (0.095, 0.07), (0.055, 0.14), (0.048, 0.15),
    ], mats['lamp_shade'], segs=14)


def add_framed_painting(col, prefix, pos_gltf, w, h, z_normal_sign, mats):
    """Gilt-framed Victorian oil painting mounted on a carriage wall."""
    x, y, z = pos_gltf
    off = 0.015 * z_normal_sign
    add_beveled_box(col, f"{prefix}_frame", (x, y, z), (w + 0.09, h + 0.09, 0.04), mats['brass'], bevel_width=0.012)
    add_box(col, f"{prefix}_canvas", (x, y, z + off), (w, h, 0.02), mats['painting_oil'])


def add_curtain_pair(col, prefix, x, y_top, z_wall, z_inward_sign, win_w, win_h, mats):
    """Brass curtain rod + pleated burgundy velvet drapes flanking a Victorian carriage window."""
    z_rod = z_wall + z_inward_sign * 0.06
    add_cylinder(col, f"{prefix}_rod", (x, y_top + 0.06, z_rod), 0.014, win_w + 0.24, mats['brass'], segs=8, axis='X')
    for side in (-1, 1):
        cx = x + side * (win_w * 0.5 + 0.05)
        add_uv_sphere(col, f"{prefix}_fin_{side}", (x + side * (win_w * 0.5 + 0.14), y_top + 0.06, z_rod), 0.026, mats['brass_bright'], segs=8)
        # 3 vertical pleated folds per curtain
        for f in range(3):
            fx = cx - side * f * 0.048
            add_cylinder(col, f"{prefix}_drape_{side}_{f}", (fx, y_top - win_h * 0.48, z_rod),
                         0.032, win_h * 0.96, mats['curtain_burgundy'], segs=8, axis='Y')
        # Gold tie-back band
        add_box(col, f"{prefix}_tie_{side}", (cx - side * 0.04, y_top - win_h * 0.62, z_rod + z_inward_sign * 0.02),
                (0.15, 0.035, 0.05), mats['brass_bright'])


def add_luggage_rack(col, prefix, x, y, z_wall, z_inward_sign, length, mats, with_case=True):
    """Overhead Victorian brass luggage rack with vintage leather suitcase."""
    zr = z_wall + z_inward_sign * 0.22
    add_cylinder(col, f"{prefix}_bar", (x, y, zr + z_inward_sign * 0.14), 0.012, length, mats['brass'], segs=8, axis='X')
    for sx in (-length * 0.44, length * 0.44):
        add_beam_between(col, f"{prefix}_br_{sx:.1f}", (x + sx, y - 0.12, z_wall), (x + sx, y, zr + z_inward_sign * 0.14), 0.02, 0.025, mats['brass'])
    for r in range(3):
        add_cylinder(col, f"{prefix}_slat_{r}", (x, y - 0.01, z_wall + z_inward_sign * (0.10 + r * 0.10)), 0.008, length, mats['brass'], segs=6, axis='X')
    if with_case:
        add_beveled_box(col, f"{prefix}_case", (x + 0.08, y + 0.13, zr), (0.58, 0.22, 0.30), mats['leather'], bevel_width=0.02)
        for sx in (-0.18, 0.18):
            add_box(col, f"{prefix}_strap_{sx:.1f}", (x + 0.08 + sx, y + 0.13, zr), (0.035, 0.23, 0.31), mats['brass'])
