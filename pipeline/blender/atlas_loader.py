"""Reusable Python API v3.1 for loading, editing, posing & rendering Open Ortho Atlas modules (Blender 4.2 LTS).

Supports ALL 3 Orthopedic Pillars + V4.2 Video Bridge:
- `01_membro_superior` (12 collections: L0..L8b + `Rig_Articulacao`, 5-bone armature)
- `02_membro_inferior` (12 collections: L0..L8b + `Rig_Articulacao`, 6-bone armature w/ coupled patella)
- `03_coluna_vertebral` (12 collections: L0..L8b + `Rig_Articulacao`, 5-bone axial armature)
- `01_ombro_cintura_escapular` (legacy Pilot v1 module)

V3.1 Production Video Bridge helpers for `@ortop.residentes`:
- Depsgraph-evaluated `_combined_bbox()`, `frame_camera()`, and `export_scene_metrics()` (pose-aware!)
- `set_transparent_background(enabled=True)` (RGBA PNG + Cycles OIDN `ACCURATE`)
- `project_landmarks_2d(target_ids)` (2D pixel & UV projection for Remotion arrows/callouts)
- `load_implant(name, ...)` (loads/caches the 5 real `@ortop.residentes` orthopedic implants)
- `render_plate(out_path, resolution, samples, transparent, callout_ids)`
"""
import json
import math
import os
import subprocess
from typing import Dict, Iterable, List, Optional, Sequence, Tuple, Union

import bmesh
import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

try:
    from bpy_extras.object_utils import world_to_camera_view
except ImportError:
    world_to_camera_view = None

DEFAULT_ATLAS_ROOT = "/home/antigravity/atlas-ortopedico-3d"
DEFAULT_IMPLANT_CACHE = os.path.join(DEFAULT_ATLAS_ROOT, "shared", "implantes_3d")
RIG_COL_NAME = "Rig_Articulacao"
RIG_OBJ_NAME = "Atlas_Rig"

IMPLANT_DRIVE_IDS = {
    "fio_kirschner_2mm_trocar": "1Ne-c1ybggEb1s5BSMp6uJ7sy5EEXnUNZ",
    "placa_lcp_bloqueada_6furos": "1rVBFeVRd6-s2CggBkKAyJ4bLw1kawTf-",
    "parafuso_canulado_stardrive_4mm": "1kZFa3F9JQA-4WIpyidUrmzjt-Mbmbeym",
    "dhs_placa_parafuso_deslizante": "10usmf6ZgDRES4l7-5ryspVKZoy5PLmWE",
    "haste_cefalomedular_pfna": "1DLbIxyjEqaMynPsh-fW9ZTg9GvhF6odC",
}

LAYER_COLLECTIONS = {
    "L0": "L0_landmarks_planos",
    "L1": "L1_ossos",
    "L1_contexto": "L1_contexto_toracico",
    "L2": "L2_cartilagem_labrum",
    "L3": "L3_ligamentos_capsula_bursas",
    "L4": "L4_musculos_tendoes",  # Legacy v1 alias
    "L4a": "L4a_musculos_superficiais",
    "L4b": "L4b_musculos_profundos",
    "L5": "L5_arterias",
    "L6": "L6_veias",
    "L7": "L7_nervos_plexos",
    "L8a": "L8a_fascias_retinculos",
    "L8b": "L8b_pele",
}

LAYER_ALIASES = {
    "L4": ["L4", "L4a", "L4b"],
    "L8": ["L8a", "L8b"],
}

ALERT_PALETTE = {
    "alert": "#00E5C8",
    "danger": "#FF3B30",
    "warning": "#FFD60A",
    "info": "#38BDF8",
    "artery": "#FF2D55",
    "nerve": "#FFE600",
    "vein": "#3B82F6",
    "focus": "#14B8A6",
}

_STATE = {
    "atlas_root": DEFAULT_ATLAS_ROOT,
    "region_id": None,
    "side": "R",
    "catalog": None,
    "loaded_layers": [],
    "style": "clinical_light",
    "current_pose_deg": {},
}


def _hex_to_rgba(hex_str: str, alpha: float = 1.0) -> Tuple[float, float, float, float]:
    h = hex_str.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

    def srgb_to_lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (srgb_to_lin(r), srgb_to_lin(g), srgb_to_lin(b), alpha)


def _expand_layers(layers: Sequence[str]) -> List[str]:
    out: List[str] = []
    for l in layers:
        if l in LAYER_ALIASES:
            for sub in LAYER_ALIASES[l]:
                if sub not in out:
                    out.append(sub)
        elif l not in out:
            out.append(l)
    return out


def _find_layer_collection(layer: str) -> Optional[bpy.types.Collection]:
    if layer == "L1_contexto":
        for cand in ("L1_contexto_toracico", "L1_contexto_pelvico", "L1_contexto_axial"):
            col = bpy.data.collections.get(cand)
            if col:
                return col
        for col in bpy.data.collections:
            if col.name.startswith("L1_contexto"):
                return col
        return None
    cname = LAYER_COLLECTIONS.get(layer, layer)
    return bpy.data.collections.get(cname)


def _ensure_object_unique_materials(obj: bpy.types.Object) -> None:
    if not hasattr(obj.data, "materials"):
        return
    for i, mat in enumerate(obj.data.materials):
        if mat and not mat.name.startswith(f"__inst_{obj.name}_"):
            dup = mat.copy()
            dup.name = f"__inst_{obj.name}_{i}"
            obj.data.materials[i] = dup


def _resolve_targets(target: Union[str, Iterable[str]]) -> List[bpy.types.Object]:
    items = [target] if isinstance(target, str) else list(target)
    objs: List[bpy.types.Object] = []
    seen = set()
    for t in items:
        if t in LAYER_ALIASES:
            for sub in LAYER_ALIASES[t]:
                col = _find_layer_collection(sub)
                if col:
                    for o in col.all_objects:
                        if o.name not in seen:
                            objs.append(o)
                            seen.add(o.name)
            continue
        if t in LAYER_COLLECTIONS or t in bpy.data.collections:
            col = _find_layer_collection(t)
            if col:
                for o in col.all_objects:
                    if o.name not in seen:
                        objs.append(o)
                        seen.add(o.name)
            continue
        alt = t[:-2] + (".R" if t.endswith(".L") else ".L") if t.endswith((".R", ".L")) else None
        for o in bpy.data.objects:
            aid = o.get("atlas_id", "")
            if o.name == t or aid == t or (alt and (o.name == alt or aid == alt)):
                if o.name not in seen:
                    objs.append(o)
                    seen.add(o.name)
    return objs


