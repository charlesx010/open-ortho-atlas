"""Builds Module 01 (v2): Full Continuous Right Upper Limb (`01_membro_superior`).

Dual-output architecture (100% editable piece-by-piece):
1. Master Blender 4.2 `.blend` (`atlas-ortopedico-3d/regioes/01_membro_superior/01_membro_superior.blend`)
   with 12 clean collections (`L0`, `L1`, `L1_contexto`, `L2`, `L3`, `L4a`, `L4b`, `L5`, `L6`, `L7`, `L8a`, `L8b`)
   plus `Studio_Netter_Light` and `Studio_Reels_Dark`.
2. 11 separate lazy-loaded `.glb` files (`apps/web/public/models/upper_limb/*.glb`) with baked
   self-occlusion Vertex AO (`COLOR_0`) and discrete Meshopt + Quantization compression (preserving
   every individual `<type>.<name>.<R|L|M>` mesh node for picking, hiding, ghosting, and editing).

Sources combined (NEVER modifies Startup.blend or commits private vendor files):
- Z-Anatomy Startup.blend (CC BY-SA 4.0)
- Live Anatomy Atlas (CC BY-SA 4.0):
  1) corrected_shapes.json (Flexor retinaculum, Palmaris longus)
  2) measured_parts.json (12 hand flexor pulleys A1-A5, C1-C3, thumb)
  3) palm.json (palmar arches, carpal tunnel nerve branches, palmar aponeurosis, thenar/hypothenar fasciae, common flexor sheath)
  4) hand_and_foot_muscles.json (palmar interosseous of index & ring merged into palmar interossei)
  5) limbs.json (22 upper-limb neurovascular/muscular path fixes)
  6) landmarks.json (validated bone landmarks for clavicle, scapula, humerus, radius, ulna, hand)

Usage:
  blender -b --factory-startup --python pipeline/blender/build_upper_limb.py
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

OUT_BLEND_DIR = os.path.join(ATLAS_ROOT, "regioes/01_membro_superior")
OUT_BLEND = os.path.join(OUT_BLEND_DIR, "01_membro_superior.blend")
OUT_REPORT = os.path.join(ATLAS_ROOT, "_refs/upper_limb_extract_report.json")
OUT_GLB_DIR = os.path.join(REPO_ROOT, "apps/web/public/models/upper_limb")

LAYER_COLS = {
    "L0": "L0_landmarks_planos",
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

GLB_FILENAMES = {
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

# Shoulder/thorax/girdle baseline whitelist (supplements Right upper limb + Right hand collections)
EXTRA_GIRDLE_WHITELIST = [
    # L1_contexto
    ("Manubrium of sternum", "bone.manubrium_sternum.M", "L1_contexto", "Netter_Context_Bone"),
    ("Body of sternum", "bone.body_sternum.M", "L1_contexto", "Netter_Context_Bone"),
    ("First rib.r", "bone.rib_01.R", "L1_contexto", "Netter_Context_Bone"),
    ("Second rib.r", "bone.rib_02.R", "L1_contexto", "Netter_Context_Bone"),
    ("Third rib.r", "bone.rib_03.R", "L1_contexto", "Netter_Context_Bone"),
    ("Fourth rib.r", "bone.rib_04.R", "L1_contexto", "Netter_Context_Bone"),
    ("Fifth rib.r", "bone.rib_05.R", "L1_contexto", "Netter_Context_Bone"),
    ("Costal cartilage of first rib.r", "cartilage.costal_01.R", "L1_contexto", "Netter_Context_Bone"),
    ("Costal cartilage of second rib.r", "cartilage.costal_02.R", "L1_contexto", "Netter_Context_Bone"),
    ("Costal cartilage of third rib.r", "cartilage.costal_03.R", "L1_contexto", "Netter_Context_Bone"),
    ("Costal cartilage of fourth rib.r", "cartilage.costal_04.R", "L1_contexto", "Netter_Context_Bone"),
    ("Costal cartilage of fifth rib.r", "cartilage.costal_05.R", "L1_contexto", "Netter_Context_Bone"),
    # L1 girdle
    ("Clavicle.r", "bone.clavicle.R", "L1", "Netter_Bone_Cortical"),
    ("Scapula.r", "bone.scapula.R", "L1", "Netter_Bone_Cortical"),
    ("Humerus.r", "bone.humerus.R", "L1", "Netter_Bone_Cortical"),
    # L2
    ("Glenoid labrum.r", "labrum.glenoid.R", "L2", "Netter_Labrum_Fibrocartilage"),
    ("Articular disc of acromioclavicular joint.r", "cartilage.disc_acromioclavicular.R", "L2", "Netter_Cartilage_Hyaline"),
    ("Articular disc of sternoclavicular joint.r", "cartilage.disc_sternoclavicular.R", "L2", "Netter_Cartilage_Hyaline"),
    ("Articular disc of distal radio-ulnar joint.r", "cartilage.tfcc_druj_disc.R", "L2", "Netter_Labrum_Fibrocartilage"),
    # L3 girdle ligaments/capsules/bursas
    ("Superior glenohumeral ligament.r", "ligament.superior_glenohumeral.R", "L3", "Netter_Ligament"),
    ("Middle glenohumeral ligament.r", "ligament.middle_glenohumeral.R", "L3", "Netter_Ligament"),
    ("Inferior glenohumeral ligament.r", "ligament.inferior_glenohumeral.R", "L3", "Netter_Ligament"),
    ("Coracohumeral ligament.r", "ligament.coracohumeral.R", "L3", "Netter_Ligament"),
    ("Transverse humeral ligament.r", "ligament.transverse_humeral.R", "L3", "Netter_Ligament"),
    ("Coraco-acromial ligament.r", "ligament.coracoacromial.R", "L3", "Netter_Ligament"),
    ("Conoid ligament.r", "ligament.conoid.R", "L3", "Netter_Ligament"),
    ("Trapezoid ligament.r", "ligament.trapezoid.R", "L3", "Netter_Ligament"),
    ("Acromioclavicular ligament.r", "ligament.acromioclavicular.R", "L3", "Netter_Ligament"),
    ("Superior transverse scapular ligament.r", "ligament.superior_transverse_scapular.R", "L3", "Netter_Ligament"),
    ("Inferior transverse scapular ligament.r", "ligament.inferior_transverse_scapular.R", "L3", "Netter_Ligament"),
    ("Anterior sternoclavicular ligament.r", "ligament.anterior_sternoclavicular.R", "L3", "Netter_Ligament"),
    ("Posterior sternoclavicular ligament.r", "ligament.posterior_sternoclavicular.R", "L3", "Netter_Ligament"),
    ("Interclavicular ligament.r", "ligament.interclavicular.M", "L3", "Netter_Ligament"),
    ("Costoclavicular ligament.r", "ligament.costoclavicular.R", "L3", "Netter_Ligament"),
    ("Articular capsule of glenohumeral joint.r", "capsule.glenohumeral.R", "L3", "Netter_Capsule"),
    ("Articular capsule of acromioclavicular joint.r", "capsule.acromioclavicular.R", "L3", "Netter_Capsule"),
    ("Articular capsule of sternoclavicular joint.r", "capsule.sternoclavicular.R", "L3", "Netter_Capsule"),
    ("Subacromial bursa.r", "bursa.subacromial.R", "L3", "Netter_Bursa"),
    ("Subdeltoid bursa.r", "bursa.subdeltoid.R", "L3", "Netter_Bursa"),
    ("Coracobrachial bursa.r", "bursa.coracobrachial.R", "L3", "Netter_Bursa"),
    ("Subtendinous bursa of infraspinatus muscle.r", "bursa.subtendinous_infraspinatus.R", "L3", "Netter_Bursa"),
    ("Subtendinous bursa of teres major muscle.r", "bursa.subtendinous_teres_major.R", "L3", "Netter_Bursa"),
    ("Subtendinous bursa of trapezius muscle.r", "bursa.subtendinous_trapezius.R", "L3", "Netter_Bursa"),
    ("Subtendinous bursa of triceps brachii muscle.r", "bursa.subtendinous_triceps.R", "L3", "Netter_Bursa"),
    # L4 thoraco-appendicular muscles
    ("Clavicular head of pectoralis major muscle.r", None, "L4a", "Netter_Muscle_Belly"),
    ("Sternocostal head of pectoralis major muscle.r", None, "L4a", "Netter_Muscle_Belly"),
    ("(Abdominal part of pectoralis major muscle).r", None, "L4a", "Netter_Muscle_Belly"),
    ("Descending part of trapezius muscle.r", None, "L4a", "Netter_Muscle_Belly"),
    ("Transverse part of trapezius muscle.r", None, "L4a", "Netter_Muscle_Belly"),
    ("Ascending part of trapezius muscle.r", None, "L4a", "Netter_Muscle_Belly"),
    ("Latissimus dorsi muscle.r", None, "L4a", "Netter_Muscle_Belly"),
    ("Pectoralis minor muscle.r", None, "L4b", "Netter_Muscle_Belly"),
    ("Subclavius muscle.r", None, "L4b", "Netter_Muscle_Belly"),
    ("Serratus anterior muscle.r", None, "L4b", "Netter_Muscle_Belly"),
    ("Rhomboid major muscle.r", None, "L4b", "Netter_Muscle_Belly"),
    ("Rhomboid minor muscle.r", None, "L4b", "Netter_Muscle_Belly"),
    ("Levator scapulae.r", None, "L4b", "Netter_Muscle_Belly"),
    # L5 proxy/girdle arteries
    ("Brachiocephalic trunk", "artery.brachiocephalic_trunk.M", "L5", "Netter_Artery"),
    ("Right subclavian artery", "artery.subclavian.R", "L5", "Netter_Artery"),
    ("Axillary artery.r", "artery.axillary.R", "L5", "Netter_Artery"),
    ("Thoraco-acromial artery.r", "artery.thoracoacromial.R", "L5", "Netter_Artery"),
    ("Pectoral branches of thoraco-acromial artery.r", "artery.thoracoacromial_pectoral.R", "L5", "Netter_Artery"),
    ("Lateral thoracic artery.r", "artery.lateral_thoracic.R", "L5", "Netter_Artery"),
    ("Subscapular artery.r", "artery.subscapular.R", "L5", "Netter_Artery"),
    ("Circumflex scapular artery.r", "artery.circumflex_scapular.R", "L5", "Netter_Artery"),
    ("Thoracodorsal artery.r", "artery.thoracodorsal.R", "L5", "Netter_Artery"),
    ("Suprascapular artery.r", "artery.suprascapular.R", "L5", "Netter_Artery"),
    # L6 girdle veins
    ("Right brachiocephalic vein", "vein.brachiocephalic.R", "L6", "Netter_Vein"),
    ("Right subclavian vein", "vein.subclavian.R", "L6", "Netter_Vein"),
    ("Axillary vein.r", "vein.axillary.R", "L6", "Netter_Vein"),
    ("Subscapular vein.r", "vein.subscapular.R", "L6", "Netter_Vein"),
    ("Circumflex scapular vein.r", "vein.circumflex_scapular.R", "L6", "Netter_Vein"),
    ("Suprascapular vein.r", "vein.suprascapular.R", "L6", "Netter_Vein"),
    ("Thoracodorsal vein.r", "vein.thoracodorsal.R", "L6", "Netter_Vein"),
    ("Lateral thoracic vein.r", "vein.lateral_thoracic.R", "L6", "Netter_Vein"),
    # L7 brachial plexus + scapular/thoracic nerves
    ("Roots of brachial plexus.r", "nerve.brachial_plexus_roots.R", "L7", "Netter_Nerve"),
    ("Superior trunk of brachial plexus.r", "nerve.brachial_plexus_superior_trunk.R", "L7", "Netter_Nerve"),
    ("Middle trunk of brachial plexus.r", "nerve.brachial_plexus_middle_trunk.R", "L7", "Netter_Nerve"),
    ("Inferior trunk of brachial plexus.r", "nerve.brachial_plexus_inferior_trunk.R", "L7", "Netter_Nerve"),
    ("Anterior division of superior trunk of brachial plexus.r", "nerve.bp_ant_div_sup_trunk.R", "L7", "Netter_Nerve"),
    ("Anterior division of middle trunk of brachial plexus.r", "nerve.bp_ant_div_mid_trunk.R", "L7", "Netter_Nerve"),
    ("Anterior division of inferior trunk of brachial plexus.r", "nerve.bp_ant_div_inf_trunk.R", "L7", "Netter_Nerve"),
    ("Posterior division of superior trunk of brachial plexus.r", "nerve.bp_post_div_sup_trunk.R", "L7", "Netter_Nerve"),
    ("Posterior division of middle trunk of brachial plexus.r", "nerve.bp_post_div_mid_trunk.R", "L7", "Netter_Nerve"),
    ("Posterior division of inferior trunk of brachial plexus.r", "nerve.bp_post_div_inf_trunk.R", "L7", "Netter_Nerve"),
    ("Posterior cord of brachial plexus.r", "nerve.bp_posterior_cord.R", "L7", "Netter_Nerve"),
    ("Superior subscapular nerve.r", "nerve.superior_subscapular.R", "L7", "Netter_Nerve"),
    ("Inferior subscapular nerve.r", "nerve.inferior_subscapular.R", "L7", "Netter_Nerve"),
    ("Thoracodorsal nerve.r", "nerve.thoracodorsal.R", "L7", "Netter_Nerve"),
    ("Long thoracic nerve.r", "nerve.long_thoracic.R", "L7", "Netter_Nerve"),
    ("Dorsal scapular nerve.r", "nerve.dorsal_scapular.R", "L7", "Netter_Nerve"),
    ("Lateral pectoral nerve.r", "nerve.lateral_pectoral.R", "L7", "Netter_Nerve"),
    ("Medial pectoral nerve.r", "nerve.medial_pectoral.R", "L7", "Netter_Nerve"),
    ("Subclavian nerve.r", "nerve.subclavian.R", "L7", "Netter_Nerve"),
    ("Accessory nerve (XI).r", "nerve.accessory_xi.R", "L7", "Netter_Nerve"),
    ("Suprascapular nerve.r", "nerve.suprascapular.R", "L7", "Netter_Nerve"),
    # L8a Fasciae, septa & retinacula
    ("Pectoral fascia.r", "fascia.pectoral.R", "L8a", "Netter_Fascia"),
    ("Clavipectoral fascia.r", "fascia.clavipectoral.R", "L8a", "Netter_Fascia"),
    ("Deltoid fascia.r", "fascia.deltoid.R", "L8a", "Netter_Fascia"),
    ("Brachial fascia.r", "fascia.brachial.R", "L8a", "Netter_Fascia"),
    ("Antebrachial fascia.r", "fascia.antebrachial.R", "L8a", "Netter_Fascia"),
    ("Dorsal fascia of hand.r", "fascia.dorsal_hand.R", "L8a", "Netter_Fascia"),
    ("Lateral intermuscular septum of arm.r", "fascia.lateral_intermuscular_septum.R", "L8a", "Netter_Fascia"),
    ("Medial intermuscular septum of arm.r", "fascia.medial_intermuscular_septum.R", "L8a", "Netter_Fascia"),
    ("Extensor retinaculum of wrist.r", "fascia.extensor_retinaculum_wrist.R", "L8a", "Netter_Fascia"),
    ("Flexor retinaculum of wrist.r", "fascia.flexor_retinaculum_wrist.R", "L8a", "Netter_Fascia"),
]

# Explicit superficial muscle classification (L4a); remaining upper-limb muscles go to L4b
SUPERFICIAL_MUSCLES_SUBSTR = (
    "deltoid muscle",
    "pectoralis major",
    "trapezius muscle",
    "latissimus dorsi",
    "biceps brachii",
    "brachioradialis",
    "pronator teres",
    "flexor carpi radialis",
    "palmaris longus",
    "flexor carpi ulnaris",
    "flexor digitorum superficialis",
    "extensor carpi radialis longus",
    "extensor carpi radialis brevis",
    "extensor digitorum",
    "extensor digiti minimi",
    "extensor carpi ulnaris",
    "anconeus",
    "palmaris brevis",
)

# Canonical atlas_id overrides for shoulder compatibility with Pilot v1
CANONICAL_IDS = {
    "Clavicle.r": "bone.clavicle.R",
    "Scapula.r": "bone.scapula.R",
    "Humerus.r": "bone.humerus.R",
    "Radius.r": "bone.radius.R",
    "Ulna.r": "bone.ulna.R",
    "Supraspinatus muscle.r": "muscle.supraspinatus.R",
    "Infraspinatus muscle.r": "muscle.infraspinatus.R",
    "Subscapularis muscle.r": "muscle.subscapularis.R",
    "Teres minor muscle.r": "muscle.teres_minor.R",
    "Teres major muscle.r": "muscle.teres_major.R",
    "Clavicular part of deltoid muscle.r": "muscle.deltoid_clavicular.R",
    "Acromial part of deltoid muscle.r": "muscle.deltoid_acromial.R",
    "Scapular spinal part of deltoid muscle.r": "muscle.deltoid_spinal.R",
    "Coracobrachialis muscle.r": "muscle.coracobrachialis.R",
    "Long head of biceps brachii.r": "muscle.biceps_long_head.R",
    "Short head of biceps brachii.r": "muscle.biceps_short_head.R",
    "Long head of triceps brachii.r": "muscle.triceps_long_head.R",
    "Lateral head of triceps brachii.r": "muscle.triceps_lateral_head.R",
    "Medial head of triceps brachii.r": "muscle.triceps_medial_head.R",
    "Brachialis muscle.r": "muscle.brachialis.R",
    "Clavicular head of pectoralis major muscle.r": "muscle.pectoralis_major_clavicular.R",
    "Sternocostal head of pectoralis major muscle.r": "muscle.pectoralis_major_sternocostal.R",
    "(Abdominal part of pectoralis major muscle).r": "muscle.pectoralis_major_abdominal.R",
    "Pectoralis minor muscle.r": "muscle.pectoralis_minor.R",
    "Subclavius muscle.r": "muscle.subclavius.R",
    "Serratus anterior muscle.r": "muscle.serratus_anterior.R",
    "Descending part of trapezius muscle.r": "muscle.trapezius_descending.R",
    "Transverse part of trapezius muscle.r": "muscle.trapezius_transverse.R",
    "Ascending part of trapezius muscle.r": "muscle.trapezius_ascending.R",
    "Rhomboid major muscle.r": "muscle.rhomboid_major.R",
    "Rhomboid minor muscle.r": "muscle.rhomboid_minor.R",
    "Latissimus dorsi muscle.r": "muscle.latissimus_dorsi.R",
    "Levator scapulae.r": "muscle.levator_scapulae.R",
    "Anterior circumflex humeral artery.r": "artery.anterior_circumflex_humeral.R",
    "Posterior circumflex humeral artery.r": "artery.posterior_circumflex_humeral.R",
    "Brachial artery.r": "artery.brachial.R",
    "Deep brachial artery.r": "artery.deep_brachial.R",
    "Radial artery.r": "artery.radial.R",
    "Ulnar artery.r": "artery.ulnar.R",
    "Cephalic vein.r": "vein.cephalic.R",
    "Basilic vein.r": "vein.basilic.R",
    "Brachial veins.r": "vein.brachial.R",
    "Anterior circumflex humeral vein.r": "vein.anterior_circumflex_humeral.R",
    "Posterior circumflex humeral vein.r": "vein.posterior_circumflex_humeral.R",
    "Axillary nerve.r": "nerve.axillary.R",
    "Muscular branches of axillary nerve.r": "nerve.axillary_muscular_branches.R",
    "Musculocutaneous nerve.r": "nerve.musculocutaneous.R",
    "Radial nerve.r": "nerve.radial.R",
    "Muscular branches of radial nerve.r": "nerve.radial_muscular_branches.R",
    "Median nerve.r": "nerve.median.R",
    "Ulnar nerve.r": "nerve.ulnar.R",
    "Anterior interosseous nerve of forearm.r": "nerve.anterior_interosseous.R",
    "Posterior interosseous nerve of forearm.r": "nerve.posterior_interosseous.R",
    "Superficial branch of radial nerve.r": "nerve.superficial_radial.R",
    "Palmar aponeurosis.r": "fascia.palmar_aponeurosis.R",
    "Thenar fascia.r": "fascia.thenar.R",
    "Hypothenar fascia.r": "fascia.hypothenar.R",
    "Flexor retinaculum of wrist.r": "fascia.flexor_retinaculum_wrist.R",
    "Extensor retinaculum of wrist.r": "fascia.extensor_retinaculum_wrist.R",
    "Common flexor tendon sheath.r": "sheath.common_flexor_tendon.R",
}

UPPER_LIMB_SKIN_PATCHES = [
    # Regions of upper limb (19)
    "Deltoid region.r",
    "Anterior region of arm.r",
    "Posterior region of arm.r",
    "Lateral bicipital groove.r",
    "Medial bicipital groove.r",
    "Anterior region of elbow.r",
    "Posterior region of elbow.r",
    "Cubital fossa.r",
    "Anterior region of forearm.r",
    "Posterior region of forearm.r",
    "Lateral border of forearm.r",
    "Medial border of forearm.r",
    "Anterior region of wrist.r",
    "Posterior region of wrist.r",
    "Radial foveola.r",
    "Palm.r",
    "Dorsum of hand.r",
    "Palmar surfaces of digits of hand.r",
    "Dorsal surfaces of digits of hand.r",
    # Right hemithorax / shoulder girdle skin patches
    "Deltopectoral triangle.r",
    "Infraclavicular fossa.r",
    "Pectoral region.r",
    "Mammary region.r",
    "Inframammary region.r",
    "Lateral region of thorax.r",
    "Presternal region.r",
    "Scapular region.r",
    "Infrascapular region.r",
    "Interscapular region.r",
    "Triangle of auscultation.r",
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


def make_atlas_id(za_name, layer):
    if za_name in CANONICAL_IDS:
        return CANONICAL_IDS[za_name]
    side = "R"
    base = za_name
    if za_name.endswith(".r"):
        base = za_name[:-2]
    elif za_name.startswith("Right "):
        base = za_name[6:]
    else:
        side = "M"

    nl = base.lower()
    if layer in ("L1", "L1_contexto"):
        prefix = "cartilage" if "cartilage" in nl else "bone"
        if prefix == "bone":
            base = re.sub(r"\s+bone$", "", base, flags=re.I)
    elif layer == "L2":
        prefix = "labrum" if "labrum" in nl else "cartilage"
    elif layer == "L3":
        if "capsule" in nl:
            prefix = "capsule"
        elif "bursa" in nl:
            prefix = "bursa"
        elif "sheath" in nl:
            prefix = "sheath"
        elif "pulley" in nl:
            prefix = "pulley"
        else:
            prefix = "ligament"
    elif layer in ("L4a", "L4b"):
        prefix = "muscle"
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


def transfer_tendon_materials_bvh(new_me, old_obj, netter_mats):
    old_mats = list(old_obj.data.materials) if hasattr(old_obj.data, "materials") else []
    is_tendon_slot = [bool(m and "tendon" in m.name.lower()) for m in old_mats]
    if not any(is_tendon_slot):
        new_me.materials.clear()
        new_me.materials.append(netter_mats["Netter_Muscle_Belly"])
        return
    old_me = old_obj.data
    mw = old_obj.matrix_world
    bvh = BVHTree.FromPolygons([mw @ v.co for v in old_me.vertices], [p.vertices[:] for p in old_me.polygons])
    new_me.materials.clear()
    new_me.materials.append(netter_mats["Netter_Muscle_Belly"])
    new_me.materials.append(netter_mats["Netter_Tendon"])
    for p in new_me.polygons:
        hit = bvh.find_nearest(p.center)
        idx = hit[2]
        if idx is not None and idx < len(old_me.polygons):
            omi = old_me.polygons[idx].material_index
            p.material_index = 1 if (omi < len(is_tendon_slot) and is_tendon_slot[omi]) else 0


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
    """Appends missing palmar interosseous (index/ring) in cm, mirrored L->R, with tendon split."""
    if len(obj.data.materials) < 2:
        # Ensure slot 0=Belly, slot 1=Tendon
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
        c0, c1, c2 = corners[i], corners[i + 2], corners[i + 1]  # reversed winding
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


def build_humeral_head_cartilage(hum_obj, glenoid_center, netter_mat):
    pts_w = [hum_obj.matrix_world @ v.co for v in hum_obj.data.vertices]
    max_z = max(p.z for p in pts_w)
    prox_pts = [p for p in pts_w if p.z > max_z - 0.052]
    med_x = max(p.x for p in prox_pts)
    head_center = Vector((med_x - 0.022, sum(p.y for p in prox_pts) / len(prox_pts), max_z - 0.022))
    to_glenoid = (glenoid_center - head_center).normalized()

    bm = bmesh.new()
    bm.from_mesh(hum_obj.data)
    bm.transform(hum_obj.matrix_world)
    bm.normal_update()
    del_faces = [f for f in bm.faces if f.calc_center_median().z < max_z - 0.072]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")

    tmp_me = bpy.data.meshes.new("_tmp_hum_prox")
    bm.to_mesh(tmp_me)
    bm.free()
    tmp_obj = bpy.data.objects.new("_tmp_hum_prox", tmp_me)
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
    plane_co = head_center + to_glenoid * 0.0055
    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=plane_co,
        plane_no=to_glenoid,
        clear_inner=True,
        clear_outer=False,
    )
    del_faces = [f for f in bm.faces if (f.calc_center_median() - head_center).length > 0.0285]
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
    for _ in range(6):
        bmesh.ops.smooth_vert(bm, verts=bverts, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * 0.0007
    bm.normal_update()

    me = bpy.data.meshes.new("cartilage.humeral_head.R_mesh")
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.materials.append(netter_mat)

    obj = bpy.data.objects.new("cartilage.humeral_head.R", me)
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


def build_glenoid_cartilage(scap_obj, labrum_center, head_center, netter_mat):
    bm = bmesh.new()
    bm.from_mesh(scap_obj.data)
    bm.transform(scap_obj.matrix_world)
    bm.normal_update()
    to_head = (head_center - labrum_center).normalized()
    keep_set = {f for f in bm.faces if (f.calc_center_median() - labrum_center).length <= 0.021 and f.normal.dot(to_head) > 0.50}
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in keep_set], context="FACES")
    if len(bm.faces) < 12:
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

    me = bpy.data.meshes.new("cartilage.glenoid_fossa.R_mesh")
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.materials.append(netter_mat)

    obj = bpy.data.objects.new("cartilage.glenoid_fossa.R", me)
    sub = obj.modifiers.new("Sub", "SUBSURF")
    sub.levels = 1
    sub.render_levels = 1
    mod = obj.modifiers.new("Solidify", "SOLIDIFY")
    mod.thickness = 0.0009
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
    """Welds Z-Anatomy `9: Regions of human body` right upper limb + hemithorax patches with whole-patch outward orientation."""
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

    # Weld touching patch borders cleanly (no holes_fill, no global recalc_face_normals, no Subsurf)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0012)

    interior = [v for v in bm.verts if not v.is_boundary]
    for _ in range(2):
        bmesh.ops.smooth_vert(bm, verts=interior, factor=0.30, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    bm.normal_update()
    print(f"  Skin envelope: {len(used)} patches joined ({flipped_patches} whole-patch flips), {len(bm.verts)} verts, {len(bm.faces)} faces")

    me = bpy.data.meshes.new("skin.upper_limb_thorax.R_mesh")
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.materials.append(netter_skin_mat)

    obj = bpy.data.objects.new("skin.upper_limb_thorax.R", me)
    return obj, used, missing_patches


def classify_upper_limb_object(obj):
    """Returns (layer, default_mat_name) or (None, None) if excluded."""
    name = obj.name
    if name.endswith((".l", ".j", ".i", ".ol", ".or", ".il", ".ir", ".el", ".er")):
        return None, None
    if name.startswith("Left "):
        return None, None
    nl = name.lower()
    # Filter obvious lower-limb / head / visceral strays
    if any(b in nl for b in ("hallucis", "foot", "toe", "ankle", "knee", "femur", "tibia", "fibula", "patell", "plantar", "pedal", "gluteal", "iliac")):
        return None, None

    sys_cols = {c.name for c in obj.users_collection}
    if "6: Lymphoid organs" in sys_cols:
        return None, None
    if "9: Regions of human body" in sys_cols:
        if "nail plate" in nl:
            return "L8b", "Netter_Nail"
        return None, None  # Handled by welded skin envelope
    if "1: Skeletal system" in sys_cols:
        return "L1", "Netter_Bone_Cortical"
    if "3: Joints" in sys_cols:
        if "labrum" in nl:
            return "L2", "Netter_Labrum_Fibrocartilage"
        if "articular disc" in nl:
            return "L2", "Netter_Labrum_Fibrocartilage" if "radio-ulnar" in nl else "Netter_Cartilage_Hyaline"
        if "capsule" in nl:
            return "L3", "Netter_Capsule"
        if "bursa" in nl:
            return "L3", "Netter_Bursa"
        return "L3", "Netter_Ligament"
    if "4: Muscular system" in sys_cols:
        if any(k in nl for k in ("fascia", "retinaculum", "aponeurosis", "septum")):
            return "L8a", "Netter_Fascia"
        if "bursa" in nl:
            return "L3", "Netter_Bursa"
        if "sheath" in nl or "pulley" in nl:
            return "L3", "Netter_Ligament"
        if "ligament" in nl:
            return "L3", "Netter_Ligament"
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
    """Fast self-occlusion Vertex AO (`only_local=True`) baked into CORNER BYTE_COLOR attr 'Color'.

    Warm clinical-illustration undertone in crevices: AO in [0..1] -> RGB warm [0.50, 0.45, 0.39] .. [1, 1, 1].
    """
    # Precompute uniform Fibonacci hemisphere directions (in tangent +Z space)
    dirs = []
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(ray_count):
        z = (i + 0.5) / ray_count  # 0..1 hemisphere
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
            dist = 0.075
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
            # Build orthonormal tangent frame around normal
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

        # Write to BYTE_COLOR CORNER attribute named "Color" (glTF COLOR_0)
        ca = me.color_attributes.get("Color")
        if ca is None:
            ca = me.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")
        me.color_attributes.active_color = ca
        me.color_attributes.render_color_index = list(me.color_attributes).index(ca)

        # Convert warm AO scalar to sRGB-safe linear RGB tuple (Three.js multiplies baseColor * COLOR_0)
        # Mild warm crevice ramp: 0.46..1.0 red, 0.42..1.0 green, 0.36..1.0 blue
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

    saved_mats = {}
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        saved_mats[obj.name] = list(obj.data.materials)
        for i, m in enumerate(obj.data.materials):
            if m and m.name in gltf_mats:
                obj.data.materials[i] = gltf_mats[m.name]

    # Bake Vertex AO once on clean working objects
    all_export_meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.get("layer") in GLB_FILENAMES]
    print(f"Baking BVH self-occlusion Vertex AO for {len(all_export_meshes)} meshes...")
    compute_bvh_vertex_ao(all_export_meshes, ray_count=16, max_dist=0.055)

    # Light adaptive decimation so uncompressed GLBs stay crisp & compact before Meshopt
    layer_stats = {}
    raw_dir = "/tmp/ooa_raw_glbs"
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

        # Compress with gltf-transform WITHOUT merging/flattening named meshes!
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

    # Restore original procedural materials (though we don't overwrite master .blend after export)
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
    depsgraph = bpy.context.evaluated_depsgraph_get()

    print("Appending materials library...")
    with bpy.data.libraries.load(NETTER_BLEND, link=False) as (src, dst):
        dst.materials = [m for m in src.materials if m.startswith("Netter_")]
        dst.collections = [c for c in ("Studio_Netter_Light", "Studio_Reels_Dark") if c in src.collections]
    netter_mats = {m.name: m for m in dst.materials if m}
    studio_cols = [c for c in dst.collections if c]

    # Load all 5 Live Anatomy Atlas JSON correction files
    with open(os.path.join(LAA_SCRIPTS, "corrected_shapes.json"), "r", encoding="utf-8") as f:
        corrected_shapes = json.load(f)
    with open(os.path.join(LAA_SCRIPTS, "measured_parts.json"), "r", encoding="utf-8") as f:
        measured_parts = json.load(f)
    with open(os.path.join(LAA_SCRIPTS, "palm.json"), "r", encoding="utf-8") as f:
        palm_shapes = json.load(f)
    with open(os.path.join(LAA_SCRIPTS, "hand_and_foot_muscles.json"), "r", encoding="utf-8") as f:
        hfm_shapes = json.load(f)
    with open(os.path.join(LAA_SCRIPTS, "limbs.json"), "r", encoding="utf-8") as f:
        limbs_data = json.load(f)
    limbs_shapes = limbs_data["shapes"]
    limbs_unit = limbs_data["unit"]

    # Collect target object map: za_name -> (atlas_id, layer, mat_name)
    targets = {}
    for za_name, aid, layer, mat_name in EXTRA_GIRDLE_WHITELIST:
        targets[za_name] = (aid or make_atlas_id(za_name, layer), layer, mat_name)

    # Pull everything inside Right upper limb & Right hand collections
    for cname in ("Right upper limb", "Right hand"):
        col = bpy.data.collections.get(cname)
        if not col:
            continue
        for o in col.all_objects:
            if o.type not in ("MESH", "CURVE"):
                continue
            if o.name in targets:
                continue
            layer, mat_name = classify_upper_limb_object(o)
            if layer is None:
                continue
            targets[o.name] = (make_atlas_id(o.name, layer), layer, mat_name)

    # Also grab upper-limb neurovascular branches from the whole scene that Z-Anatomy places outside Right upper limb
    for o in bpy.data.objects:
        if o.type not in ("MESH", "CURVE") or o.name in targets:
            continue
        nl = o.name.lower()
        if any(k in nl for k in ("artery", "vein", "nerve", "plexus")) and any(
            w in nl for w in (
                "brachial", "radial", "ulnar", "palmar", "digital", "interosseous",
                "cubital", "cephalic", "basilic", "axillary", "subclavian",
                "circumflex humeral", "musculocutaneous", "median", "suprascapular",
                "subscapular", "thoracodorsal", "metacarpal", "princeps", "indicis",
            )
        ):
            if any(bad in nl for bad in (
                "femoral", "tibial", "fibular", "plantar", "pedal", "toe", "foot", "gluteal", "iliac",
                "thoracic aorta", "internal thoracic", "intercostal", "pericard", "phrenic", "esophag",
                "bronch", "vag", "splanchnic", "facial", "temporal", "cervical", "ophthalmic", "maxillary",
                "mental", "alveolar", "lingual", "renal", "splenic", "hepatic", "gastric", "mesenteric",
                "ovarian", "testicular", "uterine", "pudendal", "obturator", "sciatic", "popliteal",
                "saphenous", "sural", "genicular", "patellar", "carotid", "jugular", "vertebral",
                "zygomatic", "infraorbital", "supraorbital", "occipital", "auricular", "laryngeal",
                "thyroid", "cranial", "median sacral", "median umbilical", "medial plantar", "lateral plantar",
                "left ",
            )):
                continue
            if o.name.endswith((".l", ".j", ".i", ".ol", ".or", ".il", ".ir")):
                continue
            sys_cols = {c.name for c in o.users_collection}
            if "5: Cardiovascular system" in sys_cols:
                layer = "L6" if any(k in nl for k in ("vein", "venous")) else "L5"
                mat_name = "Netter_Vein" if layer == "L6" else "Netter_Artery"
                targets[o.name] = (make_atlas_id(o.name, layer), layer, mat_name)
            elif "7: Nervous system & Sense organs" in sys_cols:
                targets[o.name] = (make_atlas_id(o.name, "L7"), "L7", "Netter_Nerve")

    # Remove replaced inaccurate Z-Anatomy meshes (replaced by measured_parts.json & palm.json)
    targets.pop("Cruciform part of fibrous sheath of digit of hand.r", None)

    extracted = []
    missing = []
    fixes_applied = []

    for za_name, (atlas_id, layer, mat_name) in sorted(targets.items()):
        base_name = za_name[:-2] if za_name.endswith(".r") else za_name
        src_obj = bpy.data.objects.get(za_name)

        # Pass 5 (highest precedence): limbs.json delta-encoded corrections
        if base_name in limbs_shapes and src_obj is not None:
            new_obj = make_mesh_from_limbs(base_name, limbs_shapes[base_name], limbs_unit, atlas_id, netter_mats, mat_name)
            source_tag = "z_anatomy+live_anatomy_atlas_limbs"
            fixes_applied.append(f"limbs:{za_name}")
        # Pass 3: palm.json existing replacements (Flexor/palmar arches, nerves)
        elif base_name in palm_shapes and base_name not in ("Palmar aponeurosis", "Thenar fascia", "Hypothenar fascia", "Common flexor tendon sheath"):
            me = make_mesh_from_flat_cm(atlas_id, palm_shapes[base_name], mirror=True)
            me.materials.append(netter_mats[mat_name])
            new_obj = bpy.data.objects.new(atlas_id, me)
            source_tag = "z_anatomy+live_anatomy_atlas_palm"
            fixes_applied.append(f"palm:{za_name}")
        # Pass 1: corrected_shapes.json (Flexor retinaculum, Palmaris longus)
        elif base_name in ("Flexor retinaculum of wrist", "Palmaris longus muscle") and src_obj is not None:
            me = make_mesh_from_flat_cm(atlas_id, corrected_shapes[base_name], mirror=True)
            if layer in ("L4a", "L4b"):
                transfer_tendon_materials_bvh(me, src_obj, netter_mats)
            else:
                me.materials.append(netter_mats[mat_name])
            new_obj = bpy.data.objects.new(atlas_id, me)
            source_tag = "z_anatomy+live_anatomy_atlas_corrected_shapes"
            fixes_applied.append(f"corrected:{za_name}")
        # Normal extraction from Z-Anatomy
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
            if layer in ("L4a", "L4b"):
                assign_muscle_materials_from_source(me, src_obj, netter_mats)
            else:
                me.materials.clear()
                me.materials.append(netter_mats[mat_name])
            new_obj = bpy.data.objects.new(atlas_id, me)
            source_tag = "z_anatomy_cc_by_sa_4"
        else:
            missing.append(za_name)
            continue

        new_obj["atlas_id"] = atlas_id
        new_obj["za_name"] = za_name
        new_obj["layer"] = layer
        new_obj["side"] = "M" if atlas_id.endswith(".M") else "R"
        new_obj["source"] = source_tag
        extracted.append(new_obj)

    # Pass 2: Add all 12 measured hand pulleys (measured_parts.json) -> L3
    for mname, mshape in measured_parts.items():
        if "pulley" not in mname.lower():
            continue
        aid = f"pulley.{_slug(mname)}.R"
        me = make_mesh_from_flat_cm(aid, mshape, mirror=True)
        me.materials.append(netter_mats["Netter_Ligament"])
        obj = bpy.data.objects.new(aid, me)
        obj["atlas_id"] = aid
        obj["za_name"] = f"{mname}.r"
        obj["layer"] = "L3"
        obj["side"] = "R"
        obj["source"] = "live_anatomy_atlas_measured_parts"
        extracted.append(obj)
        fixes_applied.append(f"pulley:{mname}")

    # Pass 3 (new palmar fascia/sheath overrides replacing Z-Anatomy glove mesh!)
    palm_new_map = [
        ("Palmar aponeurosis", "fascia.palmar_aponeurosis.R", "L8a", "Netter_Fascia"),
        ("Thenar fascia", "fascia.thenar.R", "L8a", "Netter_Fascia"),
        ("Hypothenar fascia", "fascia.hypothenar.R", "L8a", "Netter_Fascia"),
        ("Common flexor tendon sheath", "sheath.common_flexor_tendon.R", "L3", "Netter_Bursa"),
    ]
    # Remove any Z-Anatomy original with same atlas_id before inserting corrected palm version
    replace_aids = {aid for _, aid, _, _ in palm_new_map}
    extracted = [o for o in extracted if o["atlas_id"] not in replace_aids]
    for pname, aid, layer, mat_name in palm_new_map:
        if pname in palm_shapes:
            me = make_mesh_from_flat_cm(aid, palm_shapes[pname], mirror=True)
            me.materials.append(netter_mats[mat_name])
            obj = bpy.data.objects.new(aid, me)
            obj["atlas_id"] = aid
            obj["za_name"] = f"{pname}.r"
            obj["layer"] = layer
            obj["side"] = "R"
            obj["source"] = "live_anatomy_atlas_palm"
            extracted.append(obj)
            fixes_applied.append(f"palm_new:{pname}")

    # Pass 4: Merge missing palmar interossei (index & ring) into Palmar interossei muscles.r
    pi_obj = next((o for o in extracted if "palmar_interossei" in o["atlas_id"]), None)
    if pi_obj is not None:
        for hname, hshape in hfm_shapes.items():
            if hshape.get("part") == "Palmar interossei muscles":
                merge_hand_muscle_into_obj(pi_obj, hshape, netter_mats)
                fixes_applied.append(f"hfm:{hname}")

    # Add Nail plate.r to L8b
    nail_src = bpy.data.objects.get("Nail plate.r")
    if nail_src and nail_src.type == "MESH":
        me = bpy.data.meshes.new_from_object(nail_src.evaluated_get(depsgraph))
        me.transform(nail_src.matrix_world)
        me.name = "nail.hand.R_mesh"
        me.shade_smooth()
        me.materials.clear()
        me.materials.append(netter_mats["Netter_Nail"])
        nail_obj = bpy.data.objects.new("nail.hand.R", me)
        nail_obj["atlas_id"] = "nail.hand.R"
        nail_obj["za_name"] = "Nail plate.r"
        nail_obj["layer"] = "L8b"
        nail_obj["side"] = "R"
        nail_obj["source"] = "z_anatomy_cc_by_sa_4"
        extracted.append(nail_obj)

    # Build L8b seamless welded right upper-limb + hemithorax skin envelope!
    print("Welding L8b skin envelope from Z-Anatomy 9: Regions of human body...")
    bone_refs = [o for o in extracted if o.get("layer") in ("L1", "L1_contexto")]
    skin_obj, skin_used, skin_missing = build_skin_envelope(UPPER_LIMB_SKIN_PATCHES, depsgraph, netter_mats["Netter_Skin"], bone_refs)
    if skin_obj:
        skin_obj["atlas_id"] = "skin.upper_limb_thorax.R"
        skin_obj["za_name"] = "Right upper limb + hemithorax skin envelope (welded)"
        skin_obj["layer"] = "L8b"
        skin_obj["side"] = "R"
        skin_obj["source"] = "z_anatomy_regions_welded"
        extracted.append(skin_obj)
        print(f"  Built skin.upper_limb_thorax.R ({len(skin_obj.data.vertices)} verts, {len(skin_obj.data.polygons)} polys) from {len(skin_used)} patches. Missing: {skin_missing}")
    else:
        raise RuntimeError(f"Failed to build skin envelope! Missing: {skin_missing}")

    print("[T] Creating clean layer collections (skipping Startup deletion)...")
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
        c = bpy.data.collections.new(cname)
        col_objs[code] = c

    for o in extracted:
        col_objs[o["layer"]].objects.link(o)

    print("[T] Computing origin...")
    with open(LANDMARKS_JSON, "r", encoding="utf-8") as f:
        lm_raw = json.load(f)["items"]

    def three_to_blender(xyz):
        return Vector((xyz[0], -xyz[2], xyz[1]))

    hum_obj = by_id["bone.humerus.R"]
    scap_obj = by_id["bone.scapula.R"]
    lab_obj = by_id.get("labrum.glenoid.R")

    glenoid_lm_world = next((three_to_blender(x["male"]) for x in lm_raw if x["bone"] == "Scapula.r" and x["name"] == "Glenoid fossa"), None)
    labrum_center = sum((lab_obj.matrix_world @ Vector(c) for c in lab_obj.bound_box), Vector()) / 8.0 if lab_obj else glenoid_lm_world
    hum_pts = [hum_obj.matrix_world @ v.co for v in hum_obj.data.vertices]
    max_z = max(p.z for p in hum_pts)
    prox = [p for p in hum_pts if p.z > max_z - 0.045]
    med_x = max(p.x for p in prox)
    origin_world = Vector((med_x - 0.022, sum(p.y for p in prox) / len(prox), max_z - 0.023))

    print("[T] Building cartilage caps...")
    hum_cart = build_humeral_head_cartilage(hum_obj, labrum_center, netter_mats["Netter_Cartilage_Hyaline"])
    if hum_cart:
        hum_cart["atlas_id"] = "cartilage.humeral_head.R"
        hum_cart["za_name"] = "Articular cartilage of humeral head (reconstructed)"
        hum_cart["layer"] = "L2"
        hum_cart["side"] = "R"
        hum_cart["source"] = "anatomical_reconstruction"
        col_objs["L2"].objects.link(hum_cart)
        extracted.append(hum_cart)
        by_id["cartilage.humeral_head.R"] = hum_cart

    glen_cart = build_glenoid_cartilage(scap_obj, labrum_center, origin_world, netter_mats["Netter_Cartilage_Hyaline"])
    if glen_cart:
        glen_cart["atlas_id"] = "cartilage.glenoid_fossa.R"
        glen_cart["za_name"] = "Articular cartilage of glenoid fossa (reconstructed)"
        glen_cart["layer"] = "L2"
        glen_cart["side"] = "R"
        glen_cart["source"] = "anatomical_reconstruction"
        col_objs["L2"].objects.link(glen_cart)
        extracted.append(glen_cart)
        by_id["cartilage.glenoid_fossa.R"] = glen_cart

    print("[T] Translating meshes...")
    shift = -origin_world
    for o in extracted:
        o.data.transform(Matrix.Translation(shift))
        o.data.update()

    print("[T] Sealing L1 bones...")
    for o in col_objs["L1"].all_objects:
        if o.type == "MESH":
            seal_bone_mesh(o)

    print("[T] Building L0 landmarks...")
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
        band = [v for v in vs if abs(v.z - z_target) < 0.015]
        return sum(band, Vector()) / max(1, len(band))

    lm_records = []
    upper_bones_set = {"Clavicle.r", "Scapula.r", "Humerus.r", "Radius.r", "Ulna.r"}
    for x in lm_raw:
        bn = x.get("bone") or ""
        if bn in upper_bones_set or (bn.endswith(".r") and any(k in bn.lower() for k in ("scaphoid", "lunate", "triquet", "pisiform", "trapez", "capitate", "hamate", "metacarpal", "phalanx"))):
            pos = three_to_blender(x["male"]) + shift
            bone_short = bn.replace(".r", "").lower()
            lid = f"landmark.{_slug(bone_short)}.{_slug(x['name'])}.R"
            emp = bpy.data.objects.new(lid, None)
            emp.empty_display_type = "PLAIN_AXES"
            emp.empty_display_size = 0.007
            emp.location = pos
            emp["atlas_id"] = lid
            emp["bone"] = f"bone.{_slug(bone_short)}.R"
            emp["label_en"] = x["name"]
            emp["layer"] = "L0"
            emp["category"] = "bone_landmark"
            emp["side"] = "R"
            col_objs["L0"].objects.link(emp)
            lm_records.append({
                "atlas_id": lid,
                "bone": emp["bone"],
                "label_en": x["name"],
                "category": "bone_landmark",
                "pos_mm": [round(pos.x * 1000, 2), round(pos.y * 1000, 2), round(pos.z * 1000, 2)],
            })

    # Compute exact joint pivot centers from real bones
    pivot_gh = Vector((0.0, 0.0, 0.0))
    pivot_elbow = (obj_z_extreme("bone.humerus.R", high=False) + (obj_z_extreme("bone.radius.R", high=True) + obj_z_extreme("bone.ulna.R", high=True)) * 0.5) * 0.5
    pivot_wrist = (obj_z_extreme("bone.radius.R", high=False) + obj_z_extreme("bone.ulna.R", high=False)) * 0.5

    joint_pivots_mm = {
        "shoulder_gh": [round(c * 1000, 2) for c in pivot_gh],
        "elbow_trochlea": [round(c * 1000, 2) for c in pivot_elbow],
        "wrist_radiocarpal": [round(c * 1000, 2) for c in pivot_wrist],
    }

    for jid, jlabel, jpos in [
        ("pivot.shoulder_gh.R", "Glenohumeral joint pivot", pivot_gh),
        ("pivot.elbow_trochlea.R", "Elbow trochlea/capitellum pivot", pivot_elbow),
        ("pivot.wrist_radiocarpal.R", "Radiocarpal wrist pivot", pivot_wrist),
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

    # Add key surgical spaces / danger zones / portals
    lm_map = {r["label_en"]: Vector(r["pos_mm"]) / 1000.0 for r in lm_records}
    acromion_pt = lm_map.get("Acromion", Vector((-0.01, 0.0, 0.04)))
    coracoid_pt = lm_map.get("Coracoid process", Vector((0.03, -0.03, 0.01)))
    acromial_angle_pt = lm_map.get("Acromial angle", acromion_pt + Vector((-0.01, 0.02, -0.01)))
    bicip_pt = lm_map.get("Intertubercular sulcus", Vector((-0.01, -0.018, 0.0)))
    supraglen_pt = lm_map.get("Supraglenoid tubercle", Vector((0.025, 0.0, 0.01)))
    ax_nerve_c = obj_center("nerve.axillary.R")
    circ_post_c = obj_center("artery.posterior_circumflex_humeral.R")
    circ_scap_c = obj_center("artery.circumflex_scapular.R")
    deep_brach_c = obj_center("artery.deep_brachial.R")
    fr_c = obj_center("fascia.flexor_retinaculum_wrist.R")

    surgical_points = [
        ("landmark.space.quadrangular.R", "Quadrangular space (axillary n. + PCHA)", "anatomical_space", (ax_nerve_c + circ_post_c) * 0.5),
        ("landmark.space.triangular.R", "Triangular space (circumflex scapular a.)", "anatomical_space", circ_scap_c),
        ("landmark.space.triangular_interval.R", "Triangular interval (radial n. + deep brachial a.)", "anatomical_space", deep_brach_c),
        ("landmark.space.rotator_interval.R", "Rotator interval (SGHL + CHL + LHB)", "anatomical_space", (coracoid_pt + bicip_pt + supraglen_pt) / 3.0),
        ("landmark.space.carpal_tunnel.R", "Carpal tunnel (median n. + 9 flexor tendons)", "anatomical_space", fr_c + Vector((0, 0.008, 0))),
        ("landmark.danger.axillary_nerve_5cm.R", "Axillary nerve zone (~5-7 cm distal to acromion)", "danger_zone", Vector((acromion_pt.x - 0.018, acromion_pt.y + 0.015, acromion_pt.z - 0.055))),
        ("landmark.danger.musculocutaneous_6cm.R", "Musculocutaneous nerve (~6-8 cm distal to coracoid)", "danger_zone", coracoid_pt + Vector((-0.015, 0.005, -0.065))),
        ("landmark.danger.pin_arcade_frohse.R", "PIN / Arcade of Frohse (lateral elbow)", "danger_zone", pivot_elbow + Vector((-0.024, -0.006, -0.032))),
        ("landmark.danger.radial_artery_henry.R", "Radial artery + superficial radial n. (Henry plane)", "danger_zone", pivot_wrist + Vector((-0.018, -0.014, 0.065))),
        ("landmark.portal.posterior.R", "Posterior arthroscopic portal (soft spot)", "arthroscopic_portal", acromial_angle_pt + Vector((0.010, 0.016, -0.020))),
        ("landmark.portal.anterior_superior.R", "Anterior-superior arthroscopic portal", "arthroscopic_portal", (acromion_pt + coracoid_pt) * 0.5 + Vector((0.0, -0.022, -0.010))),
        ("landmark.portal.lateral.R", "Lateral portal (2 cm distal to acromion)", "arthroscopic_portal", acromion_pt + Vector((-0.022, -0.002, -0.020))),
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

    # Mathematical Axis Validation (HARD FAIL if violated!)
    clav_c = obj_center("bone.clavicle.R")
    scap_c = obj_center("bone.scapula.R")
    hum_c = obj_center("bone.humerus.R")
    rad_c = obj_center("bone.radius.R")
    uln_c = obj_center("bone.ulna.R")
    rad_dist = obj_z_extreme("bone.radius.R", high=False)
    uln_dist = obj_z_extreme("bone.ulna.R", high=False)
    scaph_c = obj_center("bone.scaphoid.R")
    olec_y = max(v.co.y for v in by_id["bone.ulna.R"].data.vertices if v.co.z > uln_c.z + 0.07)
    rad_head_ys = [v.co.y for v in by_id["bone.radius.R"].data.vertices if v.co.z > rad_c.z + 0.07]
    rad_head_y = sum(rad_head_ys) / max(1, len(rad_head_ys))
    phalanx_min_z = min(
        min(v.co.z for v in o.data.vertices)
        for o in col_objs["L1"].all_objects
        if o.type == "MESH" and "distal_phalanx" in o["atlas_id"]
    )
    gt_p = lm_map["Greater tubercle"]
    glen_p = lm_map["Glenoid fossa"]
    stern_p = lm_map["Sternal end"]

    checks = {
        "superior_Z_clavicle_above_humerus": clav_c.z > hum_c.z,
        "superior_Z_humerus_above_radius": hum_c.z > rad_c.z,
        "superior_Z_radius_above_scaphoid": rad_c.z > scaph_c.z,
        "superior_Z_scaphoid_above_distal_phalanx": scaph_c.z > phalanx_min_z,
        "posterior_Y_scapula_behind_clavicle": scap_c.y > clav_c.y,
        "posterior_Y_olecranon_behind_radial_head": olec_y > rad_head_y,
        "lateral_R_negX_gt_lt_glenoid": gt_p.x < glen_p.x,
        "medial_R_posX_glenoid_lt_sternal": glen_p.x < stern_p.x,
        "lateral_R_negX_radius_styloid_lt_ulna_styloid": rad_dist.x < uln_dist.x,
    }
    print("AXIS VALIDATION:", json.dumps(checks, indent=2))
    if not all(checks.values()):
        raise RuntimeError(f"AXIS VALIDATION FAILED: {checks}")

    # Verify critical orthopedic structures exist
    critical_ids = [
        "bone.clavicle.R", "bone.scapula.R", "bone.humerus.R", "bone.radius.R", "bone.ulna.R",
        "bone.scaphoid.R", "bone.lunate.R", "muscle.supraspinatus.R", "muscle.biceps_long_head.R",
        "muscle.brachioradialis.R", "muscle.pronator_quadratus.R", "nerve.axillary.R",
        "nerve.musculocutaneous.R", "nerve.radial.R", "nerve.median.R", "nerve.ulnar.R",
        "artery.axillary.R", "artery.brachial.R", "artery.radial.R", "artery.ulnar.R",
        "vein.cephalic.R", "fascia.flexor_retinaculum_wrist.R", "fascia.palmar_aponeurosis.R",
        "skin.upper_limb_thorax.R",
    ]
    present_aids = set(by_id.keys())
    missing_crit = [cid for cid in critical_ids if cid not in present_aids]
    print(f"Critical check: {len(critical_ids) - len(missing_crit)}/{len(critical_ids)} present. Missing: {missing_crit}")
    if missing_crit:
        raise RuntimeError(f"Missing critical structures: {missing_crit}")

    print("[T] Writing ONLY clean collections via bpy.data.libraries.write...")
    staging_blend = "/tmp/upper_limb_staging.blend"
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

    # Configure Netter_World with Light Path -> Is Camera Ray backdrop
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

    scene["atlas_region_id"] = "01_membro_superior"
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

    # Export 11 separate Vertex-AO baked Meshopt GLBs (on the in-memory scene; master .blend is already saved!)
    print("Exporting 11 split layer GLBs with Vertex AO + Meshopt...")
    glb_stats = export_split_layer_glbs(OUT_GLB_DIR)
    total_meshopt_mb = sum(v["meshopt_kb"] for v in glb_stats.values()) / 1024.0
    print(f"TOTAL Meshopt GLB size across all {len(glb_stats)} layers: {total_meshopt_mb:.2f} MB")

    report = {
        "region_id": "01_membro_superior",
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
