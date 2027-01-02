#!/usr/bin/env python3
"""Open Ortho Atlas v3.3 — Exportador GLB Skinned com COLOR_0 Fisico 3-Canais:

- R: Contact AO multi-objeto 24 raios (L1+L2, L4a+L4b, e L5+L6+L1 para sombra vaso-osso!)
- G: Curvatura discreta vetorizada (0.5 - 0.5*tanh(k*mean_dot)): <0.5 concavo/sulco, >0.5 crista
- B: Espessura local inversa 12 raios (0.0 grosso/opaco .. 1.0 fino/translucido para SSS)

Salvo em ``FLOAT_COLOR`` (linear, sem distorcao gamma sRGB->Linear!).
Protege malhas ``is_hero_baked == 1`` contra decimacao destrutiva (< 8500 faces) para
alinhamento 1:1 com ``UVMap_Hero`` e o atlas 2K Cycles.

Uso:
  blender -b --factory-startup --python pipeline/blender/export_v33_glbs.py
  blender -b --factory-startup --python pipeline/blender/export_v33_glbs.py -- only=spine
"""

from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
import time

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ATLAS_ROOT = "/home/antigravity/atlas-ortopedico-3d"
REPO_ROOT = "/home/antigravity/open-ortho-atlas"
RIG_COL_NAME = "Rig_Articulacao"

REGION_DEFS = {
    "upper_limb": {
        "blend": os.path.join(ATLAS_ROOT, "regioes/01_membro_superior/01_membro_superior.blend"),
        "out_dir": os.path.join(REPO_ROOT, "apps/web/public/models/upper_limb"),
        "catalogs": [
            os.path.join(REPO_ROOT, "data/upper_limb/upper_limb_catalog.json"),
            os.path.join(REPO_ROOT, "apps/web/public/data/upper_limb_catalog.json"),
            os.path.join(ATLAS_ROOT, "regioes/01_membro_superior/01_membro_superior_catalog.json"),
        ],
        "glb_files": {
            "L1": "L1_bones.glb",
            "L1_contexto": "L1_thorax_context.glb",
            "L2": "L2_cartilage.glb",
            "L3": "L3_ligaments_bursas.glb",
            "L4a": "L4a_muscles_superficial.glb",
            "L4b": "L4b_muscles_deep.glb",
            "L5": "L5_arteries.glb",
            "L6": "L6_veins.glb",
            "L7": "L7_nerves.glb",
            "L8a": "L8a_fascia.glb",
            "L8b": "L8b_skin.glb",
        },
        "layer_cols": {
            "L1": "L1_ossos",
            "L1_contexto": "L1_contexto_toracico",
            "L2": "L2_cartilagem_labrum",
            "L3": "L3_ligamentos_capsula_bursas",
            "L4a": "L4a_musculos_superficiais",
            "L4b": "L4b_musculos_profundos",
            "L5": "L5_arterias",
            "L6": "L6_veias",
            "L7": "L7_nervos_plexos",
            "L8a": "L8a_fascias_retinculos",
            "L8b": "L8b_pele",
        },
    },
    "lower_limb": {
        "blend": os.path.join(ATLAS_ROOT, "regioes/02_membro_inferior/02_membro_inferior.blend"),
        "out_dir": os.path.join(REPO_ROOT, "apps/web/public/models/lower_limb"),
        "catalogs": [
            os.path.join(REPO_ROOT, "data/lower_limb/lower_limb_catalog.json"),
            os.path.join(REPO_ROOT, "apps/web/public/data/lower_limb_catalog.json"),
            os.path.join(ATLAS_ROOT, "regioes/02_membro_inferior/02_membro_inferior_catalog.json"),
        ],
        "glb_files": {
            "L1": "L1_bones.glb",
            "L1_contexto": "L1_pelvis_context.glb",
            "L2": "L2_cartilage.glb",
            "L3": "L3_ligaments_bursas.glb",
            "L4a": "L4a_muscles_superficial.glb",
            "L4b": "L4b_muscles_deep.glb",
            "L5": "L5_arteries.glb",
            "L6": "L6_veins.glb",
            "L7": "L7_nerves.glb",
            "L8a": "L8a_fascia.glb",
            "L8b": "L8b_skin.glb",
        },
        "layer_cols": {
            "L1": "L1_ossos",
            "L1_contexto": "L1_contexto_pelvico",
            "L2": "L2_cartilagem_labrum",
            "L3": "L3_ligamentos_capsula_bursas",
            "L4a": "L4a_musculos_superficiais",
            "L4b": "L4b_musculos_profundos",
            "L5": "L5_arterias",
            "L6": "L6_veias",
            "L7": "L7_nervos_plexos",
            "L8a": "L8a_fascias_retinculos",
            "L8b": "L8b_pele",
        },
    },
    "spine": {
        "blend": os.path.join(ATLAS_ROOT, "regioes/03_coluna_vertebral/03_coluna_vertebral.blend"),
        "out_dir": os.path.join(REPO_ROOT, "apps/web/public/models/spine"),
        "catalogs": [
            os.path.join(REPO_ROOT, "data/spine/spine_catalog.json"),
            os.path.join(REPO_ROOT, "apps/web/public/data/spine_catalog.json"),
            os.path.join(ATLAS_ROOT, "regioes/03_coluna_vertebral/03_coluna_vertebral_catalog.json"),
        ],
        "glb_files": {
            "L1": "L1_bones.glb",
            "L1_contexto": "L1_axial_context.glb",
            "L2": "L2_cartilage.glb",
            "L3": "L3_ligaments_bursas.glb",
            "L4a": "L4a_muscles_superficial.glb",
            "L4b": "L4b_muscles_deep.glb",
            "L5": "L5_arteries.glb",
            "L6": "L6_veins.glb",
            "L7": "L7_nerves.glb",
            "L8a": "L8a_fascia.glb",
            "L8b": "L8b_skin.glb",
        },
        "layer_cols": {
            "L1": "L1_ossos",
            "L1_contexto": "L1_contexto_axial",
            "L2": "L2_cartilagem_labrum",
            "L3": "L3_ligamentos_capsula_bursas",
            "L4a": "L4a_musculos_superficiais",
            "L4b": "L4b_musculos_profundos",
            "L5": "L5_arterias",
            "L6": "L6_veias",
            "L7": "L7_nervos_plexos",
            "L8a": "L8a_fascias_retinculos",
            "L8b": "L8b_pele",
        },
    },
}


