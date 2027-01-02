#!/usr/bin/env python3
"""Open Ortho Atlas v3.3 — Opcao B (Hibrida Pro): Bake 2K Cycles das Pecas-Heroi.

Para cada uma das 3 regioes (upper_limb, lower_limb, spine):
1. Seleciona as pecas-heroi cirurgicas opacas (~16-19 malhas por regiao).
2. Cria UV compartilhada `UVMap_Hero` (Smart UV Project + multi-object pack_islands).
3. Faz bake em Cycles CPU com view_transform='Standard' (NUNCA AgX!) para 3 mapas 2048x2048:
   - hero_albedo.webp  (DIFFUSE color only, sRGB, q=86)
   - hero_normal.webp  (TANGENT normal, Non-Color, q=86)
   - hero_roughness.webp (ROUGHNESS, Non-Color, q=84)
4. Marca `obj["is_hero_baked"] = 1` e salva os 3 .blend mestres (limpando nos temporarios).
5. Grava o bloco `hero_atlas` nos 3 conjuntos de catalogos JSON.

Uso:
  blender -b --factory-startup --python pipeline/blender/bake_hero_atlases_v33.py
  blender -b --factory-startup --python pipeline/blender/bake_hero_atlases_v33.py -- only=spine
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time

import bpy

ATLAS_ROOT = "/home/antigravity/atlas-ortopedico-3d"
REPO_ROOT = "/home/antigravity/open-ortho-atlas"
TEX_OUT_ROOT = os.path.join(REPO_ROOT, "apps/web/public/textures")
TMP_DIR = "/tmp/ooa_bake_v33"
os.makedirs(TMP_DIR, exist_ok=True)

RES = 2048
SAMPLES = 2  # Color-only / Normal / Roughness are deterministic/low-noise; 2 samples is sharp & fast on CPU.

REGION_CONFIGS = {
    "upper_limb": {
        "blend": os.path.join(ATLAS_ROOT, "regioes/01_membro_superior/01_membro_superior.blend"),
        "catalogs": [
            os.path.join(REPO_ROOT, "data/upper_limb/upper_limb_catalog.json"),
            os.path.join(REPO_ROOT, "apps/web/public/data/upper_limb_catalog.json"),
            os.path.join(ATLAS_ROOT, "regioes/01_membro_superior/01_membro_superior_catalog.json"),
        ],
        "heroes": [
            "bone.humerus.R",
            "bone.scapula.R",
            "bone.clavicle.R",
            "bone.radius.R",
            "bone.ulna.R",
            "cartilage.humeral_head.R",
            "labrum.glenoid.R",
            "artery.subclavian.R",
            "artery.axillary.R",
            "artery.brachial.R",
            "vein.cephalic.R",
            "muscle.deltoid_acromial.R",
            "muscle.deltoid_clavicular.R",
            "muscle.pectoralis_major_sternocostal.R",
            "muscle.biceps_long_head.R",
            "muscle.supraspinatus.R",
        ],
    },
    "lower_limb": {
        "blend": os.path.join(ATLAS_ROOT, "regioes/02_membro_inferior/02_membro_inferior.blend"),
        "catalogs": [
            os.path.join(REPO_ROOT, "data/lower_limb/lower_limb_catalog.json"),
            os.path.join(REPO_ROOT, "apps/web/public/data/lower_limb_catalog.json"),
            os.path.join(ATLAS_ROOT, "regioes/02_membro_inferior/02_membro_inferior_catalog.json"),
        ],
        "heroes": [
            "bone.femur.R",
            "bone.hip_bone.R",
            "bone.tibia.R",
            "bone.fibula.R",
            "bone.patella.R",
            "bone.talus.R",
            "bone.calcaneus.R",
            "meniscus.medial.R",
            "meniscus.lateral.R",
            "artery.common_iliac.R",
            "artery.femoral.R",
            "artery.popliteal.R",
            "vein.great_saphenous.R",
            "muscle.gluteus_maximus.R",
            "muscle.gluteus_medius.R",
            "muscle.rectus_femoris.R",
            "muscle.vastus_lateralis.R",
        ],
    },
    "spine": {
        "blend": os.path.join(ATLAS_ROOT, "regioes/03_coluna_vertebral/03_coluna_vertebral.blend"),
        "catalogs": [
            os.path.join(REPO_ROOT, "data/spine/spine_catalog.json"),
            os.path.join(REPO_ROOT, "apps/web/public/data/spine_catalog.json"),
            os.path.join(ATLAS_ROOT, "regioes/03_coluna_vertebral/03_coluna_vertebral_catalog.json"),
        ],
        "heroes": [
            "bone.atlas_c1.M",
            "bone.axis_c2.M",
            "bone.vertebra_c5.M",
            "bone.vertebra_c6.M",
            "bone.vertebra_l1.M",
            "bone.vertebra_l2.M",
            "bone.vertebra_l3.M",
            "bone.vertebra_l4.M",
            "bone.vertebra_l5.M",
            "bone.sacrum.M",
            "disc.annulus_l4_l5.M",
            "disc.annulus_l5_s1.M",
            "artery.ascending_aorta.M",
            "artery.thoracic_aorta.M",
            "artery.abdominal_aorta.M",
            "artery.common_iliac_artery.L",
            "artery.common_iliac_artery.R",
            "vein.inferior_vena_cava_abdominal_part.M",
            "vein.inferior_vena_cava_thoracic_part.M",
            "vein.superior_vena_cava.M",
        ],
    },
}


def _save_webp(png_path: str, webp_path: str, quality: int = 86, kind: str = "albedo") -> float:
    os.makedirs(os.path.dirname(webp_path), exist_ok=True)
    code = """