def set_style(style: str = "clinical_light") -> None:
    """Switch between `clinical_light` (`netter_light`) and `surgical_dark` (`reels_dark`)."""
    _STATE["style"] = style
    col_light = bpy.data.collections.get("Studio_Netter_Light")
    col_dark = bpy.data.collections.get("Studio_Reels_Dark")
    is_dark = style in ("reels_dark", "surgical_dark")

    if col_light:
        col_light.hide_render = is_dark
        col_light.hide_viewport = is_dark
    if col_dark:
        col_dark.hide_render = not is_dark
        col_dark.hide_viewport = not is_dark

    scene = bpy.context.scene
    if scene.world is None:
        scene.world = bpy.data.worlds.new("Netter_World")
    scene.world.use_nodes = True
    wnodes = scene.world.node_tree.nodes
    wlinks = scene.world.node_tree.links
    wnodes.clear()
    out = wnodes.new("ShaderNodeOutputWorld")
    out.location = (420, 0)
    mix = wnodes.new("ShaderNodeMixShader")
    mix.location = (200, 0)
    lp = wnodes.new("ShaderNodeLightPath")
    lp.location = (-80, 220)
    bg_lit = wnodes.new("ShaderNodeBackground")
    bg_lit.location = (-80, 40)
    bg_cam = wnodes.new("ShaderNodeBackground")
    bg_cam.location = (-80, -120)
    if is_dark:
        bg_lit.inputs["Color"].default_value = _hex_to_rgba("#1A2230")
        bg_lit.inputs["Strength"].default_value = 0.34
        bg_cam.inputs["Color"].default_value = _hex_to_rgba("#12161E")
        bg_cam.inputs["Strength"].default_value = 1.15
    else:
        bg_lit.inputs["Color"].default_value = _hex_to_rgba("#EFE7D6")
        bg_lit.inputs["Strength"].default_value = 0.42
        bg_cam.inputs["Color"].default_value = _hex_to_rgba("#F2ECE0")
        bg_cam.inputs["Strength"].default_value = 1.45
    wlinks.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    wlinks.new(bg_lit.outputs["Background"], mix.inputs[1])
    wlinks.new(bg_cam.outputs["Background"], mix.inputs[2])
    wlinks.new(mix.outputs["Shader"], out.inputs["Surface"])

    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -0.30


def load_region(
    region_id: str,
    side: str = "R",
    layers: Optional[Sequence[str]] = None,
    include_context: bool = False,
    style: str = "clinical_light",
    catalog_root: Optional[str] = None,
    clear_scene: bool = True,
) -> dict:
    """Load a modular region `.blend` with optional layer filtering and R->L mirroring."""
    root = os.path.abspath(catalog_root or DEFAULT_ATLAS_ROOT)
    side = side.upper()
    if side not in ("R", "L"):
        raise ValueError(f"side must be 'R' or 'L', got {side!r}")

    reg_dir = os.path.join(root, "regioes", region_id)
    blend_path = os.path.join(reg_dir, f"{region_id}.blend")
    catalog_path = os.path.join(reg_dir, f"{region_id}_catalog.json")
    if not os.path.exists(blend_path):
        raise FileNotFoundError(f"Region .blend not found: {blend_path}")

    catalog = {}
    if os.path.exists(catalog_path):
        with open(catalog_path, "r", encoding="utf-8") as f:
            catalog = json.load(f)

    if clear_scene:
        bpy.ops.wm.read_factory_settings(use_empty=True)

    mat_blend = os.path.join(root, "shared", "netter_materials.blend")
    if os.path.exists(mat_blend):
        with bpy.data.libraries.load(mat_blend, link=False) as (src, dst):
            dst.collections = [c for c in ("Studio_Netter_Light", "Studio_Reels_Dark") if c in src.collections]
        for col in dst.collections:
            if col and col.name not in bpy.context.scene.collection.children:
                bpy.context.scene.collection.children.link(col)

    default_layers = ["L0", "L1", "L2", "L3", "L4", "L4a", "L4b", "L5", "L6", "L7", "L8a", "L8b"]
    wanted_layers = _expand_layers(layers) if layers is not None else default_layers
    if include_context and "L1_contexto" not in wanted_layers:
        wanted_layers.append("L1_contexto")

    wanted_col_names = list(dict.fromkeys(LAYER_COLLECTIONS[l] for l in wanted_layers if l in LAYER_COLLECTIONS))
    want_ctx = "L1_contexto" in wanted_layers
    with bpy.data.libraries.load(blend_path, link=False) as (src, dst):
        cols_to_load = [c for c in wanted_col_names if c in src.collections]
        if want_ctx:
            for c in src.collections:
                if c.startswith("L1_contexto") and c not in cols_to_load:
                    cols_to_load.append(c)
        if RIG_COL_NAME in src.collections and RIG_COL_NAME not in cols_to_load:
            cols_to_load.append(RIG_COL_NAME)
        dst.collections = cols_to_load

    for col in dst.collections:
        if col:
            bpy.context.scene.collection.children.link(col)

    rig_col = bpy.data.collections.get(RIG_COL_NAME)
    arm_obj = bpy.data.objects.get(RIG_OBJ_NAME)
    if rig_col:
        rig_col.hide_render = True
    if arm_obj and arm_obj.type == "ARMATURE":
        arm_obj.hide_render = True
        arm_obj.hide_viewport = False
        arm_obj.data.pose_position = "POSE"
        for pb in arm_obj.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)

    if side == "L":
        # Mirror Atlas_Rig edit bones first so children inherit clean mirrored rest frame
        if arm_obj and arm_obj.type == "ARMATURE":
            bpy.ops.object.select_all(action="DESELECT")
            arm_obj.select_set(True)
            bpy.context.view_layer.objects.active = arm_obj
            bpy.ops.object.mode_set(mode="EDIT")
            for eb in arm_obj.data.edit_bones:
                eb.head = Vector((-eb.head.x, eb.head.y, eb.head.z))
                eb.tail = Vector((-eb.tail.x, eb.tail.y, eb.tail.z))
                eb.roll = -eb.roll
            bpy.ops.object.mode_set(mode="OBJECT")
            for pb in arm_obj.pose.bones:
                pb.rotation_mode = "QUATERNION"
                pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)

        mirrored_meshes = set()
        for col in dst.collections:
            if not col or col.name == RIG_COL_NAME:
                continue
            for obj in col.all_objects:
                if obj.type == "MESH" and obj.data and obj.data.name not in mirrored_meshes:
                    mirrored_meshes.add(obj.data.name)
                    obj.data.transform(Matrix.Scale(-1.0, 4, (1.0, 0.0, 0.0)))
                    bm = bmesh.new()
                    bm.from_mesh(obj.data)
                    bmesh.ops.reverse_faces(bm, faces=bm.faces)
                    bm.normal_update()
                    bm.to_mesh(obj.data)
                    bm.free()
                    obj.data.update()
                elif obj.type == "EMPTY":
                    obj.location.x = -obj.location.x
                if obj.type != "ARMATURE":
                    if obj.name.endswith(".R"):
                        obj.name = obj.name[:-2] + ".L"
                    if "atlas_id" in obj and str(obj["atlas_id"]).endswith(".R"):
                        obj["atlas_id"] = str(obj["atlas_id"])[:-2] + ".L"
                    if "side" in obj:
                        obj["side"] = "L"

    bpy.context.view_layer.update()

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 12
    set_style(style)

    loaded_codes = [c for c in wanted_layers if _find_layer_collection(c)]
    _STATE.update({
        "atlas_root": root,
        "region_id": region_id,
        "side": side,
        "catalog": catalog,
        "loaded_layers": loaded_codes,
        "current_pose_deg": {},
    })
    return {
        "region_id": region_id,
        "side": side,
        "layers": loaded_codes,
        "has_rig": bool(arm_obj and arm_obj.type == "ARMATURE"),
        "object_count": sum(len(c.all_objects) for c in dst.collections if c and c.name != RIG_COL_NAME),
        "catalog": catalog,
    }


