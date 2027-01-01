"""Builds Module 03 (v3.0): Complete Articulated Spine (`03_coluna_vertebral`).

Extracts real Z-Anatomy meshes & bevel-converted CURVEs from `Startup.blend` into:
`/home/antigravity/atlas-ortopedico-3d/regioes/03_coluna_vertebral/03_coluna_vertebral.blend`
with 12 clean collections:
`L0_landmarks_planos`, `L1_ossos`, `L1_contexto_axial`, `L2_cartilagem_labrum`,
`L3_ligamentos_capsula_bursas`, `L4a_musculos_superficiais`, `L4b_musculos_profundos`,
`L5_arterias`, `L6_veias`, `L7_nervos_plexos`, `L8a_fascias_retinculos`, `L8b_pele`
plus `Studio_Netter_Light` and `Studio_Reels_Dark`.

Canonical origin: `L5-S1` intervertebral disc center sits at `(0, 0, 0)`.
Axes (Blender Z-up): `+Z` superior, `-Y` anterior, `+Y` posterior, `-X` right, `+X` left.

Usage:
  blender -b --factory-startup --python pipeline/blender/build_spine.py
"""
import json
import math
import os
import re
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

_orig_print = print
def print(*args, **kwargs):
    kwargs.setdefault("flush", True)
    _orig_print(*args, **kwargs)

ATLAS_ROOT = "/home/antigravity/atlas-ortopedico-3d"
STARTUP_BLEND = os.path.join(ATLAS_ROOT, "_vendor/z-anatomy/Z-Anatomy/Startup.blend")
NETTER_BLEND = os.path.join(ATLAS_ROOT, "shared/netter_materials.blend")
LANDMARKS_JSON = os.path.join(ATLAS_ROOT, "_vendor/live-anatomy-atlas/src/data/generated/landmarks.json")

OUT_DIR = os.path.join(ATLAS_ROOT, "regioes/03_coluna_vertebral")
OUT_BLEND = os.path.join(OUT_DIR, "03_coluna_vertebral.blend")
OUT_REPORT = os.path.join(ATLAS_ROOT, "_refs/spine_extract_report.json")

LAYER_COLS = {
    "L0": "L0_landmarks_planos",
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
}

BONES_L1 = [
    ("Atlas (C1)", "bone.atlas_c1.M"),
    ("Axis (C2)", "bone.axis_c2.M"),
    *[ (f"Vertebra C{i}", f"bone.vertebra_c{i}.M") for i in range(3, 8) ],
    *[ (f"Vertebra T{i}", f"bone.vertebra_t{i}.M") for i in range(1, 13) ],
    *[ (f"Vertebra L{i}", f"bone.vertebra_l{i}.M") for i in range(1, 6) ],
    ("Sacrum", "bone.sacrum.M"),
    ("Coccyx", "bone.coccyx.M"),
]

CONTEXT_L1 = [
    ("Hip bone.r", "bone.hip_bone_context.R"),
    ("Hip bone.l", "bone.hip_bone_context.L"),
    ("First rib.r", "bone.first_rib_context.R"),
    ("First rib.l", "bone.first_rib_context.L"),
    ("Twelfth rib.r", "bone.twelfth_rib_context.R"),
    ("Twelfth rib.l", "bone.twelfth_rib_context.L"),
]

DISC_LEVELS = [
    "C2-C3", "C3-C4", "C4-C5", "C5-C6", "C6-C7", "C7-T1",
    "T1-T2", "T2-T3", "T3-T4", "T4-T5", "T5-T6", "T6-T7",
    "T7-T8", "T8-T9", "T9-T10", "T10-T11", "T11-T12", "T12-L1",
    "L1-L2", "L2-L3", "L3-L4", "L4-L5", "L5-S1",
]

LIGAMENTS_L3 = [
    "Anterior longitudinal ligament",
    "Posterior longitudinal ligament",
    "Ligamenta flava",
    "Supraspinous ligament",
    "Interspinous ligaments",
    "Intertransverse ligaments.r",
    "Intertransverse ligaments.l",
    "Nuchal ligament",
    "Intercornual ligament.r",
    "Intercornual ligament.l",
    "Iliolumbar ligament.r",
    "Iliolumbar ligament.l",
    "Anterior sacro-iliac ligament.r",
    "Anterior sacro-iliac ligament.l",
    "Posterior sacro-iliac ligament.r",
    "Posterior sacro-iliac ligament.l",
    "Interosseous sacro-iliac ligament.r",
    "Interosseous sacro-iliac ligament.l",
    "Sacrospinous ligament.r",
    "Sacrospinous ligament.l",
    "Sacrotuberous ligament.r",
    "Sacrotuberous ligament.l",
    "Costotransverse ligament.r",
    "Costotransverse ligament.l",
    "Radiate ligament of head of rib.r",
    "Radiate ligament of head of rib.l",
]

