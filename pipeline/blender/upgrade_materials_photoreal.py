"""Open Ortho Atlas v3.3 — Photorealistic Anatomical PBR & 3-Octave Procedural Shader Upgrade.

1. Upgrades `Netter_Shader_Control` inside `/home/antigravity/atlas-ortopedico-3d/shared/netter_materials.blend`
   to a 3-octave procedural anatomical PBR shader:
   - Octave 1: Macro organic `Noise` + directional `ShaderNodeTexWave` (myofibrils / collagen / fascicles)
   - Octave 2: High-frequency micro `Noise` grain (periosteal / dermal micro-relief)
   - Octave 3: `ShaderNodeTexVoronoi` (`DISTANCE_TO_EDGE` reticulate vasa vasorum / trabecular porosity / pores)
   - `ShaderNodeNewGeometry` (`Pointiness`) for crevice darkening & anatomical ridge highlight
   - `ShaderNodeLayerWeight` (`Facing`) for living adventitia / perimysium / peritendinous sheen
   - Calibrated Random-Walk `Subsurface Weight` + `Subsurface Radius` + surgical moist `Coat Weight`
2. Recalibrates all 18 `Netter_*` materials with the Realista Cirúrgico palette (anti-PVC arteries/veins!)
   and stores `export_hex`, `base_roughness`, `base_alpha` custom properties for glTF/Three.js parity.
3. Syncs the upgraded node group and all 18 materials into ALL 3 master `.blend` files preserving every mesh assignment.

Usage:
  blender -b --factory-startup --python pipeline/blender/upgrade_materials_photoreal.py
"""
import os
import bpy

ATLAS_ROOT = "/home/antigravity/atlas-ortopedico-3d"
SHARED_MAT_BLEND = os.path.join(ATLAS_ROOT, "shared/netter_materials.blend")
MASTER_BLENDS = [
    os.path.join(ATLAS_ROOT, "regioes/01_membro_superior/01_membro_superior.blend"),
    os.path.join(ATLAS_ROOT, "regioes/02_membro_inferior/02_membro_inferior.blend"),
    os.path.join(ATLAS_ROOT, "regioes/03_coluna_vertebral/03_coluna_vertebral.blend"),
]


def _srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _hex_to_rgba(h, alpha=1.0):
    h = h.lstrip("#")
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    return (_srgb_to_lin(r), _srgb_to_lin(g), _srgb_to_lin(b), alpha)