def set_layer_visibility(layer: str, visible: bool) -> None:
    for lcode in LAYER_ALIASES.get(layer, [layer]):
        col = _find_layer_collection(lcode)
        if not col:
            continue
        col.hide_render = not visible
        col.hide_viewport = not visible
        for o in col.all_objects:
            o.hide_render = not visible
            o.hide_viewport = not visible


def set_objects_visibility(targets: Union[str, Iterable[str]], visible: bool) -> int:
    objs = _resolve_targets(targets)
    for o in objs:
        o.hide_render = not visible
        o.hide_viewport = not visible
        if visible:
            for col in bpy.data.collections:
                if o.name in col.objects:
                    col.hide_render = False
                    col.hide_viewport = False
    return len(objs)


def reset_materials() -> None:
    for mat in bpy.data.materials:
        if not mat.use_nodes or not mat.node_tree:
            continue
        grp = mat.node_tree.nodes.get("Netter_Control")
        if grp:
            grp.inputs["Ghost"].default_value = 0.0
            grp.inputs["Alert"].default_value = 0.0


def set_ghost(target: Union[str, Iterable[str]], alpha: float = 0.22) -> int:
    alpha = max(0.0, min(1.0, float(alpha)))
    ghost_val = 1.0 - alpha
    objs = _resolve_targets(target)
    count = 0
    for o in objs:
        if o.type != "MESH" or not o.data:
            continue
        _ensure_object_unique_materials(o)
        for mat in o.data.materials:
            if mat and mat.use_nodes and mat.node_tree:
                grp = mat.node_tree.nodes.get("Netter_Control")
                if grp:
                    grp.inputs["Ghost"].default_value = ghost_val
                    count += 1
    return count


def highlight(target: Union[str, Iterable[str]], color: str = "alert", strength: float = 0.72) -> int:
    hex_col = ALERT_PALETTE.get(color, color if color.startswith("#") else "#00E5C8")
    rgba = _hex_to_rgba(hex_col)
    factor = max(0.0, min(1.0, float(strength)))
    objs = _resolve_targets(target)
    count = 0
    for o in objs:
        if o.type != "MESH" or not o.data:
            continue
        _ensure_object_unique_materials(o)
        for mat in o.data.materials:
            if mat and mat.use_nodes and mat.node_tree:
                grp = mat.node_tree.nodes.get("Netter_Control")
                if grp:
                    grp.inputs["Alert"].default_value = factor
                    grp.inputs["AlertColor"].default_value = rgba
                    count += 1
    return count


def set_surgical_approach(approach_id: str, step: Optional[int] = None) -> dict:
    """Apply a surgical approach preset (optionally selecting step 1..5 in v2 catalogs)."""
    cat = _STATE.get("catalog")
    if not cat:
        raise RuntimeError("No region loaded. Call load_region() first.")
    approaches = cat.get("surgical_approaches", {})
    if isinstance(approaches, list):
        approaches = {a["id"]: a for a in approaches}
    if approach_id not in approaches:
        raise KeyError(f"Unknown approach {approach_id!r}. Available: {list(approaches.keys())}")
    preset = approaches[approach_id]

    active_spec = preset
    if step is not None and preset.get("steps"):
        steps = preset["steps"]
        idx = max(0, min(len(steps) - 1, int(step) - 1))
        active_spec = steps[idx]

    reset_materials()
    for lcode in LAYER_COLLECTIONS:
        if lcode != "L0":
            set_layer_visibility(lcode, False)

    for lcode in active_spec.get("visible_layers", []):
        set_layer_visibility(lcode, True)

    # Apply per-layer opacities if present (Ghost mode)
    for lcode, op in active_spec.get("layer_opacities", {}).items():
        if op < 0.99:
            set_ghost(lcode, alpha=float(op))

    if active_spec.get("hide_ids"):
        set_objects_visibility(active_spec["hide_ids"], False)
    if active_spec.get("show_ids"):
        set_objects_visibility(active_spec["show_ids"], True)

    for spec in active_spec.get("ghost", []):
        set_ghost(spec["ids"], alpha=spec.get("alpha", 0.22))
    if active_spec.get("ghost_ids"):
        set_ghost(active_spec["ghost_ids"], alpha=0.22)

    for spec in active_spec.get("highlight", []):
        highlight(spec["ids"], color=spec.get("color", "danger"), strength=spec.get("strength", 0.65))
    if active_spec.get("highlight_ids"):
        highlight(active_spec["highlight_ids"], color="danger", strength=0.72)

    return active_spec


