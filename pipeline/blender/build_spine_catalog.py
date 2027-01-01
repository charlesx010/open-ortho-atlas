"""Builds `spine_catalog.json` (repo, web public/data, and Drive staging) for `03_coluna_vertebral`.

Projects surgical approach incision curves directly onto `skin.spine_back.M` (posterior approaches)
or clean anatomical anterior curves (Smith-Robinson cervical / ALIF lumbar).

Usage:
  blender -b --factory-startup --python pipeline/blender/build_spine_catalog.py
"""
import csv
import json
import os
import re

import bpy
from mathutils import Vector

ATLAS_ROOT = "/home/antigravity/atlas-ortopedico-3d"
REPO_ROOT = "/home/antigravity/open-ortho-atlas"

MASTER_BLEND = os.path.join(ATLAS_ROOT, "regioes/03_coluna_vertebral/03_coluna_vertebral.blend")
REPORT_PATH = os.path.join(ATLAS_ROOT, "_refs/spine_extract_report.json")
TERMS_PTBR_PATH = os.path.join(ATLAS_ROOT, "_vendor/anatomy-studio/app/i18n/terms-pt-BR.ts")
TA2_CSV_PATH = os.path.join(ATLAS_ROOT, "_vendor/TA2.csv")

OUT_REPO = os.path.join(REPO_ROOT, "data/spine/spine_catalog.json")
OUT_WEB = os.path.join(REPO_ROOT, "apps/web/public/data/spine_catalog.json")
OUT_DRIVE = os.path.join(ATLAS_ROOT, "regioes/03_coluna_vertebral/03_coluna_vertebral_catalog.json")

