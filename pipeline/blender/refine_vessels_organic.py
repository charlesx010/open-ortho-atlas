#!/usr/bin/env python3
"""Refina a geometria vascular (camadas L5 e L6) nos 3 .blend mestres do
Open Ortho Atlas para eliminar o aspecto tubular rigido / tubo oco:

1. Subdivisao Catmull-Clark seletiva em troncos facetados/baixa densidade
   (preservando modificador Atlas_Armature e pesos de skinning).
2. Fechamento e afunilamento organico das extremidades abertas (loops de borda),
   propagando os pesos de deformacao do loop original para cada novo vertice
   (garante 0 vertices com peso zero no rig).
3. Micro-ondulacao biologica deterministica da parede vascular (e sutis
   abaulamentos valvares em veias superficiais longas).
4. Recalculo de normais externas e smooth shading integral em L5/L6.

Uso:
  blender -b --factory-startup --python pipeline/blender/refine_vessels_organic.py
"""

from __future__ import annotations

import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, noise

ATLAS_ROOT = "/home/antigravity/atlas-ortopedico-3d"
MASTER_BLENDS = [
    os.path.join(ATLAS_ROOT, "regioes/01_membro_superior/01_membro_superior.blend"),
    os.path.join(ATLAS_ROOT, "regioes/02_membro_inferior/02_membro_inferior.blend"),
    os.path.join(ATLAS_ROOT, "regioes/03_coluna_vertebral/03_coluna_vertebral.blend"),
]

TRUNK_KEYWORDS = (
    "aorta",
    "vena_cava",
    "femoral",
    "popliteal",
    "iliac",
    "axillary",
    "brachial",
    "subclavian",
    "carotid",
    "tibial",
    "jugular",
    "cephalic",
    "basilic",
    "great_saphenous",
    "azygos",
)

VALVE_VEINS = ("cephalic", "basilic", "great_saphenous", "small_saphenous")


def _max_edge_mm(me: bpy.types.Mesh) -> float:
    if not me.edges:
        return 0.0
    verts = me.vertices
    m = 0.0
    for e in me.edges:
        d = (verts[e.vertices[0]].co - verts[e.vertices[1]].co).length
        if d > m:
            m = d
    return m * 1000.0


def _apply_subsurf_keeping_armature(obj: bpy.types.Object) -> bool:
    arm_mods = [m for m in obj.modifiers if m.type == "ARMATURE"]
    for m in arm_mods:
        m.show_viewport = False
    sub = obj.modifiers.new("__vessel_subsurf", "SUBSURF")
    sub.subdivision_type = "CATMULL_CLARK"
    sub.levels = 1
    sub.render_levels = 1
    sub.boundary_smooth = "PRESERVE_CORNERS"
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_move_to_index(modifier=sub.name, index=0)
    bpy.ops.object.modifier_apply(modifier=sub.name)
    for m in arm_mods:
        m.show_viewport = True
    return True


def _find_boundary_loops(bm: bmesh.types.BMesh) -> list[list[bmesh.types.BMVert]]:
    """Trace closed simple cycles of boundary edges (4..64 verts)."""
    adj: dict[bmesh.types.BMVert, list[bmesh.types.BMEdge]] = {}
    for e in bm.edges:
        if not e.is_boundary:
            continue
        for v in e.verts:
            adj.setdefault(v, []).append(e)

    visited_edges: set[bmesh.types.BMEdge] = set()
    loops: list[list[bmesh.types.BMVert]] = []

    for e in bm.edges:
        if not e.is_boundary or e in visited_edges:
            continue
        start_v = e.verts[0]
        cur_e = e
        cur_v = start_v
        ring: list[bmesh.types.BMVert] = []
        closed = False
        for _ in range(128):
            if cur_e in visited_edges:
                break
            visited_edges.add(cur_e)
            ring.append(cur_v)
            nxt_v = cur_e.other_vert(cur_v)
            if nxt_v == start_v:
                closed = True
                break
            cand = [ed for ed in adj.get(nxt_v, []) if ed not in visited_edges]
            if not cand:
                break
            cur_v = nxt_v
            cur_e = cand[0]
        if closed and 4 <= len(ring) <= 64:
            loops.append(ring)
    return loops