# v3.3 Realista Cirurgico palette (anti-PVC wet living tissues from bone to skin)
# Fields: base_hex, crevice_hex, ridge_hex, rough, sss, sss_radius, coat, coat_rough,
#         bump, fiber_scale, stretch, alpha, wave_mix, vein_mix, fresnel_hex, fresnel_strength
MAT_SPECS = {
    "Netter_Bone_Cortical":         ("#E4D7BA", "#6B4E2E", "#F4ECD8", 0.46, 0.14, (0.88, 0.68, 0.42), 0.10, 0.34, 0.14, 48.0, (1.0, 1.0, 2.4), 1.00, 0.24, 0.24, "#F4ECD8", 0.14),
    "Netter_Bone_Cancellous":       ("#9C4430", "#42160D", "#C86F54", 0.84, 0.08, (0.90, 0.32, 0.18), 0.02, 0.52, 0.36, 175.0, (1.0, 1.0, 1.0), 1.00, 0.08, 0.48, "#C86F54", 0.06),
    "Netter_Context_Bone":          ("#D9CEB6", "#9A8E76", "#EAE2D0", 0.60, 0.05, (0.82, 0.66, 0.42), 0.03, 0.46, 0.05, 30.0, (1.0, 1.0, 1.0), 0.34, 0.10, 0.12, "#EAE2D0", 0.06),
    "Netter_Cartilage_Hyaline":     ("#C5DBE2", "#688B9C", "#E2F1F5", 0.16, 0.48, (0.58, 0.82, 0.94), 0.72, 0.09, 0.025, 36.0, (1.0, 1.0, 1.0), 0.96, 0.10, 0.14, "#E2F1F5", 0.24),
    "Netter_Labrum_Fibrocartilage": ("#D7CEBA", "#7B725E", "#EAE3D3", 0.34, 0.22, (0.76, 0.70, 0.56), 0.22, 0.22, 0.08, 56.0, (1.0, 1.0, 3.2), 1.00, 0.38, 0.18, "#EFE8D8", 0.16),
    "Netter_Ligament":              ("#EDE6D6", "#968A73", "#FAF6EB", 0.34, 0.18, (0.88, 0.78, 0.62), 0.24, 0.22, 0.18, 88.0, (1.0, 1.0, 10.5), 1.00, 0.72, 0.16, "#FAF6EB", 0.22),
    "Netter_Tendon":                ("#F2ECDD", "#A3967E", "#FDFBF3", 0.30, 0.20, (0.90, 0.80, 0.65), 0.28, 0.19, 0.20, 102.0, (1.0, 1.0, 12.5), 1.00, 0.80, 0.14, "#FDFBF3", 0.26),
    "Netter_Capsule":               ("#DDD5C1", "#8C826C", "#EFE9DA", 0.44, 0.18, (0.85, 0.72, 0.54), 0.16, 0.28, 0.14, 64.0, (1.0, 1.0, 4.2), 0.72, 0.50, 0.20, "#EFE9DA", 0.16),
    "Netter_Bursa":                 ("#A6C7D6", "#50788E", "#D6E9F2", 0.20, 0.32, (0.48, 0.74, 0.90), 0.52, 0.14, 0.03, 30.0, (1.0, 1.0, 1.5), 0.42, 0.14, 0.12, "#D6E9F2", 0.24),
    "Netter_Muscle_Belly":          ("#7D1E1B", "#310807", "#B85C54", 0.38, 0.34, (1.00, 0.28, 0.14), 0.38, 0.18, 0.26, 126.0, (1.0, 1.0, 14.5), 1.00, 0.78, 0.28, "#C2837A", 0.22),
    "Netter_Artery":                ("#8F1D22", "#3A090C", "#C25E5B", 0.30, 0.36, (1.00, 0.26, 0.18), 0.40, 0.22, 0.075, 58.0, (1.0, 1.0, 3.6), 1.00, 0.32, 0.42, "#B86B64", 0.34),
    "Netter_Vein":                  ("#2B3A5E", "#12182D", "#5E7199", 0.32, 0.34, (0.45, 0.42, 0.76), 0.38, 0.24, 0.070, 56.0, (1.0, 1.0, 3.6), 1.00, 0.26, 0.40, "#5C6D91", 0.32),
    "Netter_Nerve":                 ("#DFBD6A", "#866622", "#F5E0A0", 0.29, 0.24, (0.95, 0.78, 0.32), 0.38, 0.18, 0.12, 82.0, (1.0, 1.0, 8.5), 1.00, 0.68, 0.20, "#F5E0A0", 0.22),
    "Netter_Fascia":                ("#EAE3D4", "#9E937C", "#F7F3EA", 0.35, 0.20, (0.90, 0.82, 0.68), 0.28, 0.22, 0.10, 74.0, (1.0, 1.0, 7.2), 0.58, 0.56, 0.22, "#F7F3EA", 0.22),
    "Netter_Skin":                  ("#C99679", "#854F3B", "#E2BFA9", 0.50, 0.48, (1.00, 0.38, 0.24), 0.08, 0.40, 0.060, 96.0, (1.0, 1.0, 1.0), 1.00, 0.08, 0.34, "#D9A490", 0.16),
    "Netter_Nail":                  ("#E6BFB3", "#AD8478", "#F7DFD6", 0.21, 0.24, (1.00, 0.60, 0.50), 0.48, 0.13, 0.020, 38.0, (1.0, 1.0, 2.6), 1.00, 0.22, 0.10, "#F7DFD6", 0.20),
    "Netter_Origin_Marker":         ("#C42A2A", "#680F0F", "#E06464", 0.46, 0.08, (1.00, 0.28, 0.18), 0.08, 0.30, 0.025, 22.0, (1.0, 1.0, 1.0), 0.90, 0.05, 0.08, "#E06464", 0.08),
    "Netter_Insertion_Marker":      ("#2256A8", "#0E2854", "#5C8AD6", 0.46, 0.08, (0.40, 0.58, 1.00), 0.08, 0.30, 0.025, 22.0, (1.0, 1.0, 1.0), 0.90, 0.05, 0.08, "#5C8AD6", 0.08),
}


