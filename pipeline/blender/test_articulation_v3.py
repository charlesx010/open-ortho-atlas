"""Automated biomechanical articulation test suite for Open Ortho Atlas v3.

Tracks EXACT rest-pose anatomical vertex index sets across evaluated poses so
90-degree rotations (where proximal/distal swap Z ordering) are measured accurately.

Tests BOTH `01_membro_superior` and `02_membro_inferior` on BOTH `side='R'` and `side='L'`.

Usage:
  blender -b --factory-startup --python pipeline/blender/test_articulation_v3.py
"""
import os
import sys

import bpy
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
import atlas_loader as atlas


def _eval_world_pts(obj_name):
    obj = bpy.data.objects.get(obj_name)
    assert obj is not None, f"Missing object {obj_name}"
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    mw = ev.matrix_world
    pts = [mw @ v.co for v in me.vertices]
    ev.to_mesh_clear()
    return pts


def _mean_mm(pts, indices=None):
    sel = [pts[i] for i in indices] if indices is not None else pts
    return (sum(sel, Vector()) / len(sel)) * 1000.0


def _pick_z_band(pts, z_high=False, band_m=0.015):
    zt = max(p.z for p in pts) if z_high else min(p.z for p in pts)
    return [i for i, p in enumerate(pts) if abs(p.z - zt) <= band_m]


def _pick_lateral_distal(pts, side="R", band_m=0.020):
    zmin = min(p.z for p in pts)
    dist = [i for i, p in enumerate(pts) if p.z <= zmin + band_m]
    target_i = min(dist, key=lambda i: pts[i].x) if side == "R" else max(dist, key=lambda i: pts[i].x)
    return [target_i]


def _pick_anterior_band(pts, band_m=0.025):
    ymin = min(p.y for p in pts)
    return [i for i, p in enumerate(pts) if p.y <= ymin + band_m]


def _find_first_metatarsal(side):
    for o in bpy.data.objects:
        if o.type == "MESH" and o.get("layer") == "L1":
            nl = o.name.lower()
            if "metatars" in nl and ("1" in nl or "first" in nl or "i." in nl) and o.name.endswith(f".{side}"):
                return o.name
    raise AssertionError(f"Could not find 1st metatarsal bone for side={side}")


