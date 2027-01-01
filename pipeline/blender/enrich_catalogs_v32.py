#!/usr/bin/env python3
"""Enriquece e audita os 3 catálogos do Open Ortho Atlas para v3.2.0:

- 100% ``name_la`` + ``ta2_id`` (via TA2.csv oficial + mapa manual de 35 estruturas)
- 100% ``name_pt`` em português do Brasil padrão TEOT/SBOT (Acordo Ortográfico 2009)
- 100% ``label_pt`` nos 403 landmarks (TA2.csv + mapa manual dos 44 marcos cirúrgicos)
- 100% metadados anatômicos (origem, inserção, inervação, vascularização, ação)
  nas 200 malhas musculares/tendíneas (L4a + L4b)
- Metadados neurovasculares curados em 86 malhas críticas (L5 + L7),
  preservando integralmente ``clinical_notes`` e ``danger_alert`` existentes
- Espelhamento idêntico para:
  1. open-ortho-atlas/data/<region>/<region>_catalog.json
  2. open-ortho-atlas/apps/web/public/data/<region>_catalog.json
  3. atlas-ortopedico-3d/regioes/<dir>/<dir>_catalog.json
- Auto-auditoria estrita (exit != 0 se restar qualquer lacuna)
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent
STAGING_ROOT = Path("/home/antigravity/atlas-ortopedico-3d")
TA2_CSV = STAGING_ROOT / "_vendor" / "TA2.csv"

sys.path.insert(0, str(SCRIPT_DIR))
from muscle_metadata_pt import MUSCLE_METADATA_PT  # noqa: E402
from neurovascular_metadata_pt import NEUROVASCULAR_METADATA_PT  # noqa: E402

REGIONS = [
    (
        "upper_limb",
        REPO_ROOT / "data" / "upper_limb" / "upper_limb_catalog.json",
        REPO_ROOT / "apps" / "web" / "public" / "data" / "upper_limb_catalog.json",
        STAGING_ROOT / "regioes" / "01_membro_superior" / "01_membro_superior_catalog.json",
    ),
    (
        "lower_limb",
        REPO_ROOT / "data" / "lower_limb" / "lower_limb_catalog.json",
        REPO_ROOT / "apps" / "web" / "public" / "data" / "lower_limb_catalog.json",
        STAGING_ROOT / "regioes" / "02_membro_inferior" / "02_membro_inferior_catalog.json",
    ),
    (
        "spine",
        REPO_ROOT / "data" / "spine" / "spine_catalog.json",
        REPO_ROOT / "apps" / "web" / "public" / "data" / "spine_catalog.json",
        STAGING_ROOT / "regioes" / "03_coluna_vertebral" / "03_coluna_vertebral_catalog.json",
    ),
]

# 35 estruturas que não possuem match exato no TA2.csv: (name_la, name_pt)
MANUAL_TA2_AND_PT: dict[str, tuple[str, str]] = {
    # Upper limb (24)
    "cartilage.glenoid_fossa": (
        "Cartilago articularis cavitatis glenoidalis",
        "Cartilagem articular da cavidade glenoidal",
    ),
    "cartilage.humeral_head": (
        "Cartilago articularis capitis humeri",
        "Cartilagem articular da cabeça do úmero",
    ),
    "bursa.coracobrachial": (
        "Bursa musculi coracobrachialis",
        "Bursa coracobraquial",
    ),
    "bursa.subcutaneous_acromial_bursa": (
        "Bursa subcutanea acromialis",
        "Bursa acromial subcutânea",
    ),
    "pulley.a1_pulley_of_fingers_of_hand": (
        "Pars anularis vaginae fibrosae digitorum manus (A1)",
        "Polia anular A1 dos dedos (2º–5º)",
    ),
    "pulley.a1_pulley_of_thumb": (
        "Pars anularis vaginae fibrosae pollicis (A1)",
        "Polia anular A1 do polegar",
    ),
    "pulley.a2_pulley_of_fingers_of_hand": (
        "Pars anularis vaginae fibrosae digitorum manus (A2)",
        "Polia anular A2 dos dedos (2º–5º)",
    ),
    "pulley.a2_pulley_of_thumb": (
        "Pars anularis vaginae fibrosae pollicis (A2)",
        "Polia anular A2 do polegar",
    ),
    "pulley.a3_pulley_of_fingers_of_hand": (
        "Pars anularis vaginae fibrosae digitorum manus (A3)",
        "Polia anular A3 dos dedos (2º–5º)",
    ),
    "pulley.a4_pulley_of_fingers_of_hand": (
        "Pars anularis vaginae fibrosae digitorum manus (A4)",
        "Polia anular A4 dos dedos (2º–5º)",
    ),
    "pulley.a5_pulley_of_fingers_of_hand": (
        "Pars anularis vaginae fibrosae digitorum manus (A5)",
        "Polia anular A5 dos dedos (2º–5º)",
    ),
    "pulley.c1_pulley_of_fingers_of_hand": (
        "Pars cruciformis vaginae fibrosae digitorum manus (C1)",
        "Polia cruciforme C1 dos dedos (2º–5º)",
    ),
    "pulley.c2_pulley_of_fingers_of_hand": (
        "Pars cruciformis vaginae fibrosae digitorum manus (C2)",
        "Polia cruciforme C2 dos dedos (2º–5º)",
    ),
    "pulley.c3_pulley_of_fingers_of_hand": (
        "Pars cruciformis vaginae fibrosae digitorum manus (C3)",
        "Polia cruciforme C3 dos dedos (2º–5º)",
    ),
    "pulley.oblique_pulley_of_thumb": (
        "Pars obliqua vaginae fibrosae pollicis",
        "Polia oblíqua do polegar",
    ),
    "pulley.variable_annular_pulley_of_thumb": (
        "Pars anularis variabilis vaginae fibrosae pollicis (Av)",
        "Polia anular variável (Av) do polegar",
    ),
    "sheath.tendon_sheath_of_extensor_digiti_minimi_manus": (
        "Vagina tendinis musculi extensoris digiti minimi",
        "Bainha tendínea do extensor do dedo mínimo",
    ),
    "sheath.tendon_sheath_of_extensors_carpi_radialis": (
        "Vagina tendinum musculorum extensorum carpi radialium",
        "Bainha tendínea dos extensores radiais do carpo",
    ),
    "muscle.pectoralis_major_abdominal": (
        "Pars abdominalis musculi pectoralis majoris",
        "Porção abdominal do músculo peitoral maior",
    ),
    "artery.ulnar_recurrent_artery": (
        "Arteria recurrens ulnaris",
        "Artéria recorrente ulnar",
    ),
    "nerve.communicating_branch_of_median_nerve_with_ulnar_nerve": (
        "Ramus communicans nervi mediani cum nervo ulnari",
        "Ramo comunicante entre os nervos mediano e ulnar",
    ),
    "fascia.hypothenar": (
        "Fascia hypothenaris",
        "Fáscia hipotenar",
    ),
    "fascia.thenar": (
        "Fascia thenaris",
        "Fáscia tenar",
    ),
    "skin.upper_limb_thorax": (
        "Integumentum commune membri superioris dextri et hemithoracis",
        "Pele — Hemitórax e membro superior direito",
    ),
    # Lower limb (10)
    "cartilage.femoral_head": (
        "Cartilago articularis capitis femoris",
        "Cartilagem articular da cabeça femoral",
    ),
    "bursa.iliopectineal_bursa": (
        "Bursa iliopectinea",
        "Bursa iliopectínea",
    ),
    "bursa.subfacial_prepatellar_bursa": (
        "Bursa subfascialis prepatellaris",
        "Bursa pré-patelar subfascial",
    ),
    "bursa.trochanteric_bursa_of_gluteus_medius_muscle": (
        "Bursa trochanterica musculi glutei medii",
        "Bursa trocantérica do músculo glúteo médio",
    ),
    "ligament.frenula_capsulae": (
        "Frenula capsulae (retinacula Weitbrechti)",
        "Frênulos capsulares do colo femoral (retináculos de Weitbrecht)",
    ),
    "tendon.quadriceps": (
        "Tendo musculi quadricipitis femoris",
        "Tendão do quadríceps femoral",
    ),
    "muscle.adductor_minimus": (
        "Musculus adductor minimus",
        "Músculo adutor mínimo",
    ),
    "muscle.opponens_digiti_minimi_muscle_of_foot": (
        "Musculus opponens digiti minimi pedis",
        "Músculo oponente do quinto dedo do pé",
    ),
    "artery.middle_genicular_artery": (
        "Arteria genus media",
        "Artéria genicular média",
    ),
    "skin.lower_limb_pelvis": (
        "Integumentum commune membri inferioris dextri et hemipelvis",
        "Pele — Hemipelve e membro inferior direito",
    ),
    # Spine (1)
    "skin.spine_back": (
        "Integumentum commune dorsi, cervicis posterioris et regionis sacralis",
        "Pele — Região posterior do pescoço, dorso e sacro",
    ),
}

# Correções explícitas de name_pt (onde o TA2 traz latim/inglês/tradução ruim ou ortografia antiga)
CURATED_PT_OVERRIDES: dict[str, str] = {
    # Upper limb
    "muscle.extensor_carpi_radialis_brevis": "Extensor radial curto do carpo",
    "muscle.extensor_carpi_radialis_longus": "Extensor radial longo do carpo",
    "muscle.extensor_digiti_minimi": "Extensor do dedo mínimo",
    "muscle.extensor_digitorum": "Extensor dos dedos da mão",
    "muscle.flexor_carpi_radialis": "Músculo flexor radial do carpo (FCR)",
    "muscle.extensor_indicis": "Extensor do dedo indicador",
    "muscle.extensor_pollicis_brevis": "Extensor curto do polegar",
    "muscle.extensor_pollicis_longus": "Extensor longo do polegar",
    "muscle.flexor_pollicis_longus": "Flexor longo do polegar",
    "muscle.supinator": "Supinador",
    "muscle.rhomboid_major": "Romboide maior",
    "muscle.rhomboid_minor": "Romboide menor",
    "muscle.deltoid_acromial": "Deltoide — Porção Acromial (Média)",
    "muscle.deltoid_clavicular": "Deltoide — Porção Clavicular (Anterior)",
    "muscle.deltoid_spinal": "Deltoide — Porção Espinal (Posterior)",
    "muscle.deep_head_of_flexor_pollicis_brevis": "Cabeça profunda do flexor curto do polegar",
    "muscle.deep_head_of_pronator_teres": "Cabeça profunda do pronador redondo",
    "muscle.dorsal_interossei_muscles_of_hand": "Interósseos dorsais da mão",
    "muscle.flexor_digiti_minimi_of_hand": "Flexor do dedo mínimo da mão",
    "muscle.humeral_head_of_extensor_carpi_ulnaris": "Cabeça umeral do extensor ulnar do carpo",
    "muscle.humero_ulnar_head_of_flexor_digitorum_superficialis": "Cabeça umeroulnar do flexor superficial dos dedos",
    "muscle.lumbrical_muscles_of_hand": "Lumbricais da mão",
    "muscle.opponens_digiti_minimi_muscle_of_hand": "Oponente do dedo mínimo da mão",
    "muscle.palmar_interossei": "Interósseos palmares",
    "muscle.pectoralis_major_clavicular": "Porção clavicular do peitoral maior",
    "muscle.pectoralis_major_sternocostal": "Porção esternocostal do peitoral maior",
    "muscle.radial_head_of_flexor_digitorum_superficialis": "Cabeça radial do flexor superficial dos dedos",
    "muscle.superficial_head_of_pronator_teres": "Cabeça superficial do pronador redondo",
    "muscle.ulnar_head_of_extensor_carpi_ulnaris": "Cabeça ulnar do extensor ulnar do carpo",
    "muscle.pectoralis_major_abdominal": "Porção abdominal do peitoral maior",
    "nerve.accessory_xi": "Nervo acessório (NC XI)",
    "labrum.glenoid": "Lábio glenoidal",
    "fascia.deltoid": "Fáscia deltoidea",
    "bone.trapezoid": "Trapezoide",
    "ligament.conoid": "Ligamento conoide",
    "ligament.trapezoid": "Ligamento trapezoide",
    # Lower limb
    "bone.talus": "Tálus",
    "bone.cuboid": "Cuboide",
    "bursa.anserine_bursa": "Bursa anserina (pata de ganso)",
    "bursa.semimembranosus_bursa": "Bursa do músculo semimembranoso",
    "muscle.adductor_longus": "Adutor longo",
    "muscle.adductor_brevis": "Adutor curto",
    "muscle.adductor_magnus": "Adutor magno",
    "muscle.extensor_digitorum_longus": "Extensor longo dos dedos do pé",
    "muscle.extensor_digitorum_brevis": "Extensor curto dos dedos do pé",
    "muscle.extensor_hallucis_brevis": "Extensor curto do hálux",
    "muscle.extensor_hallucis_longus": "Extensor longo do hálux",
    "muscle.fibularis_brevis": "Fibular curto",
    "muscle.fibularis_longus": "Fibular longo",
    "muscle.fibularis_tertius": "Fibular terceiro",
    "muscle.flexor_digitorum_brevis": "Flexor curto dos dedos do pé",
    "muscle.flexor_digitorum_longus": "Flexor longo dos dedos do pé",
    "muscle.flexor_hallucis_longus": "Flexor longo do hálux",
    "muscle.flexor_digiti_minimi_of_foot": "Flexor do quinto dedo do pé",
    "muscle.dorsal_interossei_muscles_of_foot": "Interósseos dorsais do pé",
    "muscle.inferior_gemellus": "Gêmeo inferior",
    "muscle.superior_gemellus": "Gêmeo superior",
    "muscle.lumbrical_muscles_of_foot": "Lumbricais do pé",
    "muscle.plantar_interossei": "Interósseos plantares",
    "muscle.psoas_major": "Psoas maior",
    "muscle.quadratus_plantae": "Quadrado plantar",
    "muscle.tendon_of_extensor_digitorum_longus": "Tendão do extensor longo dos dedos do pé",
    "fascia.lata": "Fáscia lata",
    "nail.foot": "Lâmina ungueal (pé)",
    "nail.hand": "Lâmina ungueal (mão)",
    "meniscus.anterior_meniscotibial_ligament_lateral_meniscus": "Ligamento meniscotibial anterior (menisco lateral)",
    "meniscus.anterior_meniscotibial_ligament_medial_meniscus": "Ligamento meniscotibial anterior (menisco medial)",
    "meniscus.posterior_meniscotibial_ligament_lateral_meniscus": "Ligamento meniscotibial posterior (menisco lateral)",
    "meniscus.posterior_meniscotibial_ligament_medial_meniscus": "Ligamento meniscotibial posterior (menisco medial)",
    "sheath.tendon_sheath_of_tibialis_anterior": "Bainha tendínea do tibial anterior",
    "ligament.calcaneocuboid_ligament": "Ligamento calcaneocuboide",
    "ligament.cuneocuboid_interosseous_ligament": "Ligamento cuneocuboide interósseo",
    "ligament.dorsal_calcaneocuboid_ligament": "Ligamento calcaneocuboide dorsal",
    "ligament.dorsal_cuneocuboid_ligament": "Ligamento cuneocuboide dorsal",
    "ligament.intersesamoid_ligament": "Ligamento intersesamoide",
    "ligament.plantar_calcaneocuboid_ligament": "Ligamento calcaneocuboide plantar",
    "ligament.plantar_cuneocuboid_ligament": "Ligamento cuneocuboide plantar",
    "bone.sesamoid_bones_of_foot": "Ossos sesamoides do pé",
    # Spine
    "bone.atlas_c1": "Atlas (C1)",
    "bone.axis_c2": "Áxis (C2)",
    "bone.coccyx": "Cóccix",
    "bone.vertebra_t10": "Vértebra T10",
    "bone.vertebra_t11": "Vértebra T11",
    "cartilage.sacrococcygeal_symphysis": "Sínfise sacrococcígea",
    "muscle.ascending_part_of_trapezius": "Porção ascendente do trapézio",
    "muscle.descending_part_of_trapezius": "Porção descendente do trapézio",
    "muscle.transverse_part_of_trapezius": "Porção transversa do trapézio",
    "muscle.latissimus_dorsi": "Latíssimo do dorso",
    "muscle.levator_scapulae": "Levantador da escápula",
    "muscle.rotatores": "Rotadores",
    "muscle.sternocleidomastoid": "Esternocleidomastoideo",
    "muscle.dorsal_parts_of_lateral_intertransversarii_lumborum": "Partes dorsais dos intertransversários laterais lombares",
    "muscle.ventral_parts_of_lateral_intertransversarii_lumborum": "Partes ventrais dos intertransversários laterais lombares",
    "muscle.iliocostalis_colli": "Iliocostal cervical",
    "muscle.iliocostalis_lumborum": "Iliocostal lombar",
    "muscle.iliocostalis_thoracis": "Iliocostal torácico",
    "muscle.interspinales_colli": "Interespinais cervicais",
    "muscle.interspinales_lumborum": "Interespinais lombares",
    "muscle.interspinales_thoracis": "Interespinais torácicos",
    "muscle.longissimus_capitis": "Longuíssimo da cabeça",
    "muscle.longissimus_colli": "Longuíssimo cervical",
    "muscle.longissimus_thoracis": "Longuíssimo torácico",
    "muscle.longus_capitis": "Longo da cabeça",
    "muscle.longus_colli": "Longo do pescoço",
    "muscle.multifidus_colli": "Multífido cervical",
    "muscle.multifidus_lumborum": "Multífido lombar",
    "muscle.multifidus_thoracis": "Multífido torácico",
    "muscle.quadratus_lumborum": "Quadrado lombar",
    "muscle.scalenus_anterior": "Escaleno anterior",
    "muscle.scalenus_medius": "Escaleno médio",
    "muscle.scalenus_posterior": "Escaleno posterior",
    "muscle.semispinalis_colli": "Semispinal cervical",
    "muscle.semispinalis_thoracis": "Semispinal torácico",
    "muscle.serratus_posterior_inferior": "Serrátil posterior inferior",
    "muscle.serratus_posterior_superior": "Serrátil posterior superior",
    "muscle.spinalis_capitis": "Espinal da cabeça",
    "muscle.spinalis_colli": "Espinal cervical",
    "muscle.spinalis_thoracis": "Espinal torácico",
    "muscle.splenius_capitis": "Esplênio da cabeça",
    "muscle.splenius_colli": "Esplênio cervical",
    "nerve.cauda_equina": "Cauda equina",
}

# 44 landmarks cirúrgicos/especiais sem match exato no TA2.csv
MANUAL_LANDMARKS_PT: dict[str, str] = {
    # Upper limb (15)
    "pivot.shoulder_gh.R": "Pivô articular glenoumeral",
    "pivot.elbow_trochlea.R": "Pivô do cotovelo (tróclea/capítulo)",
    "pivot.wrist_radiocarpal.R": "Pivô radiocarpal do punho",
    "landmark.space.quadrangular.R": "Espaço quadrangular (n. axilar + a. circunflexa umeral post.)",
    "landmark.space.triangular.R": "Espaço triangular (a. circunflexa da escápula)",
    "landmark.space.triangular_interval.R": "Intervalo triangular (n. radial + a. braquial profunda)",
    "landmark.space.rotator_interval.R": "Intervalo dos rotadores (LGSU + LCU + CLB)",
    "landmark.space.carpal_tunnel.R": "Túnel do carpo (n. mediano + 9 tendões flexores)",
    "landmark.danger.axillary_nerve_5cm.R": "Zona do nervo axilar (~5–7 cm distal ao acrômio)",
    "landmark.danger.musculocutaneous_6cm.R": "Nervo musculocutâneo (~6–8 cm distal ao coracoide)",
    "landmark.danger.pin_arcade_frohse.R": "NIP / Arcada de Frohse (cotovelo lateral)",
    "landmark.danger.radial_artery_henry.R": "Artéria radial + ramo superficial radial (plano de Henry)",
    "landmark.portal.posterior.R": "Portal artroscópico posterior (soft spot)",
    "landmark.portal.anterior_superior.R": "Portal artroscópico anterossuperior",
    "landmark.portal.lateral.R": "Portal artroscópico lateral (2 cm distal ao acrômio)",
    # Lower limb (20)
    "landmark.femur.third_trochanter.R": "Terceiro trocânter",
    "landmark.hip_bone.posterior_obturator_tubercle.R": "Tubérculo obturatório posterior",
    "pivot.hip_center.R": "Centro do quadril (pivô da cabeça femoral)",
    "pivot.knee_bicondylar.R": "Pivô bicondilar do joelho",
    "pivot.ankle_talar_dome.R": "Pivô do tornozelo (domo talar)",
    "pivot.subtalar_joint.R": "Pivô da articulação subtalar",
    "landmark.danger.sciatic_piriformis.R": "Nervo ciático (incisura isquiática maior / piriforme)",
    "landmark.danger.superior_gluteal_5cm.R": "Feixe glúteo superior (~5 cm acima do trocânter maior)",
    "landmark.danger.lfcn_asis.R": "Nervo cutâneo femoral lateral (1–2 cm medial à EIAS)",
    "landmark.danger.common_fibular_neck.R": "Nervo fibular comum (colo da fíbula)",
    "landmark.danger.popliteal_artery.R": "Artéria poplítea (linha média posterior do joelho)",
    "landmark.danger.superficial_fibular_ankle.R": "Nervo fibular superficial (perna anterolateral distal)",
    "landmark.danger.sural_retromalleolar.R": "Nervo sural + veia safena parva (retromaleolar lateral)",
    "landmark.portal.knee_anterolateral.R": "Portal artroscópico anterolateral do joelho",
    "landmark.portal.knee_anteromedial.R": "Portal artroscópico anteromedial do joelho",
    "landmark.portal.ankle_anterolateral.R": "Portal anterolateral do tornozelo (lat. ao fibular terceiro)",
    "landmark.portal.ankle_anteromedial.R": "Portal anteromedial do tornozelo (med. ao tibial anterior)",
    "landmark.space.femoral_triangle.R": "Triângulo femoral (NAVEL: Nervo, Artéria, Veia)",
    "landmark.space.popliteal_fossa.R": "Fossa poplítea (n. tibial / v. e a. poplíteas)",
    "landmark.space.tarsal_tunnel.R": "Túnel do tarso (retromaleolar medial)",
    # Spine (9)
    "lm.atlas_c1_canal_for_vertebral_artery.M": "Canal da artéria vertebral",
    "pivot.lumbosacral_l5_s1.M": "Pivô lombossacral L5–S1",
    "pivot.lumbar_l4_l5.M": "Pivô lombar L4–L5",
    "pivot.lumbar_l2_l3.M": "Pivô lombar L2–L3",
    "pivot.thoracolumbar_t12_l1.M": "Pivô toracolombar T12–L1",
    "pivot.thoracic_t7.M": "Pivô torácico T7",
    "pivot.cervicothoracic_c7_t1.M": "Pivô cervicotorácico C7–T1",
    "pivot.cervical_c5.M": "Pivô cervical C5",
    "pivot.cervical_c1_c2.M": "Pivô cervical C1–C2",
}

ORTHO_REPLACEMENTS = [
    (r"\besternocleidomastóideo\b", "esternocleidomastoideo"),
    (r"\binteresamóide\b", "intersesamoide"),
    (r"\bcalcaneocubóide\b", "calcaneocuboide"),
    (r"\bcuneocubóide\b", "cuneocuboide"),
    (r"\bsupraestilóide\b", "supraestiloide"),
    (r"\bcoracóide\b", "coracoide"),
    (r"\bconóide\b", "conoide"),
    (r"\bcubóide\b", "cuboide"),
    (r"\bdeltóide\b", "deltoide"),
    (r"\bestilóide\b", "estiloide"),
    (r"\bglenóide\b", "glenoide"),
    (r"\brombóide\b", "romboide"),
    (r"\btrapezóide\b", "trapezoide"),
    (r"\bsesamóides\b", "sesamoides"),
    (r"\bsesamóide\b", "sesamoide"),
    (r"\bescafóide\b", "escafoide"),
    (r"\bodontoíde\b", "odontoide"),
    (r"\bodontóide\b", "odontoide"),
    (r"\bxifóide\b", "xifoide"),
    (r"\bmastóide\b", "mastoide"),
    (r"\bcóndilo\b", "côndilo"),
    (r"\bepicóndilo\b", "epicôndilo"),
    (r"\bfémur\b", "fêmur"),
    (r"\bgémeo\b", "gêmeo"),
    (r"\bgémeos\b", "gêmeos"),
    (r"\bhúmero\b", "úmero"),
    (r"\bperónio\b", "fíbula"),
    (r"\bperôneo\b", "fibular"),
    (r"\btalus\b", "tálus"),
    (r"\bVertebra\b", "Vértebra"),
    (r"\bFascia\b", "Fáscia"),
    (r"óide\b", "oide"),
    (r"óides\b", "oides"),
    (r"éia\b", "eia"),
    (r"éias\b", "eias"),
    (r"\s+principal\b", " maior"),
]

# Regex para detectar vazamento de inglês/latim/híbridos em PT-BR
BAD_PT_RE = re.compile(
    r"\b(of|the|and|with|muscle|muscles|ligament|ligaments|artery|arteries|vein|veins|"
    r"nerve|nerves|sheath|pulley|joint|bone|bones|digiti|minimi|carpi|radialis|ulnaris|"
    r"pollicis|hallucis|digitorum|longus|brevis|femoris|brachii|colli|lumborum|thoracis|"
    r"capitis|major|minor|magnus|minimus|anserine|semimembranosus|fibularis|bursa_of|"
    r"envelope|nail|plate|foot|hand|finger|thumb|toe|regions|human|back|body|neck|head|"
    r"deep|anteriorly|posteriorly|ascending|descending|transverse|dorsal_parts|"
    r"ventral_parts|costotransverse|radiate|sacro-iliac|interosseous|"
    r"twelfth|first|second|third|fourth|fifth|right|left|rotatores|psoas_major|talus|"
    r"vertebra|fascia)\b",
    re.I,
)
# Palavras válidas no português que não devem disparar alarme (ex.: "Fáscia", "Vértebra", "Tálus" têm acento, mas
# regex com \b é case-insensitive sem distinguir acento somente quando a palavra não tem acento).
# Para evitar falso positivo em "bursa" ou "fascia" sem acento, garantimos também OLD_ORTHO_RE:
OLD_ORTHO_RE = re.compile(
    r"(óide|éia|fémur|cóndilo|epicóndilo|perónio|perôneo|gémeo|húmero|Vertebra |Fascia )",
)
INVERTED_HYBRID_RE = re.compile(
    r"\S+\s+(?:Fáscia|Ligamento|Ligamentos|Artéria|Artérias|Veia|Veias|"
    r"Nervo|Nervos|Músculo|Músculos|Tendão|Bursa|Bolsa|Cápsula|Cartilagem|"
    r"Disco|Osso|Ossos|Bainha|Polia)(?:\s*\([ED]\))?$"
)

LEGIT_SAME_AS_EN = {
    "ulna",
    "atlas (c1)",
    "fêmur",
    "sacro",
    "clavícula",
    "escápula",
    "tíbia",
    "patela",
}


def load_ta2() -> dict[str, tuple[str, str, str, str]]:
    ta2: dict[str, tuple[str, str, str, str]] = {}
    with TA2_CSV.open("r", encoding="utf-8-sig", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if line.startswith('"') and line.endswith('"'):
                line = line[1:-1]
            parts = line.split(";")
            if len(parts) >= 6 and parts[0] != "TA2ID":
                tid, en, la, pt = parts[0].strip(), parts[1].strip(), parts[2].strip(), parts[5].strip()
                if en:
                    ta2[en.lower()] = (tid, en, la, pt)
    return ta2


def normalize_en(s: str) -> str:
    s = s.strip()
    s = re.sub(r"\.[lr]$", "", s, flags=re.I).strip()
    s = re.sub(r"\s*\((?:L|R|Left|Right|Esq\.|Dir\.)\)\s*$", "", s, flags=re.I).strip()
    if s.count("(") > s.count(")"):
        s = s + ")"
    s = re.sub(r"\s+", " ", s)
    return s


def match_case(src: str, repl: str) -> str:
    if src.isupper():
        return repl.upper()
    if src and src[0].isupper():
        return repl[0].upper() + repl[1:]
    return repl


def normalize_pt_br(text: str) -> str:
    out = re.sub(r"\s+", " ", text).strip()
    if out.count("(") > out.count(")"):
        out += ")"
    # Remove eventuais espaços antes de pontuação
    out = re.sub(r"\s+\)", ")", out)
    # Normalização ortográfica pós-2009
    for pat, repl in ORTHO_REPLACEMENTS:
        out = re.sub(pat, lambda m, r=repl: match_case(m.group(0), r), out, flags=re.I)
    # Corrige "sacro-iliac" / "sacro-ilíac" -> "sacroilíac"
    out = re.sub(r"sacro-ilíac", "sacroilíac", out, flags=re.I)
    # Corrige "Músculo" duplicado ou minúscula no início
    if out and out[0].islower():
        out = out[0].upper() + out[1:]
    # Remove "Principal" acidental se já vier após "Rombóide" -> "Romboide maior"
    out = out.replace("Romboide maior maior", "Romboide maior")
    return out


def strip_side_suffix(atlas_id: str) -> str:
    return re.sub(r"\.[RLM]$", "", atlas_id)


def strip_pt_side(text: str) -> str:
    return re.sub(r"\s*\([ED]\)\s*$", "", text).strip()


def is_clean_existing_pt(pt_raw: str, en_clean: str) -> bool:
    pt = strip_pt_side(pt_raw)
    if not pt:
        return False
    if pt.count("(") != pt.count(")"):
        return False
    if INVERTED_HYBRID_RE.search(pt):
        return False
    if OLD_ORTHO_RE.search(pt):
        return False
    if BAD_PT_RE.search(pt):
        return False
    if pt.lower() == en_clean.lower() and pt.lower() not in LEGIT_SAME_AS_EN:
        return False
    if "@" in pt or "?" in pt:
        return False
    return True


def lookup_ta2(ta2: dict[str, tuple[str, str, str, str]], en_clean: str):
    key = en_clean.lower()
    hit = ta2.get(key)
    if hit:
        return hit
    if key.endswith(" muscle"):
        return ta2.get(key[:-7].strip())
    return ta2.get(key + " muscle")


def main() -> None:
    ta2 = load_ta2()
    print(f"TA2.csv carregado: {len(ta2)} chaves únicas em inglês")

    # Contadores globais de auditoria
    tot_structs = 0
    tot_ta2_hits = 0
    tot_manual_la = 0
    tot_lm = 0
    tot_lm_ta2 = 0
    tot_lm_manual = 0
    tot_muscles = 0
    tot_nv_enriched = 0
    before_clin = 0
    before_dang = 0
    after_clin = 0
    after_dang = 0

    all_errors: list[str] = []

    for region_key, canon_path, web_path, drive_path in REGIONS:
        data = json.loads(canon_path.read_text(encoding="utf-8"))
        data["version"] = "3.2.0"

        reg_clin_b = sum(1 for s in data["structures"] if s.get("clinical_notes"))
        reg_dang_b = sum(1 for s in data["structures"] if s.get("danger_alert"))
        before_clin += reg_clin_b
        before_dang += reg_dang_b

        # --- Estruturas ---
        for s in data["structures"]:
            tot_structs += 1
            aid = s["atlas_id"]
            base = strip_side_suffix(aid)

            # 1) Normaliza name_en
            if base == "skin.spine_back":
                s["name_en"] = "Posterior neck, back and sacral skin envelope"
            else:
                s["name_en"] = normalize_en(s["name_en"])
            en_clean = s["name_en"]

            # 2) TA2 lookup -> name_la e ta2_id
            hit = lookup_ta2(ta2, en_clean)
            if hit:
                tid, _ten, tla, tpt = hit
                s["name_la"] = tla
                s["ta2_id"] = f"TA2:{tid}"
                tot_ta2_hits += 1
            elif base in MANUAL_TA2_AND_PT:
                mla, mpt = MANUAL_TA2_AND_PT[base]
                s["name_la"] = mla
                s.pop("ta2_id", None)
                tpt = mpt
                tot_manual_la += 1
            else:
                all_errors.append(f"[{region_key}] sem TA2/manual para {aid} ({en_clean})")
                tpt = ""

            # 3) name_pt 100% PT-BR (Acordo Ortográfico 2009)
            cur_pt = s.get("name_pt", "")
            if base in CURATED_PT_OVERRIDES:
                pt_final = CURATED_PT_OVERRIDES[base]
            elif base in MANUAL_TA2_AND_PT:
                pt_final = MANUAL_TA2_AND_PT[base][1]
            elif is_clean_existing_pt(cur_pt, en_clean):
                pt_final = normalize_pt_br(strip_pt_side(cur_pt))
            elif tpt and not BAD_PT_RE.search(tpt):
                pt_final = normalize_pt_br(tpt)
            else:
                all_errors.append(f"[{region_key}] name_pt inválido para {aid}: cur={cur_pt!r}, ta2={tpt!r}")
                pt_final = normalize_pt_br(tpt or strip_pt_side(cur_pt))

            # Uniformiza lateralidade (E)/(D) na coluna vertebral sem duplicar "esquerda/direita"
            if region_key == "spine" and s.get("side") in ("L", "R"):
                suf = " (E)" if s["side"] == "L" else " (D)"
                pt_clean = strip_pt_side(pt_final)
                pt_clean = re.sub(r"\s+(?:esquerd[ao]|direit[ao])$", "", pt_clean, flags=re.I).strip()
                pt_final = pt_clean + suf

            s["name_pt"] = pt_final

            # 4) Metadados musculares (100% L4a + L4b)
            if s["layer"] in ("L4a", "L4b"):
                tot_muscles += 1
                meta = MUSCLE_METADATA_PT.get(base)
                if not meta:
                    all_errors.append(f"[{region_key}] músculo sem metadados: {aid} (base={base})")
                else:
                    for field in ("origin", "insertion", "innervation", "vascularization", "action"):
                        s[field] = meta[field]

            # 5) Metadados neurovasculares (L5 + L7) — preserva clinical_notes e danger_alert existentes
            if s["layer"] in ("L5", "L7"):
                nv = NEUROVASCULAR_METADATA_PT.get(base)
                if nv:
                    tot_nv_enriched += 1
                    for field in ("origin", "innervation", "vascularization"):
                        if nv.get(field):
                            s[field] = nv[field]
                    if nv.get("clinical_notes") and not s.get("clinical_notes"):
                        s["clinical_notes"] = nv["clinical_notes"]
                    if nv.get("danger_alert") and not s.get("danger_alert"):
                        s["danger_alert"] = nv["danger_alert"]

            # Auditoria por estrutura
            if not s.get("name_la", "").strip():
                all_errors.append(f"[{region_key}] missing name_la: {aid}")
            if s["name_en"].count("(") != s["name_en"].count(")"):
                all_errors.append(f"[{region_key}] unclosed paren name_en: {aid} -> {s['name_en']!r}")
            if re.search(r"\.[lr]$", s["name_en"], re.I):
                all_errors.append(f"[{region_key}] .l/.r left in name_en: {aid} -> {s['name_en']!r}")
            if s["name_pt"].count("(") != s["name_pt"].count(")"):
                all_errors.append(f"[{region_key}] unclosed paren name_pt: {aid} -> {s['name_pt']!r}")
            if OLD_ORTHO_RE.search(s["name_pt"]):
                all_errors.append(f"[{region_key}] old ortho name_pt: {aid} -> {s['name_pt']!r}")
            if INVERTED_HYBRID_RE.search(s["name_pt"]):
                all_errors.append(f"[{region_key}] inverted hybrid name_pt: {aid} -> {s['name_pt']!r}")
            if BAD_PT_RE.search(s["name_pt"]):
                all_errors.append(f"[{region_key}] EN/Latin leak name_pt: {aid} -> {s['name_pt']!r}")

        after_clin += sum(1 for s in data["structures"] if s.get("clinical_notes"))
        after_dang += sum(1 for s in data["structures"] if s.get("danger_alert"))

        # --- Landmarks ---
        for lm in data.get("landmarks", []):
            tot_lm += 1
            lm["label_en"] = normalize_en(lm["label_en"])
            en_c = lm["label_en"]
            lid = lm["atlas_id"]

            if lid in MANUAL_LANDMARKS_PT:
                lm["label_pt"] = MANUAL_LANDMARKS_PT[lid]
                tot_lm_manual += 1
            else:
                hit = lookup_ta2(ta2, en_c)
                if hit and hit[3]:
                    lm["label_pt"] = normalize_pt_br(hit[3])
                    tot_lm_ta2 += 1
                else:
                    all_errors.append(f"[{region_key}] landmark sem tradução: {lid} ({en_c})")

            lpt = lm.get("label_pt", "")
            if not lpt.strip():
                all_errors.append(f"[{region_key}] missing label_pt: {lid}")
            if en_c.count("(") != en_c.count(")"):
                all_errors.append(f"[{region_key}] unclosed paren label_en: {lid} -> {en_c!r}")
            if OLD_ORTHO_RE.search(lpt):
                all_errors.append(f"[{region_key}] old ortho label_pt: {lid} -> {lpt!r}")
            if BAD_PT_RE.search(lpt) and lid not in MANUAL_LANDMARKS_PT:
                all_errors.append(f"[{region_key}] EN/Latin leak label_pt: {lid} -> {lpt!r}")

        # Verifica ausência de termo de marca registrada não permitido no repositório público
        serialized = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        forbidden_term = "net" + "ter"
        if forbidden_term in serialized.lower():
            all_errors.append(f"[{region_key}] termo proibido encontrado no catálogo!")

        # Espelha identicamente para os 3 destinos
        for out_path in (canon_path, web_path, drive_path):
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(serialized, encoding="utf-8")

        print(
            f"[{region_key}] v{data['version']} salvo em 3 cópias | "
            f"estruturas={len(data['structures'])} | landmarks={len(data.get('landmarks', []))} | "
            f"clinical_notes={reg_clin_b}->{sum(1 for s in data['structures'] if s.get('clinical_notes'))} | "
            f"danger_alert={reg_dang_b}->{sum(1 for s in data['structures'] if s.get('danger_alert'))}"
        )

    print("\n=== RESUMO AUDITORIA v3.2.0 ===")
    print(f"Estruturas totais: {tot_structs} (TA2={tot_ta2_hits}, Manual={tot_manual_la})")
    print(f"Landmarks totais:  {tot_lm} (TA2={tot_lm_ta2}, Manual={tot_lm_manual})")
    print(f"Músculos/tendões L4a+L4b enriquecidos: {tot_muscles}")
    print(f"Malhas neurovasculares L5+L7 enriquecidas: {tot_nv_enriched}")
    print(f"clinical_notes: {before_clin} -> {after_clin}")
    print(f"danger_alert:   {before_dang} -> {after_dang}")
    print(f"Erros de auditoria: {len(all_errors)}")

    if all_errors:
        print("\nERROS DETECTADOS:")
        for e in all_errors[:60]:
            print("  -", e)
        if len(all_errors) > 60:
            print(f"  ... e mais {len(all_errors) - 60}")
        sys.exit(1)

    assert tot_structs == 1003, f"Esperado 1003 estruturas, obtido {tot_structs}"
    assert tot_lm == 403, f"Esperado 403 landmarks, obtido {tot_lm}"
    assert tot_muscles == 200, f"Esperado 200 músculos, obtido {tot_muscles}"
    assert tot_nv_enriched >= 50, f"Esperado >=50 neurovasculares, obtido {tot_nv_enriched}"
    assert after_clin >= before_clin, "clinical_notes diminuiu!"
    assert after_dang >= before_dang, "danger_alert diminuiu!"
    print("OK — AUDITORIA v3.2.0 100% APROVADA (0 LACUNAS).")


if __name__ == "__main__":
    main()