MUSCLES_L4A = [
    "Ascending part of trapezius muscle.r", "Ascending part of trapezius muscle.l",
    "Descending part of trapezius muscle.r", "Descending part of trapezius muscle.l",
    "Transverse part of trapezius muscle.r", "Transverse part of trapezius muscle.l",
    "Latissimus dorsi muscle.r", "Latissimus dorsi muscle.l",
    "Rhomboid major muscle.r", "Rhomboid major muscle.l",
    "Rhomboid minor muscle.r", "Rhomboid minor muscle.l",
    "Levator scapulae.r", "Levator scapulae.l",
    "Serratus posterior superior muscle.r", "Serratus posterior superior muscle.l",
    "Serratus posterior inferior muscle.r", "Serratus posterior inferior muscle.l",
    "Splenius capitis muscle.r", "Splenius capitis muscle.l",
    "Splenius colli muscle.r", "Splenius colli muscle.l",
    "Sternocleidomastoid muscle.r", "Sternocleidomastoid muscle.l",
]

MUSCLES_L4B = [
    "Iliocostalis colli muscle.r", "Iliocostalis colli muscle",
    "Iliocostalis thoracis muscle.r", "Iliocostalis thoracis muscle.l",
    "Iliocostalis lumborum muscle.r", "Iliocostalis lumborum muscle.l",
    "Longissimus capitis muscle.r", "Longissimus capitis muscle.l",
    "Longissimus colli muscle.r", "Longissimus colli muscle.l",
    "Longissimus thoracis muscle.r", "Longissimus thoracis muscle.l",
    "Spinalis capitis muscle.r", "Spinalis capitis muscle.l",
    "Spinalis colli muscle.r", "Spinalis colli muscle.l",
    "Spinalis thoracis muscle.r", "Spinalis thoracis muscle.l",
    "Multifidus colli muscle.r", "Multifidus colli muscle.l",
    "Multifidus thoracis muscle.r", "Multifidus thoracis muscle.l",
    "Multifidus lumborum muscle.r", "Multifidus lumborum muscle.l",
    "Semispinalis colli muscle.r", "Semispinalis colli muscle.l",
    "Semispinalis thoracis muscle.r", "Semispinalis thoracis muscle.l",
    "Rotatores.r", "Rotatores.l",
    "Interspinales colli muscles.r", "Interspinales colli muscles.l",
    "Interspinales thoracis muscles.r", "Interspinales thoracis muscles.l",
    "Interspinales lumborum muscles.r", "Interspinales lumborum muscles.l",
    "Dorsal parts of lateral intertransversarii lumborum muscles.r",
    "Dorsal parts of lateral intertransversarii lumborum muscles.l",
    "Ventral parts of lateral intertransversarii lumborum muscles.r",
    "Ventral parts of lateral intertransversarii lumborum muscles.l",
    "Longus colli muscle.r", "Longus colli muscle.l",
    "Longus capitis muscle.r", "Longus capitis muscle.l",
    "Scalenus anterior muscle.r", "Scalenus anterior muscle.l",
    "Scalenus medius muscle.r", "Scalenus medius muscle.l",
    "Scalenus posterior muscle.r", "Scalenus posterior muscle.l",
    "Psoas major.r", "Psoas major.l",
    "Quadratus lumborum muscle.r", "Quadratus lumborum muscle.l",
]