def test_upper_limb(side):
    print(f"\n=== Upper Limb Articulation ({side}) ===")
    ctx = atlas.load_region("01_membro_superior", side=side)
    assert ctx["has_rig"], "Expected has_rig=True for 01_membro_superior"
    arm = bpy.data.objects.get("Atlas_Rig")
    assert arm and len(arm.pose.bones) == 5, f"Expected 5 bones, got {len(arm.pose.bones) if arm else 0}"

    rad_name = f"bone.radius.{side}"
    uln_name = f"bone.ulna.{side}"
    hum_name = f"bone.humerus.{side}"

    rad_pts0 = _eval_world_pts(rad_name)
    uln_pts0 = _eval_world_pts(uln_name)
    hum_pts0 = _eval_world_pts(hum_name)

    idx_rad_dist = _pick_z_band(rad_pts0, z_high=False, band_m=0.015)
    idx_rad_lat = _pick_lateral_distal(rad_pts0, side=side, band_m=0.020)
    idx_uln_dist = _pick_z_band(uln_pts0, z_high=False, band_m=0.015)
    idx_hum_dist = _pick_z_band(hum_pts0, z_high=False, band_m=0.025)

    rad_rest = _mean_mm(rad_pts0, idx_rad_dist)
    rad_lat_rest = _mean_mm(rad_pts0, idx_rad_lat)
    uln_rest = _mean_mm(uln_pts0, idx_uln_dist)
    hum_rest = _mean_mm(hum_pts0, idx_hum_dist)

    # 1) Elbow flexion 90°: distal radius moves anterior (-Y) and superior (+Z) > 120 mm
    atlas.set_pose({"elbow_flex": 90})
    rad_el = _mean_mm(_eval_world_pts(rad_name), idx_rad_dist)
    dy, dz = rad_el.y - rad_rest.y, rad_el.z - rad_rest.z
    assert dy < -120.0 and dz > 120.0, f"Elbow flex 90 failed ({side}): dy={dy:.1f}mm dz={dz:.1f}mm"
    print(f"  PASS elbow_flex 90°: dy={dy:.1f} mm, dz={dz:.1f} mm")

    # 2) Forearm pronation 80°: distal radial styloid moves anterior (-Y) and medial (+X on R, -X on L); ulna stable < 2mm
    atlas.set_pose({"forearm_pronation": 80})
    rad_lat_pr = _mean_mm(_eval_world_pts(rad_name), idx_rad_lat)
    uln_pr = _mean_mm(_eval_world_pts(uln_name), idx_uln_dist)
    d_lat = rad_lat_pr - rad_lat_rest
    d_uln = (uln_pr - uln_rest).length
    med_ok = (d_lat.x > 5.0) if side == "R" else (d_lat.x < -5.0)
    assert med_ok and d_lat.y < -5.0 and d_uln < 2.0, (
        f"Pronation 80 failed ({side}): rad_lat_delta={tuple(round(v, 2) for v in d_lat)}, uln_shift={d_uln:.2f}mm"
    )
    print(f"  PASS forearm_pronation 80°: styloid d=({d_lat.x:.1f}, {d_lat.y:.1f}, {d_lat.z:.1f}) mm, ulna_shift={d_uln:.2f} mm")

    # 3) Shoulder abduction 90°: distal humerus moves lateral (-X on R, +X on L) > 180 mm
    atlas.set_pose({"shoulder_abd": 90})
    hum_abd = _mean_mm(_eval_world_pts(hum_name), idx_hum_dist)
    dx_hum = hum_abd.x - hum_rest.x
    lat_ok = (dx_hum < -180.0) if side == "R" else (dx_hum > 180.0)
    assert lat_ok, f"Shoulder abd 90 failed ({side}): dx={dx_hum:.1f}mm"
    print(f"  PASS shoulder_abd 90°: dx={dx_hum:.1f} mm, dz={hum_abd.z - hum_rest.z:.1f} mm")

    # 4) Pose preset smoke check + reset accuracy
    atlas.set_pose_preset("kocher_pronation")
    atlas.reset_pose()
    rad_rst = _mean_mm(_eval_world_pts(rad_name), idx_rad_dist)
    err = (rad_rst - rad_rest).length
    assert err < 0.5, f"reset_pose drift ({side}): {err:.3f}mm"
    print(f"  PASS reset_pose error: {err:.3f} mm")

    # 5) Fracture bone preserves ARMATURE modifier & moves on R
    if side == "R":
        prox, dist = atlas.fracture_bone(hum_name, plane_co=(-0.03, 0.0, -0.14), plane_no=(0.0, 0.0, 1.0), displacement_mm=(-8, 3, 0))
        assert any(m.type == "ARMATURE" for m in prox.modifiers), "prox missing ARMATURE modifier"
        assert any(m.type == "ARMATURE" for m in dist.modifiers), "dist missing ARMATURE modifier"
        d_before = _mean_mm(_eval_world_pts(dist.name))
        atlas.set_pose({"shoulder_abd": 60})
        d_after = _mean_mm(_eval_world_pts(dist.name))
        shift = (d_after - d_before).length
        assert shift > 50.0, f"Fractured distal humerus did not move with shoulder_abd: shift={shift:.1f}mm"
        print(f"  PASS fracture_bone + set_pose(shoulder_abd=60°): distal shift={shift:.1f} mm")