def _mirror_axis_if_left(axis_bl: Sequence[float]) -> Vector:
    v = Vector(axis_bl).normalized()
    if _STATE.get("side") == "L":
        # Under X-reflection diag(-1, 1, 1), rotation pseudovectors transform as (ax, -ay, -az)
        return Vector((v.x, -v.y, -v.z)).normalized()
    return v


def reset_pose() -> Dict[str, float]:
    """Reset `Atlas_Rig` pose bones to anatomical rest pose (0 deg)."""
    arm_obj = bpy.data.objects.get(RIG_OBJ_NAME)
    if arm_obj and arm_obj.type == "ARMATURE":
        arm_obj.data.pose_position = "POSE"
        for pb in arm_obj.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
            pb.location = (0.0, 0.0, 0.0)
            pb.scale = (1.0, 1.0, 1.0)
        bpy.context.view_layer.update()
    _STATE["current_pose_deg"] = {}
    return {}


def set_pose(angles_deg: Dict[str, float], reset: bool = True) -> Dict[str, float]:
    """Apply biomechanical joint angles (degrees) defined in `catalog['rig_spec']['joints']`.

    Handles nested bones, sequential multi-axis joints (e.g. shoulder/hip flex -> abd -> rot),
    coupled bones (e.g. patella tracking knee_flex), and automatic X-reflection pseudovector
    mirroring when `side == 'L'`.
    """
    cat = _STATE.get("catalog") or {}
    rig_spec = cat.get("rig_spec")
    if not rig_spec:
        raise RuntimeError(f"Region {_STATE.get('region_id')!r} has no rig_spec in catalog.")
    arm_obj = bpy.data.objects.get(rig_spec.get("armature_name", RIG_OBJ_NAME))
    if not arm_obj or arm_obj.type != "ARMATURE":
        raise RuntimeError("Atlas_Rig armature not loaded in scene. Reload region with atlas_loader v3.")

    arm_obj.data.pose_position = "POSE"
    pose_state: Dict[str, float] = {} if reset else dict(_STATE.get("current_pose_deg") or {})
    for j in rig_spec.get("joints", []):
        jid = j["id"]
        if jid in angles_deg:
            val = float(angles_deg[jid])
            lo = float(j.get("min_deg", -180.0))
            hi = float(j.get("max_deg", 180.0))
            pose_state[jid] = max(lo, min(hi, val))
        elif reset:
            pose_state[jid] = float(j.get("default_deg", 0.0))

    # Always reset pose bones cleanly to identity and recompose from pose_state for order stability
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
        pb.location = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)

    arm_rot_3x3 = arm_obj.matrix_world.to_3x3()
    for j in rig_spec.get("joints", []):
        ang = float(pose_state.get(j["id"], 0.0))
        if abs(ang) < 1e-5:
            continue
        pb = arm_obj.pose.bones.get(j["bone"])
        if pb is not None:
            m_rest = (arm_rot_3x3 @ pb.bone.matrix_local.to_3x3())
            axis_w = _mirror_axis_if_left(j["axis_bl"])
            axis_local = (m_rest.inverted() @ axis_w).normalized()
            q_delta = Quaternion(axis_local, math.radians(ang))
            pb.rotation_quaternion = pb.rotation_quaternion @ q_delta

        for cp in j.get("coupled", []):
            cp_pb = arm_obj.pose.bones.get(cp["bone"])
            if cp_pb is None:
                continue
            cp_rest = (arm_rot_3x3 @ cp_pb.bone.matrix_local.to_3x3())
            cp_axis_w = _mirror_axis_if_left(cp["axis_bl"])
            cp_axis_local = (cp_rest.inverted() @ cp_axis_w).normalized()
            cp_q = Quaternion(cp_axis_local, math.radians(ang * float(cp.get("ratio", 1.0))))
            cp_pb.rotation_quaternion = cp_pb.rotation_quaternion @ cp_q

    bpy.context.view_layer.update()
    _STATE["current_pose_deg"] = pose_state
    return dict(pose_state)


def set_pose_preset(preset_id: str) -> Dict[str, float]:
    """Apply a named orthopedic pose preset from `catalog['rig_spec']['pose_presets']`."""
    cat = _STATE.get("catalog") or {}
    presets = {p["id"]: p for p in (cat.get("rig_spec") or {}).get("pose_presets", [])}
    if preset_id not in presets:
        raise KeyError(f"Unknown pose preset {preset_id!r}. Available: {list(presets.keys())}")
    return set_pose(presets[preset_id].get("angles_deg", {}), reset=True)


