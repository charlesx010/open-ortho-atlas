"""Renders Cycles/AgX articulation audit poses for BOTH limbs (4 poses each).

Usage:
  blender -b --factory-startup --python pipeline/blender/render_articulation_previews.py
"""
import math
import os
import sys

import bpy
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
import atlas_loader as atlas

ATLAS_ROOT = "/home/antigravity/atlas-ortopedico-3d"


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
    if not found:
        return Vector((-0.1, -0.1, -0.1)), Vector((0.1, 0.1, 0.1))
    return mn, mx


def frame_eval(objs, view_dir, res=(680, 680), margin=1.24, lens_mm=58.0, center_override=None, half_extent_override=None):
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

    dist_w = (half_w * margin) / max(math.tan(fov_h / 2.0), 1e-4)
    dist_h = (half_h * margin) / max(math.tan(fov_v / 2.0), 1e-4)
    dist = max(dist_w, dist_h) + half_d * 0.85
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


def render_to(out_path, res=(680, 680), samples=18):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    scene = bpy.context.scene
    scene.render.resolution_x = res[0]
    scene.render.resolution_y = res[1]
    scene.render.resolution_percentage = 100
    scene.cycles.samples = samples
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    print(f"Rendered -> {out_path}")


def render_upper_limb():
    raw = os.path.join(ATLAS_ROOT, "regioes/01_membro_superior/previews/raw_art")
    atlas.load_region("01_membro_superior", side="R", include_context=True, style="clinical_light")

    # 1) Abdução 90°
    atlas.set_pose_preset("abduction_90")
    show_only(["L1", "L2", "L3", "L4a", "L4b", "L5", "L7"])
    frame_eval([o for o in bpy.data.objects if o.type == "MESH" and not o.hide_render], (0.05, -0.99, 0.08))
    render_to(os.path.join(raw, "ul_1_abd90.png"))

    # 2) Kocher Pronação 80° (close-up cotovelo lateral)
    atlas.set_pose_preset("kocher_pronation")
    show_only(["L1", "L2", "L3", "L4b", "L5", "L7"])
    atlas.highlight(["nerve.radial.R", "artery.radial.R"], color="danger", strength=0.45)
    frame_eval([o for o in bpy.data.objects if o.get("atlas_id") in ("bone.radius.R", "bone.ulna.R")], (-0.82, -0.52, 0.18), margin=1.35)
    render_to(os.path.join(raw, "ul_2_kocher_pron80.png"))

    # 3) Cadeira de Praia + Pele translúcida
    atlas.set_pose_preset("beach_chair")
    show_only(["L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7", "L8a", "L8b"], ghosts={"L8b": 0.44, "L8a": 0.50})
    frame_eval([o for o in bpy.data.objects if o.type == "MESH" and not o.hide_render], (-0.42, -0.90, 0.12))
    render_to(os.path.join(raw, "ul_3_beach_chair_skin.png"))

    # 4) Flexão 100° Osso + Vascular + Nervo
    atlas.set_pose({"shoulder_flex": 25, "elbow_flex": 100, "forearm_pronation": 40})
    show_only(["L1", "L2", "L5", "L6", "L7"])
    frame_eval([o for o in bpy.data.objects if o.type == "MESH" and not o.hide_render], (-0.68, -0.72, 0.12))
    render_to(os.path.join(raw, "ul_4_flex100_neurovasc.png"))


def render_lower_limb():
    raw = os.path.join(ATLAS_ROOT, "regioes/02_membro_inferior/previews/raw_art")
    atlas.load_region("02_membro_inferior", side="R", include_context=True, style="clinical_light")

    # 1) Kocher-Langenbeck (Ciático)
    atlas.set_pose_preset("kocher_langenbeck_safe")
    show_only(["L1", "L2", "L3", "L4b", "L5", "L7"])
    atlas.highlight(["nerve.sciatic.R"], color="nerve", strength=0.68)
    frame_eval([o for o in bpy.data.objects if o.type == "MESH" and not o.hide_render], (-0.58, 0.80, 0.12))
    render_to(os.path.join(raw, "ll_1_kocher_langenbeck.png"))

    # 2) ATJ / Joelho 90° (patela acoplada)
    atlas.set_pose_preset("tka_flexion_90")
    show_only(["L1", "L2", "L3", "L4a", "L4b", "L5", "L7"])
    atlas.highlight(["ligament.patellar.R"], color="alert", strength=0.52)
    frame_eval([o for o in bpy.data.objects if o.get("atlas_id") in ("bone.femur.R", "bone.patella.R", "bone.tibia.R")], (-0.78, -0.58, 0.14), margin=1.18)
    render_to(os.path.join(raw, "ll_2_tka_knee90.png"))

    # 3) FABER / Patrick + Pele translúcida
    atlas.set_pose_preset("faber_patrick")
    show_only(["L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7", "L8a", "L8b"], ghosts={"L8b": 0.44, "L8a": 0.50})
    frame_eval([o for o in bpy.data.objects if o.type == "MESH" and not o.hide_render], (-0.28, -0.95, 0.12))
    render_to(os.path.join(raw, "ll_3_faber_skin.png"))

    # 4) Tornozelo (Plantiflexão + Inversão)
    atlas.set_pose_preset("anterior_drawer_ankle")
    show_only(["L1", "L2", "L3", "L4a", "L4b", "L6", "L7"])
    atlas.highlight(["nerve.sural.R"], color="nerve", strength=0.68)
    foot_objs = [o for o in bpy.data.objects if o.type == "MESH" and o.get("layer") == "L1" and o.get("atlas_id") not in ("bone.hip_bone.R", "bone.femur.R", "bone.patella.R")]
    mn, mx = eval_bbox(foot_objs)
    center = Vector(((mn.x + mx.x) * 0.5, (mn.y + mx.y) * 0.5, mn.z + 0.12))
    frame_eval(foot_objs, (-0.92, -0.35, 0.15), center_override=center, half_extent_override=0.16)
    render_to(os.path.join(raw, "ll_4_ankle_inv.png"))


def main():
    render_upper_limb()
    render_lower_limb()
    print("\nARTICULATION PREVIEWS RENDER COMPLETE!")


if __name__ == "__main__":
    main()
