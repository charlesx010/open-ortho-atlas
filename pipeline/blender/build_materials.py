"""Builds shared/netter_materials.blend: Clinical Illustration PBR shader library & studio rigs.

Creates:
- Reusable node group `Netter_Shader_Control` with inputs:
  BaseColor, CreviceColor, Roughness, Subsurface, Coat, BumpStrength,
  FiberScale, Stretch, BaseAlpha, Ghost (0..1), Alert (0..1), AlertColor
- 18 canonical materials (`Netter_*`) including `Netter_Fascia`, `Netter_Skin`, and `Netter_Nail`
- Two studio lighting collections:
  - `Studio_Netter_Light` (warm parchment #F2ECE0, calibrated Area Lights, AgX)
  - `Studio_Reels_Dark` (surgical slate #12161E for 9:16 vertical videos)

Usage:
  blender -b --factory-startup --python pipeline/blender/build_materials.py
"""
import os

import bpy
from mathutils import Vector

DEFAULT_OUT_PATH = "/home/antigravity/atlas-ortopedico-3d/shared/netter_materials.blend"


def hex_to_rgba(hex_str, alpha=1.0):
    h = hex_str.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

    def srgb_to_lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (srgb_to_lin(r), srgb_to_lin(g), srgb_to_lin(b), alpha)


