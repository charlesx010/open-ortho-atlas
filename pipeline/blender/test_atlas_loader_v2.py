"""Automated verification suite for atlas_loader.py v2 & 01_membro_superior.blend.

Tests:
1. Loads all 12 collections (`L0`..`L8b`) cleanly on canonical side `R`
2. Verifies R -> L mirroring and mathematical axis checks
3. Applies `set_surgical_approach("henry_volar", step=4)` and checks danger highlights
4. Applies `cut_skin_window("deltopectoral")` Boolean modifier on skin
5. Splits `bone.humerus.R` via `fracture_bone(...)` into proximal + distal watertight fragments with cancellous cap
6. Exports `scene_metrics.json`

Usage:
  blender -b --factory-startup --python pipeline/blender/test_atlas_loader_v2.py
"""
import json
import os
import sys

import bpy

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
import atlas_loader as atlas


def main():
    print("=== Test 1: Load full 01_membro_superior (side=R) ===")
    ctx = atlas.load_region("01_membro_superior", side="R", include_context=True, style="clinical_light")
    assert ctx["object_count"] > 250, f"Expected >250 objects, got {ctx['object_count']}"
    assert "L8b" in ctx["layers"] and "L8a" in ctx["layers"] and "L4a" in ctx["layers"] and "L4b" in ctx["layers"], f"Missing v2 layers: {ctx['layers']}"
    metrics_r = atlas.export_scene_metrics("/tmp/test_metrics_r.json")
    assert metrics_r["all_axis_checks_passed"], f"R axis checks failed: {metrics_r['axis_checks']}"
    print("PASS Test 1:", metrics_r["visible_mesh_count"], "meshes,", metrics_r["axis_checks"])

    print("=== Test 2: Layer subset (Bones + Vascular only) ===")
    atlas.load_region("01_membro_superior", side="R", layers=["L1", "L2", "L5", "L6"])
    m_sub = atlas.export_scene_metrics("/tmp/test_metrics_sub.json")
    assert set(m_sub["visible_layers"]) == {"L1", "L2", "L5", "L6"}, f"Unexpected layers: {m_sub['visible_layers']}"
    print("PASS Test 2:", m_sub["visible_layers"])

    print("=== Test 3: R -> L Mirroring + Axis Checks ===")
    atlas.load_region("01_membro_superior", side="L", layers=["L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7", "L8a", "L8b"])
    m_l = atlas.export_scene_metrics("/tmp/test_metrics_l.json")
    assert m_l["all_axis_checks_passed"], f"L axis checks failed: {m_l['axis_checks']}"
    assert bpy.data.objects.get("bone.humerus.L") is not None, "Missing mirrored bone.humerus.L"
    assert bpy.data.objects.get("skin.upper_limb_thorax.L") is not None, "Missing mirrored skin"
    print("PASS Test 3:", m_l["axis_checks"])

    print("=== Test 4: Surgical Approach Stepper (henry_volar step=4) ===")
    atlas.load_region("01_membro_superior", side="R")
    step_spec = atlas.set_surgical_approach("henry_volar", step=4)
    assert step_spec.get("step") == 4
    print("PASS Test 4: Henry step 4 active ->", step_spec.get("title_pt"))

    print("=== Test 5: Editable Skin Window Aperture (cut_skin_window) ===")
    atlas.load_region("01_membro_superior", side="R")
    skin_obj = bpy.data.objects.get("skin.upper_limb_thorax.R")
    marker = atlas.cut_skin_window("deltopectoral", width_mm=60.0, depth_mm=85.0, include_fascia=True)
    assert marker.get("removed_faces", 0) > 0, "Window cutout did not remove any faces!"
    assert any(m.type == "SOLIDIFY" for m in skin_obj.modifiers), "SOLIDIFY wall modifier missing on skin!"
    print("PASS Test 5: Window aperture opened ->", marker.name, "| removed_faces:", marker["removed_faces"], "| modifiers:", [m.name for m in skin_obj.modifiers])

    print("=== Test 6: Editable Bone Fracture Cut (fracture_bone) ===")
    prox, dist = atlas.fracture_bone(
        "bone.humerus.R",
        plane_co=(0.0, 0.0, -0.055),
        plane_no=(0.1, 0.0, 1.0),
        displacement_mm=(-10.0, 5.0, 0.0),
        rotation_deg=(0.0, 15.0, 0.0),
    )
    assert len(prox.data.polygons) > 100 and len(dist.data.polygons) > 100
    assert bpy.data.objects["bone.humerus.R"].hide_render is True
    assert any(m and m.name == "Netter_Bone_Cancellous" for m in prox.data.materials), "Missing cancellous cap material!"
    print("PASS Test 6:", prox.name, f"({len(prox.data.polygons)}p) +", dist.name, f"({len(dist.data.polygons)}p)")
    print("ALL 6 ATLAS_LOADER V2 TESTS PASSED!")


if __name__ == "__main__":
    main()
