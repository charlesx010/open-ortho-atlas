"""Renders headless Cycles/AgX visual audit views for `02_membro_inferior.blend`.

Generates raw renders in `/home/antigravity/atlas-ortopedico-3d/regioes/02_membro_inferior/previews/raw/`:
- Sheet 1 (5-panel full lower limb progression)
- Sheet 2 (4 regional close-ups: hip ant, hip post/sciatic, knee ACL/menisci, ankle lateral/sural/retinacula)
- Sheet 3 (Skin ant, skin post, fascia L8a, editable surgical window for direct_anterior_hip)

Usage:
  blender -b --factory-startup --python pipeline/blender/render_lower_limb_previews.py
"""
import math
import os
import sys

import bpy
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
import atlas_loader as atlas

RAW_DIR = "/home/antigravity/atlas-ortopedico-3d/regioes/02_membro_inferior/previews/raw"


def render_view(name, res=(500, 900), samples=20):
    scene = bpy.context.scene
    scene.render.resolution_x = res[0]
    scene.render.resolution_y = res[1]
    scene.render.resolution_percentage = 100
    scene.cycles.samples = samples
    scene.render.image_settings.file_format = "PNG"
    out = os.path.join(RAW_DIR, f"{name}.png")
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    print(f"Rendered -> {out}")


def frame_region(center, half_extent, view_dir, res=(720, 720), lens_mm=65.0):
    c = Vector(center)
    d = Vector(view_dir).normalized()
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
    fov_h = 2.0 * math.atan(36.0 / (2.0 * lens_mm))
    fov_v = 2.0 * math.atan(math.tan(fov_h / 2.0) / ar) if ar >= 1.0 else fov_h
    if ar < 1.0:
        fov_h = 2.0 * math.atan(math.tan(fov_v / 2.0) * ar)
    dist = max(half_extent / math.tan(fov_h / 2.0), half_extent / math.tan(fov_v / 2.0)) * 1.15 + half_extent * 0.6
    cam.location = c + d * dist
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam


