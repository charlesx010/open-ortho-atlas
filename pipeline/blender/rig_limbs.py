"""Adds editable anatomical armatures (`Atlas_Rig`) and smooth weights to BOTH
`01_membro_superior.blend` and `02_membro_inferior.blend`, injects `rig_spec` +
6 orthopedic `pose_presets` per limb into all catalogs, and re-exports all 22
lazy-loaded skinned Meshopt GLBs (preserving 100% of individual mesh nodes,
Vertex AO `COLOR_0`, `skins`, `JOINTS_0`, and `WEIGHTS_0`).

Usage:
  blender -b --factory-startup --python pipeline/blender/rig_limbs.py
  (or pass -- only=upper_limb / -- only=lower_limb)
"""
import json
import math
import os
import shutil
import subprocess
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

_orig_print = print
def print(*args, **kwargs):
    kwargs.setdefault("flush", True)
    _orig_print(*args, **kwargs)

ATLAS_ROOT = "/home/antigravity/atlas-ortopedico-3d"
REPO_ROOT = "/home/antigravity/open-ortho-atlas"

RIG_COL_NAME = "Rig_Articulacao"
RIG_OBJ_NAME = "Atlas_Rig"

UPPER_GLB_FILES = {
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
}

LOWER_GLB_FILES = {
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
}

LAYER_COLS_UPPER = {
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
}

LAYER_COLS_LOWER = {
    **LAYER_COLS_UPPER,
    "L1_contexto": "L1_contexto_pelvico",
}


def clamp(x, a=0.0, b=1.0):
    return a if x < a else (b if x > b else x)


def smoothstep(edge0, edge1, x):
    t = clamp((x - edge0) / (edge1 - edge0) if abs(edge1 - edge0) > 1e-8 else 0.0)
    return t * t * (3.0 - 2.0 * t)


def bl_to_three_dir(v):
    v = Vector(v).normalized()
    return [round(float(v.x), 5), round(float(v.z), 5), round(float(-v.y), 5)]


def bl_vec(v):
    v = Vector(v).normalized()
    return [round(float(v.x), 5), round(float(v.y), 5), round(float(v.z), 5)]


def _hex_to_rgba(hex_str, alpha=1.0):
    h = hex_str.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (lin(r), lin(g), lin(b), alpha)


def _get_landmark(catalog, substr, fallback):
    sub = substr.lower()
    for lm in catalog.get("landmarks", []):
        if (lm.get("label_en") or "").lower() == sub:
            return Vector(lm["pos_mm"]) / 1000.0
    for lm in catalog.get("landmarks", []):
        if sub in (lm.get("label_en") or "").lower():
            return Vector(lm["pos_mm"]) / 1000.0
    return Vector(fallback)


def _extreme_centroid(obj_name, z_high=True, band_m=0.015, fallback=(0, 0, 0)):
    obj = bpy.data.objects.get(obj_name)
    if not obj or obj.type != "MESH" or not obj.data.vertices:
        return Vector(fallback)
    pts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    zt = max(p.z for p in pts) if z_high else min(p.z for p in pts)
    band = [p for p in pts if abs(p.z - zt) <= band_m]
    return sum(band, Vector()) / max(1, len(band))


def _mesh_center(obj_name, fallback=(0, 0, 0)):
    obj = bpy.data.objects.get(obj_name)
    if not obj or obj.type != "MESH" or not obj.data.vertices:
        return Vector(fallback)
    pts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    return Vector((
        (min(p.x for p in pts) + max(p.x for p in pts)) * 0.5,
        (min(p.y for p in pts) + max(p.y for p in pts)) * 0.5,
        (min(p.z for p in pts) + max(p.z for p in pts)) * 0.5,
    ))


def _clean_existing_rig():
    old_rig = bpy.data.objects.get(RIG_OBJ_NAME)
    if old_rig:
        for obj in bpy.data.objects:
            if obj.type == "MESH":
                for m in list(obj.modifiers):
                    if m.type == "ARMATURE":
                        obj.modifiers.remove(m)
                obj.vertex_groups.clear()
                if obj.parent == old_rig:
                    obj.parent = None
        arm_data = old_rig.data
        bpy.data.objects.remove(old_rig, do_unlink=True)
        if arm_data and arm_data.users == 0:
            bpy.data.armatures.remove(arm_data)
    old_col = bpy.data.collections.get(RIG_COL_NAME)
    if old_col:
        bpy.data.collections.remove(old_col)


def _create_armature(bone_defs):
    """bone_defs: list of (name, parent_name_or_None, head_vec, tail_vec)."""
    arm_data = bpy.data.armatures.new(f"{RIG_OBJ_NAME}_Data")
    arm_obj = bpy.data.objects.new(RIG_OBJ_NAME, arm_data)
    rig_col = bpy.data.collections.new(RIG_COL_NAME)
    bpy.context.scene.collection.children.link(rig_col)
    rig_col.objects.link(arm_obj)
    rig_col.hide_render = True
    arm_obj.hide_render = True
    arm_obj.hide_viewport = False

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    eb_map = {}
    for bname, pname, head, tail in bone_defs:
        eb = arm_data.edit_bones.new(bname)
        eb.head = Vector(head)
        eb.tail = Vector(tail)
        if (eb.tail - eb.head).length < 0.005:
            eb.tail = eb.head + Vector((0, 0, 0.03))
        eb.use_deform = True
        eb.use_connect = False
        if pname and pname in eb_map:
            eb.parent = eb_map[pname]
        eb_map[bname] = eb

    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
    arm_data.pose_position = "POSE"
    return arm_obj


def _assign_weights(obj, arm_obj, bone_names, weight_fn):
    """Fast vertex-group assignment keeping top 4 non-zero normalized weights per vertex."""
    # Clear and recreate vertex groups in fixed order
    obj.vertex_groups.clear()
    vg_map = {bn: obj.vertex_groups.new(name=bn) for bn in bone_names}
    mw = obj.matrix_world
    me = obj.data
    n_verts = len(me.vertices)
    if n_verts == 0:
        return

    # Collect per-group vertex lists for batch .add()
    buckets = {bn: {} for bn in bone_names}
    for v in me.vertices:
        wp = mw @ v.co
        wdict = weight_fn(wp)
        items = [(bn, float(w)) for bn, w in wdict.items() if w > 1e-4 and bn in vg_map]
        if not items:
            items = [("root", 1.0)]
        items.sort(key=lambda kv: kv[1], reverse=True)
        items = items[:4]
        s = sum(w for _, w in items)
        if s <= 1e-8:
            items = [("root", 1.0)]
            s = 1.0
        for bn, w in items:
            nw = w / s
            buckets[bn].setdefault(round(nw, 4), []).append(v.index)

    for bn, w_to_vids in buckets.items():
        vg = vg_map[bn]
        for nw, vids in w_to_vids.items():
            if nw > 0.0 and vids:
                vg.add(vids, nw, "REPLACE")

    # Parent object to armature (keeps transform intact since all meshes sit at world origin)
    obj.parent = arm_obj
    mod = obj.modifiers.new("Atlas_Armature", "ARMATURE")
    mod.object = arm_obj
    mod.use_deform_preserve_volume = True