ARTERIES_L5 = [
    "Vertebral artery.r", "Vertebral artery.l",
    "Anterior spinal artery.r", "Anterior spinal artery.l",
    "Basilar artery",
    "Right common carotid artery", "Left common carotid artery",
    "Internal carotid artery.r", "Internal carotid artery.l",
    "External carotid artery.r", "External carotid artery.l",
    "Right subclavian artery", "Left subclavian artery",
    "Ascending aorta", "Thoracic aorta", "Abdominal aorta",
    "Lumbar arteries.r", "Lumbar arteries.l",
    "Posterior intercostal arteries.r", "Posterior intercostal arteries.l",
    "First posterior intercostal artery.r", "First posterior intercostal artery.l",
    "Second posterior intercostal artery.r", "Second posterior intercostal artery.l",
    "Supreme intercostal artery.r", "Supreme intercostal artery.l",
    "Subcostal artery.r", "Subcostal artery.l",
    "Common iliac artery.r", "Common iliac artery.l",
    "Internal iliac artery.r", "Internal iliac artery.l",
    "External iliac artery.r", "External iliac artery.l",
    "Iliolumbar artery.r", "Iliolumbar artery.l",
    "Spinal branch of iliolumbar artery.r", "Spinal branch of iliolumbar artery.l",
    "Lumbar branch of iliolumbar artery.r", "Lumbar branch of iliolumbar artery.l",
    "Median sacral artery",
]

VEINS_L6 = [
    "Vertebral vein.r", "Vertebral vein.l",
    "Internal jugular vein.r", "Internal jugular vein.l",
    "External jugular vein.r", "External jugular vein.l",
    "Anterior jugular vein.r", "Anterior jugular vein.l",
    "Right subclavian vein", "Left subclavian vein",
    "Superior vena cava",
    "Inferior vena cava (thoracic part)", "Inferior vena cava (abdominal part)",
    "Azygos vein", "Hemi-azygos vein", "Accessory hemi-azygos vein",
    "Right ascending lumbar vein", "Left ascending lumbar vein",
    "Lumbar veins.r", "Lumbar veins.l",
    "Right subcostal vein", "Left subcostal vein",
    "Common iliac vein.r", "Common iliac vein.l",
    "Internal iliac vein.r", "Internal iliac vein.l",
    "External iliac vein.r", "External iliac vein.l",
    "Iliolumbar vein.r", "Iliolumbar vein.l",
    "Lateral sacral veins.r", "Lateral sacral veins.l",
]

NERVES_L7 = [
    "White matter of spinal cord",
    "Anterior horn of spinal cord",
    "Posterior horn of spinal cord",
    "Spinal dura",
    "Cauda equina",
    "Anterior root of spinal nerve.r", "Anterior root of spinal nerve.l",
    "Posterior root of spinal nerve.r", "Posterior root of spinal nerve.l",
    "Spinal ganglion.r", "Spinal ganglion.l",
    "Ganglia of sympathetic trunk.r", "Ganglia of sympathetic trunk.l",
    "Roots of brachial plexus.r", "Roots of brachial plexus.l",
    "Superior trunk of brachial plexus.r", "Superior trunk of brachial plexus.l",
    "Middle trunk of brachial plexus.r", "Middle trunk of brachial plexus.l",
    "Inferior trunk of brachial plexus.r", "Inferior trunk of brachial plexus.l",
    "Iliohypogastric nerve.r", "Iliohypogastric nerve.l",
    "Ilio-inguinal nerve.r", "Ilio-inguinal nerve.l",
    "Genitofemoral nerve.r", "Genitofemoral nerve.l",
    "Superior gluteal nerve.r", "Superior gluteal nerve.l",
    "Inferior gluteal nerve.r", "Inferior gluteal nerve.l",
    "Pudendal nerve.r", "Pudendal nerve.l",
]

FASCIAE_L8A = [
    "Anterior layer of thoracolumbar fascia.r", "Anterior layer of thoracolumbar fascia.l",
    "Middle layer of thoracolumbar fascia.r", "Middle layer of thoracolumbar fascia.l",
    "Posterior layer of thoracolumbar fascia.r", "Posterior layer of thoracolumbar fascia.l",
    "Iliopsoas fascia.r", "Iliopsoas fascia.l",
]

SKIN_PATCHES_L8B = [
    "Vertebral region.r", "Vertebral region.l",
    "Posterior region of neck.r", "Posterior region of neck.l",
    "Lateral region of neck.r", "Lateral region of neck.l",
    "Scapular region.r", "Scapular region.l",
    "Infrascapular region.r", "Infrascapular region.l",
    "Interscapular region.r", "Interscapular region.l",
    "Triangle of auscultation.r", "Triangle of auscultation.l",
    "Lumbar region.r", "Lumbar region.l",
    "Sacral region.r", "Sacral region.l",
    "Gluteal region.r", "Gluteal region.l",
]


