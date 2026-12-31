"""Builds Module 02 (v2): Full Continuous Right Lower Limb (`02_membro_inferior`).

Dual-output architecture (100% editable piece-by-piece):
1. Master Blender 4.2 `.blend` (`atlas-ortopedico-3d/regioes/02_membro_inferior/02_membro_inferior.blend`)
   with 12 clean collections (`L0`, `L1`, `L1_contexto_pelvico`, `L2`, `L3`, `L4a`, `L4b`, `L5`, `L6`, `L7`, `L8a`, `L8b`)
   plus `Studio_Netter_Light` and `Studio_Reels_Dark`.
2. 11 separate lazy-loaded `.glb` files (`apps/web/public/models/lower_limb/*.glb`) with baked
   self-occlusion Vertex AO (`COLOR_0`) and discrete Meshopt + Quantization compression (preserving
   every individual `<type>.<name>.<R|L|M>` mesh node for picking, hiding, ghosting, and editing).

Sources combined (NEVER modifies Startup.blend or commits private vendor files):
- Z-Anatomy Startup.blend (CC BY-SA 4.0)
- Live Anatomy Atlas (CC BY-SA 4.0):
  1) patellar_ligament.py + quadriceps_tendon.py (reconstructed patellar ligament & separated quadriceps tendon)
  2) bursae_and_sheaths.py (optional rebuild of Deep infrapatellar & Subcutaneous trochanteric bursae)
  3) thigh.json (32 hip/thigh/knee neurovascular & muscular fixes + new Descending genicular artery)
  4) limbs.json (8 lower-limb neurovascular/muscular path fixes)
  5) ankle.json (superior/inferior fibular & inferior extensor retinacula, toe sheaths, sural nerve, small saphenous vein)
  6) hand_and_foot_muscles.json (2nd/3rd/4th lumbricals of foot merged into Lumbrical muscles of foot)
  7) landmarks.json (validated landmarks for hip, sacrum, femur, patella, tibia, fibula, talus, calcaneus, foot)

Usage:
  blender -b --factory-startup --python pipeline/blender/build_lower_limb.py
"""
import base64
import json
import math
import os
import re
import shutil
import subprocess
import sys
import zlib

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

_orig_print = print
def print(*args, **kwargs):
    kwargs.setdefault("flush", True)
    _orig_print(*args, **kwargs)

ATLAS_ROOT = "/home/antigravity/atlas-ortopedico-3d"
REPO_ROOT = "/home/antigravity/open-ortho-atlas"

STARTUP_BLEND = os.path.join(ATLAS_ROOT, "_vendor/z-anatomy/Z-Anatomy/Startup.blend")
NETTER_BLEND = os.path.join(ATLAS_ROOT, "shared/netter_materials.blend")
LAA_SCRIPTS = os.path.join(ATLAS_ROOT, "_vendor/live-anatomy-atlas/scripts")
LANDMARKS_JSON = os.path.join(ATLAS_ROOT, "_vendor/live-anatomy-atlas/src/data/generated/landmarks.json")

OUT_BLEND_DIR = os.path.join(ATLAS_ROOT, "regioes/02_membro_inferior")
OUT_BLEND = os.path.join(OUT_BLEND_DIR, "02_membro_inferior.blend")
OUT_REPORT = os.path.join(ATLAS_ROOT, "_refs/lower_limb_extract_report.json")
OUT_GLB_DIR = os.path.join(REPO_ROOT, "apps/web/public/models/lower_limb")

LAYER_COLS = {
    "L0": "L0_landmarks_planos",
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
}

