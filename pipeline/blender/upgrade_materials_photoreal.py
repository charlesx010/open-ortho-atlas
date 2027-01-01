"""Open Ortho Atlas v3.1 — Photorealistic Anatomical PBR & Procedural Multi-Scale Shader Upgrade.

1. Upgrades `Netter_Shader_Control` inside `/home/antigravity/atlas-ortopedico-3d/shared/netter_materials.blend`
   to a 2-octave procedural anatomical PBR shader:
   - Directional `ShaderNodeTexWave` (myofibril / collagen / nerve fascicle striations)
   - Macro organic `Noise` + micro high-frequency `Noise` grain
   - BaseColor organic mottling + Roughness wet/dry breakup + 2-scale Bump
   - Calibrated Random-Walk `Subsurface Weight` + `Subsurface Radius` + wet surgical `Coat Weight` / `Coat Roughness`
2. Recalibrates all 18 `Netter_*` materials (plus `export_hex`, `base_roughness`, `base_alpha` custom properties
   for glTF/Three.js parity).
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


# Photorealistic surgical-reference material palette (Blender linear derived from calibrated sRGB hexes)
# Fields: base_hex, crevice_hex, rough, sss, sss_radius, coat, coat_rough, bump, fiber_scale, stretch, alpha, wave_mix
MAT_SPECS = {
    "Netter_Bone_Cortical":         ("#E8DEC4", "#7F633F", 0.44, 0.08, (0.80, 0.65, 0.40), 0.10, 0.34, 0.11, 42.0, (1.0, 1.0, 2.2), 1.00, 0.25),
    "Netter_Bone_Cancellous":       ("#B25B40", "#542214", 0.82, 0.05, (0.90, 0.35, 0.18), 0.02, 0.50, 0.30, 160.0, (1.0, 1.0, 1.0), 1.00, 0.10),
    "Netter_Context_Bone":          ("#DDD4BE", "#9E937B", 0.58, 0.04, (0.80, 0.65, 0.40), 0.04, 0.45, 0.04, 28.0, (1.0, 1.0, 1.0), 0.34, 0.10),
    "Netter_Cartilage_Hyaline":     ("#B8D4DF", "#5E8394", 0.18, 0.34, (0.45, 0.72, 0.90), 0.72, 0.09, 0.02, 32.0, (1.0, 1.0, 1.0), 0.96, 0.12),
    "Netter_Labrum_Fibrocartilage": ("#D2CBB9", "#7D7563", 0.34, 0.18, (0.72, 0.68, 0.56), 0.22, 0.22, 0.06, 52.0, (1.0, 1.0, 3.0), 1.00, 0.35),
    "Netter_Ligament":              ("#EAE3D4", "#988D77", 0.34, 0.12, (0.85, 0.75, 0.58), 0.26, 0.20, 0.16, 86.0, (1.0, 1.0, 10.0), 1.00, 0.72),
    "Netter_Tendon":                ("#F0EAD9", "#A39880", 0.30, 0.14, (0.88, 0.78, 0.62), 0.28, 0.18, 0.18, 98.0, (1.0, 1.0, 12.0), 1.00, 0.80),
    "Netter_Capsule":               ("#DDD5C1", "#8C826C", 0.44, 0.14, (0.85, 0.72, 0.54), 0.18, 0.26, 0.12, 62.0, (1.0, 1.0, 4.0), 0.72, 0.50),
    "Netter_Bursa":                 ("#9EC3D6", "#4D7994", 0.20, 0.28, (0.45, 0.72, 0.90), 0.55, 0.12, 0.025, 28.0, (1.0, 1.0, 1.5), 0.42, 0.15),
    "Netter_Muscle_Belly":          ("#8E231E", "#3A0A08", 0.36, 0.22, (1.00, 0.28, 0.14), 0.38, 0.16, 0.24, 120.0, (1.0, 1.0, 14.0), 1.00, 0.82),
    "Netter_Artery":                ("#B8181D", "#4A0507", 0.20, 0.18, (1.00, 0.22, 0.12), 0.80, 0.08, 0.045, 48.0, (1.0, 1.0, 3.5), 1.00, 0.30),
    "Netter_Vein":                  ("#23477C", "#0B1A36", 0.22, 0.16, (0.42, 0.52, 0.92), 0.74, 0.10, 0.045, 46.0, (1.0, 1.0, 3.5), 1.00, 0.30),
    "Netter_Nerve":                 ("#E3BF5A", "#8C6B1C", 0.28, 0.16, (0.95, 0.78, 0.32), 0.42, 0.16, 0.10, 76.0, (1.0, 1.0, 8.0), 1.00, 0.70),
    "Netter_Fascia":                ("#E6DFCE", "#A1967F", 0.34, 0.16, (0.90, 0.82, 0.68), 0.30, 0.20, 0.08, 72.0, (1.0, 1.0, 7.0), 0.58, 0.55),
    "Netter_Skin":                  ("#CFA084", "#8A563E", 0.50, 0.35, (1.00, 0.36, 0.20), 0.10, 0.38, 0.045, 92.0, (1.0, 1.0, 1.0), 1.00, 0.10),
    "Netter_Nail":                  ("#EBCAC0", "#B58E83", 0.20, 0.18, (1.00, 0.60, 0.50), 0.52, 0.12, 0.015, 36.0, (1.0, 1.0, 2.5), 1.00, 0.20),
    "Netter_Origin_Marker":         ("#C42A2A", "#680F0F", 0.46, 0.06, (1.00, 0.28, 0.18), 0.08, 0.30, 0.025, 22.0, (1.0, 1.0, 1.0), 0.90, 0.05),
    "Netter_Insertion_Marker":      ("#2256A8", "#0E2854", 0.46, 0.06, (0.40, 0.58, 1.00), 0.08, 0.30, 0.025, 22.0, (1.0, 1.0, 1.0), 0.90, 0.05),
}


def _find_mix_rgba_sockets(mix_node):
    # Blender 4.x ShaderNodeMix with data_type='RGBA': Factor=0, A=6, B=7, Result=2
    fac = next((s for s in mix_node.inputs if s.name == "Factor" and s.type == "VALUE"), mix_node.inputs[0])
    rgba_in = [s for s in mix_node.inputs if s.type == "RGBA"]
    rgba_out = [s for s in mix_node.outputs if s.type == "RGBA"]
    return fac, rgba_in[0], rgba_in[1], rgba_out[0]


def rebuild_shader_group(ng):
    """Rebuild Netter_Shader_Control with 2-octave Wave + Noise organic PBR, SSS radius, and Coat."""
    ng.nodes.clear()
    ng.interface.clear()

    # Keep exact interface compatibility + add CoatRough, WaveMix, SSSRadius
    def add_in(name, stype, default):
        item = ng.interface.new_socket(name=name, in_out="INPUT", socket_type=stype)
        item.default_value = default
        return item

    add_in("BaseColor", "NodeSocketColor", (0.7, 0.6, 0.5, 1.0))
    add_in("CreviceColor", "NodeSocketColor", (0.3, 0.2, 0.1, 1.0))
    add_in("Roughness", "NodeSocketFloat", 0.44)
    add_in("Subsurface", "NodeSocketFloat", 0.10)
    add_in("Coat", "NodeSocketFloat", 0.18)
    add_in("BumpStrength", "NodeSocketFloat", 0.10)
    add_in("FiberScale", "NodeSocketFloat", 60.0)
    add_in("Stretch", "NodeSocketVector", (1.0, 1.0, 4.0))
    add_in("BaseAlpha", "NodeSocketFloat", 1.0)
    add_in("Ghost", "NodeSocketFloat", 0.0)
    add_in("Alert", "NodeSocketFloat", 0.0)
    add_in("AlertColor", "NodeSocketColor", (0.0, 0.784, 0.578, 1.0))
    add_in("CoatRoughness", "NodeSocketFloat", 0.18)
    add_in("WaveMix", "NodeSocketFloat", 0.45)
    add_in("SSSRadius", "NodeSocketVector", (1.0, 0.35, 0.18))
    ng.interface.new_socket(name="BSDF", in_out="OUTPUT", socket_type="NodeSocketShader")

    n_in = ng.nodes.new("NodeGroupInput")
    n_in.location = (-1300, 0)
    n_out = ng.nodes.new("NodeGroupOutput")
    n_out.location = (820, 0)

    # Coordinate + anisotropic Stretch mapping
    tc = ng.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1120, -240)
    mp = ng.nodes.new("ShaderNodeMapping")
    mp.location = (-920, -240)
    ng.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    ng.links.new(n_in.outputs["Stretch"], mp.inputs["Scale"])

    # Octave 1: Macro organic noise
    noise_macro = ng.nodes.new("ShaderNodeTexNoise")
    noise_macro.location = (-680, -100)
    noise_macro.inputs["Detail"].default_value = 6.0
    noise_macro.inputs["Roughness"].default_value = 0.58
    noise_macro.inputs["Distortion"].default_value = 0.35
    ng.links.new(mp.outputs["Vector"], noise_macro.inputs["Vector"])
    ng.links.new(n_in.outputs["FiberScale"], noise_macro.inputs["Scale"])

    # Directional fiber wave striations (myofibrils / collagen / fascicles)
    wave = ng.nodes.new("ShaderNodeTexWave")
    wave.location = (-680, -340)
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.wave_profile = "SIN"
    wave.inputs["Distortion"].default_value = 4.5
    wave.inputs["Detail"].default_value = 4.0
    wave.inputs["Detail Scale"].default_value = 2.0
    ng.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
    wave_scale = ng.nodes.new("ShaderNodeMath")
    wave_scale.operation = "MULTIPLY"
    wave_scale.inputs[1].default_value = 0.52
    wave_scale.location = (-900, -440)
    ng.links.new(n_in.outputs["FiberScale"], wave_scale.inputs[0])
    ng.links.new(wave_scale.outputs["Value"], wave.inputs["Scale"])

    # Octave 2: High-frequency micro grain (dermal pores / periosteal pitting)
    noise_micro = ng.nodes.new("ShaderNodeTexNoise")
    noise_micro.location = (-680, -600)
    noise_micro.inputs["Detail"].default_value = 8.0
    noise_micro.inputs["Roughness"].default_value = 0.65
    ng.links.new(tc.outputs["Object"], noise_micro.inputs["Vector"])
    micro_scale = ng.nodes.new("ShaderNodeMath")
    micro_scale.operation = "MULTIPLY"
    micro_scale.inputs[1].default_value = 3.2
    micro_scale.location = (-900, -600)
    ng.links.new(n_in.outputs["FiberScale"], micro_scale.inputs[0])
    ng.links.new(micro_scale.outputs["Value"], noise_micro.inputs["Scale"])

    # Blend macro noise + directional fiber wave
    tex_mix = ng.nodes.new("ShaderNodeMix")
    tex_mix.data_type = "FLOAT"
    tex_mix.location = (-400, -240)
    ng.links.new(n_in.outputs["WaveMix"], tex_mix.inputs[0])
    ng.links.new(noise_macro.outputs["Fac"], tex_mix.inputs[2])
    ng.links.new(wave.outputs["Fac"], tex_mix.inputs[3])

    # Ambient Occlusion crevice shading
    ao = ng.nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (-400, 260)
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.045
    ao_pow = ng.nodes.new("ShaderNodeMapRange")
    ao_pow.location = (-180, 260)
    ao_pow.inputs["From Min"].default_value = 0.25
    ao_pow.inputs["From Max"].default_value = 0.96
    ng.links.new(ao.outputs["AO"], ao_pow.inputs["Value"])

    # BaseColor organic mottling (subtle darkening/brightening by fiber/noise)
    mottle_mr = ng.nodes.new("ShaderNodeMapRange")
    mottle_mr.location = (-180, 40)
    mottle_mr.inputs["From Min"].default_value = 0.25
    mottle_mr.inputs["From Max"].default_value = 0.78
    mottle_mr.inputs["To Min"].default_value = 0.78
    mottle_mr.inputs["To Max"].default_value = 1.0
    ng.links.new(tex_mix.outputs[0], mottle_mr.inputs["Value"])

    # Mix BaseColor -> slightly darkened CreviceColor using AO
    mix_ao = ng.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.location = (40, 240)
    f_ao, a_ao, b_ao, r_ao = _find_mix_rgba_sockets(mix_ao)
    ng.links.new(ao_pow.outputs["Result"], f_ao)
    ng.links.new(n_in.outputs["CreviceColor"], a_ao)
    ng.links.new(n_in.outputs["BaseColor"], b_ao)

    # Mix subtle fiber mottling into AO color
    mix_mot = ng.nodes.new("ShaderNodeMix")
    mix_mot.data_type = "RGBA"
    mix_mot.location = (240, 240)
    f_m, a_m, b_m, r_m = _find_mix_rgba_sockets(mix_mot)
    ng.links.new(mottle_mr.outputs["Result"], f_m)
    ng.links.new(n_in.outputs["CreviceColor"], a_m)
    ng.links.new(r_ao, b_m)

    # Alert highlight overlay (for surgical danger zones)
    mix_alert = ng.nodes.new("ShaderNodeMix")
    mix_alert.data_type = "RGBA"
    mix_alert.location = (420, 240)
    f_al, a_al, b_al, r_al = _find_mix_rgba_sockets(mix_alert)
    ng.links.new(n_in.outputs["Alert"], f_al)
    ng.links.new(r_m, a_al)
    ng.links.new(n_in.outputs["AlertColor"], b_al)

    # Roughness wet/dry organic breakup (+/- 0.08)
    r_offset = ng.nodes.new("ShaderNodeMapRange")
    r_offset.location = (-180, -140)
    r_offset.inputs["From Min"].default_value = 0.0
    r_offset.inputs["From Max"].default_value = 1.0
    r_offset.inputs["To Min"].default_value = -0.08
    r_offset.inputs["To Max"].default_value = 0.08
    ng.links.new(tex_mix.outputs[0], r_offset.inputs["Value"])

    r_add = ng.nodes.new("ShaderNodeMath")
    r_add.operation = "ADD"
    r_add.use_clamp = True
    r_add.location = (120, -140)
    ng.links.new(n_in.outputs["Roughness"], r_add.inputs[0])
    ng.links.new(r_offset.outputs["Result"], r_add.inputs[1])

    # 2-scale Bump (macro fiber striations + micro grain)
    bump_micro = ng.nodes.new("ShaderNodeBump")
    bump_micro.location = (60, -520)
    bump_micro.inputs["Distance"].default_value = 0.0008
    micro_str = ng.nodes.new("ShaderNodeMath")
    micro_str.operation = "MULTIPLY"
    micro_str.inputs[1].default_value = 0.35
    micro_str.location = (-160, -580)
    ng.links.new(n_in.outputs["BumpStrength"], micro_str.inputs[0])
    ng.links.new(micro_str.outputs["Value"], bump_micro.inputs["Strength"])
    ng.links.new(noise_micro.outputs["Fac"], bump_micro.inputs["Height"])

    bump_macro = ng.nodes.new("ShaderNodeBump")
    bump_macro.location = (280, -400)
    bump_macro.inputs["Distance"].default_value = 0.0022
    ng.links.new(n_in.outputs["BumpStrength"], bump_macro.inputs["Strength"])
    ng.links.new(tex_mix.outputs[0], bump_macro.inputs["Height"])
    ng.links.new(bump_micro.outputs["Normal"], bump_macro.inputs["Normal"])

    # Effective alpha with Ghost support: BaseAlpha * (1 - Ghost * 0.78)
    g_mul = ng.nodes.new("ShaderNodeMath")
    g_mul.operation = "MULTIPLY"
    g_mul.inputs[1].default_value = 0.78
    g_mul.location = (40, -720)
    ng.links.new(n_in.outputs["Ghost"], g_mul.inputs[0])
    g_sub = ng.nodes.new("ShaderNodeMath")
    g_sub.operation = "SUBTRACT"
    g_sub.inputs[0].default_value = 1.0
    g_sub.location = (200, -720)
    ng.links.new(g_mul.outputs["Value"], g_sub.inputs[1])
    a_eff = ng.nodes.new("ShaderNodeMath")
    a_eff.operation = "MULTIPLY"
    a_eff.use_clamp = True
    a_eff.location = (360, -720)
    ng.links.new(n_in.outputs["BaseAlpha"], a_eff.inputs[0])
    ng.links.new(g_sub.outputs["Value"], a_eff.inputs[1])

    # Principled BSDF (Blender 4.2)
    bsdf = ng.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (560, 120)
    if hasattr(bsdf, "subsurface_method"):
        bsdf.subsurface_method = "RANDOM_WALK"
    bsdf.inputs["IOR"].default_value = 1.44
    bsdf.inputs["Specular IOR Level"].default_value = 0.52
    if "Subsurface Scale" in bsdf.inputs:
        bsdf.inputs["Subsurface Scale"].default_value = 0.008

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

    # Alert subtle emission so danger structures stay unmistakable
    if "Emission Color" in bsdf.inputs and "Emission Strength" in bsdf.inputs:
        ng.links.new(n_in.outputs["AlertColor"], bsdf.inputs["Emission Color"])
        em_mul = ng.nodes.new("ShaderNodeMath")
        em_mul.operation = "MULTIPLY"
        em_mul.inputs[1].default_value = 0.48
        em_mul.location = (360, -560)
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
        (base_hex, crev_hex, rough, sss, sss_rad, coat, coat_rough, bump, fscale, stretch, alpha, wmix) = spec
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

        # Keep metadata properties consumed by export_skinned_layer_glbs()
        mat["export_hex"] = base_hex
        mat["base_roughness"] = float(rough)
        mat["base_alpha"] = float(alpha)
        if alpha < 0.99 and hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
        updated += 1
    return updated


def main():
    print("=== Upgrading shared/netter_materials.blend ===")
    bpy.ops.wm.open_mainfile(filepath=SHARED_MAT_BLEND)
    n = apply_specs_to_materials()
    bpy.ops.wm.save_as_mainfile(filepath=SHARED_MAT_BLEND, compress=True)
    print(f"  Upgraded {n} materials + Netter_Shader_Control -> {SHARED_MAT_BLEND}")

    for bp in MASTER_BLENDS:
        print(f"\n=== Syncing photoreal materials -> {os.path.basename(bp)} ===")
        bpy.ops.wm.open_mainfile(filepath=bp)
        n = apply_specs_to_materials()
        bpy.ops.wm.save_as_mainfile(filepath=bp, compress=True)
        print(f"  Synced {n} materials -> {bp}")

    print("\nALL PHOTOREAL SHADERS & MATERIALS UPGRADED!")


if __name__ == "__main__":
    main()