def _find_mix_rgba_sockets(mix_node):
    fac = next((s for s in mix_node.inputs if s.name == "Factor" and s.type == "VALUE"), mix_node.inputs[0])
    rgba_in = [s for s in mix_node.inputs if s.type == "RGBA"]
    rgba_out = [s for s in mix_node.outputs if s.type == "RGBA"]
    return fac, rgba_in[0], rgba_in[1], rgba_out[0]


def rebuild_shader_group(ng):
    """Rebuild Netter_Shader_Control with 3-octave Noise+Wave+Voronoi, Pointiness, and LayerWeight adventitia."""
    ng.nodes.clear()
    ng.interface.clear()

    def add_in(name, stype, default):
        item = ng.interface.new_socket(name=name, in_out="INPUT", socket_type=stype)
        item.default_value = default
        return item

    add_in("BaseColor", "NodeSocketColor", (0.7, 0.6, 0.5, 1.0))
    add_in("CreviceColor", "NodeSocketColor", (0.3, 0.2, 0.1, 1.0))
    add_in("Roughness", "NodeSocketFloat", 0.44)
    add_in("Subsurface", "NodeSocketFloat", 0.14)
    add_in("Coat", "NodeSocketFloat", 0.18)
    add_in("BumpStrength", "NodeSocketFloat", 0.10)
    add_in("FiberScale", "NodeSocketFloat", 60.0)
    add_in("Stretch", "NodeSocketVector", (1.0, 1.0, 4.0))
    add_in("BaseAlpha", "NodeSocketFloat", 1.0)
    add_in("Ghost", "NodeSocketFloat", 0.0)
    add_in("Alert", "NodeSocketFloat", 0.0)
    add_in("AlertColor", "NodeSocketColor", (0.0, 0.784, 0.578, 1.0))
    add_in("CoatRoughness", "NodeSocketFloat", 0.20)
    add_in("WaveMix", "NodeSocketFloat", 0.40)
    add_in("SSSRadius", "NodeSocketVector", (1.0, 0.35, 0.18))
    add_in("RidgeColor", "NodeSocketColor", (0.9, 0.85, 0.75, 1.0))
    add_in("VeinMix", "NodeSocketFloat", 0.25)
    add_in("FresnelColor", "NodeSocketColor", (0.85, 0.70, 0.65, 1.0))
    add_in("FresnelStrength", "NodeSocketFloat", 0.20)
    ng.interface.new_socket(name="BSDF", in_out="OUTPUT", socket_type="NodeSocketShader")

    n_in = ng.nodes.new("NodeGroupInput")
    n_in.location = (-1560, 0)
    n_out = ng.nodes.new("NodeGroupOutput")
    n_out.location = (1080, 0)

    # Coordinate + anisotropic Stretch mapping
    tc = ng.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1360, -240)
    mp = ng.nodes.new("ShaderNodeMapping")
    mp.location = (-1160, -240)
    ng.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    ng.links.new(n_in.outputs["Stretch"], mp.inputs["Scale"])

    # Octave 1: Macro organic noise
    noise_macro = ng.nodes.new("ShaderNodeTexNoise")
    noise_macro.location = (-900, -80)
    noise_macro.inputs["Detail"].default_value = 7.0
    noise_macro.inputs["Roughness"].default_value = 0.60
    noise_macro.inputs["Distortion"].default_value = 0.42
    ng.links.new(mp.outputs["Vector"], noise_macro.inputs["Vector"])
    ng.links.new(n_in.outputs["FiberScale"], noise_macro.inputs["Scale"])

    # Directional fiber wave striations (myofibrils / collagen / fascicles)
    wave = ng.nodes.new("ShaderNodeTexWave")
    wave.location = (-900, -320)
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.wave_profile = "SIN"
    wave.inputs["Distortion"].default_value = 4.8
    wave.inputs["Detail"].default_value = 4.0
    wave.inputs["Detail Scale"].default_value = 2.0
    ng.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
    wave_scale = ng.nodes.new("ShaderNodeMath")
    wave_scale.operation = "MULTIPLY"
    wave_scale.inputs[1].default_value = 0.54
    wave_scale.location = (-1120, -420)
    ng.links.new(n_in.outputs["FiberScale"], wave_scale.inputs[0])
    ng.links.new(wave_scale.outputs["Value"], wave.inputs["Scale"])

    # Octave 2: High-frequency micro grain (dermal pores / periosteal pitting)
    noise_micro = ng.nodes.new("ShaderNodeTexNoise")
    noise_micro.location = (-900, -580)
    noise_micro.inputs["Detail"].default_value = 8.0
    noise_micro.inputs["Roughness"].default_value = 0.66
    ng.links.new(tc.outputs["Object"], noise_micro.inputs["Vector"])
    micro_scale = ng.nodes.new("ShaderNodeMath")
    micro_scale.operation = "MULTIPLY"
    micro_scale.inputs[1].default_value = 3.4
    micro_scale.location = (-1120, -600)
    ng.links.new(n_in.outputs["FiberScale"], micro_scale.inputs[0])
    ng.links.new(micro_scale.outputs["Value"], noise_micro.inputs["Scale"])

    # Octave 3: Voronoi reticulate web (vasa vasorum on vessels / trabecular pits / skin pores)
    vor = ng.nodes.new("ShaderNodeTexVoronoi")
    vor.location = (-900, -860)
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Randomness"].default_value = 0.88
    vor_scale = ng.nodes.new("ShaderNodeMath")
    vor_scale.operation = "MULTIPLY"
    vor_scale.inputs[1].default_value = 1.65
    vor_scale.location = (-1120, -860)
    ng.links.new(n_in.outputs["FiberScale"], vor_scale.inputs[0])
    ng.links.new(vor_scale.outputs["Value"], vor.inputs["Scale"])
    ng.links.new(tc.outputs["Object"], vor.inputs["Vector"])

    # Invert thin Voronoi edges so reticulate capillary lines pop subtly (0..1)
    vor_mr = ng.nodes.new("ShaderNodeMapRange")
    vor_mr.location = (-660, -860)
    vor_mr.inputs["From Min"].default_value = 0.0
    vor_mr.inputs["From Max"].default_value = 0.14
    vor_mr.inputs["To Min"].default_value = 1.0
    vor_mr.inputs["To Max"].default_value = 0.0
    ng.links.new(vor.outputs["Distance"], vor_mr.inputs["Value"])

    # Blend macro noise + directional wave striations
    tex_mix = ng.nodes.new("ShaderNodeMix")
    tex_mix.data_type = "FLOAT"
    tex_mix.location = (-600, -220)
    ng.links.new(n_in.outputs["WaveMix"], tex_mix.inputs[0])
    ng.links.new(noise_macro.outputs["Fac"], tex_mix.inputs[2])
    ng.links.new(wave.outputs["Fac"], tex_mix.inputs[3])

    # Blend reticulate Voronoi octave into tex_mix via VeinMix * 0.55
    vein_fac = ng.nodes.new("ShaderNodeMath")
    vein_fac.operation = "MULTIPLY"
    vein_fac.inputs[1].default_value = 0.55
    vein_fac.location = (-600, -480)
    ng.links.new(n_in.outputs["VeinMix"], vein_fac.inputs[0])

    tex_3oct = ng.nodes.new("ShaderNodeMix")
    tex_3oct.data_type = "FLOAT"
    tex_3oct.location = (-390, -280)
    ng.links.new(vein_fac.outputs["Value"], tex_3oct.inputs[0])
    ng.links.new(tex_mix.outputs[0], tex_3oct.inputs[2])
    ng.links.new(vor_mr.outputs["Result"], tex_3oct.inputs[3])

    # Ambient Occlusion crevice shading
    ao = ng.nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (-560, 320)
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.050
    ao_pow = ng.nodes.new("ShaderNodeMapRange")
    ao_pow.location = (-340, 320)
    ao_pow.inputs["From Min"].default_value = 0.22
    ao_pow.inputs["From Max"].default_value = 0.96
    ng.links.new(ao.outputs["AO"], ao_pow.inputs["Value"])

    # Pointiness ridge & micro-cavity sculpting
    geom = ng.nodes.new("ShaderNodeNewGeometry")
    geom.location = (-560, 540)
    pt_ridge = ng.nodes.new("ShaderNodeMapRange")
    pt_ridge.location = (-340, 540)
    pt_ridge.inputs["From Min"].default_value = 0.505
    pt_ridge.inputs["From Max"].default_value = 0.575
    pt_ridge.inputs["To Min"].default_value = 0.0
    pt_ridge.inputs["To Max"].default_value = 0.42
    ng.links.new(geom.outputs["Pointiness"], pt_ridge.inputs["Value"])

    # Layer Weight (Facing) for living adventitia / perimysium / peritendinous sheen
    lw = ng.nodes.new("ShaderNodeLayerWeight")
    lw.location = (-340, 740)
    lw.inputs["Blend"].default_value = 0.35
    lw_mul = ng.nodes.new("ShaderNodeMath")
    lw_mul.operation = "MULTIPLY"
    lw_mul.location = (-100, 740)
    ng.links.new(lw.outputs["Facing"], lw_mul.inputs[0])
    ng.links.new(n_in.outputs["FresnelStrength"], lw_mul.inputs[1])

    # BaseColor organic mottling
    mottle_mr = ng.nodes.new("ShaderNodeMapRange")
    mottle_mr.location = (-340, 60)
    mottle_mr.inputs["From Min"].default_value = 0.22
    mottle_mr.inputs["From Max"].default_value = 0.78
    mottle_mr.inputs["To Min"].default_value = 0.72
    mottle_mr.inputs["To Max"].default_value = 1.0
    ng.links.new(tex_3oct.outputs[0], mottle_mr.inputs["Value"])

    # 1) AO Crevice mix
    mix_ao = ng.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.location = (-100, 300)
    f_ao, a_ao, b_ao, r_ao = _find_mix_rgba_sockets(mix_ao)
    ng.links.new(ao_pow.outputs["Result"], f_ao)
    ng.links.new(n_in.outputs["CreviceColor"], a_ao)
    ng.links.new(n_in.outputs["BaseColor"], b_ao)

    # 2) Organic fiber + Voronoi mottling mix
    mix_mot = ng.nodes.new("ShaderNodeMix")
    mix_mot.data_type = "RGBA"
    mix_mot.location = (90, 300)
    f_m, a_m, b_m, r_m = _find_mix_rgba_sockets(mix_mot)
    ng.links.new(mottle_mr.outputs["Result"], f_m)
    ng.links.new(n_in.outputs["CreviceColor"], a_m)
    ng.links.new(r_ao, b_m)

    # 3) Ridge highlight from Pointiness
    mix_ridge = ng.nodes.new("ShaderNodeMix")
    mix_ridge.data_type = "RGBA"
    mix_ridge.location = (280, 300)
    f_rg, a_rg, b_rg, r_rg = _find_mix_rgba_sockets(mix_ridge)
    ng.links.new(pt_ridge.outputs["Result"], f_rg)
    ng.links.new(r_m, a_rg)
    ng.links.new(n_in.outputs["RidgeColor"], b_rg)

    # 4) Adventitia / perimysium facing tint (kills PVC vascular look!)
    mix_fr = ng.nodes.new("ShaderNodeMix")
    mix_fr.data_type = "RGBA"
    mix_fr.location = (460, 300)
    f_fr, a_fr, b_fr, r_fr = _find_mix_rgba_sockets(mix_fr)
    ng.links.new(lw_mul.outputs["Value"], f_fr)
    ng.links.new(r_rg, a_fr)
    ng.links.new(n_in.outputs["FresnelColor"], b_fr)

    # 5) Alert highlight overlay
    mix_alert = ng.nodes.new("ShaderNodeMix")
    mix_alert.data_type = "RGBA"
    mix_alert.location = (640, 300)
    f_al, a_al, b_al, r_al = _find_mix_rgba_sockets(mix_alert)
    ng.links.new(n_in.outputs["Alert"], f_al)
    ng.links.new(r_fr, a_al)
    ng.links.new(n_in.outputs["AlertColor"], b_al)

    # Roughness wet/dry organic breakup (+/- 0.09)
    r_offset = ng.nodes.new("ShaderNodeMapRange")
    r_offset.location = (-140, -140)
    r_offset.inputs["From Min"].default_value = 0.0
    r_offset.inputs["From Max"].default_value = 1.0
    r_offset.inputs["To Min"].default_value = -0.09
    r_offset.inputs["To Max"].default_value = 0.09
    ng.links.new(tex_3oct.outputs[0], r_offset.inputs["Value"])

    r_add = ng.nodes.new("ShaderNodeMath")
    r_add.operation = "ADD"
    r_add.use_clamp = True
    r_add.location = (180, -140)
    ng.links.new(n_in.outputs["Roughness"], r_add.inputs[0])
    ng.links.new(r_offset.outputs["Result"], r_add.inputs[1])

    # 2-scale Bump (macro 3-octave fibers/vasa vasorum + micro grain)
    bump_micro = ng.nodes.new("ShaderNodeBump")
    bump_micro.location = (120, -520)
    bump_micro.inputs["Distance"].default_value = 0.0008
    micro_str = ng.nodes.new("ShaderNodeMath")
    micro_str.operation = "MULTIPLY"
    micro_str.inputs[1].default_value = 0.38
    micro_str.location = (-120, -580)
    ng.links.new(n_in.outputs["BumpStrength"], micro_str.inputs[0])
    ng.links.new(micro_str.outputs["Value"], bump_micro.inputs["Strength"])
    ng.links.new(noise_micro.outputs["Fac"], bump_micro.inputs["Height"])

    bump_macro = ng.nodes.new("ShaderNodeBump")
    bump_macro.location = (360, -400)
    bump_macro.inputs["Distance"].default_value = 0.0024
    ng.links.new(n_in.outputs["BumpStrength"], bump_macro.inputs["Strength"])
    ng.links.new(tex_3oct.outputs[0], bump_macro.inputs["Height"])
    ng.links.new(bump_micro.outputs["Normal"], bump_macro.inputs["Normal"])

    # Effective alpha with Ghost support
    g_mul = ng.nodes.new("ShaderNodeMath")
    g_mul.operation = "MULTIPLY"
    g_mul.inputs[1].default_value = 0.78
    g_mul.location = (100, -720)
    ng.links.new(n_in.outputs["Ghost"], g_mul.inputs[0])
    g_sub = ng.nodes.new("ShaderNodeMath")
    g_sub.operation = "SUBTRACT"
    g_sub.inputs[0].default_value = 1.0
    g_sub.location = (280, -720)
    ng.links.new(g_mul.outputs["Value"], g_sub.inputs[1])
    a_eff = ng.nodes.new("ShaderNodeMath")
    a_eff.operation = "MULTIPLY"
    a_eff.use_clamp = True
    a_eff.location = (460, -720)
    ng.links.new(n_in.outputs["BaseAlpha"], a_eff.inputs[0])
    ng.links.new(g_sub.outputs["Value"], a_eff.inputs[1])

    # Principled BSDF (Blender 4.2)
    bsdf = ng.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (820, 120)
    if hasattr(bsdf, "subsurface_method"):
        bsdf.subsurface_method = "RANDOM_WALK"
    bsdf.inputs["IOR"].default_value = 1.44
    bsdf.inputs["Specular IOR Level"].default_value = 0.50
    if "Subsurface Scale" in bsdf.inputs:
        bsdf.inputs["Subsurface Scale"].default_value = 0.009

    ng.links.new(r_al, bsdf.inputs["Base Color"])
    ng.links.new(r_add.outputs["Value"], bsdf.inputs["Roughness"])
    ng.links.new(bump_macro.outputs["Normal"], bsdf.inputs["Normal"])
    ng.links.new(a_eff.outputs["Value"], bsdf.inputs["Alpha"])
    if "Subsurface Weight" in bsdf.inputs:
        ng.links.new(n_in.outputs["Subsurface"], bsdf.inputs["Subsurface Weight"])
    if "Subsurface Radius" in bsdf.inputs:
        ng.links.new(n_in.outputs["SSSRadius"], bsdf.inputs["Subsurface Radius"])
    if "Coat Weight" in bsdf.inputs:
        ng.links.new(n_in.outputs["Coat"], bsdf.inputs["Coat Weight"])
    if "Coat Roughness" in bsdf.inputs:
        ng.links.new(n_in.outputs["CoatRoughness"], bsdf.inputs["Coat Roughness"])

    if "Emission Color" in bsdf.inputs and "Emission Strength" in bsdf.inputs:
        ng.links.new(n_in.outputs["AlertColor"], bsdf.inputs["Emission Color"])
        em_mul = ng.nodes.new("ShaderNodeMath")
        em_mul.operation = "MULTIPLY"
        em_mul.inputs[1].default_value = 0.48
        em_mul.location = (560, -560)
        ng.links.new(n_in.outputs["Alert"], em_mul.inputs[0])
        ng.links.new(em_mul.outputs["Value"], bsdf.inputs["Emission Strength"])

    ng.links.new(bsdf.outputs["BSDF"], n_out.inputs["BSDF"])