def test_lower_limb(side):
    print(f"\n=== Lower Limb Articulation ({side}) ===")
    ctx = atlas.load_region("02_membro_inferior", side=side)
    assert ctx["has_rig"], "Expected has_rig=True for 02_membro_inferior"
    arm = bpy.data.objects.get("Atlas_Rig")
    assert arm and len(arm.pose.bones) == 6, f"Expected 6 bones, got {len(arm.pose.bones) if arm else 0}"

    fem_name = f"bone.femur.{side}"
    pat_name = f"bone.patella.{side}"
    tib_name = f"bone.tibia.{side}"
    mt1_name = _find_first_metatarsal(side)

    fem_pts0 = _eval_world_pts(fem_name)
    pat_pts0 = _eval_world_pts(pat_name)
    tib_pts0 = _eval_world_pts(tib_name)
    mt1_pts0 = _eval_world_pts(mt1_name)

    idx_fem_dist = _pick_z_band(fem_pts0, z_high=False, band_m=0.025)
    idx_tib_dist = _pick_z_band(tib_pts0, z_high=False, band_m=0.020)
    idx_mt1_ant = _pick_anterior_band(mt1_pts0, band_m=0.025)

    fem_rest = _mean_mm(fem_pts0, idx_fem_dist)
    pat_rest = _mean_mm(pat_pts0)
    tib_rest = _mean_mm(tib_pts0, idx_tib_dist)
    mt1_rest = _mean_mm(mt1_pts0, idx_mt1_ant)

    # 1) Knee flexion 90°: distal tibia moves posterior (+Y) and superior (+Z) > 200 mm; patella tracks smoothly
    atlas.set_pose({"knee_flex": 90})
    tib_kn = _mean_mm(_eval_world_pts(tib_name), idx_tib_dist)
    pat_kn = _mean_mm(_eval_world_pts(pat_name))
    dy_t, dz_t = tib_kn.y - tib_rest.y, tib_kn.z - tib_rest.z
    assert dy_t > 200.0 and dz_t > 200.0, f"Knee flex 90 failed ({side}): dy={dy_t:.1f}mm dz={dz_t:.1f}mm"
    pat_shift = pat_kn - pat_rest
    assert pat_shift.y > 3.0 and pat_shift.z < -15.0, (
        f"Patella coupled tracking unexpected ({side}): delta={tuple(round(v, 2) for v in pat_shift)}"
    )
    print(f"  PASS knee_flex 90°: tibia dy={dy_t:.1f} mm dz={dz_t:.1f} mm | patella d=({pat_shift.x:.1f}, {pat_shift.y:.1f}, {pat_shift.z:.1f}) mm")

    # 2) Hip flexion 60°: distal femur moves anterior (-Y) > 200 mm
    atlas.set_pose({"hip_flex": 60})
    fem_hf = _mean_mm(_eval_world_pts(fem_name), idx_fem_dist)
    dy_f = fem_hf.y - fem_rest.y
    assert dy_f < -200.0, f"Hip flex 60 failed ({side}): dy={dy_f:.1f}mm"
    print(f"  PASS hip_flex 60°: femur dy={dy_f:.1f} mm, dz={fem_hf.z - fem_rest.z:.1f} mm")

    # 3) Ankle dorsiflexion 20°: 1st metatarsal lifts +Z > 20 mm
    atlas.set_pose({"ankle_flex": 20})
    mt1_df = _mean_mm(_eval_world_pts(mt1_name), idx_mt1_ant)
    dz_m = mt1_df.z - mt1_rest.z
    assert dz_m > 20.0, f"Ankle dorsiflexion 20 failed ({side}): {mt1_name} dz={dz_m:.1f}mm"
    print(f"  PASS ankle_flex +20° ({mt1_name}): dz={dz_m:.1f} mm")

    # 4) Pose presets + reset
    atlas.set_pose_preset("kocher_langenbeck_safe")
    atlas.set_pose_preset("tka_flexion_90")
    atlas.reset_pose()
    tib_rst = _mean_mm(_eval_world_pts(tib_name), idx_tib_dist)
    err = (tib_rst - tib_rest).length
    assert err < 0.5, f"reset_pose drift ({side}): {err:.3f}mm"
    print(f"  PASS reset_pose error: {err:.3f} mm")