def _assign_rigid(obj, arm_obj, bone_names, target_bone):
    obj.vertex_groups.clear()
    vg = obj.vertex_groups.new(name=target_bone)
    all_idx = list(range(len(obj.data.vertices)))
    if all_idx:
        vg.add(all_idx, 1.0, "REPLACE")
    obj.parent = arm_obj
    mod = obj.modifiers.new("Atlas_Armature", "ARMATURE")
    mod.object = arm_obj
    mod.use_deform_preserve_volume = True


def compute_bvh_vertex_ao(objs, ray_count=24, max_dist=0.060):
    dirs = []
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(ray_count):
        z = (i + 0.5) / ray_count
        r = math.sqrt(max(0.0, 1.0 - z * z))
        theta = golden * i
        dirs.append(Vector((math.cos(theta) * r, math.sin(theta) * r, z)).normalized())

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

    l12_objs = [o for o in objs if o.type == "MESH" and o.get("layer") in ("L1", "L2")]
    l4_objs = [o for o in objs if o.type == "MESH" and o.get("layer") in ("L4a", "L4b")]
    bvh_l12 = _build_combined_bvh(l12_objs) if l12_objs else None
    bvh_l4 = _build_combined_bvh(l4_objs) if l4_objs else None

    for obj in objs:
        if obj.type != "MESH" or not obj.data or len(obj.data.vertices) == 0:
            continue
        me = obj.data
        layer = obj.get("layer", "")
        dist = max_dist
        use_world = False
        bvh = None
        if layer in ("L1", "L2") and bvh_l12 is not None:
            bvh = bvh_l12
            use_world = True
            dist = 0.048
        elif layer in ("L4a", "L4b") and bvh_l4 is not None:
            bvh = bvh_l4
            use_world = True
            dist = 0.052
        elif layer in ("L5", "L6", "L7"):
            dist = 0.024
        elif layer == "L8b":
            dist = 0.085
        elif layer in ("L3", "L8a"):
            dist = 0.036

        if bvh is None:
            verts = [v.co for v in me.vertices]
            polys = [p.vertices[:] for p in me.polygons]
            if not polys:
                continue
            bvh = BVHTree.FromPolygons(verts, polys, epsilon=1e-5)

        mw = obj.matrix_world
        rot_3x3 = mw.to_3x3()
        n_verts = len(me.vertices)
        vert_ao = np.ones(n_verts, dtype=np.float32)

        for vi, v in enumerate(me.vertices):
            p = (mw @ v.co) if use_world else v.co
            n = (rot_3x3 @ v.normal) if use_world else v.normal
            if n.length < 1e-6:
                continue
            n = n.normalized()
            ref = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.9 else Vector((1.0, 0.0, 0.0))
            t = ref.cross(n).normalized()
            b = n.cross(t).normalized()
            origin = p + n * 0.0008
            hits = 0.0
            for d in dirs:
                wd = t * d.x + b * d.y + n * d.z
                loc, _norm, _idx, hdist = bvh.ray_cast(origin, wd, dist)
                if loc is not None and hdist is not None:
                    hits += 1.0 - (hdist / dist) * 0.58
            occ = min(1.0, hits / ray_count)
            vert_ao[vi] = 1.0 - occ * 0.90

        ca = me.color_attributes.get("Color")
        if ca is None:
            ca = me.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")
        me.color_attributes.active_color = ca
        me.color_attributes.render_color_index = list(me.color_attributes).index(ca)

        # Richer warm anatomical crevice occlusion (foramina, sulci, joint recesses)
        ao_r = 0.38 + 0.62 * vert_ao
        ao_g = 0.34 + 0.66 * vert_ao
        ao_b = 0.28 + 0.72 * vert_ao

        loop_vids = np.empty(len(me.loops), dtype=np.int32)
        me.loops.foreach_get("vertex_index", loop_vids)
        rgba = np.empty((len(me.loops), 4), dtype=np.float32)
        rgba[:, 0] = ao_r[loop_vids]
        rgba[:, 1] = ao_g[loop_vids]
        rgba[:, 2] = ao_b[loop_vids]
        rgba[:, 3] = 1.0
        ca.data.foreach_set("color", rgba.ravel())
        me.update()


def _bake_decimate_keeping_weights(obj, ratio):
    """Apply ONLY Decimate while Armature modifier is hidden, preserving vertex groups & Armature."""
    arm_mods = [m for m in obj.modifiers if m.type == "ARMATURE"]
    for m in arm_mods:
        m.show_viewport = False
    dec = obj.modifiers.new("__web_dec", "DECIMATE")
    dec.ratio = ratio
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    # Move decimate to top so it evaluates cleanly before Armature
    bpy.ops.object.modifier_move_to_index(modifier=dec.name, index=0)
    bpy.ops.object.modifier_apply(modifier=dec.name)
    for m in arm_mods:
        m.show_viewport = True