CLINICAL_DB = {
    "bone.atlas_c1.M": {
        "name_pt": "Atlas (C1)",
        "clinical_notes": "Vértebra em anel sem corpo e sem processo espinhoso. Articula-se com côndilos occipitais e processo odontoide. Fratura de Jefferson (explosão): avaliar regra de Spence (> 6,9 mm de afastamento das massas laterais sugere lesão do ligamento transverso).",
        "danger_alert": "Artéria vertebral (segmento V3) cursa sobre o arco posterior no sulco da a. vertebral (~1,5–2 cm lateral à linha média).",
    },
    "bone.axis_c2.M": {
        "name_pt": "Áxis (C2)",
        "clinical_notes": "Abriga o processo odontoide (dente do áxis). Fraturas do odontoide (Anderson-D'Alonzo): tipo II (base) possui maior taxa de pseudoartrose; fratura do enforcado (espondilolistese traumática C2) acomete a pars interarticularis.",
    },
    "bone.vertebra_c7.M": {
        "name_pt": "Vértebra C7 (Proeminente)",
        "clinical_notes": "Transição cervicotorácica com processo espinhoso longo e não bífido. Seu forame transversário geralmente NÃO contém a artéria vertebral (ela entra em C6 em ~90%).",
    },
    "bone.vertebra_t12.M": {
        "name_pt": "Vértebra T12",
        "clinical_notes": "Fulcro da transição toracolombar (T10–L2) — segmento mais fraturado da coluna (AO Spine A/B/C; TLICS). Passagem de cifose torácica rígida para lordose lombar móvel.",
    },
    "bone.vertebra_l1.M": {
        "name_pt": "Vértebra L1",
        "clinical_notes": "Nível habitual de término do cone medular no adulto (entre T12 e L2). Fraturas explosão (A3/A4) exigem avaliação de retropulsão no canal e integridade do complexo ligamentar posterior (PLC).",
    },
    "bone.vertebra_l4.M": {
        "name_pt": "Vértebra L4",
        "clinical_notes": "Linha bicristal (Tuffier) projeta-se aproximadamente no nível L4–L5. Ponto clássico de punção, laminotomia e artrodese intersomática.",
    },
    "bone.vertebra_l5.M": {
        "name_pt": "Vértebra L5",
        "clinical_notes": "Maior corpo vertebral com forma em cunha anterior (contribui para a lordose lombossacral). Sítio clássico de espondilólise/espondilolistese ístmica (Meyerding I–V).",
    },
    "bone.sacrum.M": {
        "name_pt": "Sacro",
        "clinical_notes": "Fusão de 5 vértebras sacrais. Fraturas sacrais (Denis zonas I, II e III): zona III (central) cursa com alto risco de lesão neurológica / síndrome da cauda equina. Base para fixação S1/S2AI.",
    },
    "disc.annulus_l4_l5.M": {
        "name_pt": "Disco Intervertebral L4–L5 (Ânulo Fibroso)",
        "clinical_notes": "Junto com L5–S1, concentra ~90% das hérnias lombares. Hérnia posterolateral L4–L5 comprime tipicamente a raiz L5 (descendente) — déficit de dorsiflexão do hálux (EHL) e sensibilidade no dorso do pé.",
    },
    "disc.nucleus_l4_l5.M": {
        "name_pt": "Núcleo Pulposo L4–L5",
        "clinical_notes": "Centro gelatinoso rico em proteoglicanos e água (colágeno tipo II). Migra posteriormente na flexão lombar, podendo extruir através do ânulo e PLL.",
    },
    "disc.annulus_l5_s1.M": {
        "name_pt": "Disco Intervertebral L5–S1 (Ânulo Fibroso)",
        "clinical_notes": "Hérnia posterolateral L5–S1 comprime tipicamente a raiz S1 — hiporreflexia aquileia, fraqueza de flexão plantar (tríceps sural) e parestesia na borda lateral/planta do pé.",
    },
    "disc.nucleus_l5_s1.M": {
        "name_pt": "Núcleo Pulposo L5–S1",
        "clinical_notes": "Principal nível de extrusão discal lombar central/posterolateral; hérnia central volumosa pode desencadear síndrome da cauda equina (urgência cirúrgica!).",
        "danger_alert": "Urgência TEOT: retenção urinária, anestesia em sela e perda do tônus esfincteriano = descompressão imediata (< 24–48 h).",
    },
    "ligament.anterior_longitudinal_ligament.M": {
        "name_pt": "Ligamento Longitudinal Anterior (LLA)",
        "clinical_notes": "Faixa larga e resistente na face anterior dos corpos e discos. Principal estabilizador contra hiperextensão; lesão em hiperextensão caracteriza padrão AO Spine B3.",
    },
    "ligament.posterior_longitudinal_ligament.M": {
        "name_pt": "Ligamento Longitudinal Posterior (LLP)",
        "clinical_notes": "Mais estreito lateralmente na coluna lombar (por isso hérnias discais ocorrem preferencialmente na região posterolateral/paracentral). Restringe flexão e compõe a coluna média de Denis.",
    },
    "ligament.ligamenta_flava.M": {
        "name_pt": "Ligamento Amarelo (Ligamenta Flava)",
        "clinical_notes": "Rico em elastina (80%), une lâminas adjacentes. Sua hipertrofia é causa clássica de estenose de canal lombar (claudicação neurogênica). Na laminotomia, é aberto com cuidado para proteger o saco dural.",
    },
    "nerve.white_matter_of_spinal_cord.M": {
        "name_pt": "Medula Espinal (Substância Branca)",
        "clinical_notes": "Estende-se do forame magno até o cone medular (L1–L2). Tratos principais: corticoespinhal lateral (motor ipsilateral), espinotalâmico (dor/temperatura contralateral) e colunas posteriores (propriocepção ipsilateral).",
        "danger_alert": "Lesão crítica em abordagens cervicais/torácicas e fraturas com retropulsão.",
    },
    "nerve.cauda_equina.M": {
        "name_pt": "Cauda Equina",
        "clinical_notes": "Feixe de raízes lombossacrais (L2–Co) no saco dural abaixo do cone medular. Mais tolerante à retração medial controlada que a medula torácica/cervical.",
        "danger_alert": "Síndrome da cauda equina é emergência ortopédica/neurocirúrgica!",
    },
    "nerve.spinal_dura.M": {
        "name_pt": "Dura-máter Espinal (Saco Dural)",
        "clinical_notes": "Envoltório fibroso mais externo da medula e cauda equina. Lesão incidental (durotomia) exige sutura hermética ou selante dural para prevenir fístula liquórica.",
    },
    "artery.vertebral_artery.R": {
        "name_pt": "Artéria Vertebral (Direita)",
        "clinical_notes": "4 segmentos: V1 (pré-foraminal), V2 (forames transversários C6–C1), V3 (sulco de C1 — risco em fixação posterior C1–C2) e V4 (intracraniano).",
        "danger_alert": "Risco crítico na dissecção lateral excessiva em Smith-Robinson e parafusos C1/C2.",
    },
    "artery.vertebral_artery.L": {
        "name_pt": "Artéria Vertebral (Esquerda)",
        "clinical_notes": "Frequentemente dominante em calibre (~60%). Cursa pelos forames transversários de C6 a C1 antes de formar a artéria basilar.",
        "danger_alert": "Proteger no sulco do arco posterior de C1 (V3) e evitar desvios laterais em corpectomia cervical.",
    },
    "artery.abdominal_aorta.M": {
        "name_pt": "Aorta Abdominal",
        "clinical_notes": "Bifurca-se em artérias ilíacas comuns aproximadamente na altura do corpo de L4 (acima do disco L5–S1, criando a janela triangular segura para ALIF em L5–S1).",
        "danger_alert": "Risco vascular grave em abordagens anteriores lombares (ALIF) e extrusão anterior de curetas/instrumentais.",
    },
    "vein.inferior_vena_cava_abdominal_part.M": {
        "name_pt": "Veia Cava Inferior (Abdominal)",
        "clinical_notes": "Confluência das veias ilíacas comuns à direita e ligeiramente abaixo da bifurcação aórtica (~L4–L5). A veia ilíaca comum esquerda cruza obliquamente sobre L5–S1!",
        "danger_alert": "Principal risco hemorrágico no acesso ALIF L4–L5 / L5–S1 (tração controlada com proteção venosa).",
    },
    "vein.common_iliac_vein.L": {
        "name_pt": "Veia Ilíaca Comum (Esquerda)",
        "clinical_notes": "Cruza anteriormente ao corpo vertebral de L5 em direção à VCI — deve ser mobilizada delicadamente para a direita no acesso ALIF L4–L5 após ligadura da veia iliolombar.",
        "danger_alert": "Alta incidência de lesão venosa iatrogênica no acesso anterior lombar se não houver ligadura da v. iliolombar.",
    },
    "fascia.posterior_layer_of_thoracolumbar_fascia.R": {
        "name_pt": "Fáscia Toracolombar (Folheto Posterior, D)",
        "clinical_notes": "Estrutura aponeurótica espessa que envolve o eretor da espinha; deve ser aberta longitudinalmente na linha média (ou paramediana no acesso de Wiltse) e fechada firmemente.",
    },
    "fascia.posterior_layer_of_thoracolumbar_fascia.L": {
        "name_pt": "Fáscia Toracolombar (Folheto Posterior, E)",
        "clinical_notes": "Envolve o compartimento posterior lombar e conecta o latíssimo do dorso ao eretor da espinha e glúteo máximo.",
    },
}