MATERIAL_SPECS = {
    "Netter_Bone_Cortical": {
        "base": "#DCC79E",
        "crevice": "#8A6D44",
        "roughness": 0.50,
        "subsurface": 0.06,
        "bump": 0.08,
        "fiber_scale": 35.0,
        "anisotropic_stretch": (1.0, 1.0, 1.0),
        "alpha": 1.0,
        "coat": 0.04,
        "export_hex": "#DCC79E",
    },
    "Netter_Bone_Cancellous": {
        "base": "#AE5A3C",
        "crevice": "#612918",
        "roughness": 0.84,
        "subsurface": 0.04,
        "bump": 0.25,
        "fiber_scale": 140.0,
        "anisotropic_stretch": (1.0, 1.0, 1.0),
        "alpha": 1.0,
        "coat": 0.0,
        "export_hex": "#AE5A3C",
    },
    "Netter_Cartilage_Hyaline": {
        "base": "#8CBED6",
        "crevice": "#4E7F9E",
        "roughness": 0.26,
        "subsurface": 0.28,
        "bump": 0.015,
        "fiber_scale": 25.0,
        "anisotropic_stretch": (1.0, 1.0, 1.0),
        "alpha": 0.96,
        "coat": 0.35,
        "export_hex": "#8CBED6",
    },
    "Netter_Labrum_Fibrocartilage": {
        "base": "#AAC4CE",
        "crevice": "#5D7884",
        "roughness": 0.44,
        "subsurface": 0.14,
        "bump": 0.04,
        "fiber_scale": 45.0,
        "anisotropic_stretch": (1.0, 1.0, 2.5),
        "alpha": 1.0,
        "coat": 0.10,
        "export_hex": "#AAC4CE",
    },
    "Netter_Ligament": {
        "base": "#DED4BA",
        "crevice": "#968768",
        "roughness": 0.44,
        "subsurface": 0.08,
        "bump": 0.12,
        "fiber_scale": 80.0,
        "anisotropic_stretch": (1.0, 1.0, 8.0),
        "alpha": 1.0,
        "coat": 0.10,
        "export_hex": "#DED4BA",
    },
    "Netter_Capsule": {
        "base": "#D6CBB0",
        "crevice": "#928466",
        "roughness": 0.56,
        "subsurface": 0.10,
        "bump": 0.09,
        "fiber_scale": 55.0,
        "anisotropic_stretch": (1.0, 1.0, 3.0),
        "alpha": 0.72,
        "coat": 0.05,
        "export_hex": "#D6CBB0",
    },
    "Netter_Bursa": {
        "base": "#73B4D9",
        "crevice": "#3E7A9E",
        "roughness": 0.25,
        "subsurface": 0.22,
        "bump": 0.02,
        "fiber_scale": 25.0,
        "anisotropic_stretch": (1.0, 1.0, 1.0),
        "alpha": 0.45,
        "coat": 0.25,
        "export_hex": "#73B4D9",
    },
    "Netter_Muscle_Belly": {
        "base": "#9B2F26",
        "crevice": "#521410",
        "roughness": 0.42,
        "subsurface": 0.16,
        "bump": 0.18,
        "fiber_scale": 110.0,
        "anisotropic_stretch": (1.0, 1.0, 12.0),
        "alpha": 1.0,
        "coat": 0.16,
        "export_hex": "#9B2F26",
    },
    "Netter_Tendon": {
        "base": "#E4DCC6",
        "crevice": "#A49576",
        "roughness": 0.34,
        "subsurface": 0.10,
        "bump": 0.12,
        "fiber_scale": 95.0,
        "anisotropic_stretch": (1.0, 1.0, 10.0),
        "alpha": 1.0,
        "coat": 0.18,
        "export_hex": "#E4DCC6",
    },
    "Netter_Artery": {
        "base": "#BE1A20",
        "crevice": "#63090D",
        "roughness": 0.28,
        "subsurface": 0.14,
        "bump": 0.03,
        "fiber_scale": 40.0,
        "anisotropic_stretch": (1.0, 1.0, 3.0),
        "alpha": 1.0,
        "coat": 0.32,
        "export_hex": "#BE1A20",
    },
    "Netter_Vein": {
        "base": "#1D4A94",
        "crevice": "#0D234D",
        "roughness": 0.30,
        "subsurface": 0.12,
        "bump": 0.03,
        "fiber_scale": 40.0,
        "anisotropic_stretch": (1.0, 1.0, 3.0),
        "alpha": 1.0,
        "coat": 0.28,
        "export_hex": "#1D4A94",
    },
    "Netter_Nerve": {
        "base": "#E2AE14",
        "crevice": "#8A6304",
        "roughness": 0.34,
        "subsurface": 0.12,
        "bump": 0.07,
        "fiber_scale": 70.0,
        "anisotropic_stretch": (1.0, 1.0, 6.0),
        "alpha": 1.0,
        "coat": 0.16,
        "export_hex": "#E2AE14",
    },
    "Netter_Fascia": {
        "base": "#E8E1CF",
        "crevice": "#B5A98E",
        "roughness": 0.48,
        "subsurface": 0.12,
        "bump": 0.06,
        "fiber_scale": 65.0,
        "anisotropic_stretch": (1.0, 1.0, 6.0),
        "alpha": 0.62,
        "coat": 0.15,
        "export_hex": "#E8E1CF",
    },
    "Netter_Skin": {
        "base": "#D9A78B",
        "crevice": "#9E6B52",
        "roughness": 0.58,
        "subsurface": 0.24,
        "bump": 0.025,
        "fiber_scale": 48.0,
        "anisotropic_stretch": (1.0, 1.0, 1.0),
        "alpha": 1.0,
        "coat": 0.06,
        "export_hex": "#D9A78B",
    },
    "Netter_Nail": {
        "base": "#E6D5C7",
        "crevice": "#BFA695",
        "roughness": 0.25,
        "subsurface": 0.15,
        "bump": 0.01,
        "fiber_scale": 30.0,
        "anisotropic_stretch": (1.0, 1.0, 2.0),
        "alpha": 1.0,
        "coat": 0.35,
        "export_hex": "#E6D5C7",
    },
    "Netter_Origin_Marker": {
        "base": "#C92828",
        "crevice": "#7C1515",
        "roughness": 0.50,
        "subsurface": 0.05,
        "bump": 0.02,
        "fiber_scale": 20.0,
        "anisotropic_stretch": (1.0, 1.0, 1.0),
        "alpha": 0.90,
        "coat": 0.0,
        "export_hex": "#C92828",
    },
    "Netter_Insertion_Marker": {
        "base": "#2458A8",
        "crevice": "#133262",
        "roughness": 0.50,
        "subsurface": 0.05,
        "bump": 0.02,
        "fiber_scale": 20.0,
        "anisotropic_stretch": (1.0, 1.0, 1.0),
        "alpha": 0.90,
        "coat": 0.0,
        "export_hex": "#2458A8",
    },
    "Netter_Context_Bone": {
        "base": "#DED6C4",
        "crevice": "#BDB29B",
        "roughness": 0.62,
        "subsurface": 0.04,
        "bump": 0.03,
        "fiber_scale": 25.0,
        "anisotropic_stretch": (1.0, 1.0, 1.0),
        "alpha": 0.38,
        "coat": 0.0,
        "export_hex": "#DED6C4",
    },
}