def export_skinned_layer_glbs(arm_obj, layer_cols, glb_files, out_dir, tag):
    os.makedirs(out_dir, exist_ok=True)
    # Build glTF-safe Principled BSDF copies matching Netter_* colors
    gltf_mats = {}
    for mat_name in [m.name for m in bpy.data.materials if m.name.startswith("Netter_")]:
        orig = bpy.data.materials[mat_name]
        gmat = bpy.data.materials.new(name=f"GLTF_{mat_name}")
        gmat.use_nodes = True
        bsdf = gmat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            hex_col = orig.get("export_hex", "#EAE0C8")
            alpha = float(orig.get("base_alpha", 1.0))
            rough = float(orig.get("base_roughness", 0.45))
            bsdf.inputs["Base Color"].default_value = _hex_to_rgba(hex_col, 1.0)
            bsdf.inputs["Roughness"].default_value = rough
            bsdf.inputs["Alpha"].default_value = alpha
            bsdf.inputs["Metallic"].default_value = 0.0
            bsdf.inputs["Specular IOR Level"].default_value = 0.42
            if alpha < 0.99 and hasattr(gmat, "blend_method"):
                gmat.blend_method = "BLEND"
        gltf_mats[mat_name] = gmat

    for obj in bpy.data.objects:
        if obj.type != "MESH" or obj.get("layer") not in glb_files:
            continue
        for i, m in enumerate(obj.data.materials):
            if m and m.name in gltf_mats:
                obj.data.materials[i] = gltf_mats[m.name]

    # Ensure rig is visible & in REST pose during export
    rig_col = bpy.data.collections.get(RIG_COL_NAME)
    if rig_col:
        rig_col.hide_viewport = False
    arm_obj.hide_viewport = False
    arm_obj.data.pose_position = "REST"
    bpy.context.view_layer.update()

    # Decimate high-poly meshes safely while preserving vertex groups & Armature modifier
    all_meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.get("layer") in glb_files]
    for obj in all_meshes:
        lc = obj.get("layer", "")
        npoly = len(obj.data.polygons)
        ratio = None
        if lc == "L8b" and npoly > 18000:
            ratio = max(0.32, 14000.0 / npoly)
        elif lc == "L8a" and npoly > 12000:
            ratio = max(0.18, 8000.0 / npoly)
        elif lc in ("L4a", "L4b") and npoly > 3500:
            ratio = max(0.38, 2200.0 / npoly)
        elif lc == "L1" and npoly > 7000:
            ratio = max(0.45, 5000.0 / npoly)
        elif lc in ("L5", "L6", "L7") and npoly > 2500:
            ratio = max(0.45, 1600.0 / npoly)
        if ratio is not None and ratio < 0.97:
            _bake_decimate_keeping_weights(obj, ratio)

    print(f"[{tag}] Baking 24-ray multi-object Contact AO for {len(all_meshes)} skinned meshes...")
    compute_bvh_vertex_ao(all_meshes, ray_count=24, max_dist=0.060)

    raw_dir = f"/tmp/ooa_raw_skinned_{tag}"
    os.makedirs(raw_dir, exist_ok=True)
    layer_stats = {}

    for layer_code, filename in glb_files.items():
        col = bpy.data.collections.get(layer_cols[layer_code])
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
            export_vertex_color="ACTIVE",
            export_materials="EXPORT",
            export_draco_mesh_compression_enable=False,
        )

        # Compress with gltf-transform WITHOUT merging, flattening, or pruning bones!
        cmd = [
            "npx",
            "--yes",
            "@gltf-transform/cli",
            "optimize",
            raw_glb,
            out_glb,
            "--compress",
            "meshopt",
            "--meshopt-level",
            "high",
            "--flatten",
            "false",
            "--join",
            "false",
            "--join-meshes",
            "false",
            "--join-named",
            "false",
            "--palette",
            "false",
            "--instance",
            "false",
            "--prune",
            "false",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"gltf-transform failed for {tag}/{filename}: {res.stderr[:500]}")

        raw_kb = os.path.getsize(raw_glb) / 1024.0
        opt_kb = os.path.getsize(out_glb) / 1024.0
        layer_stats[layer_code] = {
            "file": filename,
            "mesh_count": len(meshes),
            "raw_kb": round(raw_kb, 1),
            "meshopt_kb": round(opt_kb, 1),
        }
        print(f"  [{tag}/{layer_code}] {filename}: {len(meshes)} meshes | raw={raw_kb:.1f} KB -> meshopt={opt_kb:.1f} KB")

    shutil.rmtree(raw_dir, ignore_errors=True)
    return layer_stats


def update_catalogs(paths, rig_spec, rec_poses, layer_stats):
    total_mb = round(sum(v["meshopt_kb"] for v in layer_stats.values()) / 1024.0, 2)
    for p in paths:
        if not os.path.exists(p):
            continue
        with open(p, "r", encoding="utf-8") as f:
            cat = json.load(f)
        cat["version"] = "3.4.0"
        cat["total_meshopt_mb"] = total_mb
        cat["rig_spec"] = rig_spec
        cat["attribution"] = (
            "Z-Anatomy (CC BY-SA 4.0) · Live Anatomy Atlas (CC BY-SA 4.0) · "
            "BodyParts3D (DBCLS, CC BY 4.0) · Anatomy Studio (MIT) · "
            "Rig Biomechanics inspired by human-muscle-rig (CC BY 4.0)"
        )
        for lm in cat.get("layer_manifest", []):
            lid = lm.get("id")
            if lid in layer_stats:
                lm["meshopt_kb"] = layer_stats[lid]["meshopt_kb"]
        for ap in cat.get("surgical_approaches", []):
            if ap.get("id") in rec_poses:
                ap["recommended_pose_id"] = rec_poses[ap["id"]]
        with open(p, "w", encoding="utf-8") as f:
            json.dump(cat, f, indent=2, ensure_ascii=False)
        print(f"  Updated catalog -> {p} (total_meshopt_mb={total_mb})")