def _slug(text):
    s = text.lower()
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s


def _atlas_id_from_name(prefix, src_name):
    side = "M"
    base = src_name
    if src_name.endswith(".r"):
        side = "R"
        base = src_name[:-2]
    elif src_name.endswith(".l"):
        side = "L"
        base = src_name[:-2]
    elif src_name.startswith("Right "):
        side = "R"
        base = src_name[6:]
    elif src_name.startswith("Left "):
        side = "L"
        base = src_name[5:]
    elif src_name == "Iliocostalis colli muscle":
        side = "L"
    base = re.sub(r"\s+(muscle|muscles)$", "", base, flags=re.IGNORECASE)
    return f"{prefix}.{_slug(base)}.{side}", side


def _copy_as_mesh(src_name, depsgraph):
    obj = bpy.data.objects.get(src_name)
    if obj is None or obj.type not in ("MESH", "CURVE"):
        return None, None
    ev = obj.evaluated_get(depsgraph)
    me = bpy.data.meshes.new_from_object(ev)
    if not me or len(me.vertices) < 3 or len(me.polygons) == 0:
        if me:
            bpy.data.meshes.remove(me)
        return None, obj
    me.transform(obj.matrix_world)
    me.shade_smooth()
    return me, obj


def _assign_muscle_mats(me, src_obj, netter_mats):
    orig_mats = list(src_obj.data.materials) if (src_obj and hasattr(src_obj.data, "materials")) else []
    is_tendon = [bool(m and "tendon" in m.name.lower()) for m in orig_mats]
    if any(is_tendon):
        poly_t = [is_tendon[p.material_index] if p.material_index < len(is_tendon) else False for p in me.polygons]
        me.materials.clear()
        me.materials.append(netter_mats["Netter_Muscle_Belly"])
        me.materials.append(netter_mats["Netter_Tendon"])
        for p, t in zip(me.polygons, poly_t):
            p.material_index = 1 if t else 0
    else:
        me.materials.clear()
        me.materials.append(netter_mats["Netter_Muscle_Belly"])