def apply_specs_to_materials():
    ng = bpy.data.node_groups.get("Netter_Shader_Control")
    if ng is None:
        ng = bpy.data.node_groups.new("Netter_Shader_Control", "ShaderNodeTree")
    rebuild_shader_group(ng)

    updated = 0
    for mat_name, spec in MAT_SPECS.items():
        (
            base_hex, crev_hex, ridge_hex, rough, sss, sss_rad,
            coat, coat_rough, bump, fscale, stretch, alpha,
            wmix, vmix, fr_hex, fr_str,
        ) = spec
        mat = bpy.data.materials.get(mat_name)
        if mat is None:
            mat = bpy.data.materials.new(mat_name)
        mat.use_nodes = True
        mat.node_tree.nodes.clear()
        grp = mat.node_tree.nodes.new("ShaderNodeGroup")
        grp.node_tree = ng
        grp.location = (-120, 0)
        out = mat.node_tree.nodes.new("ShaderNodeOutputMaterial")
        out.location = (220, 0)
        mat.node_tree.links.new(grp.outputs["BSDF"], out.inputs["Surface"])

        grp.inputs["BaseColor"].default_value = _hex_to_rgba(base_hex, 1.0)
        grp.inputs["CreviceColor"].default_value = _hex_to_rgba(crev_hex, 1.0)
        grp.inputs["RidgeColor"].default_value = _hex_to_rgba(ridge_hex, 1.0)
        grp.inputs["Roughness"].default_value = rough
        grp.inputs["Subsurface"].default_value = sss
        grp.inputs["Coat"].default_value = coat
        grp.inputs["BumpStrength"].default_value = bump
        grp.inputs["FiberScale"].default_value = fscale
        grp.inputs["Stretch"].default_value = stretch
        grp.inputs["BaseAlpha"].default_value = alpha
        grp.inputs["Ghost"].default_value = 0.0
        grp.inputs["Alert"].default_value = 0.0
        grp.inputs["CoatRoughness"].default_value = coat_rough
        grp.inputs["WaveMix"].default_value = wmix
        grp.inputs["SSSRadius"].default_value = sss_rad
        grp.inputs["VeinMix"].default_value = vmix
        grp.inputs["FresnelColor"].default_value = _hex_to_rgba(fr_hex, 1.0)
        grp.inputs["FresnelStrength"].default_value = fr_str

        mat["export_hex"] = base_hex
        mat["base_roughness"] = float(rough)
        mat["base_alpha"] = float(alpha)
        if alpha < 0.99 and hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
        updated += 1
    return updated


def main():
    print("=== Upgrading shared/netter_materials.blend (v3.3 3-octave PBR) ===")
    bpy.ops.wm.open_mainfile(filepath=SHARED_MAT_BLEND)
    n = apply_specs_to_materials()
    bpy.ops.wm.save_as_mainfile(filepath=SHARED_MAT_BLEND, compress=True)
    print(f"  Upgraded {n} materials + shader group -> {SHARED_MAT_BLEND}")

    for bp in MASTER_BLENDS:
        print(f"\n=== Syncing v3.3 photoreal materials -> {os.path.basename(bp)} ===")
        bpy.ops.wm.open_mainfile(filepath=bp)
        n = apply_specs_to_materials()
        bpy.ops.wm.save_as_mainfile(filepath=bp, compress=True)
        print(f"  Synced {n} materials -> {bp}")

    print("\nALL v3.3 3-OCTAVE PHOTOREAL SHADERS & MATERIALS UPGRADED!")


if __name__ == "__main__":
    main()
