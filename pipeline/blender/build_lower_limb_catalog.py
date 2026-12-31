"""Builds `lower_limb_catalog.json` (+ copies to web public/data & Drive staging) and updates `atlas_index.json`.

Runs inside Blender 4.2 (`-b --factory-startup`) so it projects every surgical approach's
3D incision polyline directly onto the real `skin.lower_limb_pelvis.R` surface (+2.5 mm normal offset).

Combines:
- Geometry & GLB stats from `_refs/lower_limb_extract_report.json`
- PT-BR dictionary from `_vendor/anatomy-studio/app/i18n/terms-pt-BR.ts` (MIT)
- Official TA2 Latin + PT-BR from `_vendor/TA2.csv` (Z-Anatomy)
- Curated clinical orthopedic/TEOT notes (O/I/N/V/A, danger alerts, 6 x 5-step surgical approaches)

Usage:
  blender -b --factory-startup --python pipeline/blender/build_lower_limb_catalog.py
"""
import csv
import json
import os
import re

import bpy
from mathutils import Vector

ATLAS_ROOT = "/home/antigravity/atlas-ortopedico-3d"
REPO_ROOT = "/home/antigravity/open-ortho-atlas"

MASTER_BLEND = os.path.join(ATLAS_ROOT, "regioes/02_membro_inferior/02_membro_inferior.blend")
REPORT_PATH = os.path.join(ATLAS_ROOT, "_refs/lower_limb_extract_report.json")
TERMS_PTBR_PATH = os.path.join(ATLAS_ROOT, "_vendor/anatomy-studio/app/i18n/terms-pt-BR.ts")
TA2_CSV_PATH = os.path.join(ATLAS_ROOT, "_vendor/TA2.csv")

OUT_REPO_CATALOG = os.path.join(REPO_ROOT, "data/lower_limb/lower_limb_catalog.json")
OUT_WEB_CATALOG = os.path.join(REPO_ROOT, "apps/web/public/data/lower_limb_catalog.json")
OUT_DRIVE_CATALOG = os.path.join(ATLAS_ROOT, "regioes/02_membro_inferior/02_membro_inferior_catalog.json")
OUT_INDEX = os.path.join(ATLAS_ROOT, "atlas_index.json")

