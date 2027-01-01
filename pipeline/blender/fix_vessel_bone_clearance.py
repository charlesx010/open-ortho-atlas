"""Open Ortho Atlas v3.1 — Structural Watertight Bone Repair & Vessel-Bone De-Penetration Solver.

1. Closes minor open boundary loops on L1 bones (e.g. humerus, sacrum, T8) so inside/outside parity is reliable.
2. Runs a cross-section-preserving tubular BFS displacement solver on L5 (arteries), L6 (veins), and L7 (nerves)
   against ALL L1 + L1_contexto bone BVHs so vessels/nerves route cleanly around cortical bone without pancaking.
3. Saves updated master .blend files in place and writes a Before/After JSON report to /tmp/clearance_fix_report.json.

Usage:
  blender -b --factory-startup --python pipeline/blender/fix_vessel_bone_clearance.py
"""
import collections
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ATLAS_ROOT = "/home/antigravity/atlas-ortopedico-3d"
REGIONS = [
    ("01_membro_superior", os.path.join(ATLAS_ROOT, "regioes/01_membro_superior/01_membro_superior.blend"), False),
    ("02_membro_inferior", os.path.join(ATLAS_ROOT, "regioes/02_membro_inferior/02_membro_inferior.blend"), False),
    ("03_coluna_vertebral", os.path.join(ATLAS_ROOT, "regioes/03_coluna_vertebral/03_coluna_vertebral.blend"), True),
]

RAY_DIRS = (
    Vector((1.0, 0.13, 0.07)).normalized(),
    Vector((-0.21, 1.0, 0.11)).normalized(),
    Vector((0.09, -0.17, 1.0)).normalized(),
)

FINE_CLEARANCE_KW = (
    "middle_genicular",
    "cauda_equina",
    "spinal_dura",
    "white_matter_of_spinal_cord",
    "anterior_horn",
    "posterior_horn",
    "anterior_root",
    "posterior_root",
    "vertebral_artery",
    "vertebral_vein",
)
CANAL_CLAMP_KW = (
    "cauda_equina",
    "spinal_dura",
    "white_matter_of_spinal_cord",
    "anterior_horn",
    "posterior_horn",
    "anterior_root",
    "posterior_root",
)


def point_inside_bvh(bvh, pt):
    votes = 0
    for d in RAY_DIRS:
        cnt = 0
        origin = pt.copy()
        for _ in range(18):
            loc, _norm, _idx, _dist = bvh.ray_cast(origin, d)
            if loc is None:
                break
            cnt += 1
            origin = loc + d * 1e-5
        if cnt % 2 == 1:
            votes += 1
    return votes >= 2


def repair_open_l1_bones():
    repaired = []
    for obj in bpy.data.objects:
        if obj.type != "MESH" or obj.get("layer") != "L1":
            continue
        me = obj.data
        bm = bmesh.new()
        bm.from_mesh(me)
        bd_edges = [e for e in bm.edges if e.is_boundary]
        if bd_edges and len(bd_edges) <= 80:
            before_bd = len(bd_edges)
            bmesh.ops.holes_fill(bm, edges=bd_edges, sides=0)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.normal_update()
            after_bd = sum(1 for e in bm.edges if e.is_boundary)
            bm.to_mesh(me)
            me.update()
            repaired.append({
                "bone": obj.get("atlas_id", obj.name),
                "boundary_before": before_bd,
                "boundary_after": after_bd,
            })
        bm.free()
    return repaired


def build_bone_bvhs():
    bvhs = []
    for obj in bpy.data.objects:
        if obj.type != "MESH" or obj.get("layer") not in ("L1", "L1_contexto"):
            continue
        me = obj.data
        if not me.polygons:
            continue
        mw = obj.matrix_world
        verts = [mw @ v.co for v in me.vertices]
        polys = [tuple(p.vertices) for p in me.polygons]
        mn = Vector((min(v.x for v in verts), min(v.y for v in verts), min(v.z for v in verts)))
        mx = Vector((max(v.x for v in verts), max(v.y for v in verts), max(v.z for v in verts)))
        ctr = (mn + mx) * 0.5
        bvh = BVHTree.FromPolygons(verts, polys)
        bvhs.append((obj.get("atlas_id", obj.name), bvh, mn, mx, ctr))
    return bvhs