def cut_skin_window(
    approach_id: str,
    width_mm: float = 48.0,
    depth_mm: float = 55.0,
    include_fascia: bool = False,
) -> bpy.types.Object:
    """Opens a real editable Boolean surgical window in `skin.upper_limb_thorax.R` (and optionally fascia)."""
    cat = _STATE.get("catalog") or {}
    approaches = cat.get("surgical_approaches", {})
    if isinstance(approaches, list):
        approaches = {a["id"]: a for a in approaches}
    if approach_id not in approaches:
        raise KeyError(f"Unknown approach {approach_id!r}")
    ap = approaches[approach_id]
    pts = [Vector(p) for p in ap.get("incision_curve_m", [])]
    if _STATE.get("side") == "L":
        pts = [Vector((-p.x, p.y, p.z)) for p in pts]
    if len(pts) < 2:
        raise ValueError(f"Approach {approach_id!r} lacks incision_curve_m")

    p_start, p_end = pts[0], pts[-1]
    center = sum(pts, Vector()) / len(pts)
    axis_len = (p_end - p_start)
    length = max(0.05, axis_len.length * 1.12)
    tangent = axis_len.normalized()

    # Estimate outward surface normal from skin mesh near center
    side = _STATE.get("side", "R")
    skin_obj = (
        bpy.data.objects.get(f"skin.upper_limb_thorax.{side}")
        or bpy.data.objects.get(f"skin.lower_limb_pelvis.{side}")
    )
    if skin_obj is None:
        l8b = _find_layer_collection("L8b")
        if l8b:
            skin_obj = next(
                (o for o in l8b.all_objects if o.type == "MESH" and str(o.get("atlas_id", o.name)).startswith("skin.")),
                None,
            )
    if skin_obj is None:
        raise RuntimeError(f"Skin object not loaded for side {side!r}!")

    out_dir = Vector((0.0, -1.0, 0.0))
    hit, loc, norm, _idx = skin_obj.closest_point_on_mesh(center)
    if hit:
        out_dir = norm.normalized()
        center = loc
        cam_focus = ap.get("camera_focus") or {}
        vd = cam_focus.get("view_dir_bl")
        if vd and len(vd) == 3:
            cam_dir = Vector((-vd[0], vd[1], vd[2]) if side == "L" else (vd[0], vd[1], vd[2]))
            if cam_dir.length > 1e-6 and out_dir.dot(cam_dir.normalized()) < 0.0:
                out_dir = -out_dir
        elif approach_id == "posterior_judet" and out_dir.y < 0:
            out_dir = -out_dir
        elif approach_id in ("deltopectoral", "henry_volar", "carpal_tunnel") and out_dir.y > 0:
            out_dir = -out_dir
    ortho = out_dir.cross(tangent).normalized()
    tangent = ortho.cross(out_dir).normalized()

    rx = width_mm / 2000.0
    ry = max(0.05, axis_len.length * 1.12) * 0.5
    half_d = depth_mm / 2000.0
    sub_radius = max(rx, ry) * 1.45

    targets = [skin_obj]
    if include_fascia:
        fcol = _find_layer_collection("L8a")
        if fcol:
            targets.extend([o for o in fcol.all_objects if o.type == "MESH"])

    total_removed = 0
    for tobj in targets:
        bm = bmesh.new()
        bm.from_mesh(tobj.data)
        # Subdivide local region once so elliptical aperture rim stays smooth
        near_edges = [
            e for e in bm.edges
            if ((e.verts[0].co + e.verts[1].co) * 0.5 - center).length <= sub_radius
        ]
        if near_edges:
            bmesh.ops.subdivide_edges(bm, edges=near_edges, cuts=1, use_grid_fill=True)

        del_faces = []
        for f in bm.faces:
            rel = f.calc_center_median() - center
            d_o = rel.dot(ortho)
            d_t = rel.dot(tangent)
            d_n = rel.dot(out_dir)
            if abs(d_n) <= half_d and ((d_o / rx) ** 2 + (d_t / ry) ** 2) <= 1.0:
                del_faces.append(f)

        if del_faces:
            total_removed += len(del_faces)
            bmesh.ops.delete(bm, geom=del_faces, context="FACES")
            # Smooth newly opened boundary rim gently
            rim_verts = [
                v for v in bm.verts
                if v.is_boundary and (v.co - center).length <= sub_radius
            ]
            for _ in range(2):
                bmesh.ops.smooth_vert(bm, verts=rim_verts, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)
            bm.normal_update()
            bm.to_mesh(tobj.data)
            tobj.data.update()
            sol = tobj.modifiers.new(f"SkinWall_{approach_id}", "SOLIDIFY")
            sol.thickness = 0.0024
            sol.offset = -1.0
        bm.free()

    # Keep a hidden metadata Empty recording window geometry for scripts/audits
    marker = bpy.data.objects.new(f"__window_{approach_id}", None)
    marker.location = center
    marker["approach_id"] = approach_id
    marker["width_mm"] = float(width_mm)
    marker["removed_faces"] = int(total_removed)
    marker.hide_render = True
    marker.hide_viewport = True
    bpy.context.scene.collection.objects.link(marker)
    return marker