def _seal_mesh(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    open_edges = [e for e in bm.edges if len(e.link_faces) == 1]
    if open_edges:
        bmesh.ops.holes_fill(bm, edges=open_edges, sides=24)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.normal_update()
        bm.to_mesh(me)
    bm.free()


def _orient_patch_outward(bm, bone_bvh):
    bm.normal_update()
    if bone_bvh is None or len(bm.faces) == 0:
        return False
    inward = 0
    for f in bm.faces:
        fc = f.calc_center_median()
        loc, _norm, _idx, _dist = bone_bvh.find_nearest(fc)
        if loc is not None and f.normal.dot(fc - loc) < 0.0:
            inward += 1
    if inward > len(bm.faces) * 0.55:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()
        return True
    return False


def _build_back_skin(patch_names, depsgraph, netter_skin_mat, bone_objs):
    b_bm = bmesh.new()
    for bo in bone_objs:
        if bo and bo.type == "MESH" and len(bo.data.polygons) > 0:
            b_bm.from_mesh(bo.data)
    b_verts = [v.co.copy() for v in b_bm.verts]
    b_polys = [[v.index for v in f.verts] for f in b_bm.faces]
    b_bm.free()
    bone_bvh = BVHTree.FromPolygons(b_verts, b_polys) if b_polys else None

    bm = bmesh.new()
    used, missing, flips = [], [], 0
    for pn in patch_names:
        so = bpy.data.objects.get(pn)
        if not so or so.type != "MESH":
            missing.append(pn)
            continue
        ev = so.evaluated_get(depsgraph)
        tme = bpy.data.meshes.new_from_object(ev)
        tme.transform(so.matrix_world)
        pbm = bmesh.new()
        pbm.from_mesh(tme)
        bpy.data.meshes.remove(tme)
        if _orient_patch_outward(pbm, bone_bvh):
            flips += 1
        tmp_me = bpy.data.meshes.new("_tmp_sp_patch")
        pbm.to_mesh(tmp_me)
        pbm.free()
        bm.from_mesh(tmp_me)
        bpy.data.meshes.remove(tmp_me)
        used.append(pn)

    if len(bm.verts) < 50:
        bm.free()
        return None, used, missing

    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0014)
    interior = [v for v in bm.verts if not v.is_boundary]
    for _ in range(2):
        bmesh.ops.smooth_vert(bm, verts=interior, factor=0.28, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    for f in bm.faces:
        f.material_index = 0
    bm.normal_update()

    me = bpy.data.meshes.new("skin.spine_back.M_mesh")
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.materials.clear()
    me.materials.append(netter_skin_mat)
    obj = bpy.data.objects.new("skin.spine_back.M", me)
    print(f"  Spine skin envelope: {len(used)} patches ({flips} flips), {len(me.vertices)} verts, {len(me.polygons)} faces")
    return obj, used, missing


def _obj_center(obj):
    pts = [v.co for v in obj.data.vertices]
    xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
    return Vector(((min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5, (min(zs) + max(zs)) * 0.5))


def _obj_bbox_mm(obj):
    pts = [v.co for v in obj.data.vertices]
    xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
    return {
        "min": [round(min(xs) * 1000, 2), round(min(ys) * 1000, 2), round(min(zs) * 1000, 2)],
        "max": [round(max(xs) * 1000, 2), round(max(ys) * 1000, 2), round(max(zs) * 1000, 2)],
    }


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(OUT_REPORT), exist_ok=True)

    print("Loading Z-Anatomy Startup.blend...")
    bpy.ops.wm.open_mainfile(filepath=STARTUP_BLEND)

    print("Loading shared PBR materials library...")
    with bpy.data.libraries.load(NETTER_BLEND, link=False) as (src, dst):
        dst.materials = [m for m in src.materials if m.startswith("Netter_")]
        dst.collections = [c for c in ("Studio_Netter_Light", "Studio_Reels_Dark") if c in src.collections]
    netter_mats = {m.name: m for m in dst.materials if m}
    studio_cols = [c for c in dst.collections if c]

    depsgraph = bpy.context.evaluated_depsgraph_get()
    extracted = []
    missing_from_source = []

    def add_obj(obj, layer, atlas_id, side, src_name, group_tag="spine"):
        obj.name = atlas_id
        obj.data.name = f"{atlas_id}_mesh"
        obj["atlas_id"] = atlas_id
        obj["layer"] = layer
        obj["side"] = side
        obj["group"] = group_tag
        obj["source"] = "z_anatomy"
        obj["source_name"] = src_name
        extracted.append(obj)
        return obj

    # 1) L1 Bones (26 axial bones)
    l1_bones = []
    for src_name, aid in BONES_L1:
        me, src = _copy_as_mesh(src_name, depsgraph)
        if not me:
            missing_from_source.append(src_name)
            continue
        _seal_mesh(me)
        me.materials.clear()
        me.materials.append(netter_mats["Netter_Bone_Cortical"])
        obj = bpy.data.objects.new(aid, me)
        add_obj(obj, "L1", aid, "M", src_name, "axial_bone")
        l1_bones.append(obj)

    # 2) L1_contexto (bilateral hip bones + ribs 1 & 12)
    for src_name, aid in CONTEXT_L1:
        me, src = _copy_as_mesh(src_name, depsgraph)
        if not me:
            missing_from_source.append(src_name)
            continue
        me.materials.clear()
        me.materials.append(netter_mats["Netter_Context_Bone"])
        side = "R" if aid.endswith(".R") else "L"
        add_obj(bpy.data.objects.new(aid, me), "L1_contexto", aid, side, src_name, "context_bone")

    # 3) L2 Discs + Nuclei + Sacrococcygeal symphysis
    for lvl in DISC_LEVELS:
        slug = lvl.lower().replace("-", "_")
        for src_pref, id_pref, mat_key, grp in [
            ("Intervertebral disc", "disc.annulus", "Netter_Labrum_Fibrocartilage", "annulus"),
            ("Nucleus pulposus", "disc.nucleus", "Netter_Cartilage_Hyaline", "nucleus"),
        ]:
            sname = f"{src_pref} {lvl}"
            me, src = _copy_as_mesh(sname, depsgraph)
            if not me:
                missing_from_source.append(sname)
                continue
            me.materials.clear()
            me.materials.append(netter_mats[mat_key])
            add_obj(bpy.data.objects.new(f"{id_pref}_{slug}.M", me), "L2", f"{id_pref}_{slug}.M", "M", sname, grp)
    me_sc, _ = _copy_as_mesh("Sacrococcygeal symphysis", depsgraph)
    if me_sc:
        me_sc.materials.clear()
        me_sc.materials.append(netter_mats["Netter_Labrum_Fibrocartilage"])
        add_obj(bpy.data.objects.new("cartilage.sacrococcygeal_symphysis.M", me_sc), "L2", "cartilage.sacrococcygeal_symphysis.M", "M", "Sacrococcygeal symphysis", "symphysis")

    # 4) L3 Ligaments
    for sname in LIGAMENTS_L3:
        me, src = _copy_as_mesh(sname, depsgraph)
        if not me:
            missing_from_source.append(sname)
            continue
        me.materials.clear()
        me.materials.append(netter_mats["Netter_Ligament"])
        aid, side = _atlas_id_from_name("ligament", sname)
        add_obj(bpy.data.objects.new(aid, me), "L3", aid, side, sname, "ligament")

    # 5) L4a Superficial & L4b Deep Muscles
    for layer_code, names, grp in [("L4a", MUSCLES_L4A, "muscle_superficial"), ("L4b", MUSCLES_L4B, "muscle_deep")]:
        for sname in names:
            me, src = _copy_as_mesh(sname, depsgraph)
            if not me:
                missing_from_source.append(sname)
                continue
            _assign_muscle_mats(me, src, netter_mats)
            aid, side = _atlas_id_from_name("muscle", sname)
            add_obj(bpy.data.objects.new(aid, me), layer_code, aid, side, sname, grp)

    # 6) L5 Arteries & L6 Veins
    for layer_code, names, prefix, mat_key, grp in [
        ("L5", ARTERIES_L5, "artery", "Netter_Artery", "artery"),
        ("L6", VEINS_L6, "vein", "Netter_Vein", "vein"),
    ]:
        for sname in names:
            me, src = _copy_as_mesh(sname, depsgraph)
            if not me:
                missing_from_source.append(sname)
                continue
            me.materials.clear()
            me.materials.append(netter_mats[mat_key])
            aid, side = _atlas_id_from_name(prefix, sname)
            add_obj(bpy.data.objects.new(aid, me), layer_code, aid, side, sname, grp)

    # 7) L7 Spinal cord, dura, cauda equina, roots, proximal plexuses
    for sname in NERVES_L7:
        me, src = _copy_as_mesh(sname, depsgraph)
        if not me:
            missing_from_source.append(sname)
            continue
        me.materials.clear()
        mat_use = netter_mats["Netter_Fascia"] if "dura" in sname.lower() else netter_mats["Netter_Nerve"]
        me.materials.append(mat_use)
        aid, side = _atlas_id_from_name("nerve", sname)
        add_obj(bpy.data.objects.new(aid, me), "L7", aid, side, sname, "nerve")

    # 8) L8a Fasciae
    for sname in FASCIAE_L8A:
        me, src = _copy_as_mesh(sname, depsgraph)
        if not me:
            missing_from_source.append(sname)
            continue
        me.materials.clear()
        me.materials.append(netter_mats["Netter_Fascia"])
        aid, side = _atlas_id_from_name("fascia", sname)
        add_obj(bpy.data.objects.new(aid, me), "L8a", aid, side, sname, "fascia")

    # 9) L8b Welded Back/Neck/Sacral Skin Envelope
    skin_obj, skin_used, skin_missing = _build_back_skin(
        SKIN_PATCHES_L8B, depsgraph, netter_mats["Netter_Skin"], l1_bones
    )
    if skin_obj:
        add_obj(skin_obj, "L8b", "skin.spine_back.M", "M", "9: Regions of human body (back+neck+sacral)", "skin")

    # Deduplicate any colliding atlas_id just in case
    seen_ids = {}
    for obj in extracted:
        aid = obj["atlas_id"]
        if aid in seen_ids:
            seen_ids[aid] += 1
            new_aid = f"{aid}_{seen_ids[aid]}"
            obj["atlas_id"] = new_aid
            obj.name = new_aid
            obj.data.name = f"{new_aid}_mesh"
        else:
            seen_ids[aid] = 1

    # Recenter so L5-S1 disc center sits at (0, 0, 0)
    l5s1 = next((o for o in extracted if o["atlas_id"] == "disc.annulus_l5_s1.M"), None)
    if l5s1 is None:
        l5s1 = next((o for o in extracted if o["atlas_id"] == "bone.sacrum.M"), None)
    origin_offset = _obj_center(l5s1) if l5s1 else Vector((0, 0, 0))
    print(f"Recentering entire spine by -origin_offset = {tuple(round(c, 4) for c in origin_offset)}")
    for obj in extracted:
        obj.data.transform(Matrix.Translation(-origin_offset))
        obj.data.update()

    # Create clean empty scene and link ONLY our 12 spine collections + studio rigs
    new_scene = bpy.data.scenes.new("OpenOrthoAtlas_Spine")
    cols = {}
    for lcode, cname in LAYER_COLS.items():
        c = bpy.data.collections.new(cname)
        new_scene.collection.children.link(c)
        cols[lcode] = c
    for obj in extracted:
        cols[obj["layer"]].objects.link(obj)
    for sc in studio_cols:
        new_scene.collection.children.link(sc)

    # Extract & recenter validated spine landmarks (LAA Y-up -> Blender Z-up: (x, -z, y))
    landmarks = []
    if os.path.exists(LANDMARKS_JSON):
        with open(LANDMARKS_JSON, "r", encoding="utf-8") as f:
            items = json.load(f).get("items", [])
        # Estimate alignment offset between Z-Anatomy Atlas (C1) and LAA Atlas (C1)
        c1_obj = next((o for o in extracted if o["atlas_id"] == "bone.atlas_c1.M"), None)
        c1_pos = _obj_center(c1_obj) if c1_obj else Vector((0, 0, 0.59))
        c1_laa = next((Vector((it["male"][0], -it["male"][2], it["male"][1])) for it in items if it.get("name") == "Anterior tubercle of atlas"), None)
        laa_shift = (c1_pos - c1_laa) if c1_laa is not None else -origin_offset
        for it in items:
            bone = it.get("bone") or ""
            if any(k in bone.lower() for k in ("vertebra", "atlas", "axis", "sacrum", "coccyx")):
                raw = it["male"]
                p_bl = Vector((raw[0], -raw[2], raw[1])) + laa_shift
                lm_id = f"lm.{_slug(bone)}_{_slug(it.get('name','pt'))}.M"
                emp = bpy.data.objects.new(lm_id, None)
                emp.location = p_bl
                emp.empty_display_size = 0.006
                emp["atlas_id"] = lm_id
                emp["layer"] = "L0"
                emp["category"] = "bone_landmark"
                cols["L0"].objects.link(emp)
                landmarks.append({
                    "atlas_id": lm_id,
                    "bone": bone,
                    "label_en": it.get("name", ""),
                    "category": "bone_landmark",
                    "pos_mm": [round(p_bl.x * 1000, 2), round(p_bl.y * 1000, 2), round(p_bl.z * 1000, 2)],
                })

    # Compute exact joint pivots in mm
    def center_mm(aid, fallback):
        o = next((x for x in extracted if x["atlas_id"] == aid), None)
        if not o:
            return fallback
        c = _obj_center(o)
        return [round(c.x * 1000, 2), round(c.y * 1000, 2), round(c.z * 1000, 2)]

    pivots_mm = {
        "lumbosacral_l5_s1": center_mm("disc.annulus_l5_s1.M", [0.0, 0.0, 0.0]),
        "lumbar_l4_l5": center_mm("disc.annulus_l4_l5.M", [0.0, 0.0, 35.0]),
        "lumbar_l2_l3": center_mm("disc.annulus_l2_l3.M", [0.0, 0.0, 100.0]),
        "thoracolumbar_t12_l1": center_mm("disc.annulus_t12_l1.M", [0.0, 0.0, 175.0]),
        "thoracic_t7": center_mm("bone.vertebra_t7.M", [0.0, 0.0, 330.0]),
        "cervicothoracic_c7_t1": center_mm("disc.annulus_c7_t1.M", [0.0, 0.0, 470.0]),
        "cervical_c5": center_mm("bone.vertebra_c5.M", [0.0, 0.0, 520.0]),
        "cervical_c1_c2": center_mm("bone.axis_c2.M", [0.0, 0.0, 580.0]),
    }

    for pname, pos in pivots_mm.items():
        emp = bpy.data.objects.new(f"pivot.{pname}.M", None)
        emp.location = Vector(pos) / 1000.0
        emp.empty_display_size = 0.012
        emp["atlas_id"] = f"pivot.{pname}.M"
        emp["layer"] = "L0"
        emp["category"] = "joint_pivot"
        cols["L0"].objects.link(emp)
        landmarks.append({
            "atlas_id": f"pivot.{pname}.M",
            "bone": None,
            "label_en": pname.replace("_", " ").title(),
            "category": "joint_pivot",
            "pos_mm": pos,
        })

    # Switch to clean scene & remove old Startup.blend scene
    old_scenes = [s for s in bpy.data.scenes if s != new_scene]
    bpy.context.window.scene = new_scene
    for s in old_scenes:
        bpy.data.scenes.remove(s)
    bpy.ops.outliner.orphans_purge(do_recursive=True)

    # Validate spine mathematical axes
    by_id = {o["atlas_id"]: _obj_center(o) for o in extracted}
    axis_checks = {
        "superior_Z_c1_above_t6": by_id["bone.atlas_c1.M"].z > by_id["bone.vertebra_t6.M"].z,
        "superior_Z_t6_above_l4": by_id["bone.vertebra_t6.M"].z > by_id["bone.vertebra_l4.M"].z,
        "superior_Z_l4_above_sacrum": by_id["bone.vertebra_l4.M"].z > by_id["bone.sacrum.M"].z,
        "superior_Z_sacrum_above_coccyx": by_id["bone.sacrum.M"].z > by_id["bone.coccyx.M"].z,
        "anterior_Y_ALL_in_front_of_supraspinous": by_id["ligament.anterior_longitudinal_ligament.M"].y < by_id["ligament.supraspinous_ligament.M"].y,
        "anterior_Y_ALL_in_front_of_PLL": by_id["ligament.anterior_longitudinal_ligament.M"].y < by_id["ligament.posterior_longitudinal_ligament.M"].y,
        "posterior_Y_flava_behind_PLL": by_id["ligament.ligamenta_flava.M"].y > by_id["ligament.posterior_longitudinal_ligament.M"].y,
        "origin_L5S1_near_zero": by_id["disc.annulus_l5_s1.M"].length < 0.005,
    }
    print("Axis checks:", axis_checks)
    assert all(axis_checks.values()), f"SPINE AXIS CHECK FAILED: {axis_checks}"

    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True)
    blend_mb = os.path.getsize(OUT_BLEND) / (1024 * 1024)
    print(f"Saved master blend -> {OUT_BLEND} ({blend_mb:.2f} MB, {len(extracted)} meshes, {len(landmarks)} landmarks)")

    layer_counts = {}
    objects_meta = []
    for o in sorted(extracted, key=lambda x: (x["layer"], x["atlas_id"])):
        lc = o["layer"]
        layer_counts[lc] = layer_counts.get(lc, 0) + 1
        c = _obj_center(o)
        bb = _obj_bbox_mm(o)
        objects_meta.append({
            "atlas_id": o["atlas_id"],
            "layer": lc,
            "side": o["side"],
            "group": o["group"],
            "source_name": o["source_name"],
            "center_mm": [round(c.x * 1000, 2), round(c.y * 1000, 2), round(c.z * 1000, 2)],
            "size_mm": [round(bb["max"][i] - bb["min"][i], 2) for i in range(3)],
        })

    report = {
        "region_id": "03_coluna_vertebral",
        "blend_path": OUT_BLEND,
        "blend_mb": round(blend_mb, 2),
        "origin_offset_m": [round(c, 5) for c in origin_offset],
        "total_meshes": len(extracted),
        "layer_counts": layer_counts,
        "axis_checks": axis_checks,
        "all_axis_checks_passed": all(axis_checks.values()),
        "joint_pivots_mm": pivots_mm,
        "landmarks": landmarks,
        "missing_from_source": missing_from_source,
        "skin_patches_used": skin_used,
        "skin_patches_missing": skin_missing,
        "objects": objects_meta,
    }
    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"Report saved -> {OUT_REPORT}")
    print(f"Layer counts: {layer_counts}")
    if missing_from_source:
        print(f"Missing from source ({len(missing_from_source)}): {missing_from_source[:20]}")


if __name__ == "__main__":
    main()
