"""Renders headless Cycles/AgX visual audit views for `03_coluna_vertebral.blend`.

Usage:
  blender -b --factory-startup --python pipeline/blender/render_spine_previews.py
"""
import math
import os
import sys

import bpy
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
import atlas_loader as atlas

RAW_DIR = "/home/antigravity/atlas-ortopedico-3d/regioes/03_coluna_vertebral/previews/raw"


def eval_bbox(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    found = False
    for o in objs:
        if o.type != "MESH" or o.hide_render:
            continue
        ev = o.evaluated_get(dg)
        for corner in ev.bound_box:
            p = ev.matrix_world @ Vector(corner)
            mn.x, mn.y, mn.z = min(mn.x, p.x), min(mn.y, p.y), min(mn.z, p.z)
            mx.x, mx.y, mx.z = max(mx.x, p.x), max(mx.y, p.y), max(mx.z, p.z)
            found = True
    return (mn, mx) if found else (Vector((-0.1, -0.1, -0.1)), Vector((0.1, 0.1, 0.1)))


def frame_objs(objs, view_dir, res=(500, 900), margin=1.18, lens_mm=60.0, center_override=None, half_extent_override=None):
    mn, mx = eval_bbox(objs)
    center = Vector(center_override) if center_override is not None else (mn + mx) * 0.5
    cam_dir = Vector(view_dir).normalized()
    world_up = Vector((0.0, 0.0, 1.0)) if abs(cam_dir.z) < 0.92 else Vector((0.0, 1.0, 0.0))
    right = world_up.cross(cam_dir).normalized()
    up = cam_dir.cross(right).normalized()
    if half_extent_override is not None:
        half_w = half_h = half_d = float(half_extent_override)
    else:
        corners = [Vector((x, y, z)) - center for x in (mn.x, mx.x) for y in (mn.y, mx.y) for z in (mn.z, mx.z)]
        half_w = max(abs(c.dot(right)) for c in corners)
        half_h = max(abs(c.dot(up)) for c in corners)
        half_d = max(abs(c.dot(cam_dir)) for c in corners)

    cam = bpy.data.objects.get("Atlas_Camera")
    if cam is None:
        cd = bpy.data.cameras.new("Atlas_Camera")
        cam = bpy.data.objects.new("Atlas_Camera", cd)
        bpy.context.scene.collection.objects.link(cam)
    cam.data.lens = lens_mm
    cam.data.sensor_width = 36.0
    cam.data.clip_start = 0.005
    cam.data.clip_end = 10.0
    ar = res[0] / float(res[1])
    if ar >= 1.0:
        fov_h = 2.0 * math.atan(36.0 / (2.0 * lens_mm))
        fov_v = 2.0 * math.atan(math.tan(fov_h / 2.0) / ar)
    else:
        fov_v = 2.0 * math.atan(36.0 / (2.0 * lens_mm))
        fov_h = 2.0 * math.atan(math.tan(fov_v / 2.0) * ar)
    dist = max((half_w * margin) / max(math.tan(fov_h / 2.0), 1e-4), (half_h * margin) / max(math.tan(fov_v / 2.0), 1e-4)) + half_d * 0.85
    cam.location = center + cam_dir * dist
    cam.rotation_euler = (-cam_dir).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam


def show_only(layers, ghosts=None):
    atlas.reset_materials()
    for lc in atlas.LAYER_COLLECTIONS:
        if lc != "L0":
            atlas.set_layer_visibility(lc, False)
    for lc in layers:
        atlas.set_layer_visibility(lc, True)
    if ghosts:
        for lc, a in ghosts.items():
            atlas.set_ghost(lc, alpha=a)


def render_to(name, res=(500, 900), samples=18):
    os.makedirs(RAW_DIR, exist_ok=True)
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.cycles.samples = samples
    scene.render.image_settings.file_format = "PNG"
    out = os.path.join(RAW_DIR, f"{name}.png")
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    print(f"Rendered -> {out}")


def main():
    ctx = atlas.load_region("03_coluna_vertebral", side="R", include_context=True, style="clinical_light")
    piv = ctx["catalog"]["joint_pivots_mm"]
    p_c12 = Vector(piv["cervical_c1_c2"]) / 1000.0
    p_t12l1 = Vector(piv["thoracolumbar_t12_l1"]) / 1000.0
    p_l45 = Vector(piv["lumbar_l4_l5"]) / 1000.0
    p_l5s1 = Vector(piv["lumbosacral_l5_s1"]) / 1000.0

    # Sheet 1: 5-panel progression
    for name, layers, ghosts, vd in [
        ("prog_1_bones", ["L1", "L2", "L1_contexto"], {"L1_contexto": 0.35}, (-0.88, -0.45, 0.06)),
        ("prog_2_bones_vasc", ["L1", "L2", "L5", "L6"], None, (-0.32, -0.94, 0.05)),
        ("prog_3_bones_vasc_nerve", ["L1", "L2", "L5", "L6", "L7"], None, (-0.65, -0.75, 0.06)),
        ("prog_4_all_no_skin", ["L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7"], None, (-0.36, 0.92, 0.08)),
        ("prog_5_full_skin", ["L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7", "L8a", "L8b"], {"L8b": 0.45, "L8a": 0.55}, (-0.42, 0.90, 0.08)),
    ]:
        show_only(layers, ghosts)
        bones = [o for o in bpy.data.objects if o.type == "MESH" and o.get("layer") in ("L1", "L2")]
        frame_objs(bones, vd, res=(500, 900), margin=1.20)
        render_to(name, res=(500, 900), samples=18)

    # Sheet 2: 4 regional close-ups
    show_only(["L1", "L2", "L3", "L5", "L7"])
    atlas.highlight(["artery.vertebral_artery.R", "artery.vertebral_artery.L"], color="artery", strength=0.6)
    frame_objs([], (-0.62, 0.78, 0.14), res=(680, 680), center_override=p_c12, half_extent_override=0.095)
    render_to("close_c1c2", res=(680, 680), samples=22)

    show_only(["L1", "L2", "L3", "L5", "L7"])
    atlas.highlight(["nerve.white_matter_of_spinal_cord.M"], color="nerve", strength=0.65)
    frame_objs([], (-0.95, 0.25, 0.08), res=(680, 680), center_override=p_t12l1, half_extent_override=0.13)
    render_to("close_t12l1", res=(680, 680), samples=22)

    show_only(["L1", "L2", "L3", "L7"])
    atlas.highlight(["disc.nucleus_l4_l5.M", "ligament.ligamenta_flava.M", "nerve.cauda_equina.M"], color="alert", strength=0.55)
    frame_objs([], (-0.82, 0.56, 0.12), res=(680, 680), center_override=p_l45, half_extent_override=0.10)
    render_to("close_l4l5", res=(680, 680), samples=22)

    show_only(["L1", "L2", "L5", "L6"])
    atlas.highlight(["vein.common_iliac_vein.L", "artery.abdominal_aorta.M"], color="danger", strength=0.52)
    frame_objs([], (0.28, -0.95, 0.12), res=(680, 680), center_override=p_l5s1 + Vector((0, 0, 0.04)), half_extent_override=0.135)
    render_to("close_l5s1_alif", res=(680, 680), samples=22)

    # Sheet 3: 4 articulation poses
    for name, preset, layers, ghosts, vd in [
        ("pose_1_lumbar_flex", "lumbar_flexion", ["L1", "L2", "L3", "L7"], None, (-0.98, -0.14, 0.06)),
        ("pose_2_cervical_acdf", "cervical_acdf_ext", ["L1", "L2", "L3", "L5", "L7"], None, (-0.82, -0.56, 0.08)),
        ("pose_3_axial_rot", "axial_rotation_r", ["L1", "L2", "L3", "L4b", "L5"], None, (-0.38, -0.92, 0.10)),
        ("pose_4_flex_skin", "lumbar_flexion", ["L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7", "L8a", "L8b"], {"L8b": 0.44, "L8a": 0.50}, (-0.92, 0.38, 0.08)),
    ]:
        atlas.set_pose_preset(preset)
        show_only(layers, ghosts)
        bones = [o for o in bpy.data.objects if o.type == "MESH" and o.get("layer") in ("L1", "L2")]
        frame_objs(bones, vd, res=(680, 680), margin=1.22)
        render_to(name, res=(680, 680), samples=18)

    print("SPINE PREVIEWS RENDER COMPLETE!")


if __name__ == "__main__":
    main()