def rig_upper_limb():
    print("\n================ RIGGING 01_membro_superior ================")
    blend_path = os.path.join(ATLAS_ROOT, "regioes/01_membro_superior/01_membro_superior.blend")
    cat_paths = [
        os.path.join(REPO_ROOT, "data/upper_limb/upper_limb_catalog.json"),
        os.path.join(REPO_ROOT, "apps/web/public/data/upper_limb_catalog.json"),
        os.path.join(ATLAS_ROOT, "regioes/01_membro_superior/01_membro_superior_catalog.json"),
    ]
    out_glb_dir = os.path.join(REPO_ROOT, "apps/web/public/models/upper_limb")

    with open(cat_paths[0], "r", encoding="utf-8") as f:
        cat = json.load(f)

    bpy.ops.wm.open_mainfile(filepath=blend_path)
    _clean_existing_rig()

    piv = cat["joint_pivots_mm"]
    p_gh = Vector(piv["shoulder_gh"]) / 1000.0
    p_el = Vector(piv["elbow_trochlea"]) / 1000.0
    p_wr = Vector(piv["wrist_radiocarpal"]) / 1000.0
    p_rad_head = _get_landmark(cat, "Head of radius", _extreme_centroid("bone.radius.R", z_high=True, band_m=0.012))
    p_uln_head = _get_landmark(cat, "Head of ulna", _extreme_centroid("bone.ulna.R", z_high=False, band_m=0.015))
    lat_ep = _get_landmark(cat, "Lateral epicondyle of humerus", p_el + Vector((-0.032, 0.0, 0.01)))
    med_ep = _get_landmark(cat, "Medial epicondyle of humerus", p_el + Vector((0.032, 0.0, 0.01)))
    p_hand_tip = p_wr + Vector((-0.01, -0.01, -0.18))

    # Verified Blender Z-up right-hand axes
    ax_sh_flex = Vector((-1.0, 0.0, 0.0))
    ax_sh_abd = Vector((0.0, 1.0, 0.0))
    ax_sh_rot = (p_el - p_gh).normalized()
    ax_el_flex = (lat_ep - med_ep).normalized()
    ax_pronate = (p_rad_head - p_uln_head).normalized()
    ax_wr_flex = Vector((-1.0, 0.0, 0.0))
    ax_wr_dev = Vector((0.0, -1.0, 0.0))

    bone_defs = [
        ("root", None, Vector((0.05, 0.0, 0.02)), Vector((0.05, 0.0, 0.14))),
        ("upper_arm", "root", p_gh, p_el),
        ("forearm_ulna", "upper_arm", p_el, p_uln_head),
        ("forearm_radius", "forearm_ulna", p_rad_head, p_uln_head),
        ("hand", "forearm_radius", p_wr, p_hand_tip),
    ]
    bone_names = [b[0] for b in bone_defs]
    arm_obj = _create_armature(bone_defs)

    u_fa = (p_wr - p_el).normalized()
    len_fa = max(0.15, (p_wr - p_el).length)
    n_gh = Vector((-0.65, 0.0, -0.76)).normalized()

    root_rigid_ids = {
        "bone.clavicle.R", "bone.scapula.R", "labrum.glenoid.R",
        "cartilage.glenoid_fossa.R", "cartilage.disc_acromioclavicular.R",
        "cartilage.disc_sternoclavicular.R",
    }
    thorax_locked_kw = (
        "clavicle", "sternoclavicular", "acromioclavicular", "coracoclavicular",
        "conoid", "trapezoid_ligament", "coracoacromial", "transverse_scapular",
        "subclavius", "serratus", "rhomboid", "levator_scapulae", "trapezius",
        "pectoralis_minor", "brachiocephalic", "subclavian", "suprascapular",
        "long_thoracic", "dorsal_scapular", "accessory_xi",
        "brachial_plexus_roots", "brachial_plexus_superior_trunk",
        "brachial_plexus_middle_trunk", "brachial_plexus_inferior_trunk",
        "bp_ant_div_", "bp_post_div_", "fascia.clavipectoral", "fascia.pectoral",
        "thoracodorsal", "circumflex_scapular", "lateral_thoracic", "thoracoacromial",
    )
    upper_arm_hugging_kw = (
        "anterior_circumflex_humeral", "posterior_circumflex_humeral",
        "deep_brachial", "middle_collateral", "radial_collateral",
        "superior_ulnar_collateral", "inferior_ulnar_collateral",
    )
    bridge_soft_kw = (
        "muscle.latissimus_dorsi", "muscle.pectoralis_major", "muscle.teres_major",
        "artery.axillary", "vein.axillary", "artery.subscapular",
        "nerve.axillary", "nerve.musculocutaneous", "nerve.medial_cord",
        "nerve.lateral_cord", "nerve.posterior_cord",
    )
    neurovasc_elbow_kw = (
        "artery.brachial", "vein.brachial", "nerve.median", "nerve.ulnar", "nerve.radial",
        "vein.basilic", "vein.cephalic",
    )
    elbow_anchor_kw = ("ligament.annular", "capsule.articular_capsule_of_elbow", "bursa.subtendinous_bursa_of_triceps", "bursa.olecranon")

    def weight_soft(v, allow_pronate=True, gh_lo=-0.048, gh_hi=0.052, el_half=0.038, lock_x_hi=0.055, lock_x_lo=-0.025):
        # C1-continuous thorax -> upper_arm modulation (eliminates discontinuous tear cliffs)
        d_gh = (v - p_gh).dot(n_gh)
        s_gh = smoothstep(gh_lo, gh_hi, d_gh) * smoothstep(lock_x_hi, lock_x_lo, v.x)

        d_el = (v - p_el).dot(u_fa)
        s_el = smoothstep(-el_half, el_half, d_el) * smoothstep(0.10, 0.45, s_gh)
        d_wr = (v - p_wr).dot(u_fa)
        s_wr = smoothstep(-0.024, 0.024, d_wr) * smoothstep(0.10, 0.40, s_el)

        w_root = 1.0 - s_gh
        w_arm = s_gh * (1.0 - s_el)
        w_fa_total = s_gh * s_el * (1.0 - s_wr)
        w_hand = s_gh * s_el * s_wr

        if allow_pronate:
            t_fa = clamp(d_el / len_fa, 0.0, 1.0)
            w_rad_frac = smoothstep(0.08, 0.92, t_fa)
        else:
            w_rad_frac = 0.0

        return {
            "root": w_root,
            "upper_arm": w_arm,
            "forearm_ulna": w_fa_total * (1.0 - w_rad_frac),
            "forearm_radius": w_fa_total * w_rad_frac,
            "hand": w_hand,
        }

    def weight_humeral_hugging(v):
        # Follow humerus rigidly above elbow crease so circumflex/profunda brachii never slice humerus
        d_el = (v - p_el).dot(u_fa)
        s_el = smoothstep(-0.020, 0.055, d_el)
        d_wr = (v - p_wr).dot(u_fa)
        s_wr = smoothstep(-0.022, 0.022, d_wr) * s_el
        return {
            "upper_arm": 1.0 - s_el,
            "forearm_ulna": s_el * (1.0 - s_wr),
            "hand": s_el * s_wr,
        }

    def weight_elbow_anchor(v):
        d_el = (v - p_el).dot(u_fa)
        s_el = smoothstep(-0.026, 0.026, d_el)
        return {"upper_arm": 1.0 - s_el, "forearm_ulna": s_el}

    count = 0
    for obj in sorted(bpy.data.objects, key=lambda o: o.name):
        if obj.type != "MESH" or obj.get("layer") not in UPPER_GLB_FILES:
            continue
        aid = str(obj.get("atlas_id", obj.name))
        lyr = obj.get("layer", "")
        al = aid.lower()
        count += 1
        obj_zmax = max(((obj.matrix_world @ v.co).z for v in obj.data.vertices), default=-999.0)

        if lyr == "L1_contexto" or aid in root_rigid_ids:
            _assign_rigid(obj, arm_obj, bone_names, "root")
        elif aid in ("bone.humerus.R", "cartilage.humeral_head.R"):
            _assign_rigid(obj, arm_obj, bone_names, "upper_arm")
        elif aid == "bone.ulna.R":
            _assign_rigid(obj, arm_obj, bone_names, "forearm_ulna")
        elif aid in ("bone.radius.R", "cartilage.tfcc_druj_disc.R"):
            _assign_rigid(obj, arm_obj, bone_names, "forearm_radius")
        elif lyr == "L1" or aid == "nail.hand.R":
            _assign_rigid(obj, arm_obj, bone_names, "hand")
        elif obj_zmax > -0.15 and any(k in al for k in thorax_locked_kw):
            _assign_rigid(obj, arm_obj, bone_names, "root")
        elif any(k in al for k in upper_arm_hugging_kw):
            _assign_weights(obj, arm_obj, bone_names, weight_humeral_hugging)
        elif any(k in al for k in elbow_anchor_kw):
            _assign_weights(obj, arm_obj, bone_names, weight_elbow_anchor)
        elif any(k in al for k in bridge_soft_kw):
            _assign_weights(obj, arm_obj, bone_names, lambda v: weight_soft(v, allow_pronate=False, gh_lo=-0.088, gh_hi=0.058, el_half=0.048, lock_x_hi=0.068, lock_x_lo=-0.032))
        elif any(k in al for k in neurovasc_elbow_kw):
            _assign_weights(obj, arm_obj, bone_names, lambda v: weight_soft(v, allow_pronate=True, el_half=0.052))
        elif aid.startswith(("muscle.biceps_", "muscle.brachialis", "muscle.triceps_", "muscle.coracobrachialis")):
            _assign_weights(obj, arm_obj, bone_names, lambda v: weight_soft(v, allow_pronate=False, el_half=0.044))
        else:
            _assign_weights(obj, arm_obj, bone_names, lambda v: weight_soft(v, allow_pronate=True))

    print(f"  Skinned {count} upper-limb meshes to Atlas_Rig (5 bones).")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
    print(f"  Saved rigged master blend -> {blend_path} ({os.path.getsize(blend_path)/1024/1024:.2f} MB)")

    rig_spec = {
        "armature_name": RIG_OBJ_NAME,
        "bones": bone_names,
        "primary_anim_joint": "elbow_flex",
        "joints": [
            {"id": "shoulder_flex", "label_pt": "Ombro — Flexão / Extensão", "bone": "upper_arm", "axis_bl": bl_vec(ax_sh_flex), "axis_three": bl_to_three_dir(ax_sh_flex), "min_deg": -40, "max_deg": 145, "default_deg": 0},
            {"id": "shoulder_abd", "label_pt": "Ombro — Abdução / Adução", "bone": "upper_arm", "axis_bl": bl_vec(ax_sh_abd), "axis_three": bl_to_three_dir(ax_sh_abd), "min_deg": -15, "max_deg": 125, "default_deg": 0},
            {"id": "shoulder_rot", "label_pt": "Ombro — Rotação Ext. / Int.", "bone": "upper_arm", "axis_bl": bl_vec(ax_sh_rot), "axis_three": bl_to_three_dir(ax_sh_rot), "min_deg": -70, "max_deg": 80, "default_deg": 0},
            {"id": "elbow_flex", "label_pt": "Cotovelo — Flexão", "bone": "forearm_ulna", "axis_bl": bl_vec(ax_el_flex), "axis_three": bl_to_three_dir(ax_el_flex), "min_deg": 0, "max_deg": 135, "default_deg": 0},
            {"id": "forearm_pronation", "label_pt": "Antebraço — Pronação", "bone": "forearm_radius", "axis_bl": bl_vec(ax_pronate), "axis_three": bl_to_three_dir(ax_pronate), "min_deg": 0, "max_deg": 85, "default_deg": 0},
            {"id": "wrist_flex", "label_pt": "Punho — Flexão / Extensão", "bone": "hand", "axis_bl": bl_vec(ax_wr_flex), "axis_three": bl_to_three_dir(ax_wr_flex), "min_deg": -65, "max_deg": 70, "default_deg": 0},
            {"id": "wrist_dev", "label_pt": "Punho — Desvio Ulnar / Radial", "bone": "hand", "axis_bl": bl_vec(ax_wr_dev), "axis_three": bl_to_three_dir(ax_wr_dev), "min_deg": -20, "max_deg": 35, "default_deg": 0},
        ],
        "pose_presets": [
            {"id": "anatomical", "label_pt": "Posição Anatômica (0°)", "angles_deg": {}},
            {"id": "beach_chair", "label_pt": "Cadeira de Praia (Deltopeit.)", "angles_deg": {"shoulder_flex": 20, "shoulder_abd": 25, "shoulder_rot": 15, "elbow_flex": 40, "forearm_pronation": 0}},
            {"id": "abduction_90", "label_pt": "Abdução 90° (Ombro)", "angles_deg": {"shoulder_abd": 90, "shoulder_rot": 20, "elbow_flex": 25}},
            {"id": "elbow_flex_90", "label_pt": "Cotovelo 90° (Neutro)", "angles_deg": {"elbow_flex": 90, "forearm_pronation": 40}},
            {"id": "kocher_pronation", "label_pt": "Kocher (Pronação 80°)", "angles_deg": {"elbow_flex": 90, "forearm_pronation": 80}},
            {"id": "henry_supine", "label_pt": "Henry (Supino + Ext. Punho)", "angles_deg": {"elbow_flex": 20, "forearm_pronation": 0, "wrist_flex": -25}},
        ],
    }
    rec_poses = {
        "deltopectoral": "beach_chair",
        "lateral_transdeltoid": "abduction_90",
        "kocher_elbow": "kocher_pronation",
        "henry_volar": "henry_supine",
    }

    stats = export_skinned_layer_glbs(arm_obj, LAYER_COLS_UPPER, UPPER_GLB_FILES, out_glb_dir, "upper_limb")
    update_catalogs(cat_paths, rig_spec, rec_poses, stats)
    return stats