def main():
    os.makedirs(RAW_DIR, exist_ok=True)
    ctx = atlas.load_region("02_membro_inferior", side="R", include_context=True, style="clinical_light")
    cat = ctx["catalog"]
    piv = cat.get("joint_pivots_mm", {})
    p_hip = Vector(piv.get("hip_center", [0, 0, 0])) / 1000.0
    p_knee = Vector(piv.get("knee_bicondylar", [0, 0, -415])) / 1000.0
    p_ankle = Vector(piv.get("ankle_talar_dome", [0, 0, -795])) / 1000.0

    # --- Sheet 1: 5-panel Full Lower Limb Progression ---
    combos = [
        ("prog_1_bones", ["L1", "L2", "L1_contexto"], {"L1_contexto": 0.45}),
        ("prog_2_bones_vasc", ["L1", "L2", "L5", "L6"], {}),
        ("prog_3_bones_vasc_nerve", ["L1", "L2", "L5", "L6", "L7"], {}),
        ("prog_4_all_no_skin", ["L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7"], {}),
        ("prog_5_full_skin", ["L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7", "L8a", "L8b"], {"L8b": 0.45, "L8a": 0.55}),
    ]
    for cname, layers, ghosts in combos:
        atlas.reset_materials()
        for lc in atlas.LAYER_COLLECTIONS:
            if lc != "L0":
                atlas.set_layer_visibility(lc, False)
        for lc in layers:
            atlas.set_layer_visibility(lc, True)
        for lc, alpha in ghosts.items():
            atlas.set_ghost(lc, alpha=alpha)
        atlas.frame_camera(view="anterior", target="L1", margin=1.18, aspect=(5, 9), lens_mm=65.0)
        render_view(cname, res=(500, 900), samples=20)

    # --- Sheet 2: 4 Regional Close-ups ---
    # 1) Hip Anterior (femoral, MCFA/LCFA, labrum)
    atlas.reset_materials()
    for lc in atlas.LAYER_COLLECTIONS:
        if lc != "L0":
            atlas.set_layer_visibility(lc, False)
    for lc in ("L1", "L2", "L3", "L4b", "L5", "L6", "L7"):
        atlas.set_layer_visibility(lc, True)
    atlas.set_objects_visibility(["capsule.hip_joint.R", "muscle.iliacus.R", "muscle.psoas_major.R"], False)
    atlas.highlight(["artery.medial_circumflex_femoral.R", "artery.femoral.R"], color="artery", strength=0.55)
    frame_region(p_hip + Vector((0.01, -0.01, -0.02)), 0.145, (-0.30, -0.94, 0.10), res=(720, 720))
    render_view("close_hip_ant", res=(720, 720), samples=24)

    # 2) Hip Posterior (sciatic nerve, piriformis, short rotators)
    atlas.reset_materials()
    for lc in atlas.LAYER_COLLECTIONS:
        if lc != "L0":
            atlas.set_layer_visibility(lc, False)
    for lc in ("L1", "L2", "L3", "L4b", "L5", "L7"):
        atlas.set_layer_visibility(lc, True)
    atlas.highlight("nerve.sciatic.R", color="nerve", strength=0.65)
    frame_region(p_hip + Vector((-0.01, 0.02, -0.01)), 0.155, (-0.42, 0.90, 0.10), res=(720, 720))
    render_view("close_hip_post", res=(720, 720), samples=24)

    # 3) Knee Anterior (ACL, PCL, menisci, patellar ligament ghosted)
    atlas.reset_materials()
    for lc in atlas.LAYER_COLLECTIONS:
        if lc != "L0":
            atlas.set_layer_visibility(lc, False)
    for lc in ("L1", "L2", "L3", "L5", "L7"):
        atlas.set_layer_visibility(lc, True)
    atlas.set_objects_visibility(["capsule.knee_joint.R", "bone.patella.R"], False)
    atlas.set_ghost("ligament.patellar.R", alpha=0.28)
    atlas.highlight(["ligament.anterior_cruciate.R"], color="danger", strength=0.58)
    frame_region(p_knee + Vector((0.0, -0.005, 0.0)), 0.115, (-0.28, -0.94, 0.18), res=(720, 720))
    render_view("close_knee_ant", res=(720, 720), samples=24)

    # 4) Ankle Lateral (ATFL, CFL, sural nerve, fibular retinacula)
    atlas.reset_materials()
    for lc in atlas.LAYER_COLLECTIONS:
        if lc != "L0":
            atlas.set_layer_visibility(lc, False)
    for lc in ("L1", "L2", "L3", "L4a", "L4b", "L6", "L7", "L8a"):
        atlas.set_layer_visibility(lc, True)
    atlas.set_ghost("L8a", alpha=0.45)
    atlas.highlight(["nerve.sural.R"], color="nerve", strength=0.68)
    frame_region(p_ankle + Vector((-0.015, 0.0, -0.015)), 0.125, (-0.94, -0.28, 0.12), res=(720, 720))
    render_view("close_ankle_lat", res=(720, 720), samples=24)

    # --- Sheet 3: Skin, Fascia & Real Editable Boolean Cutout ---
    atlas.reset_materials()
    for lc in atlas.LAYER_COLLECTIONS:
        if lc != "L0":
            atlas.set_layer_visibility(lc, False)
    atlas.set_layer_visibility("L8b", True)
    atlas.frame_camera(view="anterior", target="L8b", margin=1.15, aspect=(5, 9), lens_mm=65.0)
    render_view("skin_ant", res=(520, 920), samples=24)

    atlas.frame_camera(view="posterior", target="L8b", margin=1.15, aspect=(5, 9), lens_mm=65.0)
    render_view("skin_post", res=(520, 920), samples=24)

    atlas.reset_materials()
    for lc in atlas.LAYER_COLLECTIONS:
        if lc != "L0":
            atlas.set_layer_visibility(lc, False)
    for lc in ("L1", "L4a", "L4b", "L8a"):
        atlas.set_layer_visibility(lc, True)
    atlas.frame_camera(view="anterior", target="L1", margin=1.16, aspect=(5, 9), lens_mm=65.0)
    render_view("fascia_ant", res=(520, 920), samples=24)

    approaches_raw = cat.get("surgical_approaches", [])
    has_dah = (
        "direct_anterior_hip" in approaches_raw
        if isinstance(approaches_raw, dict)
        else any(a.get("id") == "direct_anterior_hip" for a in approaches_raw)
    )
    if has_dah:
        atlas.reset_materials()
        for lc in atlas.LAYER_COLLECTIONS:
            if lc != "L0":
                atlas.set_layer_visibility(lc, False)
        for lc in ("L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7", "L8a", "L8b"):
            atlas.set_layer_visibility(lc, True)
        atlas.cut_skin_window("direct_anterior_hip", width_mm=64.0, depth_mm=105.0, include_fascia=True)
        atlas.highlight("nerve.lateral_femoral_cutaneous.R", color="nerve", strength=0.72)
        frame_region(p_hip + Vector((-0.02, -0.02, -0.03)), 0.165, (-0.52, -0.84, 0.12), res=(720, 920))
        render_view("window_dah", res=(720, 920), samples=24)


if __name__ == "__main__":
    main()