CLINICAL_DB = {
    "bone.hip_bone.R": {
        "name_pt": "Osso do Quadril (Ilíaco / Pelve)",
        "clinical_notes": "Fusão do ílio, ísquio e púbis na cartilagem trirradiada. Abriga o acetábulo (colunas anterior e posterior de Letournel). Marcos: EIAS, EIPS, tuberosidade isquiática e incisura isquiática maior.",
    },
    "bone.femur.R": {
        "name_pt": "Fêmur",
        "clinical_notes": "Osso mais longo e resistente do corpo. Ângulo cervicodiafisário ~125–135°, anteversão femoral ~10–15°, arqueamento anterior fisiológico. Vascularização da cabeça predominante via a. circunflexa femoral medial (ramo ascendente profundo).",
    },
    "bone.patella.R": {
        "name_pt": "Patela",
        "clinical_notes": "Maior osso sesamoide do corpo. Aumenta o braço de alavanca do quadríceps em até ~30–50%. Suprimento vascular em anel anastomótico peripatelar (cuidado com desvascularização na via parapatelar lateral).",
    },
    "bone.tibia.R": {
        "name_pt": "Tíbia",
        "clinical_notes": "Principal osso de carga da perna. Platô medial côncavo e maior; platô lateral convexo e menor. Slope tibial posterior fisiológico ~7–10°.",
    },
    "bone.fibula.R": {
        "name_pt": "Fíbula",
        "clinical_notes": "Estabilizador lateral do tornozelo (maléolo lateral). Colo fibular mantém íntima relação com o nervo fibular comum (risco crítico em osteotomias e fraturas).",
    },
    "bone.talus.R": {
        "name_pt": "Tálus",
        "clinical_notes": "Mais de 60% recoberto por cartilagem hialina e sem inserções musculares diretas. Suprimento retrógrado (artéria do canal do tarso) — risco de necrose avascular (sinal de Hawkins) nas fraturas do colo.",
    },
    "bone.calcaneus.R": {
        "name_pt": "Calcâneo",
        "clinical_notes": "Maior osso do tarso. Ângulo de Böhler normal: 20–40°; ângulo crítico de Gissane: 120–145°. Sustentáculo do tálus é o 'fragmento constante' nas fraturas intra-articulares.",
    },
    "labrum.acetabular.R": {
        "name_pt": "Lábio Acetabular (Labrum)",
        "clinical_notes": "Estrutura fibrocartilaginosa em ferradura que aprofunda o acetábulo e mantém o selo de vácuo articular (lesões típicas no impacto femoroacetabular CAM/Pincer).",
    },
    "cartilage.femoral_head.R": {
        "name_pt": "Cartilagem Hialina da Cabeça Femoral",
        "clinical_notes": "Superfície articular lisa reconstruída sobre a cabeça do fêmur, poupando apenas a fóvea para o ligamento redondo.",
    },
    "meniscus.medial.R": {
        "name_pt": "Menisco Medial",
        "clinical_notes": "Formato em 'C', mais aberto e menos móvel (aderido à cápsula/LCM profundo) — lesiona-se ~3× mais que o lateral. Raiz posterior crítica para contenção axial ('hoop stress').",
    },
    "meniscus.lateral.R": {
        "name_pt": "Menisco Lateral",
        "clinical_notes": "Formato em 'O', mais móvel e livre na região do hiato poplíteo. Estabilizado pelos ligamentos meniscofemorais (Humphry/Wrisberg).",
    },
    "ligament.anterior_cruciate.R": {
        "name_pt": "Ligamento Cruzado Anterior (LCA)",
        "clinical_notes": "Principal restritor da translação anterior da tíbia (banda ântero-medial em flexão e póstero-lateral em extensão/rotação). Origem na face medial do côndilo femoral lateral; inserção na área intercondilar anterior.",
        "danger_alert": "Ruptura clássica em entorse em valgo + rotação interna/externa sem contato.",
    },
    "ligament.posterior_cruciate.R": {
        "name_pt": "Ligamento Cruzado Posterior (LCP)",
        "clinical_notes": "Principal restritor da translação posterior da tíbia (~90%). Banda ântero-lateral (tensa em flexão) e póstero-medial (tensa em extensão).",
    },
    "ligament.tibial_collateral_superficial.R": {
        "name_pt": "Ligamento Colateral Medial Superficial (LCM)",
        "clinical_notes": "Restritor primário ao estresse em valgo do joelho em flexão de 30°.",
    },
    "ligament.fibular_collateral.R": {
        "name_pt": "Ligamento Colateral Lateral (LCL)",
        "clinical_notes": "Restritor primário ao estresse em varo do joelho. Componente central do canto posterolateral (junto ao tendão poplíteo e ligamento popliteofibular).",
    },
    "ligament.patellar.R": {
        "name_pt": "Ligamento Patelar",
        "clinical_notes": "Reconstruído anatomicamente (Live Anatomy Atlas): estende-se do polo inferior da patela à tuberosidade anterior da tíbia (TAT). Índice de Insall-Salvati normal: 0,8–1,2.",
    },
    "tendon.quadriceps.R": {
        "name_pt": "Tendão do Quadríceps",
        "clinical_notes": "Separado dos 4 ventres (Live Anatomy Atlas): inserção trilaminar no polo superior da patela (reto femoral superficial, vastos medial/lateral intermediários, vasto intermédio profundo).",
    },
    "ligament.anterior_talofibular.R": {
        "name_pt": "Ligamento Talofibular Anterior (LTFA)",
        "clinical_notes": "Ligamento mais frequentemente lesado na entorse em inversão/flexão plantar do tornozelo. Avaliado pelo teste da gaveta anterior.",
    },
    "ligament.calcaneofibular.R": {
        "name_pt": "Ligamento Calcaneofibular (LCF)",
        "clinical_notes": "Cruza ambas as articulações (talocrural e subtalar); profundo aos tendões fibulares. Tenso em dorsiflexão (teste de inclinação talar).",
    },
    "ligament.anterior_tibiofibular.R": {
        "name_pt": "Ligamento Tibiofibular Anterior (Syndesmose / AITFL)",
        "clinical_notes": "Componente anterior da sindesmose tibiofibular distal (junto ao PITFL, transverso e membrana interóssea). Avulsão tibial = Tillaux-Chaput; fibular = Wagstaffe.",
    },
    "ligament.posterior_tibiofibular.R": {
        "name_pt": "Ligamento Tibiofibular Posterior (PITFL)",
        "clinical_notes": "Mais forte ligamento da sindesmose tibiofibular distal; frequentemente associado à fratura de Volkmann (maléolo posterior).",
    },
    "ligament.spring_plantar_calcaneonavicular.R": {
        "name_pt": "Ligamento Calcaneonavicular Plantar (Ligamento em Mola)",
        "clinical_notes": "Principal estabilizador estático ligamentar do arco longitudinal medial; sustenta a cabeça do tálus.",
    },
    "muscle.gluteus_maximus.R": {
        "name_pt": "Músculo Glúteo Máximo",
        "innervation": "Nervo glúteo inferior (L5–S2)",
        "action": "Principal extensor e rotador lateral do quadril; tensiona o trato iliotibial.",
    },
    "muscle.gluteus_medius.R": {
        "name_pt": "Músculo Glúteo Médio",
        "innervation": "Nervo glúteo superior (L4–S1)",
        "action": "Principal abdutor e estabilizador pélvico na marcha (sinal de Trendelenburg na insuficiência).",
        "danger_alert": "Split anterior na via de Hardinge limitado a ≤ 5 cm acima do trocanter maior para proteger o n. glúteo superior.",
    },
    "muscle.piriformis.R": {
        "name_pt": "Músculo Piriforme",
        "innervation": "Ramos diretos de S1–S2",
        "clinical_notes": "Marco anatômico da via de Kocher-Langenbeck: o nervo isquiático emerge imediatamente abaixo dele (na maioria da população) e os vasos glúteos superiores emergem acima.",
    },
    "muscle.tensor_fasciae_latae.R": {
        "name_pt": "Músculo Tensor da Fáscia Lata (TFL)",
        "innervation": "Nervo glúteo superior (L4–S1)",
        "clinical_notes": "Parede lateral do intervalo de Hueter na via anterior direta do quadril (entre TFL e sartório/reto femoral).",
    },
    "muscle.sartorius.R": {
        "name_pt": "Músculo Sartório",
        "innervation": "Nervo femoral (L2–L3)",
        "clinical_notes": "Parede medial superficial da via anterior direta do quadril e limite lateral do triângulo femoral. Forma a pata de ganso (Sartório, Grácil, Semitendíneo).",
    },
    "muscle.rectus_femoris.R": {
        "name_pt": "Músculo Reto Femoral",
        "innervation": "Nervo femoral (L2–L4)",
        "clinical_notes": "Cabeça direta na EIAI e cabeça refletida na borda acetabular superior. Intervalo profundo lateral na via anterior direta do quadril.",
    },
    "tendon.calcaneal_achilles.R": {
        "name_pt": "Tendão do Calcâneo (Aquiles)",
        "clinical_notes": "Tendão mais espesso do corpo. Zona hipovascular crítica: 2 a 6 cm proximal à inserção no calcâneo (local típico de ruptura).",
    },
    "nerve.sciatic.R": {
        "name_pt": "Nervo Isquiático (Ciático)",
        "clinical_notes": "Maior nervo do corpo (L4–S3). Corrigido via Live Anatomy Atlas: emerge abaixo do piriforme, cruza posteriormente aos rotadores externos curtos (gêmeos, obturador interno, quadrado femoral) e desce entre bíceps femoral e adutor magno.",
        "danger_alert": "ESTRUTURA CRÍTICA na via de Kocher-Langenbeck (proteger colocando o quadril em extensão e joelho em flexão!).",
    },
    "nerve.femoral.R": {
        "name_pt": "Nervo Femoral",
        "clinical_notes": "Ramo do plexo lombar (L2–L4). Passa lateralmente à artéria femoral no triângulo femoral (NAVEL).",
        "danger_alert": "Risco de neuropráxia por afastadores anteriores excessivamente mediais nas vias anteriores do quadril.",
    },
    "nerve.lateral_femoral_cutaneous.R": {
        "name_pt": "Nervo Cutâneo Femoral Lateral (LFCN)",
        "clinical_notes": "Puramente sensitivo (L2–L3). Cruza sob/sobre o ligamento inguinal 1–2 cm medial à EIAS.",
        "danger_alert": "ESTRUTURA CRÍTICA na via Anterior Direta / Smith-Petersen (lesão causa meralgia parestésica na face anterolateral da coxa).",
    },
    "nerve.superior_gluteal.R": {
        "name_pt": "Nervo Glúteo Superior",
        "clinical_notes": "Emerge acima do piriforme e cursa entre glúteo médio e mínimo (aproximadamente 5 cm proximal ao ápice do trocanter maior).",
        "danger_alert": "ESTRUTURA CRÍTICA na via lateral de Hardinge (risco de marcha de Trendelenburg iatrogênica).",
    },
    "nerve.common_fibular.R": {
        "name_pt": "Nervo Fibular Comum",
        "clinical_notes": "Contorna o colo da fíbula imediatamente subcutâneo antes de dividir-se em fibular superficial e profundo.",
        "danger_alert": "ESTRUTURA CRÍTICA na via posterolateral do joelho, luxações do joelho (canto posterolateral) e osteotomias da fíbula proximal.",
    },
    "nerve.superficial_fibular.R": {
        "name_pt": "Nervo Fibular Superficial",
        "clinical_notes": "Motor para fibular longo/brevis; perfura a fáscia crural no terço distal-lateral da perna para suprimento sensitivo dorsal do pé.",
        "danger_alert": "Risco na incisão anterolateral da fíbula distal e portais artroscópicos anterolaterais do tornozelo.",
    },
    "nerve.deep_fibular.R": {
        "name_pt": "Nervo Fibular Profundo",
        "clinical_notes": "Corrigido via Live Anatomy Atlas: desce com a a. tibial anterior no compartimento anterior até o 1º espaço interdigital dorsal.",
    },
    "nerve.tibial.R": {
        "name_pt": "Nervo Tibial",
        "clinical_notes": "Componente mais superficial/posterior na fossa poplítea. Passa no túnel do tarso posterior ao maléolo medial.",
    },
    "nerve.sural.R": {
        "name_pt": "Nervo Sural",
        "clinical_notes": "Corrigido via Live Anatomy Atlas (ankle.json): corre posteriormente ao maléolo lateral junto à veia safena parva, sobre os retináculos fibulares.",
        "danger_alert": "ESTRUTURA CRÍTICA nas vias posterolateral do tornozelo e aberta para o tendão calcâneo.",
    },
    "nerve.infrapatellar_branch_of_saphenous.R": {
        "name_pt": "Ramo Infrapatelar do Nervo Safeno",
        "danger_alert": "Frequentemente seccionado na via parapatelar medial (hipoestesia lateral à cicatriz da ATJ).",
    },
    "artery.medial_circumflex_femoral.R": {
        "name_pt": "Artéria Circunflexa Femoral Medial (MCFA)",
        "clinical_notes": "Principal fonte arterial da cabeça femoral (80% via ramo ascendente profundo no colo posterossuperior).",
        "danger_alert": "ESTRUTURA CRÍTICA na via de Kocher-Langenbeck — preservar o quadrado femoral / ramo profundo para evitar osteonecrose!",
    },
    "artery.lateral_circumflex_femoral.R": {
        "name_pt": "Artéria Circunflexa Femoral Lateral (LCFA)",
        "clinical_notes": "Corrigida via Live Anatomy Atlas: ramos ascendentes cruzam o intervalo profundo na via anterior direta do quadril.",
        "danger_alert": "Identificar e ligar/cauterizar os vasos circunflexos femorais laterais ascendentes na via anterior direta (Hueter).",
    },
    "artery.femoral.R": {
        "name_pt": "Artéria Femoral",
        "clinical_notes": "Continuação da ilíaca externa abaixo do ligamento inguinal; cruza o canal dos adutores (hiato adutor) tornando-se poplítea.",
    },
    "artery.popliteal.R": {
        "name_pt": "Artéria Poplítea",
        "clinical_notes": "Estrutura mais profunda da fossa poplítea, imediatamente posterior à cápsula do joelho e corno posterior do menisco lateral.",
        "danger_alert": "ESTRUTURA CRÍTICA na via posterior do joelho, osteotomia tibial alta, ATJ (corte tibial posterior) e luxações de joelho!",
    },
    "artery.dorsalis_pedis.R": {
        "name_pt": "Artéria Dorsal do Pé (Pediosa)",
        "clinical_notes": "Continuação da a. tibial anterior distal ao retináculo extensor, lateral ao tendão do EHL.",
    },
    "vein.great_saphenous.R": {
        "name_pt": "Veia Safena Magna",
        "clinical_notes": "Sobe anteriormente ao maléolo medial e face medial da perna/coxa até a crossa da safena.",
    },
    "vein.small_saphenous.R": {
        "name_pt": "Veia Safena Parva",
        "clinical_notes": "Corrigida via Live Anatomy Atlas (ankle.json): sobe retromaleolarmente lateral junto ao nervo sural.",
    },
    "fascia.iliotibial_tract.R": {
        "name_pt": "Trato Iliotibial (Banda Iliotibial)",
        "clinical_notes": "Espessamento lateral da fáscia lata; insere-se no tubérculo de Gerdy na tíbia anterolateral.",
    },
    "fascia.plantar_aponeurosis.R": {
        "name_pt": "Aponeurose / Fáscia Plantar",
        "clinical_notes": "Mecanismo de molinete ('windlass') na estabilização do arco longitudinal medial. Origem no tubérculo medial do calcâneo (fasciíte plantar).",
    },
    "skin.lower_limb_pelvis.R": {
        "name_pt": "Pele — Hemipelve e Membro Inferior Direito",
        "clinical_notes": "Envelope cutâneo contínuo soldado a partir de 32 regiões anatômicas. Suporta transparência fantasma (Web) e janela cirúrgica booleana real no Blender (`cut_skin_window`).",
    },
}