def rig_lower_limb():
    print("\n================ RIGGING 02_membro_inferior ================")
    blend_path = os.path.join(ATLAS_ROOT, "regioes/02_membro_inferior/02_membro_inferior.blend")
    cat_paths = [
        os.path.join(REPO_ROOT, "data/lower_limb/lower_limb_catalog.json"),
        os.path.join(REPO_ROOT, "apps/web/public/data/lower_limb_catalog.json"),
        os.path.join(ATLAS_ROOT, "regioes/02_membro_inferior/02_membro_inferior_catalog.json"),
    ]
    out_glb_dir = os.path.join(REPO_ROOT, "apps/web/public/models/lower_limb")

    with open(cat_paths[0], "r", encoding="utf-8") as f:
        cat = json.load(f)

    bpy.ops.wm.open_mainfile(filepath=blend_path)
    _clean_existing_rig()

    piv = cat["joint_pivots_mm"]
    p_hip = Vector(piv["hip_center"]) / 1000.0
    p_knee = Vector(piv["knee_bicondylar"]) / 1000.0
    p_ankle = Vector(piv["ankle_talar_dome"]) / 1000.0
    p_subtalar = Vector(piv["subtalar_joint"]) / 1000.0
    p_pat = _mesh_center("bone.patella.R", p_knee + Vector((0.0, -0.038, 0.01)))
    p_toes = p_subtalar + Vector((0.0, -0.18, -0.02))

    lat_ep = _get_landmark(cat, "Lateral epicondyle of femur", p_knee + Vector((-0.04, 0.0, 0.02)))
    med_ep = _get_landmark(cat, "Medial epicondyle of femur", p_knee + Vector((0.04, 0.0, 0.02)))
    lat_mall = _get_landmark(cat, "Lateral malleolus", p_ankle + Vector((-0.035, 0.01, -0.01)))
    med_mall = _get_landmark(cat, "Medial malleolus", p_ankle + Vector((0.025, 0.0, 0.005)))

    # Verified Blender Z-up right-hand axes
    ax_hip_flex = Vector((-1.0, 0.0, 0.0))
    ax_hip_abd = Vector((0.0, 1.0, 0.0))
    ax_hip_rot = (p_knee - p_hip).normalized()
    ax_knee_flex = (med_ep - lat_ep).normalized()
    ax_ankle_flex = (lat_mall - med_mall).normalized()
    ax_subtalar_inv = Vector((0.15, -0.90, 0.41)).normalized()

    bone_defs = [
        ("root", None, Vector((0.04, 0.0, 0.06)), Vector((0.04, 0.0, 0.18))),
        ("thigh", "root", p_hip, p_knee),
        ("patella", "thigh", p_knee, p_pat),
        ("shin", "thigh", p_knee, p_ankle),
        ("ankle", "shin", p_ankle, p_subtalar),
        ("subtalar", "ankle", p_subtalar, p_toes),
    ]
    bone_names = [b[0] for b in bone_defs]
    arm_obj = _create_armature(bone_defs)

    n_hip = Vector((-0.36, -0.05, -0.93)).normalized()
    hip_plane_o = p_hip + Vector((-0.008, 0.0, -0.010))

    root_rigid_ids = {"bone.hip_bone.R", "labrum.acetabular.R"}
    pelvis_locked_kw = (
        "sacroiliac", "sacrospinous", "sacrotuberous", "iliolumbar",
        "inguinal", "obturator_membrane", "common_iliac", "external_iliac",
        "internal_iliac", "superior_gluteal", "inferior_gluteal", "pudendal",
        "genitofemoral", "ilio_inguinal", "fascia.iliopsoas", "fascia.piriformis",
    )
    thigh_hugging_kw = (
        "lateral_circumflex_femoral",
        "deep_femoral", "perforating_femoral", "perforating_veins", "superior_lateral_genicular",
        "superior_medial_genicular", "descending_genicular",
    )
    shin_hugging_kw = (
        "anterior_tibial_recurrent",
    )
    knee_soft_kw = (
        "popliteal", "genicular_veins", "common_fibular", "tibial",
        "sciatic", "small_saphenous", "great_saphenous",
        "inferior_medial_genicular", "inferior_lateral_genicular",
    )

    pat_obj = bpy.data.objects.get("bone.patella.R")
    pat_zs = [(pat_obj.matrix_world @ v.co).z for v in pat_obj.data.vertices] if pat_obj else [p_knee.z - 0.01, p_knee.z + 0.03]
    pat_inf_z, pat_sup_z = min(pat_zs), max(pat_zs)

    def weight_patellar_lig(v):
        t = smoothstep(pat_inf_z + 0.010, pat_inf_z - 0.044, v.z)
        return {"patella": 1.0 - t, "shin": t}

    def weight_quad_tendon(v):
        t = smoothstep(pat_sup_z - 0.012, pat_sup_z + 0.056, v.z)
        return {"patella": 1.0 - t, "thigh": t}

    def weight_soft(v, knee_half=0.045, hip_lo=-0.052, hip_hi=0.055):
        # C1-continuous hip modulation (eliminates discontinuous z>0.045 cliff)
        d_hip = (v - hip_plane_o).dot(n_hip)
        s_hip = smoothstep(hip_lo, hip_hi, d_hip) * smoothstep(0.075, 0.015, v.z)

        s_knee = smoothstep(-knee_half, knee_half, p_knee.z - v.z)
        s_ankle = smoothstep(-0.032, 0.032, p_ankle.z - v.z)
        s_sub = smoothstep(-0.016, 0.016, p_subtalar.z - v.z) * smoothstep(p_ankle.y + 0.075, p_ankle.y + 0.025, v.y)

        w_root = 1.0 - s_hip
        w_thigh = s_hip * (1.0 - s_knee)
        w_shin = s_hip * s_knee * (1.0 - s_ankle)
        w_ankle = s_hip * s_knee * s_ankle * (1.0 - s_sub)
        w_sub = s_hip * s_knee * s_ankle * s_sub
        return {
            "root": w_root,
            "thigh": w_thigh,
            "shin": w_shin,
            "ankle": w_ankle,
            "subtalar": w_sub,
        }

    count = 0
    for obj in sorted(bpy.data.objects, key=lambda o: o.name):
        if obj.type != "MESH" or obj.get("layer") not in LOWER_GLB_FILES:
            continue
        aid = str(obj.get("atlas_id", obj.name))
        lyr = obj.get("layer", "")
        al = aid.lower()
        count += 1

        if lyr == "L1_contexto" or aid in root_rigid_ids:
            _assign_rigid(obj, arm_obj, bone_names, "root")
        elif aid in ("bone.femur.R", "cartilage.femoral_head.R"):
            _assign_rigid(obj, arm_obj, bone_names, "thigh")
        elif aid == "bone.patella.R":
            _assign_rigid(obj, arm_obj, bone_names, "patella")
        elif aid in ("bone.tibia.R", "bone.fibula.R", "meniscus.medial.R", "meniscus.lateral.R") or "meniscotibial" in al:
            _assign_rigid(obj, arm_obj, bone_names, "shin")
        elif aid == "bone.talus.R":
            _assign_rigid(obj, arm_obj, bone_names, "ankle")
        elif lyr == "L1" or aid == "nail.foot.R":
            _assign_rigid(obj, arm_obj, bone_names, "subtalar")
        elif any(k in al for k in pelvis_locked_kw):
            _assign_rigid(obj, arm_obj, bone_names, "root")
        elif any(k in al for k in thigh_hugging_kw):
            _assign_rigid(obj, arm_obj, bone_names, "thigh")
        elif any(k in al for k in shin_hugging_kw):
            _assign_rigid(obj, arm_obj, bone_names, "shin")
        elif aid == "ligament.patellar.R":
            _assign_weights(obj, arm_obj, bone_names, weight_patellar_lig)
        elif aid == "tendon.quadriceps.R":
            _assign_weights(obj, arm_obj, bone_names, weight_quad_tendon)
        elif aid in ("ligament.anterior_cruciate.R", "ligament.posterior_cruciate.R"):
            _assign_weights(obj, arm_obj, bone_names, lambda v: weight_soft(v, knee_half=0.022))
        elif any(k in al for k in knee_soft_kw):
            _assign_weights(obj, arm_obj, bone_names, lambda v: weight_soft(v, knee_half=0.058))
        else:
            _assign_weights(obj, arm_obj, bone_names, lambda v: weight_soft(v, knee_half=0.048))

    print(f"  Skinned {count} lower-limb meshes to Atlas_Rig (6 bones).")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
    print(f"  Saved rigged master blend -> {blend_path} ({os.path.getsize(blend_path)/1024/1024:.2f} MB)")

    rig_spec = {
        "armature_name": RIG_OBJ_NAME,
        "bones": bone_names,
        "primary_anim_joint": "knee_flex",
        "joints": [
            {"id": "hip_flex", "label_pt": "Quadril — Flexão / Extensão", "bone": "thigh", "axis_bl": bl_vec(ax_hip_flex), "axis_three": bl_to_three_dir(ax_hip_flex), "min_deg": -25, "max_deg": 120, "default_deg": 0},
            {"id": "hip_abd", "label_pt": "Quadril — Abdução / Adução", "bone": "thigh", "axis_bl": bl_vec(ax_hip_abd), "axis_three": bl_to_three_dir(ax_hip_abd), "min_deg": -20, "max_deg": 45, "default_deg": 0},
            {"id": "hip_rot", "label_pt": "Quadril — Rotação Ext. / Int.", "bone": "thigh", "axis_bl": bl_vec(ax_hip_rot), "axis_three": bl_to_three_dir(ax_hip_rot), "min_deg": -40, "max_deg": 45, "default_deg": 0},
            {
                "id": "knee_flex",
                "label_pt": "Joelho — Flexão",
                "bone": "shin",
                "axis_bl": bl_vec(ax_knee_flex),
                "axis_three": bl_to_three_dir(ax_knee_flex),
                "min_deg": 0,
                "max_deg": 130,
                "default_deg": 0,
                "coupled": [{"bone": "patella", "axis_bl": bl_vec(ax_knee_flex), "axis_three": bl_to_three_dir(ax_knee_flex), "ratio": 0.52}],
            },
            {"id": "ankle_flex", "label_pt": "Tornozelo — Dorsi / Plantiflexão", "bone": "ankle", "axis_bl": bl_vec(ax_ankle_flex), "axis_three": bl_to_three_dir(ax_ankle_flex), "min_deg": -45, "max_deg": 25, "default_deg": 0},
            {"id": "subtalar_inv", "label_pt": "Subtalar — Inversão / Eversão", "bone": "subtalar", "axis_bl": bl_vec(ax_subtalar_inv), "axis_three": bl_to_three_dir(ax_subtalar_inv), "min_deg": -20, "max_deg": 30, "default_deg": 0},
        ],
        "pose_presets": [
            {"id": "anatomical", "label_pt": "Posição Anatômica (0°)", "angles_deg": {}},
            {"id": "kocher_langenbeck_safe", "label_pt": "Kocher-Langenbeck (Ciático)", "angles_deg": {"hip_flex": -5, "knee_flex": 65}},
            {"id": "faber_patrick", "label_pt": "FABER / Patrick (Quadril)", "angles_deg": {"hip_flex": 55, "hip_abd": 35, "hip_rot": 35, "knee_flex": 75}},
            {"id": "tka_flexion_90", "label_pt": "ATJ / Joelho a 90°", "angles_deg": {"hip_flex": 45, "knee_flex": 90}},
            {"id": "sitting_90", "label_pt": "Sentado (90° / 90°)", "angles_deg": {"hip_flex": 85, "knee_flex": 85, "ankle_flex": 5}},
            {"id": "anterior_drawer_ankle", "label_pt": "Tornozelo (Plantiflexão + Inv.)", "angles_deg": {"knee_flex": 15, "ankle_flex": -25, "subtalar_inv": 20}},
        ],
    }
    rec_poses = {
        "kocher_langenbeck": "kocher_langenbeck_safe",
        "medial_parapatellar": "tka_flexion_90",
        "lateral_ankle_fibula": "anterior_drawer_ankle",
    }

    stats = export_skinned_layer_glbs(arm_obj, LAYER_COLS_LOWER, LOWER_GLB_FILES, out_glb_dir, "lower_limb")
    update_catalogs(cat_paths, rig_spec, rec_poses, stats)
    return stats


