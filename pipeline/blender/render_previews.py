"""Renders headless Cycles/AgX visual audit views for `01_membro_superior.blend`.

Generates raw renders in `/home/antigravity/atlas-ortopedico-3d/regioes/01_membro_superior/previews/raw/`:
- Sheet 1 (5-panel full limb progression): bones, bones_vasc, bones_vasc_nerve, all_deep_nv, full_with_skin
- Sheet 2 (4 regional close-ups): shoulder_ant, elbow_ant, forearm_henry, hand_carpal
- Sheet 3 (Skin, Fascia & Editable Boolean Cutout): skin_ant, skin_post, fascia_ant, window_deltopec

Usage:
  blender -b --factory-startup --python pipeline/blender/render_previews.py
"""
import os
import sys

import bpy
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
import atlas_loader as atlas

RAW_DIR = "/home/antigravity/atlas-ortopedico-3d/regioes/01_membro_superior/previews/raw"


def render_view(name, res=(600, 960), samples=24):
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
    import math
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
    ctx = atlas.load_region("01_membro_superior", side="R", style="clinical_light")
    cat = ctx["catalog"]
    piv = cat.get("joint_pivots_mm", {})
    p_gh = Vector(piv.get("shoulder_gh", [0, 0, 0])) / 1000.0
    p_el = Vector(piv.get("elbow_trochlea", [-65, -10, -295])) / 1000.0
    p_wr = Vector(piv.get("wrist_radiocarpal", [-105, -20, -535])) / 1000.0

    only_skin = os.environ.get("ONLY_SKIN") == "1"

    # --- Sheet 1: 5-panel Full Upper Limb Progression ---
    combos = [
        ("prog_1_bones", ["L1", "L2"], {}),
        ("prog_2_bones_vasc", ["L1", "L2", "L5", "L6"], {}),
        ("prog_3_bones_vasc_nerve", ["L1", "L2", "L5", "L6", "L7"], {}),
        ("prog_4_all_no_skin", ["L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7"], {}),
        ("prog_5_full_skin", ["L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7", "L8a", "L8b"], {"L8b": 0.45}),
    ]
    for cname, layers, ghosts in combos:
        if only_skin and cname != "prog_5_full_skin":
            continue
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

    if not only_skin:
        # --- Sheet 2: 4 Regional Close-ups ---
        atlas.reset_materials()
        for lc in ("L1_contexto", "L8a", "L8b"):
            atlas.set_layer_visibility(lc, False)
        for lc in ("L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7"):
            atlas.set_layer_visibility(lc, True)
        atlas.set_objects_visibility([
            "muscle.pectoralis_major_clavicular.R",
            "muscle.pectoralis_major_sternocostal.R",
            "muscle.pectoralis_major_abdominal.R",
            "muscle.deltoid_clavicular.R",
            "muscle.deltoid_acromial.R",
        ], False)
        frame_region(p_gh + Vector((0.02, 0.0, -0.02)), 0.135, (0.28, -0.94, 0.10), res=(720, 720))
        render_view("close_shoulder_ant", res=(720, 720), samples=24)

        atlas.reset_materials()
        for lc in ("L1_contexto", "L8a", "L8b"):
            atlas.set_layer_visibility(lc, False)
        for lc in ("L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7"):
            atlas.set_layer_visibility(lc, True)
        frame_region(p_el + Vector((0.0, -0.01, -0.01)), 0.115, (-0.18, -0.97, 0.10), res=(720, 720))
        render_view("close_elbow_ant", res=(720, 720), samples=24)

        atlas.reset_materials()
        for lc in ("L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7"):
            atlas.set_layer_visibility(lc, True)
        atlas.set_layer_visibility("L8a", False)
        atlas.set_layer_visibility("L8b", False)
        atlas.set_ghost("muscle.brachioradialis.R", alpha=0.22)
        atlas.highlight("artery.radial.R", color="danger", strength=0.65)
        frame_region(p_wr + Vector((0.005, 0.0, 0.065)), 0.115, (-0.10, -0.99, 0.06), res=(720, 720))
        render_view("close_forearm_henry", res=(720, 720), samples=24)

        atlas.reset_materials()
        for lc in atlas.LAYER_COLLECTIONS:
            if lc != "L0":
                atlas.set_layer_visibility(lc, False)
        for lc in ("L1", "L2", "L3", "L5", "L7", "L8a"):
            atlas.set_layer_visibility(lc, True)
        atlas.set_ghost("L8a", alpha=0.35)
        atlas.highlight("nerve.median.R", color="nerve", strength=0.65)
        frame_region(p_wr + Vector((0.0, -0.01, -0.085)), 0.105, (0.04, -0.99, -0.04), res=(720, 720))
        render_view("close_hand_carpal", res=(720, 720), samples=24)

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

    if not only_skin:
        atlas.reset_materials()
        for lc in ("L1", "L4a", "L4b", "L8a"):
            atlas.set_layer_visibility(lc, True)
        atlas.set_layer_visibility("L8b", False)
        atlas.frame_camera(view="anterior", target="L1", margin=1.16, aspect=(5, 9), lens_mm=65.0)
        render_view("fascia_ant", res=(520, 920), samples=24)

    approaches_raw = cat.get("surgical_approaches", [])
    has_deltopec = (
        "deltopectoral" in approaches_raw
        if isinstance(approaches_raw, dict)
        else any(a.get("id") == "deltopectoral" for a in approaches_raw)
    )
    if has_deltopec:
        atlas.reset_materials()
        for lc in ("L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7", "L8a", "L8b"):
            atlas.set_layer_visibility(lc, True)
        atlas.cut_skin_window("deltopectoral", width_mm=68.0, depth_mm=95.0, include_fascia=True)
        atlas.highlight("vein.cephalic.R", color="vein", strength=0.72)
        frame_region(p_gh + Vector((0.02, -0.02, -0.03)), 0.145, (-0.36, -0.92, 0.12), res=(720, 920))
        render_view("window_deltopec", res=(720, 920), samples=24)


if __name__ == "__main__":
    main()