LAYER_META = [
    ("L1", "Ossos (C1–Cóccix)", "Ossos", "L1_bones.glb", "#DCC79E", True, 1.0, "26 ossos axiais (C1–C7, T1–T12, L1–L5, sacro e cóccix) selados para corte e fratura."),
    ("L1_contexto", "Contexto (Ilíacos/Costelas)", "Contexto", "L1_axial_context.glb", "#DED6C4", False, 0.38, "Referência óssea adjacente opcional: ilíacos bilaterais e costelas 1 e 12."),
    ("L2", "Discos & Núcleos", "Discos", "L2_cartilage.glb", "#8CBED6", True, 1.0, "Todos os 23 discos intervertebrais (ânulo fibroso + núcleo pulposo) e sínfise sacrococcígea."),
    ("L3", "Ligamentos", "Ligam.", "L3_ligaments_bursas.glb", "#DED4BA", False, 1.0, "LLA, LLP, ligamento amarelo, interespinhoso, supraespinhoso, nucal, iliolombar e sacroilíacos."),
    ("L4a", "Músculos Superficiais", "Músc. Sup.", "L4a_muscles_superficial.glb", "#9B2F26", False, 1.0, "Trapézio, latíssimo do dorso, romboides, levantador da escápula, esplênios e ECM."),
    ("L4b", "Músculos Profundos", "Músc. Prof.", "L4b_muscles_deep.glb", "#81241C", False, 1.0, "Eretor da espinha, multífidos, semiespinhal, rotadores, escalenos, longo do pescoço, psoas e quadrado lombar."),
    ("L5", "Artérias", "Artérias", "L5_arteries.glb", "#BE1A20", False, 1.0, "Artérias vertebrais, carótidas, aorta torácica/abdominal, lombares, intercostais e ilíacas."),
    ("L6", "Veias", "Veias", "L6_veins.glb", "#1D4A94", False, 1.0, "Jugulares, cava superior/inferior, ázigo/hemiázigo, lombares ascendentes e ilíacas."),
    ("L7", "Medula & Nervos", "Nervos", "L7_nerves.glb", "#E2AE14", False, 1.0, "Medula espinal, dura-máter, cauda equina, raízes espinais, gânglios e plexos proximais."),
    ("L8a", "Fáscias", "Fáscias", "L8a_fascia.glb", "#E8E1CF", False, 0.72, "Folhetos anterior, médio e posterior da fáscia toracolombar e fáscia iliopsoas."),
    ("L8b", "Pele (Dorso/Pescoço)", "Pele", "L8b_skin.glb", "#D9A78B", False, 0.55, "Envelope cutâneo contínuo posterior (pescoço, dorso, lombar, sacro e glúteo)."),
]