def _bbox_overlap(amn, amx, bmn, bmx, pad=0.0):
    return not (
        amx.x + pad < bmn.x or amn.x - pad > bmx.x or
        amx.y + pad < bmn.y or amn.y - pad > bmx.y or
        amx.z + pad < bmn.z or amn.z - pad > bmx.z
    )


def _outward_push(pt, bone_list, clearance):
    """Returns best outward displacement vector if pt is inside any bone or within clearance."""
    best_push = None
    best_pen = 0.0
    for _bname, bvh, bmn, bmx, bctr in bone_list:
        if not _bbox_overlap(pt, pt, bmn, bmx, pad=clearance):
            continue
        loc, norm, _fidx, dist = bvh.find_nearest(pt)
        if loc is None:
            continue
        inside = point_inside_bvh(bvh, pt)
        if not inside and (dist is None or dist >= clearance):
            continue
        # Ensure normal points strictly outside the bone surface
        out_n = norm.copy() if norm and norm.length > 1e-6 else (pt - bctr)
        if out_n.length < 1e-6:
            out_n = Vector((0.0, -1.0, 0.0))
        out_n.normalize()
        if point_inside_bvh(bvh, loc + out_n * 0.0005):
            if not point_inside_bvh(bvh, loc - out_n * 0.0005):
                out_n = -out_n
            else:
                alt = pt - bctr
                if alt.length > 1e-6:
                    out_n = alt.normalized()
        push = (loc + out_n * clearance) - pt
        pen = push.length
        if pen > best_pen:
            best_pen = pen
            best_push = push
    return best_push