GLB_FILENAMES = {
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

# Context pelvis/spine (L1_contexto) + proximal pelvic continuity whitelist
EXTRA_PELVIS_WHITELIST = [
    # L1_contexto (optional pelvic/lumbosacral reference bones & midline symphyses/discs)
    ("Sacrum", "bone.sacrum.M", "L1_contexto", "Netter_Context_Bone"),
    ("Coccyx", "bone.coccyx.M", "L1_contexto", "Netter_Context_Bone"),
    ("Vertebra L4", "bone.vertebra_l4.M", "L1_contexto", "Netter_Context_Bone"),
    ("Vertebra L5", "bone.vertebra_l5.M", "L1_contexto", "Netter_Context_Bone"),
    ("Intervertebral disc L4-L5", "cartilage.disc_l4_l5.M", "L1_contexto", "Netter_Context_Bone"),
    ("Intervertebral disc L5-S1", "cartilage.disc_l5_s1.M", "L1_contexto", "Netter_Context_Bone"),
    ("Pubic symphysis", "cartilage.pubic_symphysis.M", "L1_contexto", "Netter_Context_Bone"),
    ("Sacrococcygeal symphysis", "cartilage.sacrococcygeal_symphysis.M", "L1_contexto", "Netter_Context_Bone"),
    ("Hip bone.l", "bone.hip_bone_contralateral.L", "L1_contexto", "Netter_Context_Bone"),
    # L3 pelvic/hip ligaments outside Right lower limb
    ("Inguinal ligament.r", "ligament.inguinal.R", "L3", "Netter_Ligament"),
    ("Sacrospinous ligament.r", "ligament.sacrospinous.R", "L3", "Netter_Ligament"),
    ("Sacrotuberous ligament.r", "ligament.sacrotuberous.R", "L3", "Netter_Ligament"),
    ("Obturator membrane.r", "ligament.obturator_membrane.R", "L3", "Netter_Ligament"),
    ("Anterior sacro-iliac ligament.r", "ligament.anterior_sacroiliac.R", "L3", "Netter_Ligament"),
    ("Posterior sacro-iliac ligament.r", "ligament.posterior_sacroiliac.R", "L3", "Netter_Ligament"),
    ("Interosseous sacro-iliac ligament.r", "ligament.interosseous_sacroiliac.R", "L3", "Netter_Ligament"),
    ("Iliolumbar ligament.r", "ligament.iliolumbar.R", "L3", "Netter_Ligament"),
    # L8a pelvic fascia outside Right lower limb
    ("Iliopsoas fascia.r", "fascia.iliopsoas.R", "L8a", "Netter_Fascia"),
    # L5 proximal pelvic/gluteal arteries
    ("Common iliac artery.r", "artery.common_iliac.R", "L5", "Netter_Artery"),
    ("External iliac artery.r", "artery.external_iliac.R", "L5", "Netter_Artery"),
    ("Internal iliac artery.r", "artery.internal_iliac.R", "L5", "Netter_Artery"),
    ("Anterior division of internal iliac artery.r", "artery.internal_iliac_ant_div.R", "L5", "Netter_Artery"),
    ("Posterior division of internal iliac artery.r", "artery.internal_iliac_post_div.R", "L5", "Netter_Artery"),
    ("Superior gluteal artery.r", "artery.superior_gluteal.R", "L5", "Netter_Artery"),
    ("Inferior gluteal artery.r", "artery.inferior_gluteal.R", "L5", "Netter_Artery"),
    ("Obturator artery.r", "artery.obturator.R", "L5", "Netter_Artery"),
    ("Iliolumbar artery.r", "artery.iliolumbar.R", "L5", "Netter_Artery"),
    ("Iliacus branch of iliolumbar artery.r", "artery.iliacus_branch_iliolumbar.R", "L5", "Netter_Artery"),
    # L6 proximal pelvic/gluteal veins
    ("Common iliac vein.r", "vein.common_iliac.R", "L6", "Netter_Vein"),
    ("External iliac vein.r", "vein.external_iliac.R", "L6", "Netter_Vein"),
    ("Internal iliac vein.r", "vein.internal_iliac.R", "L6", "Netter_Vein"),
    ("Superior gluteal veins.r", "vein.superior_gluteal.R", "L6", "Netter_Vein"),
    ("Inferior gluteal veins.r", "vein.inferior_gluteal.R", "L6", "Netter_Vein"),
    ("Iliolumbar vein.r", "vein.iliolumbar.R", "L6", "Netter_Vein"),
    # L7 proximal pelvic/gluteal nerves
    ("Pudendal nerve.r", "nerve.pudendal.R", "L7", "Netter_Nerve"),
    ("Genitofemoral nerve.r", "nerve.genitofemoral.R", "L7", "Netter_Nerve"),
    ("Obturator nerve.r", "nerve.obturator.R", "L7", "Netter_Nerve"),
    ("Lateral femoral cutaneous nerve.r", "nerve.lateral_femoral_cutaneous.R", "L7", "Netter_Nerve"),
    ("Superior gluteal nerve.r", "nerve.superior_gluteal.R", "L7", "Netter_Nerve"),
    ("Sciatic nerve.r", "nerve.sciatic.R", "L7", "Netter_Nerve"),
    ("Femoral nerve.r", "nerve.femoral.R", "L7", "Netter_Nerve"),
]

# Superficial muscles (L4a); remaining lower-limb muscles go to L4b
SUPERFICIAL_MUSCLES_SUBSTR = (
    "gluteus maximus",
    "tensor fasciae latae",
    "sartorius",
    "rectus femoris",
    "vastus lateralis",
    "vastus medialis",
    "gracilis",
    "adductor longus",
    "pectineus",
    "long head of biceps femoris",
    "semitendinosus",
    "semimembranosus",
    "tibialis anterior",
    "extensor digitorum longus",
    "fibularis longus",
    "fibularis brevis",
    "medial head of gastrocnemius",
    "lateral head of gastrocnemius",
    "soleus",
    "calcaneal tendon",
    "tendon of extensor digitorum longus",
)

# Canonical orthopedic atlas_id overrides
CANONICAL_IDS = {
    # L1 bones
    "Hip bone.r": "bone.hip_bone.R",
    "Femur.r": "bone.femur.R",
    "Patella.r": "bone.patella.R",
    "Tibia.r": "bone.tibia.R",
    "Fibula.r": "bone.fibula.R",
    "Talus.r": "bone.talus.R",
    "Calcaneus.r": "bone.calcaneus.R",
    "Navicular bone.r": "bone.navicular.R",
    "Cuboid bone.r": "bone.cuboid.R",
    "Medial cuneiform bone.r": "bone.medial_cuneiform.R",
    "Intermediate cuneiform bone.r": "bone.intermediate_cuneiform.R",
    "Lateral cuneiform bone.r": "bone.lateral_cuneiform.R",
    "First metatarsal bone.r": "bone.first_metatarsal.R",
    "Second metatarsal bone.r": "bone.second_metatarsal.R",
    "Third metatarsal bone.r": "bone.third_metatarsal.R",
    "Fourth metatarsal bone.r": "bone.fourth_metatarsal.R",
    "Fifth metatarsal bone.r": "bone.fifth_metatarsal.R",
    # L2 cartilage/labrum/menisci
    "Acetabular labrum.r": "labrum.acetabular.R",
    "Medial meniscus.r": "meniscus.medial.R",
    "Lateral meniscus.r": "meniscus.lateral.R",
    # L3 key ligaments & capsules
    "Anterior cruciate ligament.r": "ligament.anterior_cruciate.R",
    "Posterior cruciate ligament.r": "ligament.posterior_cruciate.R",
    "Superficial part of tibial collateral ligament.r": "ligament.tibial_collateral_superficial.R",
    "Deep part of tibial collateral ligament.r": "ligament.tibial_collateral_deep.R",
    "Fibular collateral ligament.r": "ligament.fibular_collateral.R",
    "Popliteofibular ligament.r": "ligament.popliteofibular.R",
    "Patellar ligament.r": "ligament.patellar.R",
    "Quadriceps tendon.r": "tendon.quadriceps.R",
    "Anterior talofibular ligament.r": "ligament.anterior_talofibular.R",
    "Calcaneofibular ligament.r": "ligament.calcaneofibular.R",
    "Posterior talofibular ligament.r": "ligament.posterior_talofibular.R",
    "Anterior tibiofibular ligament.r": "ligament.anterior_tibiofibular.R",
    "Posterior tibiofibular ligament.r": "ligament.posterior_tibiofibular.R",
    "Tibionavicular ligament.r": "ligament.tibionavicular.R",
    "Tibiocalcaneal ligament.r": "ligament.tibiocalcaneal.R",
    "Posterior tibiotalar ligament.r": "ligament.posterior_tibiotalar.R",
    "Plantar calcaneonavicular ligament.r": "ligament.spring_plantar_calcaneonavicular.R",
    "Articular capsule of hip joint.r": "capsule.hip_joint.R",
    "Articular capsule of knee joint.r": "capsule.knee_joint.R",
    "Descending part of iliofemoral ligament.r": "ligament.iliofemoral_descending.R",
    "Transverse part of iliofemoral ligament.r": "ligament.iliofemoral_transverse.R",
    "Ischiofemoral ligament.r": "ligament.ischiofemoral.R",
    "Pubofemoral ligament.r": "ligament.pubofemoral.R",
    "Ligament of head of femur.r": "ligament.head_of_femur.R",
    # L4a/L4b key muscles
    "Gluteus maximus muscle.r": "muscle.gluteus_maximus.R",
    "Gluteus medius muscle.r": "muscle.gluteus_medius.R",
    "Gluteus minimus muscle.r": "muscle.gluteus_minimus.R",
    "Tensor fasciae latae.r": "muscle.tensor_fasciae_latae.R",
    "Piriformis muscle.r": "muscle.piriformis.R",
    "Obturator internus.r": "muscle.obturator_internus.R",
    "Obturator externus.r": "muscle.obturator_externus.R",
    "Superior gemellus muscle.r": "muscle.superior_gemellus.R",
    "Inferior gemellus muscle.r": "muscle.inferior_gemellus.R",
    "Quadratus femoris muscle.r": "muscle.quadratus_femoris.R",
    "Iliacus muscle.r": "muscle.iliacus.R",
    "Psoas major.r": "muscle.psoas_major.R",
    "Sartorius muscle.r": "muscle.sartorius.R",
    "Rectus femoris muscle.r": "muscle.rectus_femoris.R",
    "Vastus lateralis muscle.r": "muscle.vastus_lateralis.R",
    "Vastus medialis muscle.r": "muscle.vastus_medialis.R",
    "Vastus intermedius muscle.r": "muscle.vastus_intermedius.R",
    "Gracilis muscle.r": "muscle.gracilis.R",
    "Pectineus muscle.r": "muscle.pectineus.R",
    "Adductor longus.r": "muscle.adductor_longus.R",
    "Adductor brevis.r": "muscle.adductor_brevis.R",
    "Adductor magnus.r": "muscle.adductor_magnus.R",
    "Long head of biceps femoris.r": "muscle.biceps_femoris_long_head.R",
    "Short head of biceps femoris.r": "muscle.biceps_femoris_short_head.R",
    "Semitendinosus muscle.r": "muscle.semitendinosus.R",
    "Semimembranosus muscle.r": "muscle.semimembranosus.R",
    "Popliteus muscle.r": "muscle.popliteus.R",
    "Tibialis anterior muscle.r": "muscle.tibialis_anterior.R",
    "Tibialis posterior muscle.r": "muscle.tibialis_posterior.R",
    "Fibularis longus muscle.r": "muscle.fibularis_longus.R",
    "Fibularis brevis muscle.r": "muscle.fibularis_brevis.R",
    "Fibularis tertius muscle.r": "muscle.fibularis_tertius.R",
    "Medial head of gastrocnemius.r": "muscle.gastrocnemius_medial_head.R",
    "Lateral head of gastrocnemius.r": "muscle.gastrocnemius_lateral_head.R",
    "Soleus muscle.r": "muscle.soleus.R",
    "Calcaneal tendon.r": "tendon.calcaneal_achilles.R",
    "Flexor hallucis longus.r": "muscle.flexor_hallucis_longus.R",
    "Flexor digitorum longus.r": "muscle.flexor_digitorum_longus.R",
    "Extensor digitorum longus.r": "muscle.extensor_digitorum_longus.R",
    "Extensor hallucis longus.r": "muscle.extensor_hallucis_longus.R",
    # L5 arteries
    "Femoral artery.r": "artery.femoral.R",
    "Deep femoral artery.r": "artery.deep_femoral.R",
    "Medial circumflex femoral artery.r": "artery.medial_circumflex_femoral.R",
    "Lateral circumflex femoral artery.r": "artery.lateral_circumflex_femoral.R",
    "Descending branch of lateral circumflex femoral artery": "artery.descending_branch_lcfa.R",
    "Descending genicular artery.r": "artery.descending_genicular.R",
    "Popliteal artery.r": "artery.popliteal.R",
    "Anterior tibial artery.r": "artery.anterior_tibial.R",
    "Posterior tibial artery.r": "artery.posterior_tibial.R",
    "Fibular artery.r": "artery.fibular.R",
    "Dorsalis pedis artery.r": "artery.dorsalis_pedis.R",
    "Superior gluteal artery.r": "artery.superior_gluteal.R",
    "Inferior gluteal artery.r": "artery.inferior_gluteal.R",
    # L6 veins
    "Femoral vein.r": "vein.femoral.R",
    "Deep femoral vein.r": "vein.deep_femoral.R",
    "Popliteal vein.r": "vein.popliteal.R",
    "Great saphenous vein.r": "vein.great_saphenous.R",
    "Small saphenous vein.r": "vein.small_saphenous.R",
    # L7 nerves
    "Sciatic nerve.r": "nerve.sciatic.R",
    "Femoral nerve.r": "nerve.femoral.R",
    "Lateral femoral cutaneous nerve.r": "nerve.lateral_femoral_cutaneous.R",
    "Superior gluteal nerve.r": "nerve.superior_gluteal.R",
    "Obturator nerve.r": "nerve.obturator.R",
    "Saphenous nerve.r": "nerve.saphenous.R",
    "Infrapatellar branch of saphenous nerve.r": "nerve.infrapatellar_branch_of_saphenous.R",
    "Tibial nerve.r": "nerve.tibial.R",
    "Common fibular nerve.r": "nerve.common_fibular.R",
    "Superficial fibular nerve.r": "nerve.superficial_fibular.R",
    "Deep fibular nerve.r": "nerve.deep_fibular.R",
    "Sural nerve.r": "nerve.sural.R",
    "Posterior femoral cutaneous nerve.r": "nerve.posterior_femoral_cutaneous.R",
    # L8a fasciae & retinacula
    "Fascia lata.r": "fascia.lata.R",
    "Iliotibial tract.r": "fascia.iliotibial_tract.R",
    "Medial patellar retinaculum.r": "fascia.medial_patellar_retinaculum.R",
    "Lateral patellar retinaculum.r": "fascia.lateral_patellar_retinaculum.R",
    "Crural fascia.r": "fascia.crural.R",
    "Flexor retinaculum of ankle.r": "fascia.flexor_retinaculum_ankle.R",
    "Superior extensor retinaculum of ankle.r": "fascia.superior_extensor_retinaculum_ankle.R",
    "Inferior extensor retinaculum of ankle.r": "fascia.inferior_extensor_retinaculum_ankle.R",
    "Superior fibular retinaculum.r": "fascia.superior_fibular_retinaculum.R",
    "Inferior fibular retinaculum.r": "fascia.inferior_fibular_retinaculum.R",
    "Plantar aponeurosis.r": "fascia.plantar_aponeurosis.R",
}

LOWER_LIMB_SKIN_PATCHES = [
    # Hemipelvis / hip / gluteal (7)
    "Gluteal region.r",
    "Gluteal fold.r",
    "Hip region.r",
    "Inguinal region.r",
    "Hypogastric region.r",
    "Femoral triangle.r",
    "Sacral region.r",
    # Thigh / knee / leg (7)
    "Anterior region of thigh.r",
    "Posterior region of thigh.r",
    "Anterior region of knee.r",
    "Posterior region of knee.r",
    "Popliteal fossa.r",
    "Anterior region of leg.r",
    "Posterior region of leg.r",
    # Ankle (5)
    "Anterior region of ankle.r",
    "Lateral malleolus.r",
    "Medial malleolus.r",
    "Lateral retromalleolar region.r",
    "Medial retromalleolar region.r",
    # Foot & toes (13)
    "Dorsum of foot.r",
    "Heel region.r",
    "Lateral border of foot.r",
    "Medial border of foot.r",
    "Metatarsal region.r",
    "Sole.r",
    "Hallucial eminence.r",
    "Medial part of longitudinal arch of foot.r",
    "Lateral part of longitudinal arch of foot.r",
    "Proximal transverse arch of foot.r",
    "Distal transverse arch of foot.r",
    "Dorsal surfaces of digits of foot.r",
    "Plantar surfaces of digits of foot.r",
]


def _slug(s):
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9]+", "_", s)
    return s.strip("_")