SPINE_GLB_FILES = {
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
}

LAYER_COLS_SPINE = {
    **LAYER_COLS_UPPER,
    "L1_contexto": "L1_contexto_axial",
}


def rig_spine():
    print("\n================ RIGGING 03_coluna_vertebral ================")
    blend_path = os.path.join(ATLAS_ROOT, "regioes/03_coluna_vertebral/03_coluna_vertebral.blend")
    cat_paths = [
        os.path.join(REPO_ROOT, "data/spine/spine_catalog.json"),
        os.path.join(REPO_ROOT, "apps/web/public/data/spine_catalog.json"),
        os.path.join(ATLAS_ROOT, "regioes/03_coluna_vertebral/03_coluna_vertebral_catalog.json"),
    ]
    out_glb_dir = os.path.join(REPO_ROOT, "apps/web/public/models/spine")

    with open(cat_paths[0], "r", encoding="utf-8") as f:
        cat = json.load(f)

    bpy.ops.wm.open_mainfile(filepath=blend_path)
    _clean_existing_rig()

    piv = cat["joint_pivots_mm"]
    p_l5s1 = Vector(piv["lumbosacral_l5_s1"]) / 1000.0
    p_l23 = Vector(piv["lumbar_l2_l3"]) / 1000.0
    p_t12l1 = Vector(piv["thoracolumbar_t12_l1"]) / 1000.0
    p_c7t1 = Vector(piv["cervicothoracic_c7_t1"]) / 1000.0
    p_c1 = _mesh_center("bone.atlas_c1.M", p_c7t1 + Vector((0.0, 0.0, 0.12)))

    # Verified Blender Z-up right-hand axes (vertebrae stack UP +Z):
    # +X x +Z = -Y (anterior flexion); -Y x +Z = -X (right lateral bend); -Z x -Y = -X (right axial rotation)
    ax_flex = Vector((1.0, 0.0, 0.0))
    ax_lat_r = Vector((0.0, -1.0, 0.0))
    ax_rot_r = Vector((0.0, 0.0, -1.0))

    bone_defs = [
        ("root", None, Vector((0.0, p_l5s1.y, p_l5s1.z - 0.08)), p_l5s1),
        ("lumbar_lower", "root", p_l5s1, p_l23),
        ("lumbar_upper", "lumbar_lower", p_l23, p_t12l1),
        ("thoracic", "lumbar_upper", p_t12l1, p_c7t1),
        ("cervical", "thoracic", p_c7t1, p_c1 + Vector((0.0, 0.0, 0.02))),
    ]
    bone_names = [b[0] for b in bone_defs]
    arm_obj = _create_armature(bone_defs)

    pelvis_rigid = {
        "bone.sacrum.M", "bone.coccyx.M", "cartilage.sacrococcygeal_symphysis.M",
    }
    pelvic_lig_kw = ("sacroiliac", "sacrospinous", "sacrotuberous", "iliolumbar", "intercornual")
    lumbar_lower_bones = {"bone.vertebra_l5.M", "bone.vertebra_l4.M"}
    lumbar_upper_bones = {"bone.vertebra_l3.M", "bone.vertebra_l2.M", "bone.vertebra_l1.M"}
    thoracic_bones = {f"bone.vertebra_t{i}.M" for i in range(1, 13)}
    cervical_bones = {"bone.atlas_c1.M", "bone.axis_c2.M"} | {f"bone.vertebra_c{i}.M" for i in range(3, 8)}

    def weight_spine_soft(v, band=0.032):
        z = v.z
        s1 = smoothstep(p_l5s1.z - band, p_l5s1.z + band, z)
        s2 = smoothstep(p_l23.z - band, p_l23.z + band, z)
        s3 = smoothstep(p_t12l1.z - band, p_t12l1.z + band, z)
        s4 = smoothstep(p_c7t1.z - band, p_c7t1.z + band, z)
        return {
            "root": 1.0 - s1,
            "lumbar_lower": s1 * (1.0 - s2),
            "lumbar_upper": s1 * s2 * (1.0 - s3),
            "thoracic": s1 * s2 * s3 * (1.0 - s4),
            "cervical": s1 * s2 * s3 * s4,
        }

    count = 0
    for obj in sorted(bpy.data.objects, key=lambda o: o.name):
        if obj.type != "MESH" or obj.get("layer") not in SPINE_GLB_FILES:
            continue
        aid = str(obj.get("atlas_id", obj.name))
        lyr = obj.get("layer", "")
        al = aid.lower()
        count += 1

        if aid in ("bone.first_rib_context.R", "bone.first_rib_context.L", "bone.twelfth_rib_context.R", "bone.twelfth_rib_context.L"):
            _assign_rigid(obj, arm_obj, bone_names, "thoracic")
        elif lyr == "L1_contexto" or aid in pelvis_rigid:
            _assign_rigid(obj, arm_obj, bone_names, "root")
        elif aid in lumbar_lower_bones:
            _assign_rigid(obj, arm_obj, bone_names, "lumbar_lower")
        elif aid in lumbar_upper_bones:
            _assign_rigid(obj, arm_obj, bone_names, "lumbar_upper")
        elif aid in thoracic_bones:
            _assign_rigid(obj, arm_obj, bone_names, "thoracic")
        elif aid in cervical_bones:
            _assign_rigid(obj, arm_obj, bone_names, "cervical")
        elif any(k in al for k in pelvic_lig_kw) and "lumbar_branch" not in al:
            _assign_rigid(obj, arm_obj, bone_names, "root")
        elif "roots_of_brachial_plexus" in al:
            _assign_weights(obj, arm_obj, bone_names, lambda v: weight_spine_soft(v, band=0.042))
        elif "cauda_equina" in al or "spinal_dura" in al:
            _assign_weights(obj, arm_obj, bone_names, lambda v: weight_spine_soft(v, band=0.024))
        elif lyr == "L2":
            _assign_weights(obj, arm_obj, bone_names, lambda v: weight_spine_soft(v, band=0.015))
        else:
            _assign_weights(obj, arm_obj, bone_names, lambda v: weight_spine_soft(v, band=0.032))

    print(f"  Skinned {count} spine meshes to Atlas_Rig (5 bones).")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
    print(f"  Saved rigged spine master blend -> {blend_path} ({os.path.getsize(blend_path)/1024/1024:.2f} MB)")

    rig_spec = {
        "armature_name": RIG_OBJ_NAME,
        "bones": bone_names,
        "primary_anim_joint": "lumbar_flex",
        "joints": [
            {
                "id": "lumbar_flex",
                "label_pt": "Lombar — Flexão / Extensão",
                "bone": "lumbar_lower",
                "axis_bl": bl_vec(ax_flex),
                "axis_three": bl_to_three_dir(ax_flex),
                "min_deg": -25,
                "max_deg": 50,
                "default_deg": 0,
                "coupled": [{"bone": "lumbar_upper", "axis_bl": bl_vec(ax_flex), "axis_three": bl_to_three_dir(ax_flex), "ratio": 0.85}],
            },
            {
                "id": "lumbar_lat",
                "label_pt": "Lombar — Inclinação Lat. (D/E)",
                "bone": "lumbar_lower",
                "axis_bl": bl_vec(ax_lat_r),
                "axis_three": bl_to_three_dir(ax_lat_r),
                "min_deg": -25,
                "max_deg": 25,
                "default_deg": 0,
                "coupled": [{"bone": "lumbar_upper", "axis_bl": bl_vec(ax_lat_r), "axis_three": bl_to_three_dir(ax_lat_r), "ratio": 0.70}],
            },
            {"id": "thoracic_flex", "label_pt": "Torácica — Flexão / Extensão", "bone": "thoracic", "axis_bl": bl_vec(ax_flex), "axis_three": bl_to_three_dir(ax_flex), "min_deg": -15, "max_deg": 35, "default_deg": 0},
            {"id": "thoracic_rot", "label_pt": "Torácica — Rotação Axial (D/E)", "bone": "thoracic", "axis_bl": bl_vec(ax_rot_r), "axis_three": bl_to_three_dir(ax_rot_r), "min_deg": -35, "max_deg": 35, "default_deg": 0},
            {"id": "cervical_flex", "label_pt": "Cervical — Flexão / Extensão", "bone": "cervical", "axis_bl": bl_vec(ax_flex), "axis_three": bl_to_three_dir(ax_flex), "min_deg": -45, "max_deg": 50, "default_deg": 0},
            {"id": "cervical_rot", "label_pt": "Cervical — Rotação Axial (D/E)", "bone": "cervical", "axis_bl": bl_vec(ax_rot_r), "axis_three": bl_to_three_dir(ax_rot_r), "min_deg": -60, "max_deg": 60, "default_deg": 0},
        ],
        "pose_presets": [
            {"id": "anatomical", "label_pt": "Posição Anatômica (0°)", "angles_deg": {}},
            {"id": "lumbar_flexion", "label_pt": "Flexão Lombar (Abertura)", "angles_deg": {"lumbar_flex": 16, "thoracic_flex": 5}},
            {"id": "lumbar_extension", "label_pt": "Extensão Lombar (ALIF)", "angles_deg": {"lumbar_flex": -12, "thoracic_flex": -4}},
            {"id": "cervical_acdf_ext", "label_pt": "Extensão Cervical (ACDF)", "angles_deg": {"cervical_flex": -22}},
            {"id": "cervical_post_flex", "label_pt": "Flexão Cervical (Posterior)", "angles_deg": {"cervical_flex": 32}},
            {"id": "axial_rotation_r", "label_pt": "Rotação Axial Direita", "angles_deg": {"thoracic_rot": 22, "cervical_rot": 40}},
        ],
    }
    rec_poses = {
        "smith_robinson_cervical": "cervical_acdf_ext",
        "posterior_cervical": "cervical_post_flex",
        "lumbar_microdiscectomy": "lumbar_flexion",
        "alif_anterior_lumbar": "lumbar_extension",
    }

    stats = export_skinned_layer_glbs(arm_obj, LAYER_COLS_SPINE, SPINE_GLB_FILES, out_glb_dir, "spine")
    update_catalogs(cat_paths, rig_spec, rec_poses, stats)
    return stats


def main():
    only = None
    if "--" in sys.argv:
        for arg in sys.argv[sys.argv.index("--") + 1 :]:
            if arg.startswith("only="):
                only = arg.split("=", 1)[1].strip()
    if only in (None, "upper_limb"):
        rig_upper_limb()
    if only in (None, "lower_limb"):
        rig_lower_limb()
    if only in (None, "spine"):
        rig_spine()
    print("\nRIGGING + SKINNED MESHOPT EXPORT COMPLETE!")


if __name__ == "__main__":
    main()