def load_terms_ptbr():
    d = {}
    if not os.path.exists(TERMS_PTBR_PATH):
        return d
    pat = re.compile(r"^\s*'([^']+)'\s*:\s*\[([^\]]+)\]")
    with open(TERMS_PTBR_PATH, "r", encoding="utf-8") as f:
        for line in f:
            m = pat.match(line)
            if m:
                key = m.group(1).strip().lower()
                vals = re.findall(r"'([^']+)'", m.group(2))
                if vals:
                    d[key] = vals[0]
    return d


def load_ta2_maps():
    en_to_la = {}
    en_to_pt = {}
    if not os.path.exists(TA2_CSV_PATH):
        return en_to_la, en_to_pt
    with open(TA2_CSV_PATH, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f, delimiter=";")
        for row in reader:
            en = (row.get("English") or "").strip().lower()
            la = (row.get("Latin") or "").strip()
            pt = (row.get("Portugues") or "").strip()
            if en:
                if la:
                    en_to_la[en] = la
                if pt:
                    en_to_pt[en] = pt
    return en_to_la, en_to_pt


def clean_en_name(za_name):
    n = re.sub(r"\.(r|l)$", "", za_name)
    n = re.sub(r"\s*\(reconstructed\)\s*", "", n, flags=re.I)
    n = re.sub(r"\s*\(welded\)\s*", "", n, flags=re.I)
    return n.strip("() ").strip()


def translate_name(atlas_id, za_name, terms_pt, ta2_la, ta2_pt):
    if atlas_id in CLINICAL_DB and CLINICAL_DB[atlas_id].get("name_pt"):
        en = clean_en_name(za_name)
        la = ta2_la.get(en.lower(), "")
        return CLINICAL_DB[atlas_id]["name_pt"], en, la
    en = clean_en_name(za_name)
    en_l = en.lower()
    en_no_muscle = re.sub(r"\s+muscles?$", "", en_l).strip()
    en_no_bone = re.sub(r"\s+bone$", "", en_l).strip()
    pt = None
    la = ""
    for cand in (en_l, en_no_muscle, en_no_bone):
        if not pt and cand in terms_pt:
            pt = terms_pt[cand]
        if not pt and cand in ta2_pt:
            pt = ta2_pt[cand]
        if not la and cand in ta2_la:
            la = ta2_la[cand]
    return pt or en, en, la