def _srgb_to_lin(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _hex_to_rgba(h: str, alpha: float = 1.0):
    h = h.lstrip("#")
    return (_srgb_to_lin(int(h[0:2], 16) / 255.0), _srgb_to_lin(int(h[2:4], 16) / 255.0), _srgb_to_lin(int(h[4:6], 16) / 255.0), alpha)


def _fibonacci_hemisphere(n: int):
    dirs = []
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(n):
        z = (i + 0.5) / n
        r = math.sqrt(max(0.0, 1.0 - z * z))
        theta = golden * i
        dirs.append(Vector((math.cos(theta) * r, math.sin(theta) * r, z)).normalized())
    return dirs


def _build_combined_bvh(group_objs):
    verts = []
    polys = []
    offset = 0
    for go in group_objs:
        if go.type != "MESH" or not go.data or not go.data.polygons:
            continue
        mw = go.matrix_world
        verts.extend([mw @ v.co for v in go.data.vertices])
        for p in go.data.polygons:
            polys.append(tuple(idx + offset for idx in p.vertices))
        offset += len(go.data.vertices)
    return BVHTree.FromPolygons(verts, polys, epsilon=1e-5) if polys else None


def _vectorized_curvature(me: bpy.types.Mesh, k: float = 1.8, smooth_iters: int = 3) -> np.ndarray:
    """Returns per-vertex smoothed curvature in [0..1]: <0.5 concave/sulcus, 0.5 flat, >0.5 convex/ridge."""
    n_verts = len(me.vertices)
    if n_verts == 0 or len(me.edges) == 0:
        return np.full(n_verts, 0.5, dtype=np.float32)

    co = np.empty(n_verts * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape((n_verts, 3))

    nrm = np.empty(n_verts * 3, dtype=np.float32)
    me.vertices.foreach_get("normal", nrm)
    nrm = nrm.reshape((n_verts, 3))
    nlen = np.linalg.norm(nrm, axis=1, keepdims=True)
    nrm = np.where(nlen > 1e-6, nrm / np.maximum(nlen, 1e-6), np.array([0.0, 0.0, 1.0], dtype=np.float32))

    ev = np.empty(len(me.edges) * 2, dtype=np.int32)
    me.edges.foreach_get("vertices", ev)
    ev = ev.reshape((-1, 2))
    a = ev[:, 0]
    b = ev[:, 1]
    d = co[b] - co[a]
    dlen = np.linalg.norm(d, axis=1, keepdims=True)
    du = d / np.maximum(dlen, 1e-6)

    # For vertex a: neighbor is b, edge dir = +du -> concave if dot(n_a, +du) > 0
    dot_a = np.sum(nrm[a] * du, axis=1)
    dot_b = np.sum(nrm[b] * (-du), axis=1)

    acc = np.zeros(n_verts, dtype=np.float32)
    cnt = np.zeros(n_verts, dtype=np.float32)
    np.add.at(acc, a, dot_a)
    np.add.at(cnt, a, 1.0)
    np.add.at(acc, b, dot_b)
    np.add.at(cnt, b, 1.0)
    mean_dot = acc / np.maximum(cnt, 1.0)

    # Vectorized Laplacian smoothing across edge neighbors (kills diagonal triangle striping!)
    for _ in range(smooth_iters):
        n_acc = np.zeros(n_verts, dtype=np.float32)
        np.add.at(n_acc, a, mean_dot[b])
        np.add.at(n_acc, b, mean_dot[a])
        nbr_avg = n_acc / np.maximum(cnt, 1.0)
        mean_dot = 0.5 * mean_dot + 0.5 * nbr_avg

    # Map negative dot (ridge/convex) -> >0.5; positive dot (sulcus/concave) -> <0.5
    curv = 0.5 - 0.5 * np.tanh(k * mean_dot)
    return np.clip(curv, 0.0, 1.0).astype(np.float32)


def compute_physical_vertex_maps(objs, ao_rays=24, thick_rays=12):
    dirs_ao = _fibonacci_hemisphere(ao_rays)
    dirs_th = _fibonacci_hemisphere(thick_rays)

    l12_objs = [o for o in objs if o.type == "MESH" and o.get("layer") in ("L1", "L2")]
    l4_objs = [o for o in objs if o.type == "MESH" and o.get("layer") in ("L4a", "L4b")]
    l561_objs = [o for o in objs if o.type == "MESH" and o.get("layer") in ("L1", "L5", "L6")]

    bvh_l12 = _build_combined_bvh(l12_objs) if l12_objs else None
    bvh_l4 = _build_combined_bvh(l4_objs) if l4_objs else None
    bvh_l561 = _build_combined_bvh(l561_objs) if l561_objs else None

    for obj in objs:
        if obj.type != "MESH" or not obj.data or len(obj.data.vertices) == 0:
            continue
        me = obj.data
        layer = obj.get("layer", "")

        verts_loc = [v.co for v in me.vertices]
        polys_loc = [p.vertices[:] for p in me.polygons]
        if not polys_loc:
            continue
        bvh_self = BVHTree.FromPolygons(verts_loc, polys_loc, epsilon=1e-5)

        if layer in ("L1", "L2") and bvh_l12 is not None:
            bvh_ao = bvh_l12
            use_world = True
            dist_ao = 0.050
        elif layer in ("L4a", "L4b") and bvh_l4 is not None:
            bvh_ao = bvh_l4
            use_world = True
            dist_ao = 0.054
        elif layer in ("L5", "L6") and bvh_l561 is not None:
            bvh_ao = bvh_l561
            use_world = True
            dist_ao = 0.032
        elif layer == "L7":
            bvh_ao = bvh_self
            use_world = False
            dist_ao = 0.024
        elif layer == "L8b":
            bvh_ao = bvh_self
            use_world = False
            dist_ao = 0.085
        else:
            bvh_ao = bvh_self
            use_world = False
            dist_ao = 0.036

        dist_thick = 0.025 if layer in ("L1", "L1_contexto", "L4a", "L4b", "L8b") else 0.012
        mw = obj.matrix_world
        rot_3x3 = mw.to_3x3()
        n_verts = len(me.vertices)
        vert_ao = np.ones(n_verts, dtype=np.float32)
        vert_thin = np.full(n_verts, 0.25, dtype=np.float32)

        for vi, v in enumerate(me.vertices):
            p_loc = v.co
            n_loc = v.normal
            if n_loc.length < 1e-6:
                continue
            n_loc_u = n_loc.normalized()

            # Tangent frame local (for thickness)
            ref_l = Vector((0.0, 0.0, 1.0)) if abs(n_loc_u.z) < 0.9 else Vector((1.0, 0.0, 0.0))
            tl = ref_l.cross(n_loc_u).normalized()
            bl = n_loc_u.cross(tl).normalized()

            # AO raycast
            if use_world:
                p_w = mw @ p_loc
                n_w = (rot_3x3 @ n_loc).normalized()
                ref_w = Vector((0.0, 0.0, 1.0)) if abs(n_w.z) < 0.9 else Vector((1.0, 0.0, 0.0))
                tw = ref_w.cross(n_w).normalized()
                bw = n_w.cross(tw).normalized()
                orig_ao = p_w + n_w * 0.0008
                hits = 0.0
                for d in dirs_ao:
                    wd = tw * d.x + bw * d.y + n_w * d.z
                    loc, _norm, _idx, hdist = bvh_ao.ray_cast(orig_ao, wd, dist_ao)
                    if loc is not None and hdist is not None:
                        hits += 1.0 - (hdist / dist_ao) * 0.58
            else:
                orig_ao = p_loc + n_loc_u * 0.0008
                hits = 0.0
                for d in dirs_ao:
                    wd = tl * d.x + bl * d.y + n_loc_u * d.z
                    loc, _norm, _idx, hdist = bvh_ao.ray_cast(orig_ao, wd, dist_ao)
                    if loc is not None and hdist is not None:
                        hits += 1.0 - (hdist / dist_ao) * 0.58

            occ = min(1.0, hits / ao_rays)
            vert_ao[vi] = max(0.08, 1.0 - occ * 0.92)

            # Local inverted thickness (12 rays inside self BVH)
            orig_th = p_loc - n_loc_u * 0.0006
            th_sum = 0.0
            th_hits = 0
            for d in dirs_th:
                wd = tl * d.x + bl * d.y - n_loc_u * d.z
                loc, _norm, _idx, hdist = bvh_self.ray_cast(orig_th, wd, dist_thick)
                if loc is not None and hdist is not None:
                    th_sum += hdist
                    th_hits += 1
            if th_hits > 0:
                avg_d = th_sum / th_hits
                vert_thin[vi] = max(0.0, min(1.0, 1.0 - (avg_d / dist_thick)))
            else:
                vert_thin[vi] = 0.0

        # Curvature vectorized + 3-pass Laplacian smoothing
        vert_curv = _vectorized_curvature(me, k=1.8, smooth_iters=3)

        # Write LINEAR FLOAT_COLOR (NO sRGB gamma distortion!)
        old_ca = me.color_attributes.get("Color")
        if old_ca is not None and old_ca.data_type != "FLOAT_COLOR":
            me.color_attributes.remove(old_ca)
            old_ca = None
        if old_ca is None:
            ca = me.color_attributes.new(name="Color", type="FLOAT_COLOR", domain="CORNER")
        else:
            ca = old_ca
        me.color_attributes.active_color = ca
        me.color_attributes.render_color_index = list(me.color_attributes).index(ca)

        loop_vids = np.empty(len(me.loops), dtype=np.int32)
        me.loops.foreach_get("vertex_index", loop_vids)
        rgba = np.empty((len(me.loops), 4), dtype=np.float32)
        rgba[:, 0] = vert_ao[loop_vids]
        rgba[:, 1] = vert_curv[loop_vids]
        rgba[:, 2] = vert_thin[loop_vids]
        rgba[:, 3] = 1.0
        ca.data.foreach_set("color", rgba.ravel())
        me.update()


def _bake_decimate_keeping_weights(obj, ratio):
    arm_mods = [m for m in obj.modifiers if m.type == "ARMATURE"]
    for m in arm_mods:
        m.show_viewport = False
    dec = obj.modifiers.new("__web_dec", "DECIMATE")
    dec.ratio = ratio
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_move_to_index(modifier=dec.name, index=0)
    bpy.ops.object.modifier_apply(modifier=dec.name)
    for m in arm_mods:
        m.show_viewport = True


def export_region(region_key: str) -> None:
    t0 = time.time()
    cfg = REGION_DEFS[region_key]
    print(f"\n=== Exporting v3.3 GLBs (3-channel physical COLOR_0): {region_key} ===")
    bpy.ops.wm.open_mainfile(filepath=cfg["blend"])

    # Read actual spine GLB filenames from catalog if needed
    glb_files = dict(cfg["glb_files"])
    if os.path.exists(cfg["catalogs"][0]):
        cat0 = json.load(open(cfg["catalogs"][0], "r", encoding="utf-8"))
        for lm in cat0.get("layer_manifest", []):
            if lm["id"] in glb_files:
                glb_files[lm["id"]] = lm["file"]

    # Build glTF-safe Principled BSDF copies preserving slot names (Tendon/Muscle_Belly/Fascia/Cancellous!)
    gltf_mats = {}
    for mat_name in [m.name for m in bpy.data.materials if m.get("export_hex")]:
        orig = bpy.data.materials[mat_name]
        suffix = mat_name.split("_", 1)[1] if "_" in mat_name else mat_name
        gmat = bpy.data.materials.new(name=f"GLTF_Tissue_{suffix}")
        gmat.use_nodes = True
        bsdf = gmat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            hex_col = orig.get("export_hex", "#E4D7BA")
            alpha = float(orig.get("base_alpha", 1.0))
            rough = float(orig.get("base_roughness", 0.45))
            bsdf.inputs["Base Color"].default_value = _hex_to_rgba(hex_col, 1.0)
            bsdf.inputs["Roughness"].default_value = rough
            bsdf.inputs["Alpha"].default_value = alpha
            bsdf.inputs["Metallic"].default_value = 0.0
            bsdf.inputs["Specular IOR Level"].default_value = 0.48
            if alpha < 0.99 and hasattr(gmat, "blend_method"):
                gmat.blend_method = "BLEND"
        gltf_mats[mat_name] = gmat

    for obj in bpy.data.objects:
        if obj.type != "MESH" or obj.get("layer") not in glb_files:
            continue
        for i, m in enumerate(obj.data.materials):
            if m and m.name in gltf_mats:
                obj.data.materials[i] = gltf_mats[m.name]

    rig_col = bpy.data.collections.get(RIG_COL_NAME)
    if rig_col:
        rig_col.hide_viewport = False
    arm_obj = bpy.data.objects.get("Atlas_Rig") or next(
        (o for o in bpy.data.objects if o.type == "ARMATURE"), None
    )
    arm_obj.hide_viewport = False
    arm_obj.data.pose_position = "REST"
    bpy.context.view_layer.update()

    all_meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.get("layer") in glb_files]

    # Selective decimation (NEVER decimate hero-baked meshes so UVMap_Hero stays 1:1!)
    # Also strip UV layers in memory on non-hero meshes so TEXCOORD_0 stays lean.
    dec_cnt = 0
    for obj in all_meshes:
        lc = obj.get("layer", "")
        npoly = len(obj.data.polygons)
        is_hero = bool(obj.get("is_hero_baked", 0))
        if is_hero:
            continue
        for uv_layer in list(obj.data.uv_layers):
            obj.data.uv_layers.remove(uv_layer)
        ratio = None
        if lc == "L8b" and npoly > 18000:
            ratio = max(0.32, 14000.0 / npoly)
        elif lc == "L8a" and npoly > 12000:
            ratio = max(0.18, 8000.0 / npoly)
        elif lc in ("L4a", "L4b") and npoly > 3500:
            ratio = max(0.42, 2400.0 / npoly)
        elif lc == "L1" and npoly > 7000:
            ratio = max(0.45, 5000.0 / npoly)
        elif lc in ("L5", "L6", "L7") and npoly > 4500:
            ratio = max(0.50, 2800.0 / npoly)
        if ratio is not None and ratio < 0.97:
            _bake_decimate_keeping_weights(obj, ratio)
            dec_cnt += 1

    print(f"  [{region_key}] decimated={dec_cnt} (heroes protected), baking physical RGB COLOR_0 (AO/Curv/Thick) on {len(all_meshes)} meshes...", flush=True)
    compute_physical_vertex_maps(all_meshes, ao_rays=24, thick_rays=12)

    out_dir = cfg["out_dir"]
    os.makedirs(out_dir, exist_ok=True)
    raw_dir = f"/tmp/ooa_raw_v33_{region_key}"
    os.makedirs(raw_dir, exist_ok=True)
    layer_stats = {}

    for layer_code, filename in glb_files.items():
        col = bpy.data.collections.get(cfg["layer_cols"][layer_code])
        if not col:
            continue
        meshes = [o for o in col.all_objects if o.type == "MESH"]
        if not meshes:
            continue

        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True)
        for obj in meshes:
            obj.hide_viewport = False
            obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj

        raw_glb = os.path.join(raw_dir, filename)
        out_glb = os.path.join(out_dir, filename)
        bpy.ops.export_scene.gltf(
            filepath=raw_glb,
            export_format="GLB",
            use_selection=True,
            export_apply=False,
            export_skins=True,
            export_def_bones=True,
            export_all_influences=False,
            export_extras=True,
            export_yup=True,
            export_normals=True,
            export_texcoords=True,
            export_vertex_color="ACTIVE",
            export_materials="EXPORT",
            export_draco_mesh_compression_enable=False,
        )

        cmd = [
            "npx", "--yes", "@gltf-transform/cli", "optimize",
            raw_glb, out_glb,
            "--compress", "meshopt", "--meshopt-level", "high",
            "--flatten", "false", "--join", "false", "--join-meshes", "false",
            "--join-named", "false", "--palette", "false", "--instance", "false",
            "--prune", "false",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"gltf-transform failed for {region_key}/{filename}: {res.stderr[:500]}")

        raw_kb = os.path.getsize(raw_glb) / 1024.0
        opt_kb = os.path.getsize(out_glb) / 1024.0
        layer_stats[layer_code] = {"file": filename, "mesh_count": len(meshes), "meshopt_kb": round(opt_kb, 1)}
        print(f"  [{region_key}/{layer_code}] {filename}: {len(meshes)} meshes | raw={raw_kb:.1f} KB -> meshopt={opt_kb:.1f} KB", flush=True)

    shutil.rmtree(raw_dir, ignore_errors=True)
    if len(layer_stats) != len(glb_files):
        missing = sorted(set(glb_files) - set(layer_stats))
        raise RuntimeError(f"[{region_key}] Missing exported layers: {missing}")
    total_mb = round(sum(v["meshopt_kb"] for v in layer_stats.values()) / 1024.0, 2)
    print(f"  [{region_key}] TOTAL MESHOPT = {total_mb:.2f} MB (elapsed {time.time()-t0:.1f}s)", flush=True)

    for cp in cfg["catalogs"]:
        if not os.path.exists(cp):
            continue
        with open(cp, "r", encoding="utf-8") as f:
            cat = json.load(f)
        cat["version"] = "3.4.0"
        cat["total_meshopt_mb"] = total_mb
        for lm in cat.get("layer_manifest", []):
            lid = lm.get("id")
            if lid in layer_stats:
                lm["meshopt_kb"] = layer_stats[lid]["meshopt_kb"]
        with open(cp, "w", encoding="utf-8") as f:
            json.dump(cat, f, indent=2, ensure_ascii=False)
            f.write("\n")


def main() -> None:
    only = None
    if "--" in sys.argv:
        for arg in sys.argv[sys.argv.index("--") + 1 :]:
            if arg.startswith("only="):
                only = arg.split("=", 1)[1].strip()
    for rk in ("upper_limb", "lower_limb", "spine"):
        if only in (None, rk):
            export_region(rk)
    print("\nALL 33 v3.3.0 SKINNED MESHOPT GLBS EXPORTED!")


if __name__ == "__main__":
    main()