QUICK_COMBOS = [
    {"id": "bones", "label_pt": "Só Osso + Discos", "layers": ["L1", "L2"]},
    {"id": "bones_vasc", "label_pt": "Osso + Vascular", "layers": ["L1", "L2", "L5", "L6"]},
    {"id": "bones_vasc_nerve", "label_pt": "Osso + Vasc + Medula", "layers": ["L1", "L2", "L5", "L6", "L7"]},
    {"id": "musc_vasc_nerve", "label_pt": "Osso + Músc + Vasc + Nervo", "layers": ["L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7"]},
    {"id": "full_skin", "label_pt": "Completo + Pele", "layers": ["L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7", "L8a", "L8b"], "opacities": {"L8b": 0.48, "L8a": 0.58}},
]


def load_ptbr_map():
    m = {}
    if os.path.exists(TERMS_PTBR_PATH):
        txt = open(TERMS_PTBR_PATH, "r", encoding="utf-8", errors="ignore").read()
        for k, v in re.findall(r'"([^"]+)"\s*:\s*"([^"]+)"', txt):
            m[k.lower()] = v
    return m


def load_ta2_latin():
    m = {}
    if os.path.exists(TA2_CSV_PATH):
        with open(TA2_CSV_PATH, "r", encoding="utf-8", errors="ignore") as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) >= 4:
                    en = row[2].strip().lower()
                    la = row[1].strip()
                    if en and la and en not in m:
                        m[en] = la
    return m


def translate_fallback(src_name):
    s = re.sub(r"\.(r|l)$", "", src_name)
    s = re.sub(r"^(Right|Left)\s+", "", s)
    reps = [
        ("Vertebra ", "Vértebra "),
        ("Intervertebral disc ", "Disco Intervertebral "),
        ("Nucleus pulposus ", "Núcleo Pulposo "),
        ("Anterior longitudinal ligament", "Ligamento Longitudinal Anterior"),
        ("Posterior longitudinal ligament", "Ligamento Longitudinal Posterior"),
        ("Ligamenta flava", "Ligamentos Amarelos"),
        ("Supraspinous ligament", "Ligamento Supraespinhoso"),
        ("Interspinous ligaments", "Ligamentos Interespinhosos"),
        ("Intertransverse ligaments", "Ligamentos Intertransversários"),
        ("Nuchal ligament", "Ligamento Nucal"),
        ("Iliolumbar ligament", "Ligamento Iliolombar"),
        ("Sacrospinous ligament", "Ligamento Sacroespinhal"),
        ("Sacrotuberous ligament", "Ligamento Sacrotuberal"),
        ("Hip bone", "Osso do Quadril (Contexto)"),
        ("First rib", "Primeira Costela (Contexto)"),
        ("Twelfth rib", "Décima Segunda Costela (Contexto)"),
        ("muscle", "Músculo"),
        ("artery", "Artéria"),
        ("vein", "Veia"),
        ("nerve", "Nervo"),
        ("fascia", "Fáscia"),
    ]
    for a, b in reps:
        s = s.replace(a, b)
    if src_name.endswith(".r") or src_name.startswith("Right "):
        s += " (D)"
    elif src_name.endswith(".l") or src_name.startswith("Left "):
        s += " (E)"
    return s


def project_curve_to_skin(skin_obj, pts, push_dir):
    out = []
    pdir = Vector(push_dir).normalized()
    for p in pts:
        v = Vector(p)
        if skin_obj:
            hit, loc, norm, _idx = skin_obj.closest_point_on_mesh(v)
            if hit and (loc - v).length < 0.14:
                n = norm.normalized()
                if n.dot(pdir) < 0:
                    n = -n
                v = loc + n * 0.0028
        out.append([round(float(v.x), 5), round(float(v.y), 5), round(float(v.z), 5)])
    return out