def project_curve_onto_skin(skin_obj, control_pts, out_offset=0.0032):
    pts = []
    for raw in control_pts:
        p = Vector(raw)
        hit, loc, norm, _idx = skin_obj.closest_point_on_mesh(p)
        if hit:
            n = norm.normalized()
            pts.append([round(float(loc.x + n.x * out_offset), 4), round(float(loc.y + n.y * out_offset), 4), round(float(loc.z + n.z * out_offset), 4)])
        else:
            pts.append([round(float(p.x), 4), round(float(p.y), 4), round(float(p.z), 4)])
    return pts


def main():
    with open(REPORT_PATH, "r", encoding="utf-8") as f:
        report = json.load(f)

    terms_pt = load_terms_ptbr()
    ta2_la, ta2_pt = load_ta2_maps()

    bpy.ops.wm.open_mainfile(filepath=MASTER_BLEND)
    skin_obj = bpy.data.objects.get("skin.lower_limb_pelvis.R")
    if skin_obj is None:
        raise RuntimeError("skin.lower_limb_pelvis.R missing in master blend!")

    def cast_skin_along_ray(origin, direction, fallback):
        ok, loc, norm, _idx = skin_obj.ray_cast(origin, direction.normalized(), distance=0.28)
        if ok:
            p = loc + direction.normalized() * 0.0028
            return [round(float(p.x), 4), round(float(p.y), 4), round(float(p.z), 4)]
        return project_curve_onto_skin(skin_obj, [fallback], out_offset=0.0035)[0]

    piv = report["joint_pivots_mm"]
    p_hip = Vector(piv["hip_center"]) / 1000.0
    p_knee = Vector(piv["knee_bicondylar"]) / 1000.0
    p_ankle = Vector(piv["ankle_talar_dome"]) / 1000.0
    lm_map = {r["label_en"]: Vector(r["pos_mm"]) / 1000.0 for r in report["landmarks"]}
    asis = lm_map.get("Anterior superior iliac spine", p_hip + Vector((-0.045, -0.075, 0.095)))
    gt = lm_map.get("Greater trochanter", p_hip + Vector((-0.055, 0.0, -0.02)))
    lat_mall = lm_map.get("Lateral malleolus", p_ankle + Vector((-0.028, 0.008, -0.015)))

    # Project 6 classic orthopedic incision curves onto the real skin envelope
    inc_dah = [
        cast_skin_along_ray(asis + Vector((-0.015, 0.0, -0.020)), Vector((-0.55, -0.84, 0.05)), asis + Vector((-0.03, -0.04, -0.02))),
        cast_skin_along_ray(p_hip + Vector((-0.028, 0.0, -0.010)), Vector((-0.55, -0.84, 0.0)), p_hip + Vector((-0.05, -0.06, -0.01))),
        cast_skin_along_ray(p_hip + Vector((-0.032, 0.0, -0.060)), Vector((-0.58, -0.81, -0.02)), p_hip + Vector((-0.055, -0.06, -0.06))),
        cast_skin_along_ray(p_hip + Vector((-0.034, 0.0, -0.115)), Vector((-0.60, -0.80, -0.02)), p_hip + Vector((-0.055, -0.06, -0.115))),
    ]
    inc_kl = [
        cast_skin_along_ray(gt + Vector((0.045, 0.0, 0.090)), Vector((-0.22, 0.97, 0.08)), gt + Vector((0.03, 0.09, 0.09))),
        cast_skin_along_ray(gt + Vector((0.012, 0.0, 0.030)), Vector((-0.42, 0.90, 0.02)), gt + Vector((-0.02, 0.09, 0.03))),
        cast_skin_along_ray(gt + Vector((0.002, 0.0, -0.035)), Vector((-0.72, 0.69, 0.0)), gt + Vector((-0.04, 0.07, -0.035))),
        cast_skin_along_ray(gt + Vector((0.002, 0.0, -0.105)), Vector((-0.82, 0.57, 0.0)), gt + Vector((-0.05, 0.05, -0.105))),
    ]
    inc_hardinge = [
        cast_skin_along_ray(gt + Vector((0.0, 0.0, 0.055)), Vector((-1.0, -0.05, 0.0)), gt + Vector((-0.06, 0.0, 0.055))),
        cast_skin_along_ray(gt + Vector((0.0, 0.0, 0.000)), Vector((-1.0, -0.05, 0.0)), gt + Vector((-0.06, 0.0, 0.0))),
        cast_skin_along_ray(gt + Vector((0.0, 0.0, -0.065)), Vector((-1.0, -0.05, 0.0)), gt + Vector((-0.06, 0.0, -0.065))),
    ]
    inc_mparapat = [
        cast_skin_along_ray(p_knee + Vector((0.008, 0.0, 0.085)), Vector((0.12, -0.99, 0.0)), p_knee + Vector((0.01, -0.065, 0.085))),
        cast_skin_along_ray(p_knee + Vector((0.022, 0.0, 0.015)), Vector((0.28, -0.96, 0.0)), p_knee + Vector((0.028, -0.06, 0.015))),
        cast_skin_along_ray(p_knee + Vector((0.014, 0.0, -0.060)), Vector((0.16, -0.99, 0.0)), p_knee + Vector((0.018, -0.058, -0.060))),
    ]
    inc_plknee = [
        cast_skin_along_ray(p_knee + Vector((-0.018, 0.0, 0.075)), Vector((-0.94, 0.34, 0.0)), p_knee + Vector((-0.065, 0.025, 0.075))),
        cast_skin_along_ray(p_knee + Vector((-0.022, 0.0, 0.010)), Vector((-0.96, 0.28, 0.0)), p_knee + Vector((-0.068, 0.02, 0.01))),
        cast_skin_along_ray(p_knee + Vector((-0.025, 0.0, -0.055)), Vector((-0.94, 0.34, 0.0)), p_knee + Vector((-0.068, 0.022, -0.055))),
    ]
    inc_ankle_lat = [
        cast_skin_along_ray(lat_mall + Vector((0.010, 0.0, 0.095)), Vector((-0.96, 0.26, 0.0)), lat_mall + Vector((-0.032, 0.01, 0.095))),
        cast_skin_along_ray(lat_mall + Vector((0.004, 0.0, 0.035)), Vector((-0.98, 0.18, 0.0)), lat_mall + Vector((-0.030, 0.008, 0.035))),
        cast_skin_along_ray(lat_mall + Vector((0.002, 0.0, -0.012)), Vector((-0.95, 0.10, -0.18)), lat_mall + Vector((-0.028, 0.005, -0.012))),
    ]

    structures_out = []
    valid_ids = set()
    for s in report["structures"]:
        aid = s["atlas_id"]
        valid_ids.add(aid)
        pt, en, la = translate_name(aid, s["za_name"], terms_pt, ta2_la, ta2_pt)
        clin = CLINICAL_DB.get(aid, {})
        bmin, bmax = s["bbox_mm"]["min"], s["bbox_mm"]["max"]
        entry = {
            "atlas_id": aid,
            "name_pt": pt,
            "name_en": en,
            "name_la": la,
            "layer": s["layer"],
            "group": s["layer"],
            "side": s["side"],
            "center_mm": s["center_mm"],
            "size_mm": [round(bmax[i] - bmin[i], 2) for i in range(3)],
        }
        for field in ("clinical_notes", "origin", "insertion", "innervation", "vascularization", "action", "danger_alert"):
            if field in clin:
                entry[field] = clin[field]
        structures_out.append(entry)

    layer_meta_defs = [
        ("L1", "Ossos (32 estruturas)", "Ossos", "#DCC79E", True, 1.0, "Ilíaco, fêmur, patela, tíbia, fíbula, tarso, metatarsos e falanges selados para fratura."),
        ("L2", "Cartilagem, Labrum e Meniscos", "Cartilagem", "#8CBED6", True, 1.0, "Lábio acetabular, cartilagem da cabeça femoral e meniscos medial e lateral."),
        ("L3", "Ligamentos, Cápsulas e Bursas", "Ligamentos", "#DED4BA", False, 1.0, "LCA, LCP, LCM/LCL, ligamento patelar, tendão quadricipital, LTFA/LCF, sindesmose e bursas."),
        ("L4a", "Músculos Superficiais", "Músc. Sup.", "#9B2F26", False, 1.0, "Glúteo máximo, TFL, sartório, reto femoral, vastos, isquiotibiais, tibial anterior, fibulares e tríceps sural."),
        ("L4b", "Músculos Profundos e Pé", "Músc. Prof.", "#7D231C", False, 1.0, "Glúteo médio/mínimo, piriforme, rotadores externos curtos, poplíteo, tibial posterior, FHL e intrínsecos do pé."),
        ("L5", "Artérias", "Artérias", "#BE1A20", False, 1.0, "Ilíacas, glúteas, femoral, profunda, circunflexas (MCFA/LCFA), genicular descendente, poplítea, tibiais e pediosa."),
        ("L6", "Veias", "Veias", "#1D4A94", False, 1.0, "Ilíacas, femoral, poplítea, safena magna, safena parva (corrigida) e arcos venosos."),
        ("L7", "Nervos e Plexo Lombossacral", "Nervos", "#E2AE14", False, 1.0, "Isquiático, femoral, LFCN, glúteo superior, obturador, tibial, fibular comum/prof./sup. e sural."),
        ("L8a", "Fáscias, TIT e Retináculos", "Fáscias", "#E8E1CF", False, 0.72, "Fáscia lata, trato iliotibial, retináculos patelares/extensores/fibulares, fáscia crural e aponeurose plantar."),
        ("L8b", "Pele e Unhas", "Pele", "#D9A78B", False, 0.65, "Envelope cutâneo contínuo soldado de 32 regiões da hemipelve e membro inferior."),
        ("L1_contexto", "Contexto Pélvico e L4–S1 (opcional)", "Pelve", "#CFC7B4", False, 0.45, "Sacro, cóccix, L4–L5, discos, sínfise púbica e ilíaco contralateral."),
    ]
    glb_layers = report["glb_layers"]
    layer_manifest = []
    for lid, lbl, short_lbl, hex_c, def_vis, def_op, desc in layer_meta_defs:
        gs = glb_layers.get(lid, {})
        layer_manifest.append({
            "id": lid,
            "label_pt": lbl,
            "short_pt": short_lbl,
            "file": gs.get("file", ""),
            "color_hex": hex_c,
            "default_visible": def_vis,
            "default_opacity": def_op,
            "mesh_count": gs.get("mesh_count", 0),
            "meshopt_kb": gs.get("meshopt_kb", 0.0),
            "description_pt": desc,
        })

    quick_combos = [
        {"id": "bones", "label_pt": "Só Osso", "layers": ["L1", "L2"]},
        {"id": "bones_vasc", "label_pt": "Osso + Vascular", "layers": ["L1", "L2", "L5", "L6"]},
        {"id": "bones_vasc_nerve", "label_pt": "Osso + Vasc + Nervo", "layers": ["L1", "L2", "L5", "L6", "L7"]},
        {"id": "bones_musc_nv", "label_pt": "Osso + Músc + Vasc + Nervo", "layers": ["L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7"]},
        {"id": "full_skin", "label_pt": "Completo + Pele", "layers": ["L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7", "L8a", "L8b"], "opacities": {"L8b": 0.52, "L8a": 0.65}},
    ]

    surgical_approaches = [
        {
            "id": "direct_anterior_hip",
            "title_pt": "Via Anterior Direta (Hueter)",
            "region_pt": "Quadril Anterior",
            "indications_pt": "ATQ anterior, drenagem séptica, cabeça/colo do fêmur",
            "internervous_plane_pt": "Sup.: Sartório (n. femoral) × TFL (n. glúteo sup.) · Prof.: Reto femoral × Glúteo médio",
            "danger_structures": ["nerve.lateral_femoral_cutaneous.R", "artery.lateral_circumflex_femoral.R", "nerve.femoral.R"],
            "incision_curve_m": inc_dah,
            "camera_focus": {
                "target_bl_m": [round(p_hip.x - 0.015, 4), round(p_hip.y - 0.02, 4), round(p_hip.z - 0.02, 4)],
                "view_dir_bl": [-0.52, -0.84, 0.14],
                "distance_m": 0.44,
            },
            "steps": [
                {
                    "step": 1, "layer_badge": "Pele L8b", "title_pt": "Incisão de Hueter",
                    "description_pt": "Inicia 2 cm lateral e distal à EIAS, seguindo o ventre muscular do tensor da fáscia lata (TFL).",
                    "visible_layers": ["L1", "L2", "L4a", "L4b", "L5", "L6", "L7", "L8a", "L8b"],
                    "layer_opacities": {"L8b": 0.92}, "show_incision": True,
                },
                {
                    "step": 2, "layer_badge": "Fáscia L8a", "title_pt": "Fáscia do TFL e Proteção do LFCN",
                    "description_pt": "Incisão longitudinal sobre o ventre do TFL (permanece lateral à bainha do sartório para proteger o n. cutâneo femoral lateral).",
                    "visible_layers": ["L1", "L2", "L4a", "L4b", "L5", "L6", "L7", "L8a"],
                    "layer_opacities": {"L8a": 0.55}, "highlight_ids": ["nerve.lateral_femoral_cutaneous.R"],
                },
                {
                    "step": 3, "layer_badge": "Plano Sup. L4a", "title_pt": "Intervalo TFL × Sartório / Reto Femoral",
                    "description_pt": "Desloca-se o TFL lateralmente e o sartório + reto femoral medialmente.",
                    "visible_layers": ["L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7"],
                    "ghost_ids": ["muscle.tensor_fasciae_latae.R", "muscle.sartorius.R", "muscle.rectus_femoris.R"],
                    "highlight_ids": ["nerve.lateral_femoral_cutaneous.R"],
                },
                {
                    "step": 4, "layer_badge": "Profundo & Risco", "title_pt": "Vasos Circunflexos Laterais e N. Femoral",
                    "description_pt": "Ligadura cuidadosa dos ramos ascendentes da a. circunflexa femoral lateral ('leash of vessels') antes da capsulotomia.",
                    "visible_layers": ["L1", "L2", "L3", "L4b", "L5", "L6", "L7"],
                    "ghost_ids": ["muscle.gluteus_medius.R", "muscle.iliacus.R"],
                    "highlight_ids": ["artery.lateral_circumflex_femoral.R", "nerve.femoral.R", "nerve.lateral_femoral_cutaneous.R"],
                },
                {
                    "step": 5, "layer_badge": "Cápsula & Osso", "title_pt": "Colo Femoral, Cabeça e Labrum",
                    "description_pt": "Capsulotomia anterior em 'T' ou capsulectomia limitada expondo o colo femoral, cabeça e rebordo acetabular anterior.",
                    "visible_layers": ["L1", "L2", "L3", "L5", "L7"],
                    "hide_ids": ["capsule.hip_joint.R", "ligament.iliofemoral_descending.R"],
                    "highlight_ids": ["artery.lateral_circumflex_femoral.R"],
                },
            ],
        },
        {
            "id": "kocher_langenbeck",
            "title_pt": "Via Posterior de Kocher-Langenbeck",
            "region_pt": "Quadril / Acetábulo Posterior",
            "indications_pt": "Fraturas de parede/coluna posterior do acetábulo, ATQ posterior",
            "internervous_plane_pt": "Sem plano internervoso verdadeiro (split no glúteo máximo — ramo inf. n. glúteo sup.)",
            "danger_structures": ["nerve.sciatic.R", "artery.medial_circumflex_femoral.R", "artery.superior_gluteal.R"],
            "incision_curve_m": inc_kl,
            "camera_focus": {
                "target_bl_m": [round(p_hip.x - 0.01, 4), round(p_hip.y + 0.02, 4), round(p_hip.z - 0.01, 4)],
                "view_dir_bl": [-0.46, 0.88, 0.12],
                "distance_m": 0.46,
            },
            "steps": [
                {
                    "step": 1, "layer_badge": "Pele L8b", "title_pt": "Incisão Posterolateral Curva",
                    "description_pt": "Da EIPS direcionada ao trocanter maior, descendo ~10 cm sobre a diáfise femoral.",
                    "visible_layers": ["L1", "L2", "L4a", "L4b", "L5", "L6", "L7", "L8a", "L8b"],
                    "layer_opacities": {"L8b": 0.92}, "show_incision": True,
                },
                {
                    "step": 2, "layer_badge": "Fáscia L8a", "title_pt": "Fáscia Lata e Trato Iliotibial",
                    "description_pt": "Incisão longitudinal do trato iliotibial estendendo-se proximalmente sobre a fáscia do glúteo máximo.",
                    "visible_layers": ["L1", "L2", "L4a", "L4b", "L5", "L7", "L8a"],
                    "layer_opacities": {"L8a": 0.55},
                },
                {
                    "step": 3, "layer_badge": "Plano Sup. L4a", "title_pt": "Split do Glúteo Máximo",
                    "description_pt": "Divisão romba das fibras do glúteo máximo na direção das fibras, expondo os rotadores externos curtos e o piriforme.",
                    "visible_layers": ["L1", "L2", "L3", "L4a", "L4b", "L5", "L7"],
                    "ghost_ids": ["muscle.gluteus_maximus.R"],
                    "highlight_ids": ["nerve.sciatic.R"],
                },
                {
                    "step": 4, "layer_badge": "Profundo & Risco", "title_pt": "Nervo Isquiático e MCFA",
                    "description_pt": "Identificação e proteção do n. isquiático (estender quadril + fletir joelho!). Preservar o quadrado femoral para proteger o ramo profundo da a. circunflexa femoral medial.",
                    "visible_layers": ["L1", "L2", "L3", "L4b", "L5", "L7"],
                    "ghost_ids": ["muscle.piriformis.R", "muscle.obturator_internus.R"],
                    "highlight_ids": ["nerve.sciatic.R", "artery.medial_circumflex_femoral.R", "artery.superior_gluteal.R"],
                },
                {
                    "step": 5, "layer_badge": "Cápsula & Osso", "title_pt": "Parede Posterior do Acetábulo",
                    "description_pt": "Tenotomia reparada do piriforme/obturador interno e afastamento da coluna posterior (exposição para placa de reconstrução acetabular).",
                    "visible_layers": ["L1", "L2", "L3", "L5", "L7"],
                    "hide_ids": ["capsule.hip_joint.R", "ligament.ischiofemoral.R"],
                    "highlight_ids": ["nerve.sciatic.R", "artery.medial_circumflex_femoral.R"],
                },
            ],
        },
        {
            "id": "lateral_hardinge",
            "title_pt": "Via Lateral Direta (Hardinge)",
            "region_pt": "Quadril Lateral",
            "indications_pt": "Hemiartroplastia e ATQ lateral, osteossíntese do colo femoral",
            "internervous_plane_pt": "Transmuscular no glúteo médio (terço anterior) e vasto lateral",
            "danger_structures": ["nerve.superior_gluteal.R", "artery.superior_gluteal.R"],
            "incision_curve_m": inc_hardinge,
            "camera_focus": {
                "target_bl_m": [round(p_hip.x - 0.03, 4), round(p_hip.y, 4), round(p_hip.z - 0.02, 4)],
                "view_dir_bl": [-0.98, -0.14, 0.10],
                "distance_m": 0.42,
            },
            "steps": [
                {
                    "step": 1, "layer_badge": "Pele L8b", "title_pt": "Incisão Lateral Centrada no Trocanter",
                    "description_pt": "Incisão longitudinal reta sobre o ápice do trocanter maior (5 cm proximal e 5–8 cm distal).",
                    "visible_layers": ["L1", "L2", "L4a", "L4b", "L5", "L7", "L8a", "L8b"],
                    "layer_opacities": {"L8b": 0.92}, "show_incision": True,
                },
                {
                    "step": 2, "layer_badge": "Fáscia L8a", "title_pt": "Abertura da Fáscia Lata / TIT",
                    "description_pt": "Divisão longitudinal do trato iliotibial revelando a bursa trocantérica e a inserção do glúteo médio.",
                    "visible_layers": ["L1", "L2", "L4a", "L4b", "L5", "L7", "L8a"],
                    "layer_opacities": {"L8a": 0.55},
                },
                {
                    "step": 3, "layer_badge": "Plano Sup. L4a", "title_pt": "Exposição do Glúteo Médio",
                    "description_pt": "Afastamento anterior/posterior da fáscia lata e borda anterior do glúteo máximo.",
                    "visible_layers": ["L1", "L2", "L3", "L4a", "L4b", "L5", "L7"],
                    "ghost_ids": ["muscle.gluteus_maximus.R", "muscle.tensor_fasciae_latae.R"],
                },
                {
                    "step": 4, "layer_badge": "Profundo & Risco", "title_pt": "Split ≤ 5 cm & Nervo Glúteo Superior",
                    "description_pt": "Split do terço anterior do glúteo médio contínuo com o vasto lateral. NÃO exceder 5 cm acima do trocanter maior!",
                    "visible_layers": ["L1", "L2", "L3", "L4b", "L5", "L7"],
                    "ghost_ids": ["muscle.gluteus_medius.R"],
                    "highlight_ids": ["nerve.superior_gluteal.R", "artery.superior_gluteal.R"],
                },
                {
                    "step": 5, "layer_badge": "Cápsula & Osso", "title_pt": "Cápsula Anterolateral e Colo Femoral",
                    "description_pt": "Abertura capsular expondo articulação coxofemoral anterior sem deslocamento posterior do nervo isquiático.",
                    "visible_layers": ["L1", "L2", "L3", "L5", "L7"],
                    "hide_ids": ["capsule.hip_joint.R"],
                    "highlight_ids": ["nerve.superior_gluteal.R"],
                },
            ],
        },
        {
            "id": "medial_parapatellar",
            "title_pt": "Via Parapatelar Medial",
            "region_pt": "Joelho Anterior",
            "indications_pt": "Artroplastia total do joelho (ATJ), fraturas intra-articulares do fêmur distal/patela",
            "internervous_plane_pt": "Vasto medial / retináculo medial (artrotomia medial com eversão patelar)",
            "danger_structures": ["nerve.infrapatellar_branch_of_saphenous.R", "artery.popliteal.R", "ligament.patellar.R"],
            "incision_curve_m": inc_mparapat,
            "camera_focus": {
                "target_bl_m": [round(p_knee.x, 4), round(p_knee.y - 0.015, 4), round(p_knee.z, 4)],
                "view_dir_bl": [0.22, -0.96, 0.14],
                "distance_m": 0.36,
            },
            "steps": [
                {
                    "step": 1, "layer_badge": "Pele L8b", "title_pt": "Incisão Mediana Anterior",
                    "description_pt": "Incisão longitudinal mediana centrada na patela até a tuberosidade anterior da tíbia (TAT).",
                    "visible_layers": ["L1", "L2", "L3", "L4a", "L4b", "L5", "L7", "L8a", "L8b"],
                    "layer_opacities": {"L8b": 0.92}, "show_incision": True,
                },
                {
                    "step": 2, "layer_badge": "Fáscia L8a", "title_pt": "Retináculo Patelar Medial",
                    "description_pt": "Dissecção subcutânea criando retalhos espessos; atenção ao ramo infrapatelar do n. safeno.",
                    "visible_layers": ["L1", "L2", "L3", "L4a", "L4b", "L5", "L7", "L8a"],
                    "layer_opacities": {"L8a": 0.60}, "highlight_ids": ["nerve.infrapatellar_branch_of_saphenous.R"],
                },
                {
                    "step": 3, "layer_badge": "Plano Sup. L4a", "title_pt": "Artrotomia Parapatelar Medial",
                    "description_pt": "Divisão do tendão quadricipital (mantendo ~4 mm de manguito medial para sutura), contornando a patela até a margem medial do lig. patelar.",
                    "visible_layers": ["L1", "L2", "L3", "L4a", "L5", "L7"],
                    "ghost_ids": ["muscle.vastus_medialis.R", "bone.patella.R"],
                    "highlight_ids": ["ligament.patellar.R"],
                },
                {
                    "step": 4, "layer_badge": "Profundo & Risco", "title_pt": "Ligamentos Cruzados e Meniscos",
                    "description_pt": "Eversão/lateralização da patela revelando LCA, LCP, meniscos medial/lateral. Cuidado com a artéria poplítea na cápsula posterior durante cortes tibiais!",
                    "visible_layers": ["L1", "L2", "L3", "L5", "L7"],
                    "hide_ids": ["capsule.knee_joint.R", "bone.patella.R"],
                    "highlight_ids": ["ligament.anterior_cruciate.R", "artery.popliteal.R"],
                },
                {
                    "step": 5, "layer_badge": "Cartilagem & Osso", "title_pt": "Côndilos Femorais e Platô Tibial",
                    "description_pt": "Exposição completa dos côndilos femorais, tróclea, meniscos e platô tibial em flexão do joelho.",
                    "visible_layers": ["L1", "L2", "L3"],
                    "hide_ids": ["capsule.knee_joint.R", "bone.patella.R"],
                },
            ],
        },
        {
            "id": "posterolateral_knee",
            "title_pt": "Via Lateral / Posterolateral do Joelho",
            "region_pt": "Joelho Lateral",
            "indications_pt": "Reconstrução do canto posterolateral (LCL/poplíteo), platô lateral posterior",
            "internervous_plane_pt": "Trato iliotibial (n. glúteo sup.) × Bíceps femoral (n. fibular comum / tibial)",
            "danger_structures": ["nerve.common_fibular.R", "artery.popliteal.R", "ligament.fibular_collateral.R"],
            "incision_curve_m": inc_plknee,
            "camera_focus": {
                "target_bl_m": [round(p_knee.x - 0.02, 4), round(p_knee.y + 0.01, 4), round(p_knee.z - 0.01, 4)],
                "view_dir_bl": [-0.94, 0.34, 0.10],
                "distance_m": 0.36,
            },
            "steps": [
                {
                    "step": 1, "layer_badge": "Pele L8b", "title_pt": "Incisão Lateral em 'S' / Hockey-stick",
                    "description_pt": "Centrada sobre o epicôndilo lateral em direção à cabeça da fíbula e tubérculo de Gerdy.",
                    "visible_layers": ["L1", "L2", "L3", "L4a", "L4b", "L5", "L7", "L8a", "L8b"],
                    "layer_opacities": {"L8b": 0.92}, "show_incision": True,
                },
                {
                    "step": 2, "layer_badge": "Fáscia L8a", "title_pt": "Trato Iliotibial e Fáscia Lateral",
                    "description_pt": "Abertura na borda posterior do trato iliotibial para abrir as 3 janelas posterolaterais.",
                    "visible_layers": ["L1", "L2", "L3", "L4a", "L4b", "L5", "L7", "L8a"],
                    "layer_opacities": {"L8a": 0.55},
                },
                {
                    "step": 3, "layer_badge": "Plano Sup. L4a", "title_pt": "Neurólise do Nervo Fibular Comum",
                    "description_pt": "SEMPRE identificar e isolar o nervo fibular comum na borda posterior do bíceps femoral antes de avançar profundamente!",
                    "visible_layers": ["L1", "L2", "L3", "L4a", "L4b", "L5", "L7"],
                    "ghost_ids": ["muscle.biceps_femoris_long_head.R", "muscle.biceps_femoris_short_head.R"],
                    "highlight_ids": ["nerve.common_fibular.R"],
                },
                {
                    "step": 4, "layer_badge": "Profundo & Risco", "title_pt": "Complexo LCL, Poplíteo e Popliteofibular",
                    "description_pt": "Exposição do LCL, tendão do poplíteo e lig. popliteofibular com proteção da a. poplítea (retraída medialmente).",
                    "visible_layers": ["L1", "L2", "L3", "L4b", "L5", "L7"],
                    "highlight_ids": ["nerve.common_fibular.R", "ligament.fibular_collateral.R", "artery.popliteal.R"],
                },
                {
                    "step": 5, "layer_badge": "Osso L1", "title_pt": "Cabeça da Fíbula e Côndilo Lateral",
                    "description_pt": "Visão direta dos túneis de reconstrução na cabeça da fíbula, epicôndilo lateral e menisco lateral.",
                    "visible_layers": ["L1", "L2", "L3", "L7"],
                    "highlight_ids": ["nerve.common_fibular.R"],
                },
            ],
        },
        {
            "id": "lateral_ankle_fibula",
            "title_pt": "Via Lateral do Tornozelo",
            "region_pt": "Tornozelo / Fíbula Distal",
            "indications_pt": "Fratura do maléolo lateral (Weber A/B/C), sindesmose e reconstrução de LTFA/LCF",
            "internervous_plane_pt": "Fibular curto (n. fibular sup.) × Extensor longo dos dedos / terceiro fibular (n. fibular prof.)",
            "danger_structures": ["nerve.superficial_fibular.R", "nerve.sural.R", "vein.small_saphenous.R"],
            "incision_curve_m": inc_ankle_lat,
            "camera_focus": {
                "target_bl_m": [round(lat_mall.x, 4), round(lat_mall.y, 4), round(lat_mall.z + 0.025, 4)],
                "view_dir_bl": [-0.95, -0.22, 0.12],
                "distance_m": 0.30,
            },
            "steps": [
                {
                    "step": 1, "layer_badge": "Pele L8b", "title_pt": "Incisão Longitudinal sobre a Fíbula Distal",
                    "description_pt": "Reta ao longo da margem posterior/lateral da fíbula distal; curva suavemente anteriormente sob o maléolo lateral se estendida.",
                    "visible_layers": ["L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7", "L8a", "L8b"],
                    "layer_opacities": {"L8b": 0.92}, "show_incision": True,
                },
                {
                    "step": 2, "layer_badge": "Fáscia L8a", "title_pt": "Retináculos Fibulares & Nn. Superficiais",
                    "description_pt": "Proteger o n. fibular superficial (anterior-proximal) e o n. sural + v. safena parva (retromaleolar lateral — corrigidos via ankle.json).",
                    "visible_layers": ["L1", "L2", "L3", "L4a", "L4b", "L6", "L7", "L8a"],
                    "layer_opacities": {"L8a": 0.65},
                    "highlight_ids": ["nerve.superficial_fibular.R", "nerve.sural.R", "vein.small_saphenous.R"],
                },
                {
                    "step": 3, "layer_badge": "Plano Sup. L4a", "title_pt": "Tendões Fibulares Longo e Curto",
                    "description_pt": "Retração posterior dos tendões fibulares protegendo a bainha sinovial no sulco retromaleolar.",
                    "visible_layers": ["L1", "L2", "L3", "L4a", "L6", "L7"],
                    "ghost_ids": ["muscle.fibularis_longus.R", "muscle.fibularis_brevis.R"],
                    "highlight_ids": ["nerve.sural.R"],
                },
                {
                    "step": 4, "layer_badge": "Profundo & Risco", "title_pt": "Sindesmose (AITFL) e Complexo Lateral",
                    "description_pt": "Visualização direta do ligamento tibiofibular anterior (AITFL), talofibular anterior (LTFA) e calcaneofibular (LCF).",
                    "visible_layers": ["L1", "L2", "L3", "L7"],
                    "highlight_ids": ["ligament.anterior_tibiofibular.R", "ligament.anterior_talofibular.R", "ligament.calcaneofibular.R"],
                },
                {
                    "step": 5, "layer_badge": "Osso L1", "title_pt": "Maléolo Lateral e Domo Talar",
                    "description_pt": "Exposição subperiosteal para placa lateral/posterolateral antiglide e inspeção articular do domo talar lateral.",
                    "visible_layers": ["L1", "L2", "L3"],
                },
            ],
        },
    ]

    # Validate 100% of referenced atlas_ids exist!
    broken_refs = []
    for ap in surgical_approaches:
        for did in ap["danger_structures"]:
            if did not in valid_ids:
                broken_refs.append((ap["id"], "danger", did))
        for st in ap["steps"]:
            for key in ("hide_ids", "ghost_ids", "highlight_ids"):
                for ref in st.get(key, []):
                    if ref not in valid_ids:
                        broken_refs.append((ap["id"], f"step{st['step']}.{key}", ref))
    if broken_refs:
        raise RuntimeError(f"BROKEN atlas_id REFERENCES IN LOWER-LIMB APPROACHES: {broken_refs}")
    print("Approach ID validation: 100% valid across all 6 lower-limb approaches x 5 steps!")

    catalog = {
        "region_id": "02_membro_inferior",
        "title_pt": "Membro Inferior Direito Completo",
        "version": "2.0.0",
        "attribution": "Z-Anatomy (CC BY-SA 4.0) · Live Anatomy Atlas (CC BY-SA 4.0) · BodyParts3D (DBCLS, CC BY 4.0) · Anatomy Studio (MIT)",
        "total_meshes": report["total_meshes"],
        "total_meshopt_mb": report["total_meshopt_glb_mb"],
        "joint_pivots_mm": report["joint_pivots_mm"],
        "layer_manifest": layer_manifest,
        "quick_combos": quick_combos,
        "structures": structures_out,
        "landmarks": report["landmarks"],
        "surgical_approaches": surgical_approaches,
    }

    for path in (OUT_REPO_CATALOG, OUT_WEB_CATALOG, OUT_DRIVE_CATALOG):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(catalog, f, indent=2, ensure_ascii=False)
        print(f"Saved catalog -> {path} ({os.path.getsize(path)/1024:.1f} KB)")

    # Update local atlas_index.json preserving existing Drive IDs!
    index = {}
    if os.path.exists(OUT_INDEX):
        with open(OUT_INDEX, "r", encoding="utf-8") as f:
            index = json.load(f)
    index["version"] = "2.1.0"
    existing_mods = index.get("modules", [])
    existing_ll = next((m for m in existing_mods if m.get("region_id") == "02_membro_inferior"), {})
    modules = [m for m in existing_mods if m.get("region_id") != "02_membro_inferior"]
    ll_entry = {
        "region_id": "02_membro_inferior",
        "title_pt": "Membro Inferior Direito Completo (10 camadas editáveis)",
        "status": "publicado_v2",
        "canonical_side": "R",
        "meshes": report["total_meshes"],
        "landmarks": report["total_landmarks"],
        "master_blend_mb": report["master_blend_mb"],
        "total_meshopt_glb_mb": report["total_meshopt_glb_mb"],
        "drive_ids": existing_ll.get("drive_ids", {}),
    }
    # Insert right after 01_membro_superior
    ins_pos = 1 if modules and modules[0].get("region_id") == "01_membro_superior" else 0
    modules.insert(ins_pos, ll_entry)
    index["modules"] = modules
    with open(OUT_INDEX, "w", encoding="utf-8") as f:
        json.dump(index, f, indent=2, ensure_ascii=False)
    print(f"Updated index -> {OUT_INDEX}")


if __name__ == "__main__":
    main()