def test_spine():
    print("\n=== Spine Articulation (M) ===")
    ctx = atlas.load_region("03_coluna_vertebral", side="R")
    assert ctx["has_rig"], "Expected has_rig=True for 03_coluna_vertebral"
    arm = bpy.data.objects.get("Atlas_Rig")
    assert arm and len(arm.pose.bones) == 5, f"Expected 5 bones, got {len(arm.pose.bones) if arm else 0}"

    l1_name = "bone.vertebra_l1.M"
    c1_name = "bone.atlas_c1.M"
    sac_name = "bone.sacrum.M"

    l1_rest = _mean_mm(_eval_world_pts(l1_name))
    c1_rest = _mean_mm(_eval_world_pts(c1_name))
    sac_rest = _mean_mm(_eval_world_pts(sac_name))

    # 1) Lumbar flexion 40°: L1 moves anterior (-Y) > 25 mm while sacrum stays stable (< 2 mm)
    atlas.set_pose({"lumbar_flex": 40})
    l1_fl = _mean_mm(_eval_world_pts(l1_name))
    sac_fl = _mean_mm(_eval_world_pts(sac_name))
    dy_l1 = l1_fl.y - l1_rest.y
    d_sac = (sac_fl - sac_rest).length
    assert dy_l1 < -25.0 and d_sac < 2.0, f"lumbar_flex 40° failed: dy_l1={dy_l1:.1f}mm d_sac={d_sac:.2f}mm"
    print(f"  PASS lumbar_flex 40°: L1 dy={dy_l1:.1f} mm, dz={l1_fl.z - l1_rest.z:.1f} mm, sacrum_shift={d_sac:.2f} mm")

    # 2) Cervical flexion 35°: C1 moves anterior (-Y) > 20 mm
    atlas.set_pose({"cervical_flex": 35})
    c1_fl = _mean_mm(_eval_world_pts(c1_name))
    dy_c1 = c1_fl.y - c1_rest.y
    assert dy_c1 < -20.0, f"cervical_flex 35° failed: dy_c1={dy_c1:.1f}mm"
    print(f"  PASS cervical_flex 35°: C1 dy={dy_c1:.1f} mm, dz={c1_fl.z - c1_rest.z:.1f} mm")

    # 3) Cervical axial rotation 45°: anterior arch of C1 turns toward -X
    c1_pts0 = _eval_world_pts(c1_name)
    idx_c1_ant = _pick_anterior_band(c1_pts0, band_m=0.012)
    c1_ant_rest = _mean_mm(c1_pts0, idx_c1_ant)
    atlas.set_pose({"cervical_rot": 45})
    c1_ant_rot = _mean_mm(_eval_world_pts(c1_name), idx_c1_ant)
    dx_c1_rot = c1_ant_rot.x - c1_ant_rest.x
    assert dx_c1_rot < -5.0, f"cervical_rot 45° failed: dx={dx_c1_rot:.1f}mm"
    print(f"  PASS cervical_rot 45°: C1 anterior arch dx={dx_c1_rot:.1f} mm")

    # 4) Pose presets + reset accuracy (< 0.5 mm)
    atlas.set_pose_preset("lumbar_flexion")
    atlas.set_pose_preset("cervical_acdf_ext")
    atlas.set_pose_preset("axial_rotation_r")
    atlas.reset_pose()
    l1_rst = _mean_mm(_eval_world_pts(l1_name))
    c1_rst = _mean_mm(_eval_world_pts(c1_name))
    err = max((l1_rst - l1_rest).length, (c1_rst - c1_rest).length)
    assert err < 0.5, f"spine reset_pose drift: {err:.3f}mm"
    print(f"  PASS reset_pose max error: {err:.3f} mm")

    # 5) V4.2 video bridge smoke checks: frame_camera, project_landmarks_2d, load_implant
    atlas.frame_camera("oblique_3_4_ant", target=[l1_name, "bone.vertebra_l4.M", sac_name], aspect=(9, 16), resolution=(540, 960))
    proj = atlas.project_landmarks_2d([l1_name, "bone.vertebra_l4.M", sac_name])
    assert all(k in proj and proj[k]["in_frame"] for k in (l1_name, "bone.vertebra_l4.M", sac_name)), f"Projection failed: {proj}"
    print(f"  PASS project_landmarks_2d: {proj}")

    imp = atlas.load_implant("placa_lcp_bloqueada_6furos", location=(0.0, -0.05, 0.05), material="titanium")
    assert len(imp) >= 1 and any(o.type == "MESH" for o in imp), "load_implant returned no meshes"
    max_dim = max(imp[0].dimensions)
    assert 0.09 < max_dim < 0.14, f"Expected implant normalized to meters (~0.112 m), got max_dim={max_dim:.4f} m"
    print(f"  PASS load_implant(placa_lcp_bloqueada_6furos): loaded {len(imp)} objects, max_dim={max_dim:.4f} m")


def main():
    test_upper_limb("R")
    test_upper_limb("L")
    test_lower_limb("R")
    test_lower_limb("L")
    test_spine()
    print("\nALL ARTICULATION V3 + VIDEO BRIDGE TESTS PASSED (UPPER + LOWER + SPINE)!")


if __name__ == "__main__":
    main()