def fracture_bone(
    bone_id: str,
    plane_co: Sequence[float],
    plane_no: Sequence[float],
    displacement_mm: Sequence[float] = (0.0, 0.0, 0.0),
    rotation_deg: Sequence[float] = (0.0, 0.0, 0.0),
) -> Tuple[bpy.types.Object, bpy.types.Object]:
    """Splits a watertight L1 bone along a fracture plane into proximal/distal independent editable meshes."""
    matches = _resolve_targets(bone_id)
    if not matches:
        raise KeyError(f"Bone not found: {bone_id!r}")
    orig = matches[0]
    p_co = Vector(plane_co)
    p_no = Vector(plane_no).normalized()

    # Load cancellous bone material for cut cap
    cancellous_mat = bpy.data.materials.get("Netter_Bone_Cancellous")
    if cancellous_mat is None:
        mat_blend = os.path.join(_STATE["atlas_root"], "shared", "netter_materials.blend")
        if os.path.exists(mat_blend):
            with bpy.data.libraries.load(mat_blend, link=False) as (src, dst):
                dst.materials = ["Netter_Bone_Cancellous"] if "Netter_Bone_Cancellous" in src.materials else []
            cancellous_mat = dst.materials[0] if dst.materials else None

    def _split_half(keep_outer: bool, suffix: str) -> bpy.types.Object:
        me_copy = orig.data.copy()
        me_copy.name = f"{orig.name}_{suffix}_mesh"
        bm = bmesh.new()
        bm.from_mesh(me_copy)
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        ret = bmesh.ops.bisect_plane(
            bm,
            geom=geom,
            plane_co=p_co,
            plane_no=p_no,
            clear_inner=keep_outer,
            clear_outer=not keep_outer,
        )
        cut_edges = [e for e in ret["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
        if cut_edges:
            filled = bmesh.ops.holes_fill(bm, edges=cut_edges, sides=0)
            if cancellous_mat is not None:
                if cancellous_mat.name not in [m.name for m in me_copy.materials if m]:
                    me_copy.materials.append(cancellous_mat)
                c_idx = next(i for i, m in enumerate(me_copy.materials) if m and m.name == cancellous_mat.name)
                for f in filled.get("faces", []):
                    f.material_index = c_idx
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.normal_update()
        bm.to_mesh(me_copy)
        bm.free()

        new_obj = bpy.data.objects.new(f"{orig.name}.{suffix}", me_copy)
        new_obj["atlas_id"] = f"{orig.get('atlas_id', orig.name)}.{suffix}"
        new_obj["layer"] = orig.get("layer", "L1")
        new_obj["side"] = orig.get("side", _STATE["side"])
        new_obj["source"] = "fracture_bisect_plane"
        for col in orig.users_collection:
            col.objects.link(new_obj)

        # Preserve vertex groups, parent, and ARMATURE modifiers so fractured halves pose cleanly
        if orig.vertex_groups:
            vg_totals: Dict[str, float] = {}
            for vg in orig.vertex_groups:
                new_obj.vertex_groups.new(name=vg.name)
                vg_totals[vg.name] = 0.0
            orig_names = [vg.name for vg in orig.vertex_groups]
            for v in orig.data.vertices:
                for g in v.groups:
                    if 0 <= g.group < len(orig_names):
                        vg_totals[orig_names[g.group]] += g.weight
            dom_name = max(vg_totals.items(), key=lambda kv: kv[1])[0] if vg_totals else None
            if dom_name:
                unweighted = [
                    v.index
                    for v in new_obj.data.vertices
                    if sum(g.weight for g in v.groups) < 1e-4
                ]
                if unweighted:
                    new_obj.vertex_groups[dom_name].add(unweighted, 1.0, "REPLACE")

        if orig.parent is not None:
            new_obj.parent = orig.parent
        for m in orig.modifiers:
            if m.type == "ARMATURE":
                m_copy = new_obj.modifiers.new(m.name, "ARMATURE")
                m_copy.object = m.object
                m_copy.use_deform_preserve_volume = m.use_deform_preserve_volume
        return new_obj

    prox_obj = _split_half(keep_outer=True, suffix="proximal")
    dist_obj = _split_half(keep_outer=False, suffix="distal")

    # Apply displacement + angulation to distal fragment around cut plane centroid
    disp = Vector(displacement_mm) / 1000.0
    rot_m = Euler([math.radians(a) for a in rotation_deg], "XYZ").to_matrix().to_4x4()
    xf = Matrix.Translation(p_co + disp) @ rot_m @ Matrix.Translation(-p_co)
    dist_obj.data.transform(xf)
    dist_obj.data.update()

    # Hide intact original bone (kept in scene for full non-destructive editability!)
    orig.hide_render = True
    orig.hide_viewport = True
    return prox_obj, dist_obj


def import_implant(
    glb_path: str,
    location: Sequence[float] = (0.0, 0.0, 0.0),
    rotation_deg: Sequence[float] = (0.0, 0.0, 0.0),
    scale: float = 1.0,
    name: Optional[str] = None,
) -> List[bpy.types.Object]:
    """Import an external plate, screw, nail, or instrument GLB into `Implants_Instruments`."""
    if not os.path.exists(glb_path):
        raise FileNotFoundError(f"Implant GLB not found: {glb_path}")
    imp_col = bpy.data.collections.get("Implants_Instruments")
    if imp_col is None:
        imp_col = bpy.data.collections.new("Implants_Instruments")
        bpy.context.scene.collection.children.link(imp_col)

    before = set(bpy.data.objects.keys())
    bpy.ops.import_scene.gltf(filepath=glb_path)
    added = [bpy.data.objects[k] for k in bpy.data.objects.keys() if k not in before]
    for obj in added:
        for col in list(obj.users_collection):
            col.objects.unlink(obj)
        imp_col.objects.link(obj)
        obj.location = Vector(location)
        obj.rotation_mode = "XYZ"
        obj.rotation_euler = Euler([math.radians(a) for a in rotation_deg], "XYZ")
        obj.scale = (scale, scale, scale)
        if name and len(added) == 1:
            obj.name = name
    return added


def _combined_bbox(objs: Iterable[bpy.types.Object]) -> Tuple[Vector, Vector]:
    dg = bpy.context.evaluated_depsgraph_get()
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    found = False
    for o in objs:
        if o.type != "MESH" or o.hide_render:
            continue
        ev = o.evaluated_get(dg)
        for corner in ev.bound_box:
            p = ev.matrix_world @ Vector(corner)
            mins.x = min(mins.x, p.x)
            mins.y = min(mins.y, p.y)
            mins.z = min(mins.z, p.z)
            maxs.x = max(maxs.x, p.x)
            maxs.y = max(maxs.y, p.y)
            maxs.z = max(maxs.z, p.z)
            found = True
    if not found:
        return Vector((-0.1, -0.1, -0.1)), Vector((0.1, 0.1, 0.1))
    return mins, maxs


def frame_camera(
    view: str = "anterior",
    target: Optional[Union[str, Iterable[str]]] = None,
    margin: float = 1.20,
    aspect: Tuple[int, int] = (1, 1),
    lens_mm: float = 65.0,
    resolution: Optional[Tuple[int, int]] = None,
) -> bpy.types.Object:
    side = _STATE.get("side", "R")
    lat_sign = -1.0 if side == "R" else 1.0
    view_dirs = {
        "anterior": Vector((0.0, -1.0, 0.04)).normalized(),
        "posterior": Vector((0.0, 1.0, 0.06)).normalized(),
        "lateral": Vector((lat_sign, -0.05, 0.04)).normalized(),
        "medial": Vector((-lat_sign, -0.05, 0.04)).normalized(),
        "superior": Vector((0.05 * lat_sign, -0.12, 1.0)).normalized(),
        "anterolateral": Vector((0.68 * lat_sign, -0.72, 0.10)).normalized(),
        "posterolateral": Vector((0.68 * lat_sign, 0.72, 0.12)).normalized(),
        "deltopectoral": Vector((0.38 * lat_sign, -0.92, 0.12)).normalized(),
        "palmar": Vector((0.05 * lat_sign, -0.99, 0.06)).normalized(),
        "posterolateral_hip": Vector((0.62 * lat_sign, 0.77, 0.10)).normalized(),
        "anterolateral_hip": Vector((0.55 * lat_sign, -0.82, 0.08)).normalized(),
        "knee_anterior": Vector((0.08 * lat_sign, -0.99, 0.08)).normalized(),
        "ankle_lateral": Vector((0.96 * lat_sign, -0.26, 0.08)).normalized(),
        "plantar": Vector((0.0, 0.08, -0.99)).normalized(),
        "cervical_ant": Vector((0.28 * lat_sign, -0.95, 0.08)).normalized(),
        "cervical_post": Vector((0.22 * lat_sign, 0.96, 0.12)).normalized(),
        "lumbar_post": Vector((0.24 * lat_sign, 0.96, 0.12)).normalized(),
        "lumbar_lat": Vector((0.98 * lat_sign, -0.14, 0.06)).normalized(),
        "alif_ant": Vector((-0.24 * lat_sign, -0.96, 0.14)).normalized(),
        "oblique_3_4_ant": Vector((0.58 * lat_sign, -0.78, 0.22)).normalized(),
        "oblique_3_4_post": Vector((0.58 * lat_sign, 0.78, 0.22)).normalized(),
    }
    cam_dir = view_dirs.get(view, view_dirs["anterior"])

    if target is None:
        objs = [o for o in bpy.data.objects if o.type == "MESH" and not o.hide_render]
    else:
        objs = [o for o in _resolve_targets(target) if o.type == "MESH"]

    bmin, bmax = _combined_bbox(objs)
    center = (bmin + bmax) * 0.5
    world_up = Vector((0.0, 0.0, 1.0)) if abs(cam_dir.z) < 0.92 else Vector((0.0, 1.0, 0.0))
    right = world_up.cross(cam_dir).normalized()
    up = cam_dir.cross(right).normalized()

    corners = [Vector((x, y, z)) - center for x in (bmin.x, bmax.x) for y in (bmin.y, bmax.y) for z in (bmin.z, bmax.z)]
    half_w = max(abs(c.dot(right)) for c in corners)
    half_h = max(abs(c.dot(up)) for c in corners)
    half_d = max(abs(c.dot(cam_dir)) for c in corners)

    cam_obj = bpy.data.objects.get("Atlas_Camera")
    if cam_obj is None:
        cdata = bpy.data.cameras.new("Atlas_Camera")
        cam_obj = bpy.data.objects.new("Atlas_Camera", cdata)
        bpy.context.scene.collection.objects.link(cam_obj)
    cam_obj.data.lens = lens_mm
    cam_obj.data.sensor_width = 36.0
    cam_obj.data.clip_start = 0.005
    cam_obj.data.clip_end = 10.0

    ar = aspect[0] / float(aspect[1])
    if ar >= 1.0:
        fov_h = 2.0 * math.atan(cam_obj.data.sensor_width / (2.0 * lens_mm))
        fov_v = 2.0 * math.atan(math.tan(fov_h / 2.0) / ar)
    else:
        fov_v = 2.0 * math.atan(cam_obj.data.sensor_width / (2.0 * lens_mm))
        fov_h = 2.0 * math.atan(math.tan(fov_v / 2.0) * ar)

    dist_w = (half_w * margin) / max(math.tan(fov_h / 2.0), 1e-4)
    dist_h = (half_h * margin) / max(math.tan(fov_v / 2.0), 1e-4)
    dist = max(dist_w, dist_h) + half_d * 0.85

    cam_obj.location = center + cam_dir * dist
    cam_obj.rotation_euler = (-cam_dir).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam_obj

    if resolution:
        bpy.context.scene.render.resolution_x = resolution[0]
        bpy.context.scene.render.resolution_y = resolution[1]
        bpy.context.scene.render.resolution_percentage = 100
    bpy.context.view_layer.update()
    return cam_obj


def set_transparent_background(enabled: bool = True) -> None:
    """Configure RGBA transparent Cycles output with OIDN `ACCURATE` denoising for V4.2 video plates."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.render.film_transparent = bool(enabled)
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if enabled else "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    if hasattr(scene.cycles, "denoising_input_passes"):
        scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"


def project_landmarks_2d(target_ids: Optional[Sequence[str]] = None) -> Dict[str, dict]:
    """Project evaluated world centroids of `target_ids` into active camera pixels & UV (Remotion-ready)."""
    scene = bpy.context.scene
    cam = scene.camera
    if cam is None or world_to_camera_view is None:
        return {}
    res_x = int(scene.render.resolution_x)
    res_y = int(scene.render.resolution_y)
    dg = bpy.context.evaluated_depsgraph_get()
    ids = list(target_ids) if target_ids is not None else [
        o.get("atlas_id", o.name)
        for o in bpy.data.objects
        if o.type == "EMPTY" and o.get("category") in ("joint_pivot", "danger_zone")
    ]
    out: Dict[str, dict] = {}
    for tid in ids:
        matches = _resolve_targets(tid)
        if not matches:
            continue
        obj = matches[0]
        if obj.type == "MESH":
            mn, mx = _combined_bbox([obj])
            wp = (mn + mx) * 0.5
        else:
            ev = obj.evaluated_get(dg)
            wp = ev.matrix_world.translation.copy()
        ndc = world_to_camera_view(scene, cam, wp)
        u = float(ndc.x)
        v_top = float(1.0 - ndc.y)
        in_frame = (0.0 <= u <= 1.0) and (0.0 <= v_top <= 1.0) and (float(ndc.z) > 0.0)
        out[tid] = {
            "u": round(u, 4),
            "v": round(v_top, 4),
            "px": round(u * res_x, 1),
            "py": round(v_top * res_y, 1),
            "in_frame": bool(in_frame),
            "depth_m": round(float(ndc.z), 4),
        }
    return out


def _get_or_create_implant_material(kind: str = "titanium") -> bpy.types.Material:
    name = "Netter_Implant_Steel" if kind == "steel" else "Netter_Implant_Titanium"
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            hex_col = "#CFD5DC" if kind == "steel" else "#B6BEC6"
            bsdf.inputs["Base Color"].default_value = _hex_to_rgba(hex_col, 1.0)
            bsdf.inputs["Metallic"].default_value = 0.98 if kind == "steel" else 0.94
            bsdf.inputs["Roughness"].default_value = 0.16 if kind == "steel" else 0.22
            if "Coat Weight" in bsdf.inputs:
                bsdf.inputs["Coat Weight"].default_value = 0.20
    return mat


def load_implant(
    implant_name: str,
    location: Sequence[float] = (0.0, 0.0, 0.0),
    rotation_deg: Sequence[float] = (0.0, 0.0, 0.0),
    scale: float = 1.0,
    material: str = "titanium",
    parent_to: Optional[str] = None,
    cache_dir: str = DEFAULT_IMPLANT_CACHE,
) -> List[bpy.types.Object]:
    """Load one of the 5 `@ortop.residentes` real orthopedic implants from local cache (or Drive fallback)."""
    key = implant_name[:-4] if implant_name.endswith(".glb") else implant_name
    os.makedirs(cache_dir, exist_ok=True)
    glb_path = os.path.join(cache_dir, f"{key}.glb")
    if not os.path.exists(glb_path):
        did = IMPLANT_DRIVE_IDS.get(key)
        if not did:
            raise FileNotFoundError(f"Unknown implant {implant_name!r}. Available: {list(IMPLANT_DRIVE_IDS.keys())}")
        subprocess.run(["gdrive", "readonly", "download", did, "--out", glb_path], check=True)

    added = import_implant(glb_path, location=location, rotation_deg=rotation_deg, scale=scale, name=key)
    mat = _get_or_create_implant_material(material)
    parent_obj = _resolve_targets(parent_to)[0] if parent_to and _resolve_targets(parent_to) else None
    for obj in added:
        if obj.type == "MESH" and obj.data:
            if obj.data.vertices:
                max_extent = max(
                    max(v.co[i] for v in obj.data.vertices) - min(v.co[i] for v in obj.data.vertices)
                    for i in range(3)
                )
                if max_extent > 2.0:
                    obj.data.transform(Matrix.Scale(0.001, 4))
                    obj.data.update()
            obj.data.materials.clear()
            obj.data.materials.append(mat)
            obj["atlas_id"] = f"implant.{key}"
            obj["layer"] = "implants"
        if parent_obj is not None:
            mw = obj.matrix_world.copy()
            obj.parent = parent_obj
            obj.matrix_world = mw
    bpy.context.view_layer.update()
    return added


def render_plate(
    out_path: str,
    resolution: Tuple[int, int] = (1080, 1920),
    samples: int = 32,
    transparent: bool = True,
    callout_ids: Optional[Sequence[str]] = None,
) -> dict:
    """Render a V4.2-ready Cycles OIDN plate and optionally project 2D callout coordinates."""
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    set_transparent_background(transparent)
    scene = bpy.context.scene
    scene.render.resolution_x = int(resolution[0])
    scene.render.resolution_y = int(resolution[1])
    scene.render.resolution_percentage = 100
    scene.cycles.samples = int(samples)
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    callouts = project_landmarks_2d(callout_ids) if callout_ids else {}
    return {
        "path": out_path,
        "resolution": [int(resolution[0]), int(resolution[1])],
        "samples": int(samples),
        "transparent": bool(transparent),
        "projected_callouts": callouts,
    }


def export_scene_metrics(out_path: str) -> dict:
    side = _STATE.get("side", "R")
    visible_meshes = [o for o in bpy.data.objects if o.type == "MESH" and not o.hide_render]
    bmin, bmax = _combined_bbox(visible_meshes)
    bones = {}
    for o in visible_meshes:
        if o.get("layer") == "L1":
            mn, mx = _combined_bbox([o])
            bones[o.get("atlas_id", o.name)] = {
                "center_mm": [round(((mn[i] + mx[i]) * 0.5) * 1000.0, 2) for i in range(3)],
                "size_mm": [round((mx[i] - mn[i]) * 1000.0, 2) for i in range(3)],
            }

    axis_checks = {}
    ck, hk, sk, rk = f"bone.clavicle.{side}", f"bone.humerus.{side}", f"bone.scapula.{side}", f"bone.radius.{side}"
    if ck in bones and hk in bones and sk in bones:
        axis_checks["superior_Z_clav_above_hum"] = bones[ck]["center_mm"][2] > bones[hk]["center_mm"][2]
        axis_checks["posterior_Y_scap_behind_clav"] = bones[sk]["center_mm"][1] > bones[ck]["center_mm"][1]
        axis_checks["lateral_expected_X"] = (
            bones[hk]["center_mm"][0] < bones[sk]["center_mm"][0]
            if side == "R"
            else bones[hk]["center_mm"][0] > bones[sk]["center_mm"][0]
        )
    if hk in bones and rk in bones:
        axis_checks["superior_Z_hum_above_rad"] = bones[hk]["center_mm"][2] > bones[rk]["center_mm"][2]

    hip_k = f"bone.hip_bone.{side}"
    fem_k = f"bone.femur.{side}"
    pat_k = f"bone.patella.{side}"
    tib_k = f"bone.tibia.{side}"
    fib_k = f"bone.fibula.{side}"
    tal_k = f"bone.talus.{side}"
    if fem_k in bones and tib_k in bones:
        if hip_k in bones:
            axis_checks["superior_Z_hip_above_femur"] = bones[hip_k]["center_mm"][2] > bones[fem_k]["center_mm"][2]
        axis_checks["superior_Z_femur_above_tibia"] = bones[fem_k]["center_mm"][2] > bones[tib_k]["center_mm"][2]
        if tal_k in bones:
            axis_checks["superior_Z_tibia_above_talus"] = bones[tib_k]["center_mm"][2] > bones[tal_k]["center_mm"][2]
        if pat_k in bones:
            axis_checks["anterior_Y_patella_in_front_of_femur"] = bones[pat_k]["center_mm"][1] < bones[fem_k]["center_mm"][1]
        if fib_k in bones:
            axis_checks["lateral_expected_X_fibula_tibia"] = (
                bones[fib_k]["center_mm"][0] < bones[tib_k]["center_mm"][0]
                if side == "R"
                else bones[fib_k]["center_mm"][0] > bones[tib_k]["center_mm"][0]
            )

    # Spine axis checks
    if "bone.atlas_c1.M" in bones and "bone.sacrum.M" in bones:
        if "bone.vertebra_t6.M" in bones:
            axis_checks["superior_Z_c1_above_t6"] = bones["bone.atlas_c1.M"]["center_mm"][2] > bones["bone.vertebra_t6.M"]["center_mm"][2]
        if "bone.vertebra_l4.M" in bones and "bone.vertebra_t6.M" in bones:
            axis_checks["superior_Z_t6_above_l4"] = bones["bone.vertebra_t6.M"]["center_mm"][2] > bones["bone.vertebra_l4.M"]["center_mm"][2]
        if "bone.vertebra_l4.M" in bones:
            axis_checks["superior_Z_l4_above_sacrum"] = bones["bone.vertebra_l4.M"]["center_mm"][2] > bones["bone.sacrum.M"]["center_mm"][2]
        if "bone.coccyx.M" in bones:
            axis_checks["superior_Z_sacrum_above_coccyx"] = bones["bone.sacrum.M"]["center_mm"][2] > bones["bone.coccyx.M"]["center_mm"][2]

    metrics = {
        "region_id": _STATE.get("region_id"),
        "side": side,
        "style": _STATE.get("style"),
        "blender_version": bpy.app.version_string,
        "axis_checks": axis_checks,
        "all_axis_checks_passed": all(axis_checks.values()) if axis_checks else None,
        "visible_mesh_count": len(visible_meshes),
        "visible_layers": sorted({o.get("layer", "unknown") for o in visible_meshes}),
        "scene_bbox_mm": {"min": [round(c * 1000.0, 2) for c in bmin], "max": [round(c * 1000.0, 2) for c in bmax]},
        "bones_count": len(bones),
    }
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2, ensure_ascii=False)
    return metrics