def _hex_to_rgba(hex_str, alpha=1.0):
    h = hex_str.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (lin(r), lin(g), lin(b), alpha)


def _unpack_delta(text, width):
    steps = np.frombuffer(zlib.decompress(base64.b64decode(text)), "<i4").reshape(-1, width)
    return np.cumsum(steps, axis=0)


def make_atlas_id(za_name, layer, force_side=None):
    if za_name in CANONICAL_IDS:
        return CANONICAL_IDS[za_name]
    side = force_side or "R"
    base = za_name
    if za_name.endswith(".r"):
        base = za_name[:-2]
    elif za_name.endswith(".l"):
        base = za_name[:-2]
        side = "L"
    elif za_name.startswith("Right "):
        base = za_name[6:]
    elif layer == "L1_contexto":
        side = "M"

    nl = base.lower()
    if layer in ("L1", "L1_contexto"):
        prefix = "cartilage" if ("cartilage" in nl or "disc" in nl or "symphysis" in nl) else "bone"
        if prefix == "bone":
            base = re.sub(r"\s+bone$", "", base, flags=re.I)
    elif layer == "L2":
        if "labrum" in nl:
            prefix = "labrum"
        elif "meniscus" in nl:
            prefix = "meniscus"
        else:
            prefix = "cartilage"
    elif layer == "L3":
        if "capsule" in nl:
            prefix = "capsule"
        elif "bursa" in nl:
            prefix = "bursa"
        elif "sheath" in nl:
            prefix = "sheath"
        elif "tendon" in nl:
            prefix = "tendon"
        else:
            prefix = "ligament"
    elif layer in ("L4a", "L4b"):
        prefix = "tendon" if "calcaneal tendon" in nl else "muscle"
        base = re.sub(r"\s+muscles?$", "", base, flags=re.I)
    elif layer == "L5":
        prefix = "artery"
    elif layer == "L6":
        prefix = "vein"
    elif layer == "L7":
        prefix = "nerve"
    elif layer == "L8a":
        prefix = "fascia"
    elif layer == "L8b":
        prefix = "nail" if "nail" in nl else "skin"
    else:
        prefix = "part"
    return f"{prefix}.{_slug(base)}.{side}"


def make_mesh_from_flat_cm(name, shape, mirror=True):
    """Creates mesh from live-anatomy-atlas flat vertices (cm) & flat triangles, mirrored L->R."""
    flat = shape["vertices"]
    corners = shape["triangles"]
    pts = [(flat[i] / 100.0, flat[i + 1] / 100.0, flat[i + 2] / 100.0) for i in range(0, len(flat), 3)]
    tris = [(corners[i], corners[i + 1], corners[i + 2]) for i in range(0, len(corners), 3)]
    if mirror:
        pts = [(-x, y, z) for x, y, z in pts]
        tris = [(a, c, b) for a, b, c in tris]
    me = bpy.data.meshes.new(name + "_mesh")
    me.from_pydata(pts, [], tris)
    me.shade_smooth()
    if hasattr(me, "set_sharp_from_angle"):
        me.set_sharp_from_angle(angle=math.radians(55))
    return me


def assign_muscle_materials_from_source(me, src_obj, netter_mats):
    orig_mats = list(src_obj.data.materials) if hasattr(src_obj.data, "materials") else []
    is_tendon_slot = [bool(m and "tendon" in m.name.lower()) for m in orig_mats]
    if any(is_tendon_slot):
        poly_is_tendon = [
            is_tendon_slot[p.material_index] if p.material_index < len(is_tendon_slot) else False
            for p in me.polygons
        ]
        me.materials.clear()
        me.materials.append(netter_mats["Netter_Muscle_Belly"])
        me.materials.append(netter_mats["Netter_Tendon"])
        for p, is_t in zip(me.polygons, poly_is_tendon):
            p.material_index = 1 if is_t else 0
    else:
        me.materials.clear()
        me.materials.append(netter_mats["Netter_Muscle_Belly"])


def make_mesh_from_limbs(base_name, shape, unit, atlas_id, netter_mats, fallback_mat):
    pts = _unpack_delta(shape["vertices"], 3) * unit / 100.0
    tris = _unpack_delta(shape["triangles"], 1).reshape(-1, 3)
    pts[:, 0] = -pts[:, 0]
    tris = tris[:, [0, 2, 1]]
    me = bpy.data.meshes.new(atlas_id + "_mesh")
    me.from_pydata(pts.tolist(), [], tris.tolist())
    if "tendonFrom" in shape:
        me.materials.append(netter_mats["Netter_Muscle_Belly"])
        me.materials.append(netter_mats["Netter_Tendon"])
        tfrom = shape["tendonFrom"]
        for i, poly in enumerate(me.polygons):
            poly.material_index = 1 if i >= tfrom else 0
    else:
        me.materials.append(netter_mats[fallback_mat])
    me.shade_smooth()
    return bpy.data.objects.new(atlas_id, me)