import sys, numpy as np
from PIL import Image

png_p, webp_p, q, kind = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
arr = np.asarray(Image.open(png_p).convert("RGB"), dtype=np.uint8).copy()
valid = arr.sum(axis=-1) > 3
passes = 12 if kind == "normal" else 24
for _ in range(passes):
    inv = ~valid
    if not inv.any():
        break
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        sv = np.roll(np.roll(valid, dy, axis=0), dx, axis=1)
        sa = np.roll(np.roll(arr, dy, axis=0), dx, axis=1)
        fill = inv & sv
        if fill.any():
            arr[fill] = sa[fill]
            valid[fill] = True
            inv = ~valid
if (~valid).any():
    if kind == "normal":
        arr[~valid] = (128, 128, 255)
    else:
        fg = arr[arr.sum(axis=-1) > 3]
        arr[~valid] = fg.mean(axis=0).astype(np.uint8) if len(fg) else (128, 128, 128)
Image.fromarray(arr, mode="RGB").save(webp_p, "WEBP", quality=q, method=4)
"""
    import shutil
    candidates = [
        "/opt/pyenv/shims/python3",
        shutil.which("python3"),
        "/usr/bin/python3",
    ]
    py = next((c for c in candidates if c and os.path.exists(c)), "python3")
    res = subprocess.run([py, "-c", code, png_path, webp_path, str(quality), kind], capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"WebP convert failed ({py}): {res.stderr}")
    os.remove(png_path)
    return os.path.getsize(webp_path) / (1024.0 * 1024.0)


def _setup_cycles_bake(scene: bpy.types.Scene) -> None:
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = SAMPLES
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 1
    scene.cycles.transmission_bounces = 0
    scene.cycles.transparent_max_bounces = 2
    # CRITICAL: Standard view transform prevents double tonemapping on baked albedo
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    scene.render.bake.margin = 32
    scene.render.bake.margin_type = "EXTEND"
    scene.render.bake.use_clear = True
    scene.render.bake.use_selected_to_active = False


def _prepare_hero_uvs(hero_objs: list[bpy.types.Object]) -> None:
    for obj in hero_objs:
        obj.hide_viewport = False
        obj.hide_render = False
        obj["is_hero_baked"] = 1
        me = obj.data
        uv = me.uv_layers.get("UVMap_Hero")
        if uv is None:
            uv = me.uv_layers.new(name="UVMap_Hero")
        # Ensure UVMap_Hero is active and render-active, and remove stale extras so glTF exports it as TEXCOORD_0
        for layer in list(me.uv_layers):
            if layer.name != "UVMap_Hero":
                me.uv_layers.remove(layer)
        me.uv_layers.active = uv
        uv.active_render = True

    bpy.ops.object.select_all(action="DESELECT")
    for obj in hero_objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = hero_objs[0]

    # Disable armature during UV unwrap (keeps REST coordinates deterministic)
    arm_states = []
    for obj in hero_objs:
        for m in obj.modifiers:
            if m.type == "ARMATURE":
                arm_states.append((m, m.show_viewport))
                m.show_viewport = False

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(89.0),
        island_margin=0.008,
        area_weight=0.0,
        correct_aspect=True,
        scale_to_bounds=False,
    )
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, margin=0.008)
    bpy.ops.object.mode_set(mode="OBJECT")

    for mod, prev in arm_states:
        mod.show_viewport = prev


def _attach_bake_targets(hero_mats: list[bpy.types.Material], img: bpy.types.Image) -> list[tuple[bpy.types.Material, bpy.types.Node]]:
    created = []
    for mat in hero_mats:
        if not mat.use_nodes:
            continue
        nt = mat.node_tree
        node = nt.nodes.new("ShaderNodeTexImage")
        node.name = "__ooa_bake_target"
        node.image = img
        for n in nt.nodes:
            n.select = False
        node.select = True
        nt.nodes.active = node
        created.append((mat, node))
    return created


def _remove_bake_targets(created: list[tuple[bpy.types.Material, bpy.types.Node]]) -> None:
    for mat, node in created:
        if mat and mat.node_tree and node.name in mat.node_tree.nodes:
            mat.node_tree.nodes.remove(node)


def bake_region(region_key: str) -> None:
    t0 = time.time()
    cfg = REGION_CONFIGS[region_key]
    print(f"\n=== Baking 2K hero atlas: {region_key} ===")
    bpy.ops.wm.open_mainfile(filepath=cfg["blend"])

    arm = bpy.data.objects.get("Atlas_Rig") or next(
        (o for o in bpy.data.objects if o.type == "ARMATURE"), None
    )
    if arm:
        arm.data.pose_position = "REST"
    bpy.context.view_layer.update()

    hero_objs = []
    hero_ids = []
    for aid in cfg["heroes"]:
        obj = bpy.data.objects.get(aid)
        if obj and obj.type == "MESH" and obj.data and len(obj.data.polygons) > 0:
            hero_objs.append(obj)
            hero_ids.append(aid)
        else:
            print(f"  [WARN] hero missing in {region_key}: {aid}")

    print(f"  Selected {len(hero_objs)}/{len(cfg['heroes'])} hero meshes")
    _prepare_hero_uvs(hero_objs)

    # Unique materials across hero objects
    hero_mats = []
    seen_mats = set()
    for obj in hero_objs:
        for slot in obj.material_slots:
            m = slot.material
            if m and m.name not in seen_mats:
                seen_mats.add(m.name)
                hero_mats.append(m)

    scene = bpy.context.scene
    _setup_cycles_bake(scene)

    # Ensure only hero objects are selected
    bpy.ops.object.select_all(action="DESELECT")
    for obj in hero_objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = hero_objs[0]

    out_dir = os.path.join(TEX_OUT_ROOT, region_key)
    os.makedirs(out_dir, exist_ok=True)
    total_mb = 0.0

    # 1) ALBEDO (DIFFUSE color only, sRGB)
    img_alb = bpy.data.images.new(f"__alb_{region_key}", width=RES, height=RES, alpha=False, float_buffer=False)
    img_alb.colorspace_settings.name = "sRGB"
    nodes = _attach_bake_targets(hero_mats, img_alb)
    t_b = time.time()
    bpy.ops.object.bake(
        type="DIFFUSE",
        pass_filter={"COLOR"},
        margin=32,
        use_clear=True,
    )
    png_alb = os.path.join(TMP_DIR, f"{region_key}_albedo.png")
    img_alb.filepath_raw = png_alb
    img_alb.file_format = "PNG"
    img_alb.save()
    _remove_bake_targets(nodes)
    bpy.data.images.remove(img_alb)
    mb_alb = _save_webp(png_alb, os.path.join(out_dir, "hero_albedo.webp"), quality=86, kind="albedo")
    total_mb += mb_alb
    print(f"  hero_albedo.webp: {mb_alb:.2f} MB ({time.time()-t_b:.1f}s)")

    # 2) TANGENT NORMAL (Non-Color)
    img_nrm = bpy.data.images.new(f"__nrm_{region_key}", width=RES, height=RES, alpha=False, float_buffer=False)
    img_nrm.colorspace_settings.name = "Non-Color"
    nodes = _attach_bake_targets(hero_mats, img_nrm)
    t_b = time.time()
    bpy.ops.object.bake(
        type="NORMAL",
        normal_space="TANGENT",
        normal_r="POS_X",
        normal_g="POS_Y",
        normal_b="POS_Z",
        margin=32,
        use_clear=True,
    )
    png_nrm = os.path.join(TMP_DIR, f"{region_key}_normal.png")
    img_nrm.filepath_raw = png_nrm
    img_nrm.file_format = "PNG"
    img_nrm.save()
    _remove_bake_targets(nodes)
    bpy.data.images.remove(img_nrm)
    mb_nrm = _save_webp(png_nrm, os.path.join(out_dir, "hero_normal.webp"), quality=86, kind="normal")
    total_mb += mb_nrm
    print(f"  hero_normal.webp: {mb_nrm:.2f} MB ({time.time()-t_b:.1f}s)")

    # 3) ROUGHNESS (Non-Color)
    img_rgh = bpy.data.images.new(f"__rgh_{region_key}", width=RES, height=RES, alpha=False, float_buffer=False)
    img_rgh.colorspace_settings.name = "Non-Color"
    nodes = _attach_bake_targets(hero_mats, img_rgh)
    t_b = time.time()
    bpy.ops.object.bake(
        type="ROUGHNESS",
        margin=32,
        use_clear=True,
    )
    png_rgh = os.path.join(TMP_DIR, f"{region_key}_roughness.png")
    img_rgh.filepath_raw = png_rgh
    img_rgh.file_format = "PNG"
    img_rgh.save()
    _remove_bake_targets(nodes)
    bpy.data.images.remove(img_rgh)
    mb_rgh = _save_webp(png_rgh, os.path.join(out_dir, "hero_roughness.webp"), quality=84, kind="roughness")
    total_mb += mb_rgh
    print(f"  hero_roughness.webp: {mb_rgh:.2f} MB ({time.time()-t_b:.1f}s)")

    # Restore AgX for future renders in .blend
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        scene.view_settings.look = "None"
    bpy.ops.wm.save_as_mainfile(filepath=cfg["blend"], compress=True)
    print(f"  Saved UVs & hero flags -> {cfg['blend']} (total textures: {total_mb:.2f} MB, elapsed: {time.time()-t0:.1f}s)")

    hero_meta = {
        "albedo": f"./textures/{region_key}/hero_albedo.webp",
        "normal": f"./textures/{region_key}/hero_normal.webp",
        "roughness": f"./textures/{region_key}/hero_roughness.webp",
        "size_mb": round(total_mb, 2),
        "hero_ids": hero_ids,
    }
    for cp in cfg["catalogs"]:
        if not os.path.exists(cp):
            continue
        with open(cp, "r", encoding="utf-8") as f:
            cat = json.load(f)
        cat["hero_atlas"] = hero_meta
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
            bake_region(rk)
    print("\nALL HERO 2K CYCLES ATLASES BAKED!")


if __name__ == "__main__":
    main()