def main():
    with open(REPORT_PATH, "r", encoding="utf-8") as f:
        report = json.load(f)

    bpy.ops.wm.open_mainfile(filepath=MASTER_BLEND)
    skin_obj = bpy.data.objects.get("skin.spine_back.M")
    ptbr_map = load_ptbr_map()
    ta2_map = load_ta2_latin()

    structures = []
    for item in report["objects"]:
        aid = item["atlas_id"]
        sname = item["source_name"]
        base_en = re.sub(r"\.(r|l)$", "", sname)
        cdb = CLINICAL_DB.get(aid, {})
        name_pt = cdb.get("name_pt") or ptbr_map.get(base_en.lower()) or translate_fallback(sname)
        name_la = ta2_map.get(base_en.lower(), "")
        entry = {
            "atlas_id": aid,
            "name_pt": name_pt,
            "name_en": sname,
            "name_la": name_la,
            "layer": item["layer"],
            "group": item["group"],
            "side": item["side"],
            "center_mm": item["center_mm"],
            "size_mm": item["size_mm"],
        }
        for k in ("clinical_notes", "danger_alert"):
            if k in cdb:
                entry[k] = cdb[k]
        structures.append(entry)

    # Read rig_spec if already rigged
    existing_rig = None
    existing_total_mb = round(sum(0 for _ in []), 2)
    if os.path.exists(OUT_REPO):
        old_cat = json.load(open(OUT_REPO, "r", encoding="utf-8"))
        existing_rig = old_cat.get("rig_spec")
        existing_total_mb = old_cat.get("total_meshopt_mb", 0.0)

    piv = report["joint_pivots_mm"]
    p_c5 = Vector(piv["cervical_c5"]) / 1000.0
    p_t7 = Vector(piv["thoracic_t7"]) / 1000.0
    p_l45 = Vector(piv["lumbar_l4_l5"]) / 1000.0
    p_l5s1 = Vector(piv["lumbosacral_l5_s1"]) / 1000.0

    # 5 canonical orthopedic/neurosurgical spine approaches (5 steps each)
    approaches = [
        {
            "id": "smith_robinson_cervical",
            "title_pt": "Via Anterior Cervical (Smith-Robinson)",
            "region_pt": "Coluna Cervical (C3–C7)",
            "indications_pt": "ACDF, hérnia discal cervical, mielopatia espondilótica e corpectomia.",
            "internervous_plane_pt": "Plano entre bainha carotídea (lateral) e eixo traqueoesofágico (medial).",
            "danger_structures": ["artery.right_common_carotid_artery.R", "artery.vertebral_artery.R", "nerve.white_matter_of_spinal_cord.M"],
            "recommended_pose_id": "cervical_acdf_ext",
            "incision_curve_m": [
                [round(p_c5.x - 0.042, 4), round(p_c5.y - 0.072, 4), round(p_c5.z + 0.005, 4)],
                [round(p_c5.x - 0.015, 4), round(p_c5.y - 0.080, 4), round(p_c5.z + 0.004, 4)],
                [round(p_c5.x + 0.008, 4), round(p_c5.y - 0.078, 4), round(p_c5.z + 0.003, 4)],
            ],
            "camera_focus": {
                "target_bl_m": [round(p_c5.x, 4), round(p_c5.y - 0.01, 4), round(p_c5.z, 4)],
                "view_dir_bl": [-0.32, -0.94, 0.12],
                "distance_m": 0.34,
            },
            "steps": [
                {"step": 1, "title_pt": "Incisão Transversa Cervical", "layer_badge": "Pele", "description_pt": "Incisão transversa em prega cutânea anterior direita na projeção do nível alvo (C5–C6).", "visible_layers": ["L1", "L2", "L4a", "L8b"], "layer_opacities": {"L8b": 0.72}, "show_incision": True},
                {"step": 2, "title_pt": "Afastamento do ECM", "layer_badge": "Superficial", "description_pt": "Abertura do platisma e afastamento lateral do esternocleidomastóideo.", "visible_layers": ["L1", "L2", "L4a", "L5", "L6"], "layer_opacities": {"L4a": 0.32}, "show_incision": False},
                {"step": 3, "title_pt": "Plano Vasculonervoso", "layer_badge": "Vascular", "description_pt": "Dissecção romba medial à bainha carotídea e veia jugular interna, lateral à traqueia/esôfago.", "visible_layers": ["L1", "L2", "L4b", "L5", "L6"], "highlight_ids": ["artery.right_common_carotid_artery.R"], "show_incision": False},
                {"step": 4, "title_pt": "Músculo Longo do Pescoço & A. Vertebral", "layer_badge": "Risco", "description_pt": "Descolamento subperiosteal do longo do pescoço; manter afastadores estritamente mediais aos processos unciformes para proteger a a. vertebral.", "visible_layers": ["L1", "L2", "L3", "L4b", "L5", "L7"], "highlight_ids": ["artery.vertebral_artery.R", "nerve.white_matter_of_spinal_cord.M"], "show_incision": False},
                {"step": 5, "title_pt": "Discectomia & Exposição do LLA/LLP", "layer_badge": "Osso/Disco", "description_pt": "Exposição do disco intervertebral, ressecção do ânulo/núcleo e descompressão até o LLP.", "visible_layers": ["L1", "L2", "L3"], "highlight_ids": ["disc.annulus_c5_c6.M", "ligament.posterior_longitudinal_ligament.M"], "show_incision": False},
            ],
        },
        {
            "id": "posterior_cervical",
            "title_pt": "Via Posterior Cervical (Mediana)",
            "region_pt": "Coluna Cervical (C1–C7)",
            "indications_pt": "Laminoplastia, laminectomia, fixação de massa lateral e artrodese C1–C2.",
            "internervous_plane_pt": "Plano avascular pela linha média (ligamento nucal / rafe mediana).",
            "danger_structures": ["artery.vertebral_artery.R", "artery.vertebral_artery.L", "nerve.white_matter_of_spinal_cord.M"],
            "recommended_pose_id": "cervical_post_flex",
            "incision_curve_m": project_curve_to_skin(skin_obj, [
                [0.0, p_c5.y + 0.095, p_c5.z + 0.075],
                [0.0, p_c5.y + 0.098, p_c5.z + 0.01],
                [0.0, p_c5.y + 0.095, p_c5.z - 0.055],
            ], (0, 1, 0)),
            "camera_focus": {
                "target_bl_m": [0.0, round(p_c5.y + 0.02, 4), round(p_c5.z + 0.01, 4)],
                "view_dir_bl": [-0.22, 0.96, 0.14],
                "distance_m": 0.34,
            },
            "steps": [
                {"step": 1, "title_pt": "Incisão Mediana Posterior", "layer_badge": "Pele", "description_pt": "Incisão longitudinal mediana entre a protuberância occipital externa e o processo espinhoso de C7.", "visible_layers": ["L1", "L2", "L8b"], "layer_opacities": {"L8b": 0.85}, "show_incision": True},
                {"step": 2, "title_pt": "Ligamento Nucal & Trapézio", "layer_badge": "Fáscia", "description_pt": "Dissecção rigorosamente pela linha média avascular através do ligamento nucal.", "visible_layers": ["L1", "L2", "L3", "L4a"], "layer_opacities": {"L4a": 0.40}, "show_incision": False},
                {"step": 3, "title_pt": "Afastamento Paravertebral", "layer_badge": "Profundo", "description_pt": "Descolamento subperiosteal de esplênios, semiespinhal e multífidos expondo lâminas e massas laterais.", "visible_layers": ["L1", "L2", "L3", "L4b"], "layer_opacities": {"L4b": 0.38}, "show_incision": False},
                {"step": 4, "title_pt": "Proteção da Artéria Vertebral (V3)", "layer_badge": "Risco", "description_pt": "Cuidado extremo no sulco do arco posterior de C1 (~1,5–2 cm lateral à linha média) e forames transversários.", "visible_layers": ["L1", "L2", "L3", "L5", "L7"], "highlight_ids": ["artery.vertebral_artery.R", "artery.vertebral_artery.L"], "show_incision": False},
                {"step": 5, "title_pt": "Lâminas & Massas Laterais", "layer_badge": "Osso", "description_pt": "Exposição óssea completa para parafusos de massa lateral ou laminoplastia open-door.", "visible_layers": ["L1", "L2", "L3"], "highlight_ids": ["bone.atlas_c1.M", "bone.axis_c2.M"], "show_incision": False},
            ],
        },
        {
            "id": "posterior_thoracic_pedicle",
            "title_pt": "Via Posterior Torácica (Pedículos)",
            "region_pt": "Coluna Torácica (T4–T12)",
            "indications_pt": "Fraturas toracolombares (AO Spine), escoliose idiopática e parafusos pediculares.",
            "internervous_plane_pt": "Linha média entre músculos paravertebrais inervados por ramos dorsais segmentares.",
            "danger_structures": ["nerve.white_matter_of_spinal_cord.M", "artery.thoracic_aorta.M"],
            "recommended_pose_id": "anatomical",
            "incision_curve_m": project_curve_to_skin(skin_obj, [
                [0.0, p_t7.y + 0.085, p_t7.z + 0.09],
                [0.0, p_t7.y + 0.090, p_t7.z],
                [0.0, p_t7.y + 0.085, p_t7.z - 0.09],
            ], (0, 1, 0)),
            "camera_focus": {
                "target_bl_m": [0.0, round(p_t7.y + 0.01, 4), round(p_t7.z, 4)],
                "view_dir_bl": [-0.30, 0.94, 0.14],
                "distance_m": 0.44,
            },
            "steps": [
                {"step": 1, "title_pt": "Incisão Mediana Torácica", "layer_badge": "Pele", "description_pt": "Marcação longitudinal sobre os processos espinhosos torácicos guiada por radioscopia.", "visible_layers": ["L1", "L2", "L8b"], "layer_opacities": {"L8b": 0.85}, "show_incision": True},
                {"step": 2, "title_pt": "Trapézio, Romboides & Fáscia", "layer_badge": "Superficial", "description_pt": "Abertura longitudinal da fáscia superficial e inserções mediais de trapézio e romboides.", "visible_layers": ["L1", "L2", "L4a", "L8a"], "layer_opacities": {"L4a": 0.35}, "show_incision": False},
                {"step": 3, "title_pt": "Eretor da Espinha & Multífidos", "layer_badge": "Profundo", "description_pt": "Elevação subperiosteal lateral até as pontas dos processos transversos torácicos.", "visible_layers": ["L1", "L2", "L3", "L4b"], "layer_opacities": {"L4b": 0.32}, "show_incision": False},
                {"step": 4, "title_pt": "Medula Espinal & Aorta Anterior", "layer_badge": "Risco", "description_pt": "Evitar violação medial do pedículo (medula torácica) e perfuração anterior (aorta torácica descendente).", "visible_layers": ["L1", "L2", "L5", "L7"], "highlight_ids": ["nerve.white_matter_of_spinal_cord.M", "artery.thoracic_aorta.M"], "show_incision": False},
                {"step": 5, "title_pt": "Entrada Pedicular & Facetas", "layer_badge": "Osso", "description_pt": "Exposição óssea das articulações facetárias e junção processo transverso / pars para instrumentação.", "visible_layers": ["L1", "L2", "L3"], "highlight_ids": ["bone.vertebra_t7.M", "bone.vertebra_t8.M"], "show_incision": False},
            ],
        },
        {
            "id": "lumbar_microdiscectomy",
            "title_pt": "Microdiscectomia Lombar (L4–L5)",
            "region_pt": "Coluna Lombar (L4–S1)",
            "indications_pt": "Hérnia discal lombar sintomática, estenose de canal e síndrome da cauda equina.",
            "internervous_plane_pt": "Elevação subperiosteal do multífido (ramos dorsais) / rafe da fáscia toracolombar.",
            "danger_structures": ["nerve.cauda_equina.M", "nerve.spinal_dura.M", "artery.abdominal_aorta.M"],
            "recommended_pose_id": "lumbar_flexion",
            "incision_curve_m": project_curve_to_skin(skin_obj, [
                [0.0, p_l45.y + 0.095, p_l45.z + 0.045],
                [0.0, p_l45.y + 0.098, p_l45.z],
                [0.0, p_l45.y + 0.095, p_l45.z - 0.045],
            ], (0, 1, 0)),
            "camera_focus": {
                "target_bl_m": [0.0, round(p_l45.y + 0.01, 4), round(p_l45.z, 4)],
                "view_dir_bl": [-0.36, 0.92, 0.16],
                "distance_m": 0.34,
            },
            "steps": [
                {"step": 1, "title_pt": "Incisão Mediana Lombar (L4–L5)", "layer_badge": "Pele", "description_pt": "Incisão longitudinal curta (3–5 cm) centrada no espaço interlaminar L4–L5 confirmado por radioscopia.", "visible_layers": ["L1", "L2", "L8b"], "layer_opacities": {"L8b": 0.82}, "show_incision": True},
                {"step": 2, "title_pt": "Fáscia Toracolombar", "layer_badge": "Fáscia", "description_pt": "Abertura longitudinal do folheto posterior da fáscia toracolombar justa-espinhosa.", "visible_layers": ["L1", "L2", "L3", "L8a"], "layer_opacities": {"L8a": 0.65}, "show_incision": False},
                {"step": 3, "title_pt": "Descolamento dos Multífidos", "layer_badge": "Profundo", "description_pt": "Elevação subperiosteal lateral preservando a cápsula facetária L4–L5.", "visible_layers": ["L1", "L2", "L3", "L4b"], "layer_opacities": {"L4b": 0.32}, "show_incision": False},
                {"step": 4, "title_pt": "Ligamento Amarelo & Saco Dural", "layer_badge": "Risco", "description_pt": "Laminotomia inferior de L4 e abertura cuidadosa do ligamento amarelo protegendo dura-máter e cauda equina.", "visible_layers": ["L1", "L2", "L3", "L7"], "highlight_ids": ["ligament.ligamenta_flava.M", "nerve.cauda_equina.M", "nerve.spinal_dura.M"], "show_incision": False},
                {"step": 5, "title_pt": "Disco & Núcleo Pulposo L4–L5", "layer_badge": "Osso/Disco", "description_pt": "Retração medial suave da raiz/saco dural e remoção do fragmento extruso do núcleo pulposo L4–L5.", "visible_layers": ["L1", "L2", "L7"], "highlight_ids": ["disc.annulus_l4_l5.M", "disc.nucleus_l4_l5.M"], "show_incision": False},
            ],
        },
        {
            "id": "alif_anterior_lumbar",
            "title_pt": "Via Anterior Lombar (ALIF L5–S1)",
            "region_pt": "Transição Lombossacral (L4–S1)",
            "indications_pt": "Artrodese intersomática anterior, restauração de lordose e espondilolistese.",
            "internervous_plane_pt": "Acesso retroperitoneal medial ao músculo psoas maior, janela infra-bifurcação vascular.",
            "danger_structures": ["artery.abdominal_aorta.M", "vein.inferior_vena_cava_abdominal_part.M", "vein.common_iliac_vein.L"],
            "recommended_pose_id": "lumbar_extension",
            "incision_curve_m": [
                [round(p_l5s1.x + 0.025, 4), round(p_l5s1.y - 0.145, 4), round(p_l5s1.z + 0.035, 4)],
                [round(p_l5s1.x, 4), round(p_l5s1.y - 0.150, 4), round(p_l5s1.z + 0.020, 4)],
                [round(p_l5s1.x - 0.025, 4), round(p_l5s1.y - 0.145, 4), round(p_l5s1.z + 0.005, 4)],
            ],
            "camera_focus": {
                "target_bl_m": [round(p_l5s1.x, 4), round(p_l5s1.y - 0.01, 4), round(p_l5s1.z + 0.03, 4)],
                "view_dir_bl": [0.24, -0.96, 0.14],
                "distance_m": 0.42,
            },
            "steps": [
                {"step": 1, "title_pt": "Incisão Abdominal Anterior", "layer_badge": "Pele/Plano", "description_pt": "Acesso Pfannenstiel ou paramediano esquerdo retroperitoneal focado em L5–S1.", "visible_layers": ["L1", "L2", "L1_contexto", "L5", "L6"], "layer_opacities": {"L1_contexto": 0.35}, "show_incision": True},
                {"step": 2, "title_pt": "Plano Medial ao Psoas", "layer_badge": "Profundo", "description_pt": "Rebatimento peritoneal para direita e exposição anterior sobre o psoas e promontório.", "visible_layers": ["L1", "L2", "L4b", "L5", "L6"], "layer_opacities": {"L4b": 0.42}, "show_incision": False},
                {"step": 3, "title_pt": "Bifurcação Aorto-Ilíaca", "layer_badge": "Vascular", "description_pt": "Identificação da bifurcação aórtica e da veia ilíaca comum esquerda cruzando sobre L5–S1.", "visible_layers": ["L1", "L2", "L5", "L6"], "highlight_ids": ["artery.abdominal_aorta.M", "vein.common_iliac_vein.L"], "show_incision": False},
                {"step": 4, "title_pt": "Ligadura Vasos Sacrais Medianos", "layer_badge": "Risco", "description_pt": "Ligadura segura dos vasos sacrais medianos e afastamento lateral das estruturas ilíacas.", "visible_layers": ["L1", "L2", "L3", "L5", "L6"], "highlight_ids": ["artery.median_sacral_artery.M", "vein.inferior_vena_cava_abdominal_part.M"], "show_incision": False},
                {"step": 5, "title_pt": "Janela Discal L5–S1", "layer_badge": "Osso/Disco", "description_pt": "Incisão do LLA e discectomia ampla L5–S1 com preservação das placas terminais para cage lordótico.", "visible_layers": ["L1", "L2", "L3"], "highlight_ids": ["disc.annulus_l5_s1.M", "ligament.anterior_longitudinal_ligament.M"], "show_incision": False},
            ],
        },
    ]

    layer_manifest = []
    for lid, label_pt, short_pt, fn, hex_c, def_vis, def_op, desc_pt in LAYER_META:
        layer_manifest.append({
            "id": lid,
            "label_pt": label_pt,
            "short_pt": short_pt,
            "file": fn,
            "color_hex": hex_c,
            "default_visible": def_vis,
            "default_opacity": def_op,
            "mesh_count": report["layer_counts"].get(lid, 0),
            "meshopt_kb": 0.0,
            "description_pt": desc_pt,
        })

    catalog = {
        "region_id": "03_coluna_vertebral",
        "title_pt": "Coluna Vertebral Completa (C1–Cóccix)",
        "version": "3.0.0",
        "attribution": (
            "Z-Anatomy (CC BY-SA 4.0) · Live Anatomy Atlas (CC BY-SA 4.0) · "
            "BodyParts3D (DBCLS, CC BY 4.0) · Anatomy Studio (MIT) · "
            "Rig Biomechanics inspired by human-muscle-rig (CC BY 4.0)"
        ),
        "total_meshes": report["total_meshes"],
        "total_meshopt_mb": existing_total_mb,
        "joint_pivots_mm": piv,
        "layer_manifest": layer_manifest,
        "quick_combos": QUICK_COMBOS,
        "structures": structures,
        "landmarks": report["landmarks"],
        "surgical_approaches": approaches,
    }
    if existing_rig:
        catalog["rig_spec"] = existing_rig

    for out_path in (OUT_REPO, OUT_WEB, OUT_DRIVE):
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(catalog, f, indent=2, ensure_ascii=False)
        print(f"Saved catalog -> {out_path} ({os.path.getsize(out_path)/1024:.1f} KB)")


if __name__ == "__main__":
    main()