def _count_deep_inside(wverts, bone_list, deep_thresh=0.0008):
    step = max(1, len(wverts) // 500)
    deep = 0
    max_d = 0.0
    for i in range(0, len(wverts), step):
        p = wverts[i]
        for _bname, bvh, bmn, bmx, _bctr in bone_list:
            if not _bbox_overlap(p, p, bmn, bmx, pad=0.0):
                continue
            if point_inside_bvh(bvh, p):
                _loc, _norm, _fi, dist = bvh.find_nearest(p)
                d = dist or 0.0
                if d > max_d:
                    max_d = d
                if d >= deep_thresh:
                    deep += 1
    return deep, max_d * 1000.0


def solve_region(region_id, blend_path, is_spine):
    print(f"\n================ CLEARANCE SOLVER: {region_id} ================")
    bpy.ops.wm.open_mainfile(filepath=blend_path)
    # Force REST pose so raw mesh edits correspond cleanly to rest anatomy
    arm = bpy.data.objects.get("Atlas_Rig")
    saved_pose_pos = None
    if arm and arm.type == "ARMATURE":
        saved_pose_pos = arm.data.pose_position
        arm.data.pose_position = "REST"
        bpy.context.view_layer.update()

    repaired_bones = repair_open_l1_bones()
    if repaired_bones:
        print(f"  Repaired {len(repaired_bones)} open L1 bones: {repaired_bones}")

    bone_bvhs = build_bone_bvhs()
    print(f"  Built {len(bone_bvhs)} bone BVHs (L1 + L1_contexto).")

    max_clamp_default = 0.008 if is_spine else 0.012
    before_tot = 0
    after_tot = 0
    modified_list = []

    for obj in sorted(bpy.data.objects, key=lambda o: o.name):
        if obj.type != "MESH":
            continue
        lay = obj.get("layer", "")
        if lay not in ("L5", "L6", "L7"):
            continue
        aid = str(obj.get("atlas_id", obj.name))
        al = aid.lower()
        me = obj.data
        n = len(me.vertices)
        if n == 0:
            continue

        mw = obj.matrix_world
        inv_rot = mw.to_3x3().inverted()
        orig_w = [mw @ v.co for v in me.vertices]
        vmn = Vector((min(v.x for v in orig_w), min(v.y for v in orig_w), min(v.z for v in orig_w)))
        vmx = Vector((max(v.x for v in orig_w), max(v.y for v in orig_w), max(v.z for v in orig_w)))

        if any(k in al for k in FINE_CLEARANCE_KW):
            clearance = 0.00065
        elif lay in ("L5", "L6"):
            clearance = 0.00125
        else:
            clearance = 0.00105

        max_disp = 0.0030 if any(k in al for k in CANAL_CLAMP_KW) else max_clamp_default
        near_bones = [b for b in bone_bvhs if _bbox_overlap(vmn, vmx, b[2], b[3], pad=clearance + max_disp)]
        if not near_bones:
            continue

        deep_before, maxd_before = _count_deep_inside(orig_w, near_bones)
        # Also test coarse edge midpoints so thin edges crossing a rib/shaft trigger the solver
        wverts = [p.copy() for p in orig_w]
        has_hit = deep_before > 0
        if not has_hit:
            e_step = max(1, len(me.edges) // 600)
            for ei in range(0, len(me.edges), e_step):
                a, b = me.edges[ei].vertices
                mid = (wverts[a] + wverts[b]) * 0.5
                if _outward_push(mid, near_bones, clearance) is not None:
                    has_hit = True
                    break
        if not has_hit:
            continue

        if deep_before > 0:
            before_tot += 1

        # Build vertex adjacency graph once for cross-section-preserving propagation
        adj = [[] for _ in range(n)]
        for e in me.edges:
            a, b = e.vertices[0], e.vertices[1]
            adj[a].append(b)
            adj[b].append(a)

        max_applied_mm = 0.0
        for _it in range(4):
            raw_push = [None] * n
            seeds = []
            for vi in range(n):
                p = wverts[vi]
                push = _outward_push(p, near_bones, clearance)
                if push is not None and push.length > 1e-5:
                    raw_push[vi] = push
                    seeds.append((vi, push))

            # Inject edge-midpoint penetrations onto endpoints so thin piercing segments lift out
            e_step = max(1, len(me.edges) // 1200)
            for ei in range(0, len(me.edges), e_step):
                a, b = me.edges[ei].vertices
                mid = (wverts[a] + wverts[b]) * 0.5
                mpush = _outward_push(mid, near_bones, clearance)
                if mpush is not None and mpush.length > 1e-5:
                    for ep in (a, b):
                        if raw_push[ep] is None or mpush.length > raw_push[ep].length:
                            raw_push[ep] = mpush.copy()
                            seeds.append((ep, mpush))

            if not seeds:
                break

            # Cross-section-preserving BFS propagation (8 hops, Gaussian falloff exp(-(hop/3.2)^2))
            disp = [Vector((0.0, 0.0, 0.0)) for _ in range(n)]
            weight_sum = [0.0] * n
            best_vec = [Vector((0.0, 0.0, 0.0)) for _ in range(n)]
            best_w = [0.0] * n

            # Sort strongest seeds first and cap BFS visits cleanly via hop distance tracking
            hop_best = [99] * n
            q = collections.deque()
            for vi, pv in seeds:
                if pv.length > disp[vi].length:
                    disp[vi] = pv.copy()
                    best_vec[vi] = pv.copy()
                    best_w[vi] = 1.0
                    hop_best[vi] = 0
                    q.append((vi, 0, pv))

            while q:
                u, h, sv = q.popleft()
                if h >= 8:
                    continue
                nh = h + 1
                fw = math.exp(-((nh / 3.2) ** 2))
                for nb in adj[u]:
                    cand = sv * fw
                    if raw_push[nb] is not None and raw_push[nb].length >= cand.length:
                        continue
                    # Preserve dominant cylinder push direction while blending smoothly
                    if cand.length > best_vec[nb].length * 1.02 or (hop_best[nb] > nh and cand.length > 1e-5):
                        disp[nb] += cand
                        weight_sum[nb] += fw
                        if cand.length > best_vec[nb].length:
                            best_vec[nb] = cand.copy()
                            best_w[nb] = fw
                        if nh < hop_best[nb]:
                            hop_best[nb] = nh
                            q.append((nb, nh, sv))

            final_disp = [Vector((0.0, 0.0, 0.0)) for _ in range(n)]
            for vi in range(n):
                if raw_push[vi] is not None:
                    final_disp[vi] = raw_push[vi]
                elif best_vec[vi].length > 1e-6:
                    avg = disp[vi] / max(1.0, weight_sum[vi])
                    # Keep strong peak cylindrical shift blended gently with local average
                    final_disp[vi] = best_vec[vi] * 0.72 + avg * 0.28

            # 2 Laplacian smoothing passes on the DISPLACEMENT field only (keeps tube circular!)
            for _sm in range(2):
                nxt = [final_disp[i].copy() for i in range(n)]
                for vi in range(n):
                    nbs = adj[vi]
                    if not nbs:
                        continue
                    avg_nb = sum((final_disp[k] for k in nbs), Vector((0.0, 0.0, 0.0))) / len(nbs)
                    if raw_push[vi] is not None:
                        # Do not shrink penetration push below required clearance
                        blended = final_disp[vi] * 0.85 + avg_nb * 0.15
                        if blended.dot(raw_push[vi].normalized()) < raw_push[vi].length:
                            blended = raw_push[vi]
                        nxt[vi] = blended
                    else:
                        nxt[vi] = final_disp[vi] * 0.55 + avg_nb * 0.45
                final_disp = nxt

            # Apply clamped cumulative displacement relative to original rest geometry
            for vi in range(n):
                d = final_disp[vi]
                if d.length < 1e-6:
                    continue
                cand_w = wverts[vi] + d
                total = cand_w - orig_w[vi]
                if total.length > max_disp:
                    cand_w = orig_w[vi] + total.normalized() * max_disp
                wverts[vi] = cand_w
                max_applied_mm = max(max_applied_mm, (cand_w - orig_w[vi]).length * 1000.0)

        # Write repaired coordinates back into mesh local space
        if max_applied_mm > 0.05:
            for vi in range(n):
                dw = wverts[vi] - orig_w[vi]
                if dw.length > 1e-7:
                    me.vertices[vi].co += inv_rot @ dw
            me.update()

        deep_after, maxd_after = _count_deep_inside(wverts, near_bones)
        if deep_after > 0:
            after_tot += 1
        if deep_before > 0 or max_applied_mm > 0.1:
            modified_list.append({
                "structure": aid,
                "layer": lay,
                "deep_before": deep_before,
                "maxd_before_mm": round(maxd_before, 2),
                "deep_after": deep_after,
                "maxd_after_mm": round(maxd_after, 2),
                "max_shift_mm": round(max_applied_mm, 2),
            })

    if arm and arm.type == "ARMATURE" and saved_pose_pos:
        arm.data.pose_position = saved_pose_pos
        bpy.context.view_layer.update()

    bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
    modified_list.sort(key=lambda x: (-x["maxd_after_mm"], -x["maxd_before_mm"]))
    print(f"  Deep-clipping structures: {before_tot} -> {after_tot} (modified {len(modified_list)} meshes)")
    for item in modified_list[:10]:
        print(f"    [{item['layer']}] {item['structure']:46s} {item['maxd_before_mm']:4.2f}mm -> {item['maxd_after_mm']:4.2f}mm (shift={item['max_shift_mm']:.2f}mm)")
    return {
        "region": region_id,
        "repaired_bones": repaired_bones,
        "deep_structures_before": before_tot,
        "deep_structures_after": after_tot,
        "modified_count": len(modified_list),
        "modified": modified_list,
    }


def main():
    report = [solve_region(rid, bp, is_sp) for rid, bp, is_sp in REGIONS]
    out_path = "/tmp/clearance_fix_report.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"\nSaved clearance fix report -> {out_path}")


if __name__ == "__main__":
    main()