def build_shader_control_group():
    if "Netter_Shader_Control" in bpy.data.node_groups:
        bpy.data.node_groups.remove(bpy.data.node_groups["Netter_Shader_Control"])

    ng = bpy.data.node_groups.new("Netter_Shader_Control", "ShaderNodeTree")

    inputs = [
        ("BaseColor", "NodeSocketColor", (0.85, 0.80, 0.70, 1.0)),
        ("CreviceColor", "NodeSocketColor", (0.55, 0.45, 0.35, 1.0)),
        ("Roughness", "NodeSocketFloat", 0.45),
        ("Subsurface", "NodeSocketFloat", 0.12),
        ("Coat", "NodeSocketFloat", 0.10),
        ("BumpStrength", "NodeSocketFloat", 0.06),
        ("FiberScale", "NodeSocketFloat", 40.0),
        ("Stretch", "NodeSocketVector", (1.0, 1.0, 1.0)),
        ("BaseAlpha", "NodeSocketFloat", 1.0),
        ("Ghost", "NodeSocketFloat", 0.0),
        ("Alert", "NodeSocketFloat", 0.0),
        ("AlertColor", "NodeSocketColor", hex_to_rgba("#00E5C8")),
    ]
    for name, stype, default in inputs:
        sock = ng.interface.new_socket(name=name, in_out="INPUT", socket_type=stype)
        sock.default_value = default
        if name in ("Roughness", "Subsurface", "Coat", "BaseAlpha", "Ghost", "Alert"):
            sock.min_value = 0.0
            sock.max_value = 1.0
    ng.interface.new_socket(name="Shader", in_out="OUTPUT", socket_type="NodeSocketShader")

    nodes = ng.nodes
    links = ng.links

    gi = nodes.new("NodeGroupInput")
    gi.location = (-1100, 0)
    go = nodes.new("NodeGroupOutput")
    go.location = (700, 0)

    tex_coord = nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1000, -350)
    mapping = nodes.new("ShaderNodeMapping")
    mapping.location = (-820, -350)
    links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])
    links.new(gi.outputs["Stretch"], mapping.inputs["Scale"])

    noise = nodes.new("ShaderNodeTexNoise")
    noise.location = (-620, -350)
    noise.noise_type = "FBM"
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.58
    links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    links.new(gi.outputs["FiberScale"], noise.inputs["Scale"])

    ao = nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (-620, 220)
    ao.samples = 12
    ao.inputs["Distance"].default_value = 0.048

    ao_mix = nodes.new("ShaderNodeMix")
    ao_mix.data_type = "FLOAT"
    ao_mix.location = (-400, 140)
    ao_mix.inputs["Factor"].default_value = 0.20
    links.new(ao.outputs["AO"], ao_mix.inputs["A"])
    links.new(noise.outputs["Fac"], ao_mix.inputs["B"])

    col_ramp = nodes.new("ShaderNodeMapRange")
    col_ramp.location = (-220, 160)
    col_ramp.inputs["From Min"].default_value = 0.30
    col_ramp.inputs["From Max"].default_value = 0.96
    col_ramp.clamp = True
    links.new(ao_mix.outputs["Result"], col_ramp.inputs["Value"])

    base_crevice = nodes.new("ShaderNodeMix")
    base_crevice.data_type = "RGBA"
    base_crevice.location = (-30, 220)
    links.new(col_ramp.outputs["Result"], base_crevice.inputs["Factor"])
    links.new(gi.outputs["CreviceColor"], base_crevice.inputs["A"])
    links.new(gi.outputs["BaseColor"], base_crevice.inputs["B"])

    alert_mix = nodes.new("ShaderNodeMix")
    alert_mix.data_type = "RGBA"
    alert_mix.location = (170, 220)
    links.new(gi.outputs["Alert"], alert_mix.inputs["Factor"])
    links.new(base_crevice.outputs["Result"], alert_mix.inputs["A"])
    links.new(gi.outputs["AlertColor"], alert_mix.inputs["B"])

    rough_map = nodes.new("ShaderNodeMapRange")
    rough_map.location = (-220, -140)
    rough_map.inputs["From Min"].default_value = 0.0
    rough_map.inputs["From Max"].default_value = 1.0
    rough_map.inputs["To Min"].default_value = -0.06
    rough_map.inputs["To Max"].default_value = 0.06
    links.new(noise.outputs["Fac"], rough_map.inputs["Value"])

    rough_add = nodes.new("ShaderNodeMath")
    rough_add.operation = "ADD"
    rough_add.use_clamp = True
    rough_add.location = (-20, -120)
    links.new(gi.outputs["Roughness"], rough_add.inputs[0])
    links.new(rough_map.outputs["Result"], rough_add.inputs[1])

    bump = nodes.new("ShaderNodeBump")
    bump.location = (120, -340)
    bump.inputs["Distance"].default_value = 0.0025
    links.new(gi.outputs["BumpStrength"], bump.inputs["Strength"])
    links.new(noise.outputs["Fac"], bump.inputs["Height"])

    inv_ghost = nodes.new("ShaderNodeMath")
    inv_ghost.operation = "SUBTRACT"
    inv_ghost.location = (-220, -480)
    inv_ghost.inputs[0].default_value = 1.0
    links.new(gi.outputs["Ghost"], inv_ghost.inputs[1])

    alpha_mul = nodes.new("ShaderNodeMath")
    alpha_mul.operation = "MULTIPLY"
    alpha_mul.location = (-40, -480)
    links.new(gi.outputs["BaseAlpha"], alpha_mul.inputs[0])
    links.new(inv_ghost.outputs["Value"], alpha_mul.inputs[1])

    em_mul = nodes.new("ShaderNodeMath")
    em_mul.operation = "MULTIPLY"
    em_mul.location = (170, -10)
    em_mul.inputs[1].default_value = 1.65
    links.new(gi.outputs["Alert"], em_mul.inputs[0])

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (380, 120)
    bsdf.inputs["Specular IOR Level"].default_value = 0.48
    bsdf.inputs["Subsurface Scale"].default_value = 0.006
    bsdf.inputs["Coat Roughness"].default_value = 0.28
    links.new(alert_mix.outputs["Result"], bsdf.inputs["Base Color"])
    links.new(rough_add.outputs["Value"], bsdf.inputs["Roughness"])
    links.new(gi.outputs["Subsurface"], bsdf.inputs["Subsurface Weight"])
    links.new(gi.outputs["Coat"], bsdf.inputs["Coat Weight"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    links.new(alpha_mul.outputs["Value"], bsdf.inputs["Alpha"])
    links.new(gi.outputs["AlertColor"], bsdf.inputs["Emission Color"])
    links.new(em_mul.outputs["Value"], bsdf.inputs["Emission Strength"])

    links.new(bsdf.outputs["BSDF"], go.inputs["Shader"])
    return ng


def create_material(name, spec, node_group):
    if name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[name])
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_fake_user = True
    mat["export_hex"] = spec["export_hex"]
    mat["base_alpha"] = spec["alpha"]
    mat["base_roughness"] = spec["roughness"]
    if spec["alpha"] < 0.99 and hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"

    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    grp = nodes.new("ShaderNodeGroup")
    grp.name = "Netter_Control"
    grp.node_tree = node_group
    grp.location = (0, 0)
    grp.inputs["BaseColor"].default_value = hex_to_rgba(spec["base"])
    grp.inputs["CreviceColor"].default_value = hex_to_rgba(spec["crevice"])
    grp.inputs["Roughness"].default_value = spec["roughness"]
    grp.inputs["Subsurface"].default_value = spec["subsurface"]
    grp.inputs["Coat"].default_value = spec["coat"]
    grp.inputs["BumpStrength"].default_value = spec["bump"]
    grp.inputs["FiberScale"].default_value = spec["fiber_scale"]
    grp.inputs["Stretch"].default_value = spec["anisotropic_stretch"]
    grp.inputs["BaseAlpha"].default_value = spec["alpha"]
    grp.inputs["Ghost"].default_value = 0.0
    grp.inputs["Alert"].default_value = 0.0
    grp.inputs["AlertColor"].default_value = hex_to_rgba("#00E5C8")

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (340, 0)
    links.new(grp.outputs["Shader"], out.inputs["Surface"])
    return mat


def add_area_light(name, location, target, energy, size, color, collection):
    ldata = bpy.data.lights.new(name=name, type="AREA")
    ldata.energy = energy
    ldata.shape = "RECTANGLE"
    ldata.size = size[0]
    ldata.size_y = size[1]
    ldata.color = color
    obj = bpy.data.objects.new(name, ldata)
    obj.location = location
    direction = (target[0] - location[0], target[1] - location[1], target[2] - location[2])
    obj.rotation_euler = Vector(direction).to_track_quat("-Z", "Y").to_euler()
    collection.objects.link(obj)
    return obj


def configure_world(scene, is_dark=False):
    if scene.world is None:
        scene.world = bpy.data.worlds.new("Netter_World")
    scene.world.use_nodes = True
    wnodes = scene.world.node_tree.nodes
    wlinks = scene.world.node_tree.links
    wnodes.clear()
    out = wnodes.new("ShaderNodeOutputWorld")
    out.location = (420, 0)
    mix = wnodes.new("ShaderNodeMixShader")
    mix.location = (200, 0)
    lp = wnodes.new("ShaderNodeLightPath")
    lp.location = (-80, 220)
    bg_lit = wnodes.new("ShaderNodeBackground")
    bg_lit.location = (-80, 40)
    bg_cam = wnodes.new("ShaderNodeBackground")
    bg_cam.location = (-80, -120)
    if is_dark:
        bg_lit.inputs["Color"].default_value = hex_to_rgba("#1A2230")
        bg_lit.inputs["Strength"].default_value = 0.34
        bg_cam.inputs["Color"].default_value = hex_to_rgba("#12161E")
        bg_cam.inputs["Strength"].default_value = 1.15
    else:
        bg_lit.inputs["Color"].default_value = hex_to_rgba("#EFE7D6")
        bg_lit.inputs["Strength"].default_value = 0.42
        bg_cam.inputs["Color"].default_value = hex_to_rgba("#F2ECE0")
        bg_cam.inputs["Strength"].default_value = 1.45
    wlinks.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    wlinks.new(bg_lit.outputs["Background"], mix.inputs[1])
    wlinks.new(bg_cam.outputs["Background"], mix.inputs[2])
    wlinks.new(mix.outputs["Shader"], out.inputs["Surface"])


def create_studios():
    target = (0.0, 0.0, -0.25)
    # Studio 1: Clinical Illustration Light (warm parchment #F2ECE0)
    col_light = bpy.data.collections.new("Studio_Netter_Light")
    bpy.context.scene.collection.children.link(col_light)
    add_area_light("Netter_Key_Front", (-0.85, -1.05, 0.45), target, 24.0, (1.10, 1.30), (1.0, 0.96, 0.90), col_light)
    add_area_light("Netter_Fill_Right", (0.95, -0.55, 0.05), target, 7.5, (1.40, 1.40), (0.90, 0.95, 1.0), col_light)
    add_area_light("Netter_Back_Rim", (-0.45, 1.10, 0.40), target, 19.0, (1.10, 1.30), (1.0, 0.97, 0.92), col_light)
    add_area_light("Netter_Back_Fill", (0.72, 1.05, -0.35), target, 7.0, (1.20, 1.40), (0.92, 0.96, 1.0), col_light)

    # Studio 2: Surgical Studio Dark (#12161E)
    col_dark = bpy.data.collections.new("Studio_Reels_Dark")
    bpy.context.scene.collection.children.link(col_dark)
    add_area_light("Dark_Key_Front", (-0.75, -0.95, 0.45), target, 28.0, (1.00, 1.25), (1.0, 0.97, 0.92), col_dark)
    add_area_light("Dark_Fill_Side", (0.92, -0.45, 0.05), target, 7.5, (1.30, 1.30), (0.78, 0.88, 1.0), col_dark)
    add_area_light("Dark_Rim_Cool", (-0.35, 1.08, 0.42), target, 26.0, (0.95, 1.25), (0.84, 0.92, 1.0), col_dark)
    col_dark.hide_render = True
    col_dark.hide_viewport = True

    scene = bpy.context.scene
    configure_world(scene, is_dark=False)
    scene["bg_netter_light"] = "#F2ECE0"
    scene["bg_reels_dark"] = "#12161E"


def main():
    out_path = os.environ.get("NETTER_MATERIALS_OUT", DEFAULT_OUT_PATH)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    ng = build_shader_control_group()
    for name, spec in MATERIAL_SPECS.items():
        create_material(name, spec, ng)
    create_studios()

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -0.30

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=out_path)
    print(f"Saved {len(MATERIAL_SPECS)} materials + 2 studio rigs -> {out_path}")


if __name__ == "__main__":
    main()
