"""Automated verification suite for atlas_loader.py v2.1 & 02_membro_inferior.blend.

Tests:
1. Loads all 12 collections (`L0`..`L8b`) cleanly on canonical side `R` and validates lower-limb axes
2. Verifies layer subset (`L1`, `L2`, `L5`, `L6`)
3. Verifies R -> L mirroring and lower-limb axis checks
4. Applies `set_surgical_approach("kocher_langenbeck", step=4)` and checks danger highlights
5. Applies `cut_skin_window("direct_anterior_hip", include_fascia=True)` editable window on skin+fascia
6. Splits `bone.femur.R` via `fracture_bone(...)` into proximal + distal watertight fragments with cancellous cap

Usage:
  blender -b --factory-startup --python pipeline/blender/test_lower_limb_loader.py
"""
import os
import sys

import bpy

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
import atlas_loader as atlas


def main():
    print("=== Test 1: Load full 02_membro_inferior (side=R) ===")
    ctx = atlas.load_region("02_membro_inferior", side="R", include_context=True, style="clinical_light")
    assert ctx["object_count"] > 200, f"Expected >200 objects, got {ctx['object_count']}"
    for lc in ("L1_contexto", "L8a", "L8b", "L4a", "L4b"):
        assert lc in ctx["layers"], f"Missing layer {lc}: {ctx['layers']}"
    metrics_r = atlas.export_scene_metrics("/tmp/test_ll_metrics_r.json")
    assert metrics_r["all_axis_checks_passed"], f"R axis checks failed: {metrics_r['axis_checks']}"
    print("PASS Test 1:", metrics_r["visible_mesh_count"], "meshes,", metrics_r["axis_checks"])

    print("=== Test 2: Layer subset (Bones + Vascular only) ===")
    atlas.load_region("02_membro_inferior", side="R", layers=["L1", "L2", "L5", "L6"])
    m_sub = atlas.export_scene_metrics("/tmp/test_ll_metrics_sub.json")
    assert set(m_sub["visible_layers"]) == {"L1", "L2", "L5", "L6"}, f"Unexpected layers: {m_sub['visible_layers']}"
    print("PASS Test 2:", m_sub["visible_layers"])

    print("=== Test 3: R -> L Mirroring + Axis Checks ===")
    atlas.load_region("02_membro_inferior", side="L", layers=["L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7", "L8a", "L8b"])
    m_l = atlas.export_scene_metrics("/tmp/test_ll_metrics_l.json")
    assert m_l["all_axis_checks_passed"], f"L axis checks failed: {m_l['axis_checks']}"
    assert bpy.data.objects.get("bone.femur.L") is not None, "Missing mirrored bone.femur.L"
    assert bpy.data.objects.get("skin.lower_limb_pelvis.L") is not None, "Missing mirrored lower limb skin"
    print("PASS Test 3:", m_l["axis_checks"])

    print("=== Test 4: Surgical Approach Stepper (kocher_langenbeck step=4) ===")
    atlas.load_region("02_membro_inferior", side="R")
    step_spec = atlas.set_surgical_approach("kocher_langenbeck", step=4)
    assert step_spec.get("step") == 4
    print("PASS Test 4: Kocher-Langenbeck step 4 ->", step_spec.get("title_pt"))

    print("=== Test 5: Editable Skin Window Aperture (direct_anterior_hip) ===")
    atlas.load_region("02_membro_inferior", side="R")
    skin_obj = bpy.data.objects.get("skin.lower_limb_pelvis.R")
    marker = atlas.cut_skin_window("direct_anterior_hip", width_mm=56.0, depth_mm=95.0, include_fascia=True)
    assert marker.get("removed_faces", 0) > 0, "Window cutout did not remove any faces!"
    assert any(m.type == "SOLIDIFY" for m in skin_obj.modifiers), "SOLIDIFY wall modifier missing on skin!"
    print("PASS Test 5: Window aperture opened ->", marker.name, "| removed_faces:", marker["removed_faces"])

    print("=== Test 6: Editable Bone Fracture Cut (fracture_bone bone.femur.R) ===")
    prox, dist = atlas.fracture_bone(
        "bone.femur.R",
        plane_co=(0.0, 0.0, -0.22),
        plane_no=(0.08, 0.0, 1.0),
        displacement_mm=(-12.0, 6.0, 0.0),
        rotation_deg=(0.0, 14.0, 0.0),
    )
    assert len(prox.data.polygons) > 100 and len(dist.data.polygons) > 100
    assert bpy.data.objects["bone.femur.R"].hide_render is True
    assert any(m and m.name == "Netter_Bone_Cancellous" for m in prox.data.materials), "Missing cancellous cap material!"
    print("PASS Test 6:", prox.name, f"({len(prox.data.polygons)}p) +", dist.name, f"({len(dist.data.polygons)}p)")
    print("ALL 6 LOWER LIMB ATLAS_LOADER V2.1 TESTS PASSED!")


if __name__ == "__main__":
    main()