def _loop_avg_weights(ring: list[bmesh.types.BMVert], dvert_lay) -> dict[int, float]:
    acc: dict[int, float] = {}
    for v in ring:
        dv = v[dvert_lay]
        for gidx, w in dv.items():
            acc[gidx] = acc.get(gidx, 0.0) + float(w)
    if not acc:
        return {}
    total = sum(acc.values())
    if total <= 1e-8:
        return {}
    return {k: v / total for k, v in acc.items()}


def _assign_weights(vert: bmesh.types.BMVert, dvert_lay, weights: dict[int, float]) -> None:
    if not weights:
        return
    dv = vert[dvert_lay]
    for gidx, w in weights.items():
        if w > 1e-5:
            dv[gidx] = w


def _cap_open_loops(bm: bmesh.types.BMesh, dvert_lay) -> int:
    loops = _find_boundary_loops(bm)
    capped = 0
    for ring in loops:
        if any(not v.is_valid for v in ring):
            continue
        # Ensure ring edges still boundary
        n_ring = len(ring)
        center = sum((v.co for v in ring), Vector((0.0, 0.0, 0.0))) / n_ring
        radii = [(v.co - center).length for v in ring]
        r_med = sorted(radii)[n_ring // 2]
        if r_med < 1e-5 or r_med > 0.040:
            continue

        # Estimate outward direction away from interior neighboring vertices
        ring_set = set(ring)
        out_acc = Vector((0.0, 0.0, 0.0))
        for v in ring:
            for ed in v.link_edges:
                ov = ed.other_vert(v)
                if ov not in ring_set:
                    d = v.co - ov.co
                    if d.length > 1e-6:
                        out_acc += d.normalized()
        if out_acc.length < 1e-5:
            # Fallback to ring plane normal
            n_acc = Vector((0.0, 0.0, 0.0))
            for i in range(n_ring):
                a = ring[i].co - center
                b = ring[(i + 1) % n_ring].co - center
                n_acc += a.cross(b)
            if n_acc.length < 1e-8:
                continue
            out_dir = n_acc.normalized()
        else:
            out_dir = out_acc.normalized()

        avg_w = _loop_avg_weights(ring, dvert_lay)

        # Thin branch vs thick trunk organic cap geometry
        if r_med < 0.0022:
            s1, o1 = 0.58, 0.45 * r_med
            s2, o2 = 0.0, 0.85 * r_med
        else:
            s1, o1 = 0.86, 0.16 * r_med
            s2, o2 = 0.55, 0.04 * r_med
            o3 = -0.10 * r_med

        # First intermediate ring
        ring1 = []
        for v in ring:
            rel = v.co - center
            co1 = center + rel * s1 + out_dir * o1
            nv = bm.verts.new(co1)
            _assign_weights(nv, dvert_lay, avg_w)
            ring1.append(nv)

        def _make_quad(v0, v1, v2, v3):
            try:
                f = bm.faces.new((v0, v1, v2, v3))
                f.smooth = True
            except ValueError:
                pass

        def _make_tri(v0, v1, v2):
            try:
                f = bm.faces.new((v0, v1, v2))
                f.smooth = True
            except ValueError:
                pass

        for i in range(n_ring):
            ni = (i + 1) % n_ring
            _make_quad(ring[i], ring[ni], ring1[ni], ring1[i])

        if r_med < 0.0022:
            tip = bm.verts.new(center + out_dir * o2)
            _assign_weights(tip, dvert_lay, avg_w)
            for i in range(n_ring):
                ni = (i + 1) % n_ring
                _make_tri(ring1[i], ring1[ni], tip)
        else:
            ring2 = []
            for v in ring:
                rel = v.co - center
                co2 = center + rel * s2 + out_dir * o2
                nv = bm.verts.new(co2)
                _assign_weights(nv, dvert_lay, avg_w)
                ring2.append(nv)
            for i in range(n_ring):
                ni = (i + 1) % n_ring
                _make_quad(ring1[i], ring1[ni], ring2[ni], ring2[i])
            tip = bm.verts.new(center + out_dir * o3)
            _assign_weights(tip, dvert_lay, avg_w)
            for i in range(n_ring):
                ni = (i + 1) % n_ring
                _make_tri(ring2[i], ring2[ni], tip)

        capped += 1
    return capped


def _estimate_local_radius(v: bmesh.types.BMVert) -> float:
    lens = [ed.calc_length() for ed in v.link_edges]
    if not lens:
        return 0.002
    # Approximate cross-section radius from typical ring segment length (~12..24 segs)
    return max(0.0008, min(0.020, (sum(lens) / len(lens)) * 2.4))


def _apply_organic_ripple(bm: bmesh.types.BMesh, is_valve_vein: bool, seed_vec: Vector) -> None:
    # Identify original principal axis length for venous valve subtle beads
    if is_valve_vein and len(bm.verts) > 0:
        zs = [v.co.z for v in bm.verts]
        zmin = min(zs)
    else:
        zmin = 0.0

    # Smooth normals before displacement
    bm.normal_update()
    disp = []
    for v in bm.verts:
        if v.is_boundary:
            disp.append(Vector((0.0, 0.0, 0.0)))
            continue
        p = v.co
        r_loc = _estimate_local_radius(v)
        amp = min(0.00028, 0.035 * r_loc)
        n1 = noise.noise(p * 22.0 + seed_vec)
        n2 = noise.noise(p * 58.0 + seed_vec * 1.7)
        d = (n1 * 0.70 + n2 * 0.30) * amp
        if is_valve_vein:
            # Very subtle anatomical valve bulge every ~45 mm
            phase = ((p.z - zmin) % 0.045) / 0.045
            if phase < 0.25:
                s = math.sin((phase / 0.25) * math.pi)
                d += 0.00012 * s
        disp.append(v.normal * d)

    for v, dv in zip(bm.verts, disp):
        v.co += dv


def _count_zero_weight_verts(obj: bpy.types.Object) -> int:
    if not obj.vertex_groups:
        return 0
    zero = 0
    for v in obj.data.vertices:
        if not v.groups or sum(g.weight for g in v.groups) < 1e-5:
            zero += 1
    return zero


def _count_open_loops(obj: bpy.types.Object) -> int:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    n = len(_find_boundary_loops(bm))
    bm.free()
    return n


def process_blend(blend_path: str) -> None:
    tag = os.path.basename(blend_path)
    print(f"\n=== Refining vessels (anti-PVC): {tag} ===")
    bpy.ops.wm.open_mainfile(filepath=blend_path)

    # Keep rig in rest pose
    arm = bpy.data.objects.get("Atlas_Rig") or next(
        (o for o in bpy.data.objects if o.type == "ARMATURE"), None
    )
    if arm:
        arm.data.pose_position = "REST"
    bpy.context.view_layer.update()

    vessels = [
        o for o in bpy.data.objects if o.type == "MESH" and o.get("layer") in ("L5", "L6")
    ]
    subdiv_cnt = 0
    capped_total = 0
    open_after = 0
    zero_w_total = 0

    for idx, obj in enumerate(vessels):
        me = obj.data
        npoly = len(me.polygons)
        name_low = obj.name.lower()
        max_e = _max_edge_mm(me)
        is_trunk = any(k in name_low for k in TRUNK_KEYWORDS)

        # A. Selective Catmull-Clark subdivision for faceted/low-density trunks
        if npoly < 4500 and (max_e > 6.5 or (npoly < 1800 and is_trunk)):
            _apply_subsurf_keeping_armature(obj)
            subdiv_cnt += 1

        # B. Cap open ends + C. Organic micro-ripple in BMesh preserving deform weights
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        dvert_lay = bm.verts.layers.deform.verify()
        capped_total += _cap_open_loops(bm, dvert_lay)

        is_valve = obj.get("layer") == "L6" and any(k in name_low for k in VALVE_VEINS)
        seed_vec = Vector((idx * 3.17, idx * 1.43, idx * 2.09))
        _apply_organic_ripple(bm, is_valve, seed_vec)

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        for f in bm.faces:
            f.smooth = True

        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()

        rem_open = _count_open_loops(obj)
        open_after += rem_open
        zw = _count_zero_weight_verts(obj)
        zero_w_total += zw

    print(
        f"  [{tag}] vessels={len(vessels)} | subdivided={subdiv_cnt} | "
        f"capped_loops={capped_total} | remaining_open_loops={open_after} | zero_weight_verts={zero_w_total}"
    )

    if zero_w_total > 0:
        print(f"  ERROR: {zero_w_total} zero-weight vertices found in {tag}!", file=sys.stderr)
        sys.exit(2)

    bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
    print(f"  Saved {blend_path}")


def main() -> None:
    for bp in MASTER_BLENDS:
        process_blend(bp)
    print("\nALL 3 MASTER BLENDS VESSEL-REFINED SUCCESSFULLY!")


if __name__ == "__main__":
    main()