def merge_hand_muscle_into_obj(obj, shape, netter_mats):
    """Appends missing foot lumbricals (2nd-4th) in cm, mirrored L->R, with tendon split."""
    if len(obj.data.materials) < 2:
        has_tendon = any(m and "Tendon" in m.name for m in obj.data.materials)
        if not has_tendon:
            obj.data.materials.append(netter_mats["Netter_Tendon"])
    muscle_idx = next((i for i, m in enumerate(obj.data.materials) if m and "Muscle_Belly" in m.name), 0)
    tendon_idx = next((i for i, m in enumerate(obj.data.materials) if m and "Tendon" in m.name), 1)
    flat = shape["vertices"]
    corners = shape["triangles"]
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    verts = [bm.verts.new((-flat[i] / 100.0, flat[i + 1] / 100.0, flat[i + 2] / 100.0)) for i in range(0, len(flat), 3)]
    tfrom = shape.get("tendonFrom", 10**9)
    for i in range(0, len(corners), 3):
        c0, c1, c2 = corners[i], corners[i + 2], corners[i + 1]
        try:
            f = bm.faces.new((verts[c0], verts[c1], verts[c2]))
            f.material_index = tendon_idx if (i // 3) >= tfrom else muscle_idx
            f.smooth = True
        except ValueError:
            pass
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def is_watertight(mesh):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    ok = all(e.is_manifold and len(e.link_faces) == 2 for e in bm.edges) if bm.edges else False
    bm.free()
    return ok


def seal_bone_mesh(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    open_edges = [e for e in bm.edges if len(e.link_faces) == 1]
    if open_edges:
        bmesh.ops.holes_fill(bm, edges=open_edges, sides=24)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.normal_update()
        bm.to_mesh(obj.data)
        obj.data.update()
    bm.free()


def build_femoral_head_cartilage(fem_obj, acet_center, head_center, netter_mat):
    """Smooth hyaline cartilage cap reconstructed on the right femoral head facing acetabulum."""
    pts_w = [fem_obj.matrix_world @ v.co for v in fem_obj.data.vertices]
    max_z = max(p.z for p in pts_w)
    to_acet = (acet_center - head_center).normalized()

    bm = bmesh.new()
    bm.from_mesh(fem_obj.data)
    bm.transform(fem_obj.matrix_world)
    bm.normal_update()
    del_faces = [f for f in bm.faces if f.calc_center_median().z < max_z - 0.080]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")

    tmp_me = bpy.data.meshes.new("_tmp_fem_prox")
    bm.to_mesh(tmp_me)
    bm.free()
    tmp_obj = bpy.data.objects.new("_tmp_fem_prox", tmp_me)
    bpy.context.scene.collection.objects.link(tmp_obj)
    sub = tmp_obj.modifiers.new("Sub", "SUBSURF")
    sub.levels = 2
    sub.render_levels = 2
    deps = bpy.context.evaluated_depsgraph_get()
    hi_me = bpy.data.meshes.new_from_object(tmp_obj.evaluated_get(deps))
    bpy.data.objects.remove(tmp_obj, do_unlink=True)
    bpy.data.meshes.remove(tmp_me)

    bm = bmesh.new()
    bm.from_mesh(hi_me)
    bpy.data.meshes.remove(hi_me)
    bm.normal_update()
    plane_co = head_center - to_acet * 0.0055
    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=plane_co,
        plane_no=to_acet,
        clear_inner=True,
        clear_outer=False,
    )
    del_faces = [f for f in bm.faces if (f.calc_center_median() - head_center).length > 0.029]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")
    if len(bm.faces) < 20:
        bm.free()
        return None

    visited, islands = set(), []
    for f in bm.faces:
        if f in visited:
            continue
        comp, stack = [], [f]
        visited.add(f)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.edges:
                for lf in e.link_faces:
                    if lf not in visited:
                        visited.add(lf)
                        stack.append(lf)
        islands.append(comp)
    largest = max(islands, key=len)
    if len(islands) > 1:
        keep = set(largest)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in keep], context="FACES")

    bverts = [v for v in bm.verts if v.is_boundary]
    for _ in range(5):
        bmesh.ops.smooth_vert(bm, verts=bverts, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * 0.0007
    bm.normal_update()

    me = bpy.data.meshes.new("cartilage.femoral_head.R_mesh")
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.materials.append(netter_mat)

    obj = bpy.data.objects.new("cartilage.femoral_head.R", me)
    mod = obj.modifiers.new("Solidify", "SOLIDIFY")
    mod.thickness = 0.0010
    mod.offset = 1.0
    bpy.context.scene.collection.objects.link(obj)
    deps = bpy.context.evaluated_depsgraph_get()
    baked = bpy.data.meshes.new_from_object(obj.evaluated_get(deps))
    baked.materials.clear()
    baked.materials.append(netter_mat)
    baked.shade_smooth()
    obj.modifiers.clear()
    obj.data = baked
    bpy.context.scene.collection.objects.unlink(obj)
    return obj


def _orient_patch_outward_majority(bm, bone_bvh):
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


def build_skin_envelope(patch_names, depsgraph, netter_skin_mat, bone_objs):
    """Welds Z-Anatomy `9: Regions of human body` lower limb + hemipelvis patches (whole-patch orientation, no Subsurf)."""
    b_bm = bmesh.new()
    for bo in bone_objs:
        if bo and bo.type == "MESH" and len(bo.data.polygons) > 0:
            b_bm.from_mesh(bo.data)
    b_verts = [v.co.copy() for v in b_bm.verts]
    b_polys = [[v.index for v in f.verts] for f in b_bm.faces]
    b_bm.free()
    bone_bvh = BVHTree.FromPolygons(b_verts, b_polys) if b_polys else None

    bm = bmesh.new()
    used = []
    missing_patches = []
    flipped_patches = 0
    for pn in patch_names:
        so = bpy.data.objects.get(pn)
        if not so or so.type != "MESH":
            missing_patches.append(pn)
            continue
        ev = so.evaluated_get(depsgraph)
        tme = bpy.data.meshes.new_from_object(ev)
        tme.transform(so.matrix_world)
        pbm = bmesh.new()
        pbm.from_mesh(tme)
        bpy.data.meshes.remove(tme)
        if _orient_patch_outward_majority(pbm, bone_bvh):
            flipped_patches += 1
        tmp_me = bpy.data.meshes.new("_tmp_patch")
        pbm.to_mesh(tmp_me)
        pbm.free()
        bm.from_mesh(tmp_me)
        bpy.data.meshes.remove(tmp_me)
        used.append(pn)

    if len(bm.verts) < 50:
        bm.free()
        return None, used, missing_patches

    # Clip stray vertices crossing past midline (Right side X <= 0.015 m)
    stray = [v for v in bm.verts if v.co.x > 0.015]
    if stray:
        bmesh.ops.delete(bm, geom=stray, context="VERTS")

    # Weld touching patch borders cleanly (NO holes_fill, NO global recalc_face_normals, NO Subsurf)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0012)

    interior = [v for v in bm.verts if not v.is_boundary]
    for _ in range(2):
        bmesh.ops.smooth_vert(bm, verts=interior, factor=0.30, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    for f in bm.faces:
        f.material_index = 0
    bm.normal_update()
    print(f"  Skin envelope: {len(used)} patches joined ({flipped_patches} whole-patch flips), {len(bm.verts)} verts, {len(bm.faces)} faces")

    me = bpy.data.meshes.new("skin.lower_limb_pelvis.R_mesh")
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.materials.clear()
    me.materials.append(netter_skin_mat)

    obj = bpy.data.objects.new("skin.lower_limb_pelvis.R", me)
    return obj, used, missing_patches


def classify_lower_limb_object(obj):
    """Returns (layer, default_mat_name) or (None, None) if excluded."""
    name = obj.name
    if name.endswith((".l", ".j", ".i", ".ol", ".or", ".il", ".ir", ".el", ".er")):
        return None, None
    if name.startswith("Left "):
        return None, None
    nl = name.lower()
    if any(b in nl for b in ("humerus", "radius", "ulna", "clavicle", "scapula", "carpal", "metacarpal", "hand", "brachial", "axillary", "cubital", "deltoid muscle", "deltoid fascia", "subdeltoid", "penis", "prostate", "testis", "bladder", "urethra", "epididymis", "seminal", "ductus deferens", "ejaculatory")):
        return None, None

    sys_cols = {c.name for c in obj.users_collection}
    if "6: Lymphoid organs" in sys_cols or "8: Visceral systems" in sys_cols:
        return None, None
    if "9: Regions of human body" in sys_cols:
        if "nail plate" in nl:
            return "L8b", "Netter_Nail"
        return None, None
    if "1: Skeletal system" in sys_cols:
        return "L1", "Netter_Bone_Cortical"
    if "3: Joints" in sys_cols:
        if "labrum" in nl or "meniscus" in nl:
            return "L2", "Netter_Labrum_Fibrocartilage"
        if "articular disc" in nl:
            return "L2", "Netter_Cartilage_Hyaline"
        if "capsule" in nl:
            return "L3", "Netter_Capsule"
        if "bursa" in nl or "fat pad" in nl:
            return "L3", "Netter_Bursa"
        return "L3", "Netter_Ligament"
    if "4: Muscular system" in sys_cols:
        if "tensor fasciae latae" in nl:
            return "L4a", "Netter_Muscle_Belly"
        if any(k in nl for k in ("fascia", "retinaculum", "aponeurosis", "septum", "iliotibial tract", "iliopectineal arch")):
            return "L8a", "Netter_Fascia"
        if "bursa" in nl:
            return "L3", "Netter_Bursa"
        if "sheath" in nl:
            return "L3", "Netter_Bursa"
        if "ligament" in nl:
            return "L3", "Netter_Ligament"
        if "calcaneal tendon" in nl or "tendon of extensor digitorum longus" in nl:
            return "L4a", "Netter_Tendon"
        if any(k in nl for k in SUPERFICIAL_MUSCLES_SUBSTR):
            return "L4a", "Netter_Muscle_Belly"
        return "L4b", "Netter_Muscle_Belly"
    if "5: Cardiovascular system" in sys_cols:
        if any(k in nl for k in ("vein", "venous", "vena")):
            return "L6", "Netter_Vein"
        return "L5", "Netter_Artery"
    if "7: Nervous system & Sense organs" in sys_cols:
        return "L7", "Netter_Nerve"
    return None, None


def compute_bvh_vertex_ao(objs, ray_count=16, max_dist=0.055):
    """Fast self-occlusion Vertex AO (`only_local=True`) baked into CORNER BYTE_COLOR attr 'Color'."""
    dirs = []
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(ray_count):
        z = (i + 0.5) / ray_count
        r = math.sqrt(max(0.0, 1.0 - z * z))
        theta = golden * i
        dirs.append(Vector((math.cos(theta) * r, math.sin(theta) * r, z)).normalized())

    for obj in objs:
        if obj.type != "MESH" or not obj.data or len(obj.data.vertices) == 0:
            continue
        me = obj.data
        layer = obj.get("layer", "")
        dist = max_dist
        if layer in ("L5", "L6", "L7"):
            dist = 0.022
        elif layer == "L8b":
            dist = 0.080
        elif layer in ("L3", "L8a"):
            dist = 0.032

        verts = [v.co for v in me.vertices]
        polys = [p.vertices[:] for p in me.polygons]
        if not polys:
            continue

        bvh = BVHTree.FromPolygons(verts, polys, epsilon=1e-5)
        n_verts = len(me.vertices)
        vert_ao = np.ones(n_verts, dtype=np.float32)

        for vi, v in enumerate(me.vertices):
            p = v.co
            n = v.normal
            if n.length < 1e-6:
                continue
            n = n.normalized()
            ref = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.9 else Vector((1.0, 0.0, 0.0))
            t = ref.cross(n).normalized()
            b = n.cross(t).normalized()
            origin = p + n * 0.0006
            hits = 0.0
            for d in dirs:
                wd = t * d.x + b * d.y + n * d.z
                loc, _norm, _idx, hdist = bvh.ray_cast(origin, wd, dist)
                if loc is not None and hdist is not None:
                    hits += 1.0 - (hdist / dist) * 0.55
            occ = min(1.0, hits / ray_count)
            vert_ao[vi] = 1.0 - occ * 0.85

        ca = me.color_attributes.get("Color")
        if ca is None:
            ca = me.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")
        me.color_attributes.active_color = ca
        me.color_attributes.render_color_index = list(me.color_attributes).index(ca)

        ao_r = 0.46 + 0.54 * vert_ao
        ao_g = 0.42 + 0.58 * vert_ao
        ao_b = 0.36 + 0.64 * vert_ao

        loop_vids = np.empty(len(me.loops), dtype=np.int32)
        me.loops.foreach_get("vertex_index", loop_vids)
        rgba = np.empty((len(me.loops), 4), dtype=np.float32)
        rgba[:, 0] = ao_r[loop_vids]
        rgba[:, 1] = ao_g[loop_vids]
        rgba[:, 2] = ao_b[loop_vids]
        rgba[:, 3] = 1.0
        ca.data.foreach_set("color", rgba.ravel())
        me.update()


def export_split_layer_glbs(out_dir):
    """Exports 11 separate GLB files with glTF-safe Principled BSDF materials + Vertex AO (`COLOR_0`)."""
    os.makedirs(out_dir, exist_ok=True)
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

    saved_mats = {}
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        saved_mats[obj.name] = list(obj.data.materials)
        for i, m in enumerate(obj.data.materials):
            if m and m.name in gltf_mats:
                obj.data.materials[i] = gltf_mats[m.name]

    all_export_meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.get("layer") in GLB_FILENAMES]
    print(f"Baking BVH self-occlusion Vertex AO for {len(all_export_meshes)} meshes...")
    compute_bvh_vertex_ao(all_export_meshes, ray_count=16, max_dist=0.055)

    layer_stats = {}
    raw_dir = "/tmp/ooa_raw_glbs_lower"
    os.makedirs(raw_dir, exist_ok=True)

    for layer_code, filename in GLB_FILENAMES.items():
        col = bpy.data.collections.get(LAYER_COLS[layer_code])
        if not col:
            continue
        meshes = [o for o in col.all_objects if o.type == "MESH"]
        if not meshes:
            continue

        bpy.ops.object.select_all(action="DESELECT")
        dec_mods = []
        tri_total = 0
        for obj in meshes:
            npoly = len(obj.data.polygons)
            if layer_code == "L8b" and npoly > 18000:
                mod = obj.modifiers.new("__web_dec", "DECIMATE")
                mod.ratio = max(0.32, 14000.0 / npoly)
                dec_mods.append((obj, mod))
            elif layer_code in ("L4a", "L4b") and npoly > 3500:
                mod = obj.modifiers.new("__web_dec", "DECIMATE")
                mod.ratio = max(0.38, 2200.0 / npoly)
                dec_mods.append((obj, mod))
            elif layer_code == "L1" and npoly > 7000:
                mod = obj.modifiers.new("__web_dec", "DECIMATE")
                mod.ratio = max(0.45, 5000.0 / npoly)
                dec_mods.append((obj, mod))
            elif layer_code in ("L5", "L6", "L7") and npoly > 2500:
                mod = obj.modifiers.new("__web_dec", "DECIMATE")
                mod.ratio = max(0.45, 1600.0 / npoly)
                dec_mods.append((obj, mod))
            obj.select_set(True)
            tri_total += npoly

        raw_glb = os.path.join(raw_dir, filename)
        out_glb = os.path.join(out_dir, filename)
        bpy.ops.export_scene.gltf(
            filepath=raw_glb,
            export_format="GLB",
            use_selection=True,
            export_apply=True,
            export_extras=True,
            export_yup=True,
            export_normals=True,
            export_vertex_color="ACTIVE",
            export_materials="EXPORT",
            export_draco_mesh_compression_enable=False,
        )

        for obj, mod in dec_mods:
            obj.modifiers.remove(mod)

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
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            print(f"WARN gltf-transform failed for {filename}: {res.stderr[:300]}")
            shutil.copy2(raw_glb, out_glb)

        raw_kb = os.path.getsize(raw_glb) / 1024.0
        opt_kb = os.path.getsize(out_glb) / 1024.0
        layer_stats[layer_code] = {
            "file": filename,
            "mesh_count": len(meshes),
            "source_polys": tri_total,
            "raw_kb": round(raw_kb, 1),
            "meshopt_kb": round(opt_kb, 1),
        }
        print(f"  [{layer_code}] {filename}: {len(meshes)} meshes | raw={raw_kb:.1f} KB -> meshopt={opt_kb:.1f} KB")

    for oname, mats in saved_mats.items():
        obj = bpy.data.objects.get(oname)
        if obj and obj.data:
            for i, m in enumerate(mats):
                obj.data.materials[i] = m
    for gmat in gltf_mats.values():
        bpy.data.materials.remove(gmat)

    shutil.rmtree(raw_dir, ignore_errors=True)
    return layer_stats


def mesh_stats(obj):
    pts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    if not pts:
        return {"verts": 0, "faces": 0, "watertight": False, "bbox_mm": {"min": [0, 0, 0], "max": [0, 0, 0]}, "center_mm": [0, 0, 0]}
    xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
    return {
        "verts": len(obj.data.vertices),
        "faces": len(obj.data.polygons),
        "watertight": is_watertight(obj.data),
        "bbox_mm": {
            "min": [round(min(xs) * 1000, 2), round(min(ys) * 1000, 2), round(min(zs) * 1000, 2)],
            "max": [round(max(xs) * 1000, 2), round(max(ys) * 1000, 2), round(max(zs) * 1000, 2)],
        },
        "center_mm": [
            round(((min(xs) + max(xs)) * 0.5) * 1000, 2),
            round(((min(ys) + max(ys)) * 0.5) * 1000, 2),
            round(((min(zs) + max(zs)) * 0.5) * 1000, 2),
        ],
    }


def main():
    os.makedirs(OUT_BLEND_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(OUT_REPORT), exist_ok=True)

    print("Loading Z-Anatomy Startup.blend...")
    bpy.ops.wm.open_mainfile(filepath=STARTUP_BLEND)

    print("Appending materials library...")
    with bpy.data.libraries.load(NETTER_BLEND, link=False) as (src, dst):
        dst.materials = [m for m in src.materials if m.startswith("Netter_")]
        dst.collections = [c for c in ("Studio_Netter_Light", "Studio_Reels_Dark") if c in src.collections]
    netter_mats = {m.name: m for m in dst.materials if m}
    studio_cols = [c for c in dst.collections if c]

    # Run Live Anatomy Atlas knee extensor reconstruction FIRST (before extracting quadriceps / thigh.json!)
    print("Running Live Anatomy Atlas patellar_ligament + quadriceps_tendon reconstruction...")
    if LAA_SCRIPTS not in sys.path:
        sys.path.insert(0, LAA_SCRIPTS)
    import patellar_ligament
    import quadriceps_tendon

    depsgraph = bpy.context.evaluated_depsgraph_get()
    pat_objs = patellar_ligament.build_ligaments(depsgraph)
    patellar_ligament.trim_quadriceps()
    quad_objs = quadriceps_tendon.separate_tendons()
    print(f"  Built patellar ligaments: {[o.name for o in pat_objs]} | quadriceps tendons: {[o.name for o in quad_objs]}")

    # Optional safe rebuild of Deep infrapatellar & Subcutaneous trochanteric bursae
    rebuilt_bursae = {}
    try:
        import bursae_and_sheaths
        depsgraph = bpy.context.evaluated_depsgraph_get()
        for bname in ("Deep infrapatellar bursa", "Subcutaneous trochanteric bursa"):
            if bname in bursae_and_sheaths.REBUILT:
                spec = bursae_and_sheaths.REBUILT[bname]
                left_mesh = bursae_and_sheaths._lens(
                    bname,
                    lambda n: bursae_and_sheaths._tree(n, depsgraph),
                    **spec,
                )
                right_mesh = bursae_and_sheaths._mirror(left_mesh)
                robj = bpy.data.objects.new(f"{bname} (rebuilt).r", right_mesh)
                bpy.context.scene.collection.objects.link(robj)
                rebuilt_bursae[f"{bname}.r"] = robj
                bpy.data.meshes.remove(left_mesh)
        print(f"  Rebuilt bursae: {list(rebuilt_bursae.keys())}")
    except Exception as exc:
        print(f"  WARN optional bursae rebuild skipped (using Z-Anatomy originals): {exc}")

    depsgraph = bpy.context.evaluated_depsgraph_get()

    # Load Live Anatomy Atlas JSON correction files
    with open(os.path.join(LAA_SCRIPTS, "thigh.json"), "r", encoding="utf-8") as f:
        thigh_data = json.load(f)
    thigh_shapes = thigh_data["shapes"]
    thigh_unit = thigh_data["unit"]

    with open(os.path.join(LAA_SCRIPTS, "limbs.json"), "r", encoding="utf-8") as f:
        limbs_data = json.load(f)
    limbs_shapes = limbs_data["shapes"]
    limbs_unit = limbs_data["unit"]

    with open(os.path.join(LAA_SCRIPTS, "ankle.json"), "r", encoding="utf-8") as f:
        ankle_shapes = json.load(f)

    with open(os.path.join(LAA_SCRIPTS, "hand_and_foot_muscles.json"), "r", encoding="utf-8") as f:
        hfm_shapes = json.load(f)

    # Collect target object map: za_name -> (atlas_id, layer, mat_name)
    targets = {}
    for za_name, aid, layer, mat_name in EXTRA_PELVIS_WHITELIST:
        targets[za_name] = (aid or make_atlas_id(za_name, layer), layer, mat_name)

    # Add reconstructed Patellar ligament.r & Quadriceps tendon.r
    targets["Patellar ligament.r"] = ("ligament.patellar.R", "L3", "Netter_Ligament")
    targets["Quadriceps tendon.r"] = ("tendon.quadriceps.R", "L3", "Netter_Tendon")

    # Add new Descending genicular artery.r from thigh.json
    targets["Descending genicular artery.r"] = ("artery.descending_genicular.R", "L5", "Netter_Artery")

    # Pull everything inside Right lower limb & Right foot collections
    for cname in ("Right lower limb", "Right foot"):
        col = bpy.data.collections.get(cname)
        if not col:
            continue
        for o in col.all_objects:
            if o.type not in ("MESH", "CURVE"):
                continue
            if o.name in targets:
                continue
            layer, mat_name = classify_lower_limb_object(o)
            if layer is None:
                continue
            targets[o.name] = (make_atlas_id(o.name, layer, force_side="R"), layer, mat_name)

    # Scan whole scene for right-sided lumbosacral/lumbar/sacral plexus & gluteal/femoral/tibial/fibular nerves/vessels
    for o in bpy.data.objects:
        if o.type not in ("MESH", "CURVE") or o.name in targets:
            continue
        if o.name.endswith((".l", ".j", ".i", ".ol", ".or", ".il", ".ir", ".el", ".er")) or o.name.startswith("Left "):
            continue
        nl = o.name.lower()
        if any(bad in nl for bad in (
            "viscer", "phrenic", "coeliac", "celiac", "renal", "mesenteric", "hypogastric",
            "enteric", "rectal", "uterovaginal", "prostatic", "ovarian", "testicular", "vaginal",
            "uterine", "vesical", "brachial", "cranial", "optic", "cardiac", "pulmonary", "hepatic",
            "splenic", "gastric", "carotid", "jugular", "subclavian", "axillary", "radial", "ulnar",
            "thoracic", "facial", "cervical", "intercostal",
        )):
            continue
        sys_cols = {c.name for c in o.users_collection}
        if "7: Nervous system & Sense organs" in sys_cols:
            if any(w in nl for w in (
                "lumbosacral", "lumbar plexus", "sacral plexus", "sciatic", "inferior gluteal",
                "superior gluteal", "femoral nerve", "obturator nerve", "pudendal nerve",
                "posterior femoral cutaneous", "lateral femoral cutaneous", "nerve to piriformis",
                "nerve to quadratus femoris", "nerve to obturator internus", "tibial nerve",
                "common fibular", "superficial fibular", "deep fibular", "sural nerve", "saphenous nerve",
            )):
                targets[o.name] = (make_atlas_id(o.name, "L7", force_side="R"), "L7", "Netter_Nerve")
        elif "5: Cardiovascular system" in sys_cols:
            if any(w in nl for w in (
                "common iliac", "external iliac", "internal iliac", "superior gluteal",
                "inferior gluteal", "circumflex femoral", "deep femoral", "popliteal",
                "anterior tibial", "posterior tibial", "fibular artery", "fibular veins",
                "great saphenous", "small saphenous", "genicular", "patellar anastomosis",
            )):
                layer = "L6" if any(k in nl for k in ("vein", "venous")) else "L5"
                mat_name = "Netter_Vein" if layer == "L6" else "Netter_Artery"
                targets[o.name] = (make_atlas_id(o.name, layer, force_side="R"), layer, mat_name)

    extracted = []
    missing = []
    fixes_applied = ["patellar_ligament:build_ligaments", "quadriceps_tendon:separate_tendons"]
    if rebuilt_bursae:
        fixes_applied.extend([f"bursa_rebuilt:{k}" for k in rebuilt_bursae])

    ankle_layer_map = {
        "Superior fibular retinaculum": ("L8a", "Netter_Fascia"),
        "Inferior fibular retinaculum": ("L8a", "Netter_Fascia"),
        "Inferior extensor retinaculum of ankle": ("L8a", "Netter_Fascia"),
        "Tendon sheaths of toes": ("L3", "Netter_Bursa"),
        "Sural nerve": ("L7", "Netter_Nerve"),
        "Small saphenous vein": ("L6", "Netter_Vein"),
    }

    for za_name, (atlas_id, layer, mat_name) in sorted(targets.items()):
        base_name = za_name[:-2] if za_name.endswith(".r") else za_name
        src_obj = rebuilt_bursae.get(za_name) or bpy.data.objects.get(za_name)

        # Priority 1: ankle.json (replaces retinacula, sural nerve, small saphenous vein)
        if base_name in ankle_shapes and base_name in ankle_layer_map:
            a_layer, a_mat = ankle_layer_map[base_name]
            me = make_mesh_from_flat_cm(atlas_id, ankle_shapes[base_name], mirror=True)
            me.materials.append(netter_mats[a_mat])
            new_obj = bpy.data.objects.new(atlas_id, me)
            layer = a_layer
            source_tag = "z_anatomy+live_anatomy_atlas_ankle"
            fixes_applied.append(f"ankle:{za_name}")
        # Priority 2: thigh.json (32 hip/thigh/knee fixes + new Descending genicular artery)
        elif base_name in thigh_shapes:
            new_obj = make_mesh_from_limbs(base_name, thigh_shapes[base_name], thigh_unit, atlas_id, netter_mats, mat_name)
            source_tag = "z_anatomy+live_anatomy_atlas_thigh"
            fixes_applied.append(f"thigh:{za_name}")
        # Priority 3: limbs.json (8 lower-limb fixes)
        elif base_name in limbs_shapes:
            new_obj = make_mesh_from_limbs(base_name, limbs_shapes[base_name], limbs_unit, atlas_id, netter_mats, mat_name)
            source_tag = "z_anatomy+live_anatomy_atlas_limbs"
            fixes_applied.append(f"limbs:{za_name}")
        # Normal extraction from Z-Anatomy (or reconstructed patellar/quadriceps/bursae)
        elif src_obj is not None:
            if src_obj.type == "CURVE":
                old_res = src_obj.data.resolution_u
                old_bev = src_obj.data.bevel_resolution
                src_obj.data.resolution_u = max(4, min(old_res, 6))
                src_obj.data.bevel_resolution = max(2, min(old_bev, 3))
                ev = src_obj.evaluated_get(depsgraph)
                me = bpy.data.meshes.new_from_object(ev)
                src_obj.data.resolution_u = old_res
                src_obj.data.bevel_resolution = old_bev
            else:
                ev = src_obj.evaluated_get(depsgraph)
                me = bpy.data.meshes.new_from_object(ev)

            me.transform(src_obj.matrix_world)
            me.name = atlas_id + "_mesh"
            me.shade_smooth()
            if layer in ("L4a", "L4b") and "calcaneal tendon" not in za_name.lower() and "tendon of extensor digitorum longus" not in za_name.lower():
                assign_muscle_materials_from_source(me, src_obj, netter_mats)
            else:
                me.materials.clear()
                me.materials.append(netter_mats[mat_name])
            new_obj = bpy.data.objects.new(atlas_id, me)
            if za_name in ("Patellar ligament.r", "Quadriceps tendon.r"):
                source_tag = "live_anatomy_atlas_knee_reconstruction"
            elif za_name in rebuilt_bursae:
                source_tag = "live_anatomy_atlas_bursae"
            else:
                source_tag = "z_anatomy_cc_by_sa_4"
        else:
            missing.append(za_name)
            continue

        new_obj["atlas_id"] = atlas_id
        new_obj["za_name"] = za_name
        new_obj["layer"] = layer
        new_obj["side"] = "M" if atlas_id.endswith(".M") else ("L" if atlas_id.endswith(".L") else "R")
        new_obj["source"] = source_tag
        extracted.append(new_obj)

    # Ensure new ankle.json objects that weren't in Z-Anatomy get added (Tendon sheaths of toes, etc.)
    present_za_bases = {(o["za_name"][:-2] if o["za_name"].endswith(".r") else o["za_name"]) for o in extracted}
    for base_name, (a_layer, a_mat) in ankle_layer_map.items():
        if base_name in ankle_shapes and base_name not in present_za_bases:
            aid = make_atlas_id(f"{base_name}.r", a_layer, force_side="R")
            me = make_mesh_from_flat_cm(aid, ankle_shapes[base_name], mirror=True)
            me.materials.append(netter_mats[a_mat])
            obj = bpy.data.objects.new(aid, me)
            obj["atlas_id"] = aid
            obj["za_name"] = f"{base_name}.r"
            obj["layer"] = a_layer
            obj["side"] = "R"
            obj["source"] = "live_anatomy_atlas_ankle"
            extracted.append(obj)
            fixes_applied.append(f"ankle_new:{base_name}")

    # Merge missing foot lumbricals (2nd-4th) from hand_and_foot_muscles.json into Lumbrical muscles of foot.r
    lumb_obj = next((o for o in extracted if "lumbrical_muscles_of_foot" in o["atlas_id"]), None)
    if lumb_obj is not None:
        for hname, hshape in hfm_shapes.items():
            if hshape.get("part") == "Lumbrical muscles of foot":
                merge_hand_muscle_into_obj(lumb_obj, hshape, netter_mats)
                fixes_applied.append(f"hfm:{hname}")

    # Add Nail plate (foot).r to L8b
    nail_src = bpy.data.objects.get("Nail plate (foot).r")
    if nail_src and nail_src.type == "MESH":
        me = bpy.data.meshes.new_from_object(nail_src.evaluated_get(depsgraph))
        me.transform(nail_src.matrix_world)
        me.name = "nail.foot.R_mesh"
        me.shade_smooth()
        me.materials.clear()
        me.materials.append(netter_mats["Netter_Nail"])
        nail_obj = bpy.data.objects.new("nail.foot.R", me)
        nail_obj["atlas_id"] = "nail.foot.R"
        nail_obj["za_name"] = "Nail plate (foot).r"
        nail_obj["layer"] = "L8b"
        nail_obj["side"] = "R"
        nail_obj["source"] = "z_anatomy_cc_by_sa_4"
        extracted.append(nail_obj)

    # Build L8b welded right lower-limb + hemipelvis skin envelope
    print("Welding L8b skin envelope from Z-Anatomy 9: Regions of human body...")
    bone_refs = [o for o in extracted if o.get("layer") in ("L1", "L1_contexto")]
    skin_obj, skin_used, skin_missing = build_skin_envelope(LOWER_LIMB_SKIN_PATCHES, depsgraph, netter_mats["Netter_Skin"], bone_refs)
    if skin_obj:
        skin_obj["atlas_id"] = "skin.lower_limb_pelvis.R"
        skin_obj["za_name"] = "Right lower limb + hemipelvis skin envelope (welded)"
        skin_obj["layer"] = "L8b"
        skin_obj["side"] = "R"
        skin_obj["source"] = "z_anatomy_regions_welded"
        extracted.append(skin_obj)
        print(f"  Built skin.lower_limb_pelvis.R ({len(skin_obj.data.vertices)} verts, {len(skin_obj.data.polygons)} polys) from {len(skin_used)} patches. Missing: {skin_missing}")
    else:
        raise RuntimeError(f"Failed to build skin envelope! Missing: {skin_missing}")

    # Deduplicate any duplicate atlas_id collisions cleanly
    by_id = {}
    deduped = []
    for o in extracted:
        aid = o["atlas_id"]
        if aid in by_id:
            print(f"  WARN duplicate atlas_id skipped: {aid} (za={o.get('za_name')})")
            continue
        by_id[aid] = o
        deduped.append(o)
    extracted = deduped

    col_objs = {}
    for code, cname in LAYER_COLS.items():
        col_objs[code] = bpy.data.collections.new(cname)

    for o in extracted:
        col_objs[o["layer"]].objects.link(o)

    print("[T] Computing origin at Right femoral head center...")
    with open(LANDMARKS_JSON, "r", encoding="utf-8") as f:
        lm_raw = json.load(f)["items"]

    def three_to_blender(xyz):
        return Vector((xyz[0], -xyz[2], xyz[1]))

    hip_obj = by_id["bone.hip_bone.R"]
    fem_obj = by_id["bone.femur.R"]
    lab_obj = by_id.get("labrum.acetabular.R")

    acet_lm = next((three_to_blender(x["male"]) for x in lm_raw if x["bone"] == "Hip bone.r" and x["name"] in ("Acetabular fossa", "Acetabulum")), None)
    acet_center = sum((lab_obj.matrix_world @ Vector(c) for c in lab_obj.bound_box), Vector()) / 8.0 if lab_obj else acet_lm

    fem_pts = [fem_obj.matrix_world @ v.co for v in fem_obj.data.vertices]
    max_z = max(p.z for p in fem_pts)
    prox = [p for p in fem_pts if p.z > max_z - 0.052]
    med_x = max(p.x for p in prox)
    head_band = [p for p in prox if p.x > med_x - 0.045]
    origin_world = Vector((
        (min(p.x for p in head_band) + max(p.x for p in head_band)) * 0.5,
        (min(p.y for p in head_band) + max(p.y for p in head_band)) * 0.5,
        (min(p.z for p in head_band) + max(p.z for p in head_band)) * 0.5,
    ))

    print("[T] Building reconstructed femoral head hyaline cartilage cap...")
    fem_cart = build_femoral_head_cartilage(fem_obj, acet_center or (origin_world + Vector((0.02, 0.0, 0.01))), origin_world, netter_mats["Netter_Cartilage_Hyaline"])
    if fem_cart:
        fem_cart["atlas_id"] = "cartilage.femoral_head.R"
        fem_cart["za_name"] = "Articular cartilage of femoral head (reconstructed)"
        fem_cart["layer"] = "L2"
        fem_cart["side"] = "R"
        fem_cart["source"] = "anatomical_reconstruction"
        col_objs["L2"].objects.link(fem_cart)
        extracted.append(fem_cart)
        by_id["cartilage.femoral_head.R"] = fem_cart

    print("[T] Translating all meshes so Right femoral head center = (0,0,0)...")
    shift = -origin_world
    for o in extracted:
        o.data.transform(Matrix.Translation(shift))
        o.data.update()

    print("[T] Sealing L1 bones watertight...")
    for o in col_objs["L1"].all_objects:
        if o.type == "MESH":
            seal_bone_mesh(o)

    print("[T] Building L0 landmarks & surgical spaces...")
    def obj_center(aid):
        o = by_id.get(aid)
        if not o or o.type != "MESH":
            return Vector((0, 0, 0))
        vs = [v.co for v in o.data.vertices]
        if not vs:
            return Vector((0, 0, 0))
        return Vector((
            (min(v.x for v in vs) + max(v.x for v in vs)) * 0.5,
            (min(v.y for v in vs) + max(v.y for v in vs)) * 0.5,
            (min(v.z for v in vs) + max(v.z for v in vs)) * 0.5,
        ))

    def obj_z_extreme(aid, high=True):
        o = by_id.get(aid)
        if not o or o.type != "MESH":
            return Vector((0, 0, 0))
        vs = [v.co for v in o.data.vertices]
        z_target = max(v.z for v in vs) if high else min(v.z for v in vs)
        band = [v for v in vs if abs(v.z - z_target) < 0.018]
        return sum(band, Vector()) / max(1, len(band))

    lm_records = []
    lower_bones_match = ("hip bone", "femur", "patella", "tibia", "fibula", "talus", "calcaneus", "cuboid", "navicular", "cuneiform", "metatarsal", "foot")
    for x in lm_raw:
        bn = x.get("bone") or ""
        bl = bn.lower()
        is_sacrum = bn == "Sacrum"
        is_lower_r = bn.endswith(".r") and any(k in bl for k in lower_bones_match)
        if not (is_sacrum or is_lower_r):
            continue
        pos = three_to_blender(x["male"]) + shift
        bone_short = bn.replace(".r", "").lower()
        side_tag = "M" if is_sacrum else "R"
        lid = f"landmark.{_slug(bone_short)}.{_slug(x['name'])}.{side_tag}"
        emp = bpy.data.objects.new(lid, None)
        emp.empty_display_type = "PLAIN_AXES"
        emp.empty_display_size = 0.007
        emp.location = pos
        emp["atlas_id"] = lid
        emp["bone"] = f"bone.{_slug(bone_short)}.{side_tag}"
        emp["label_en"] = x["name"]
        emp["layer"] = "L0"
        emp["category"] = "bone_landmark"
        emp["side"] = side_tag
        col_objs["L0"].objects.link(emp)
        lm_records.append({
            "atlas_id": lid,
            "bone": emp["bone"],
            "label_en": x["name"],
            "category": "bone_landmark",
            "pos_mm": [round(pos.x * 1000, 2), round(pos.y * 1000, 2), round(pos.z * 1000, 2)],
        })

    # Compute 4 exact joint pivots from real bones
    pivot_hip = Vector((0.0, 0.0, 0.0))
    pivot_knee = (obj_z_extreme("bone.femur.R", high=False) + obj_z_extreme("bone.tibia.R", high=True)) * 0.5
    pivot_ankle = (obj_z_extreme("bone.tibia.R", high=False) + obj_z_extreme("bone.talus.R", high=True)) * 0.5
    pivot_subtalar = (obj_z_extreme("bone.talus.R", high=False) + obj_z_extreme("bone.calcaneus.R", high=True)) * 0.5

    joint_pivots_mm = {
        "hip_center": [round(c * 1000, 2) for c in pivot_hip],
        "knee_bicondylar": [round(c * 1000, 2) for c in pivot_knee],
        "ankle_talar_dome": [round(c * 1000, 2) for c in pivot_ankle],
        "subtalar_joint": [round(c * 1000, 2) for c in pivot_subtalar],
    }

    for jid, jlabel, jpos in [
        ("pivot.hip_center.R", "Hip center (femoral head pivot)", pivot_hip),
        ("pivot.knee_bicondylar.R", "Knee bicondylar pivot", pivot_knee),
        ("pivot.ankle_talar_dome.R", "Ankle talar dome pivot", pivot_ankle),
        ("pivot.subtalar_joint.R", "Subtalar joint pivot", pivot_subtalar),
    ]:
        emp = bpy.data.objects.new(jid, None)
        emp.empty_display_type = "SPHERE"
        emp.empty_display_size = 0.008
        emp.location = jpos
        emp["atlas_id"] = jid
        emp["label_en"] = jlabel
        emp["layer"] = "L0"
        emp["category"] = "joint_pivot"
        emp["side"] = "R"
        col_objs["L0"].objects.link(emp)
        lm_records.append({
            "atlas_id": jid,
            "bone": None,
            "label_en": jlabel,
            "category": "joint_pivot",
            "pos_mm": [round(c * 1000, 2) for c in jpos],
        })

    lm_map = {r["label_en"]: Vector(r["pos_mm"]) / 1000.0 for r in lm_records}
    gt_p = lm_map.get("Greater trochanter", Vector((-0.055, 0.0, -0.02)))
    asis_p = lm_map.get("Anterior superior iliac spine", Vector((-0.045, -0.075, 0.095)))
    fib_head_p = lm_map.get("Head of fibula", pivot_knee + Vector((-0.032, 0.015, -0.038)))
    lat_mall_p = lm_map.get("Lateral malleolus", pivot_ankle + Vector((-0.028, 0.008, -0.015)))
    med_mall_p = lm_map.get("Medial malleolus", pivot_ankle + Vector((0.024, 0.004, -0.005)))
    sciatic_c = obj_center("nerve.sciatic.R")
    sup_glut_c = obj_center("artery.superior_gluteal.R")
    pop_art_c = obj_center("artery.popliteal.R")

    surgical_points = [
        ("landmark.danger.sciatic_piriformis.R", "Sciatic nerve (greater sciatic notch / piriformis)", "danger_zone", Vector((sciatic_c.x, sciatic_c.y, gt_p.z + 0.02))),
        ("landmark.danger.superior_gluteal_5cm.R", "Superior gluteal n./a. (~5 cm above greater trochanter)", "danger_zone", Vector((gt_p.x, gt_p.y + 0.01, gt_p.z + 0.052))),
        ("landmark.danger.lfcn_asis.R", "Lateral femoral cutaneous n. (1-2 cm medial to ASIS)", "danger_zone", asis_p + Vector((0.015, -0.005, -0.02))),
        ("landmark.danger.common_fibular_neck.R", "Common fibular nerve (fibular neck)", "danger_zone", fib_head_p + Vector((-0.008, 0.006, -0.022))),
        ("landmark.danger.popliteal_artery.R", "Popliteal artery (posterior knee midline)", "danger_zone", pop_art_c),
        ("landmark.danger.superficial_fibular_ankle.R", "Superficial fibular n. (anterior-lateral distal leg)", "danger_zone", lat_mall_p + Vector((0.008, -0.024, 0.065))),
        ("landmark.danger.sural_retromalleolar.R", "Sural nerve + small saphenous v. (lateral retromalleolar)", "danger_zone", lat_mall_p + Vector((-0.004, 0.020, 0.005))),
        ("landmark.portal.knee_anterolateral.R", "Knee anterolateral arthroscopic portal", "arthroscopic_portal", pivot_knee + Vector((-0.020, -0.048, -0.005))),
        ("landmark.portal.knee_anteromedial.R", "Knee anteromedial arthroscopic portal", "arthroscopic_portal", pivot_knee + Vector((0.020, -0.048, -0.005))),
        ("landmark.portal.ankle_anterolateral.R", "Ankle anterolateral portal (lat. to peroneus tertius)", "arthroscopic_portal", pivot_ankle + Vector((-0.018, -0.036, 0.006))),
        ("landmark.portal.ankle_anteromedial.R", "Ankle anteromedial portal (med. to tibialis anterior)", "arthroscopic_portal", pivot_ankle + Vector((0.016, -0.036, 0.006))),
        ("landmark.space.femoral_triangle.R", "Femoral triangle (NAVEL: Nerve, Artery, Vein)", "anatomical_space", obj_center("artery.femoral.R") + Vector((0, -0.01, 0.14))),
        ("landmark.space.popliteal_fossa.R", "Popliteal fossa (tibial n. / popliteal v. / a.)", "anatomical_space", pop_art_c + Vector((0, 0.015, 0))),
        ("landmark.space.tarsal_tunnel.R", "Tarsal tunnel (medial retromalleolar)", "anatomical_space", med_mall_p + Vector((0.004, 0.016, -0.012))),
    ]
    for lid, label, cat, pos in surgical_points:
        emp = bpy.data.objects.new(lid, None)
        emp.empty_display_type = "SPHERE"
        emp.empty_display_size = 0.006
        emp.location = pos
        emp["atlas_id"] = lid
        emp["label_en"] = label
        emp["layer"] = "L0"
        emp["category"] = cat
        emp["side"] = "R"
        col_objs["L0"].objects.link(emp)
        lm_records.append({
            "atlas_id": lid,
            "bone": None,
            "label_en": label,
            "category": cat,
            "pos_mm": [round(pos.x * 1000, 2), round(pos.y * 1000, 2), round(pos.z * 1000, 2)],
        })

    # Mathematical Axis Validation (10 HARD CHECKS!)
    hip_c = obj_center("bone.hip_bone.R")
    fem_c = obj_center("bone.femur.R")
    pat_c = obj_center("bone.patella.R")
    tib_c = obj_center("bone.tibia.R")
    fib_c = obj_center("bone.fibula.R")
    tal_c = obj_center("bone.talus.R")
    calc_c = obj_center("bone.calcaneus.R")
    mt1_c = obj_center("bone.first_metatarsal.R")
    mt5_c = obj_center("bone.fifth_metatarsal.R")

    checks = {
        "superior_Z_hip_above_femur": hip_c.z > fem_c.z,
        "superior_Z_femur_above_tibia": fem_c.z > tib_c.z,
        "superior_Z_tibia_above_talus": tib_c.z > tal_c.z,
        "superior_Z_talus_above_calcaneus": tal_c.z > calc_c.z,
        "anterior_Y_patella_in_front_of_femur": pat_c.y < fem_c.y,
        "anterior_Y_metatarsal_in_front_of_calcaneus": mt1_c.y < calc_c.y,
        "posterior_Y_calcaneus_behind_talus": calc_c.y > tal_c.y,
        "lateral_R_negX_fibula_lt_tibia": fib_c.x < tib_c.x,
        "lateral_R_negX_gt_lt_hip_center": gt_p.x < 0.0,
        "lateral_R_negX_mt5_lt_mt1": mt5_c.x < mt1_c.x,
    }
    print("AXIS VALIDATION (10 checks):", json.dumps(checks, indent=2))
    if not all(checks.values()):
        raise RuntimeError(f"AXIS VALIDATION FAILED: {checks}")

    critical_ids = [
        "bone.hip_bone.R", "bone.femur.R", "bone.patella.R", "bone.tibia.R", "bone.fibula.R",
        "bone.talus.R", "bone.calcaneus.R", "bone.navicular.R", "bone.cuboid.R",
        "labrum.acetabular.R", "meniscus.medial.R", "meniscus.lateral.R", "cartilage.femoral_head.R",
        "ligament.anterior_cruciate.R", "ligament.posterior_cruciate.R", "ligament.patellar.R",
        "tendon.quadriceps.R", "ligament.anterior_talofibular.R", "ligament.calcaneofibular.R",
        "artery.femoral.R", "artery.medial_circumflex_femoral.R", "artery.popliteal.R",
        "artery.anterior_tibial.R", "artery.posterior_tibial.R", "artery.dorsalis_pedis.R",
        "nerve.sciatic.R", "nerve.femoral.R", "nerve.common_fibular.R", "nerve.tibial.R", "nerve.sural.R",
        "fascia.iliotibial_tract.R", "fascia.plantar_aponeurosis.R", "skin.lower_limb_pelvis.R",
    ]
    present_aids = set(by_id.keys())
    missing_crit = [cid for cid in critical_ids if cid not in present_aids]
    print(f"Critical check: {len(critical_ids) - len(missing_crit)}/{len(critical_ids)} present. Missing: {missing_crit}")
    if missing_crit:
        raise RuntimeError(f"Missing critical structures: {missing_crit}")

    print("[T] Writing ONLY clean collections via bpy.data.libraries.write...")
    staging_blend = "/tmp/lower_limb_staging.blend"
    datablocks = set(col_objs.values()) | set(studio_cols)
    bpy.data.libraries.write(staging_blend, datablocks, compress=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    keep_cols = list(LAYER_COLS.values()) + ["Studio_Netter_Light", "Studio_Reels_Dark"]
    with bpy.data.libraries.load(staging_blend, link=False) as (src, dst):
        dst.collections = [c for c in keep_cols if c in src.collections]
    for col in dst.collections:
        if col:
            bpy.context.scene.collection.children.link(col)
    if os.path.exists(staging_blend):
        os.remove(staging_blend)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -0.30

    world = bpy.data.worlds.new("Netter_World")
    world.use_nodes = True
    wnodes, wlinks = world.node_tree.nodes, world.node_tree.links
    wnodes.clear()
    wout = wnodes.new("ShaderNodeOutputWorld")
    wmix = wnodes.new("ShaderNodeMixShader")
    wlp = wnodes.new("ShaderNodeLightPath")
    wbg_lit = wnodes.new("ShaderNodeBackground")
    wbg_lit.inputs["Color"].default_value = _hex_to_rgba("#EFE7D6")
    wbg_lit.inputs["Strength"].default_value = 0.42
    wbg_cam = wnodes.new("ShaderNodeBackground")
    wbg_cam.inputs["Color"].default_value = _hex_to_rgba("#F2ECE0")
    wbg_cam.inputs["Strength"].default_value = 1.45
    wlinks.new(wlp.outputs["Is Camera Ray"], wmix.inputs["Fac"])
    wlinks.new(wbg_lit.outputs["Background"], wmix.inputs[1])
    wlinks.new(wbg_cam.outputs["Background"], wmix.inputs[2])
    wlinks.new(wmix.outputs["Shader"], wout.inputs["Surface"])
    scene.world = world

    scene["atlas_region_id"] = "02_membro_inferior"
    scene["atlas_side"] = "R"
    origin_list = [round(origin_world.x, 5), round(origin_world.y, 5), round(origin_world.z, 5)]
    scene["global_body_origin_m"] = origin_list
    scene["joint_pivots_json"] = json.dumps(joint_pivots_mm)

    cdark = bpy.data.collections.get("Studio_Reels_Dark")
    if cdark:
        cdark.hide_render = True
        cdark.hide_viewport = True

    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True)
    blend_mb = os.path.getsize(OUT_BLEND) / 1024.0 / 1024.0
    print(f"Saved clean master blend -> {OUT_BLEND} ({blend_mb:.2f} MB)")

    # Write structure report BEFORE Vertex AO / decimation modifies anything
    structures = []
    layer_counts = {}
    for o in sorted(bpy.data.objects, key=lambda x: (x.get("layer", ""), x.name)):
        if o.type != "MESH" or "atlas_id" not in o:
            continue
        st = mesh_stats(o)
        lyr = o["layer"]
        layer_counts[lyr] = layer_counts.get(lyr, 0) + 1
        structures.append({
            "atlas_id": o["atlas_id"],
            "za_name": o["za_name"],
            "layer": lyr,
            "side": o["side"],
            "source": o["source"],
            **st,
        })

    print("Exporting 11 split layer GLBs with Vertex AO + Meshopt...")
    glb_stats = export_split_layer_glbs(OUT_GLB_DIR)
    total_meshopt_mb = sum(v["meshopt_kb"] for v in glb_stats.values()) / 1024.0
    print(f"TOTAL Meshopt GLB size across all {len(glb_stats)} layers: {total_meshopt_mb:.2f} MB")

    report = {
        "region_id": "02_membro_inferior",
        "side_canonical": "R",
        "global_body_origin_m": origin_list,
        "joint_pivots_mm": joint_pivots_mm,
        "axis_checks": checks,
        "missing_from_source": missing,
        "skin_patches_used": skin_used,
        "skin_patches_missing": skin_missing,
        "fixes_applied_count": len(fixes_applied),
        "fixes_applied": fixes_applied,
        "total_meshes": len(structures),
        "total_landmarks": len(lm_records),
        "layer_counts": layer_counts,
        "master_blend_mb": round(blend_mb, 2),
        "total_meshopt_glb_mb": round(total_meshopt_mb, 2),
        "glb_layers": glb_stats,
        "structures": structures,
        "landmarks": lm_records,
    }
    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"Saved extract report -> {OUT_REPORT}")


if __name__ == "__main__":
    main()
