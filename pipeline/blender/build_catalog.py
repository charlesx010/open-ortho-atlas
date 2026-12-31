"""Builds `upper_limb_catalog.json` (+ copies to web public/data & Drive staging) and updates `atlas_index.json`.

Runs inside Blender 4.2 (`-b --factory-startup`) so it projects every surgical approach's
3D incision polyline directly onto the real `skin.upper_limb_thorax.R` surface (+2.5 mm normal offset).

Combines:
- Geometry & GLB stats from `_refs/upper_limb_extract_report.json`
- PT-BR dictionary from `_vendor/anatomy-studio/app/i18n/terms-pt-BR.ts` (MIT)
- Official TA2 Latin + PT-BR from `_vendor/TA2.csv` (Z-Anatomy)
- Curated clinical orthopedic/TEOT notes (O/I/N/V/A, danger alerts, 6 x 5-step surgical approaches)

Usage:
  blender -b --factory-startup --python pipeline/blender/build_catalog.py
"""
import csv
import json
import os
import re
import sys

import bpy
from mathutils import Vector

ATLAS_ROOT = "/home/antigravity/atlas-ortopedico-3d"
REPO_ROOT = "/home/antigravity/open-ortho-atlas"

MASTER_BLEND = os.path.join(ATLAS_ROOT, "regioes/01_membro_superior/01_membro_superior.blend")
REPORT_PATH = os.path.join(ATLAS_ROOT, "_refs/upper_limb_extract_report.json")
TERMS_PTBR_PATH = os.path.join(ATLAS_ROOT, "_vendor/anatomy-studio/app/i18n/terms-pt-BR.ts")
TA2_CSV_PATH = os.path.join(ATLAS_ROOT, "_vendor/TA2.csv")

OUT_REPO_CATALOG = os.path.join(REPO_ROOT, "data/upper_limb/upper_limb_catalog.json")
OUT_WEB_CATALOG = os.path.join(REPO_ROOT, "apps/web/public/data/upper_limb_catalog.json")
OUT_DRIVE_CATALOG = os.path.join(ATLAS_ROOT, "regioes/01_membro_superior/01_membro_superior_catalog.json")
OUT_INDEX = os.path.join(ATLAS_ROOT, "atlas_index.json")

# Curated high-yield orthopedic clinical database (PT-BR, TEOT focus)
CLINICAL_DB = {
    "bone.clavicle.R": {
        "name_pt": "Clavícula",
        "clinical_notes": "Primeiro osso a ossificar (intramembranosa, 5ª–6ª semana). Articula-se com manúbrio esternal (EC) e acrômio (AC). Protege vasos subclávios e plexo braquial.",
    },
    "bone.scapula.R": {
        "name_pt": "Escápula",
        "clinical_notes": "Anteversão fisiológica de 30–40° no plano escapular. Marco cirúrgico: coracoide, acrômio, espinha e incisuras supraescapular/espinoglenoidal.",
    },
    "bone.humerus.R": {
        "name_pt": "Úmero",
        "clinical_notes": "Cabeça (1/3 de esfera, retroversão 30–40°, ângulo cervicodiafisário ~135°). Na diáfise: sulco do nervo radial (~14 cm proximal ao epicôndilo lateral).",
    },
    "bone.radius.R": {
        "name_pt": "Rádio",
        "clinical_notes": "Osso lateral do antebraço em supinação. Apresenta inclinação radial (~22–23°), inclinação volar (~11°) e altura radial (~11–12 mm).",
    },
    "bone.ulna.R": {
        "name_pt": "Ulna",
        "clinical_notes": "Osso medial e estabilizador longitudinal do antebraço. Olécrano, processo coronoide (inserção do braquial) e cabeça distal articulada na incisura sigmoide do rádio.",
    },
    "bone.scaphoid.R": {
        "name_pt": "Escafoide",
        "clinical_notes": "Osso do carpo mais frequentemente fraturado. Suprimento vascular retrógrado pela a. radial (ramo dorsal) — risco de necrose avascular no polo proximal.",
    },
    "bone.lunate.R": {
        "name_pt": "Semilunar",
        "clinical_notes": "Eixo central da fileira proximal. Doença de Kienböck (necrose avascular) e luxação perilunar (estágio IV de Mayfield).",
    },
    "labrum.glenoid.R": {
        "name_pt": "Lábio Glenoidal (Labrum)",
        "clinical_notes": "Aprofunda a glenoide em 50% e aumenta área de contato em 75%. Lesão ântero-inferior (3–6h) = Bankart; superior = SLAP.",
    },
    "cartilage.tfcc_druj_disc.R": {
        "name_pt": "Complexo da Fibrocartilagem Triangular (CFCT / Disco ARUD)",
        "clinical_notes": "Principal estabilizador da articulação radioulnar distal (ARUD). Absorve ~20% da carga axial ulnocarpal.",
    },
    "fascia.flexor_retinaculum_wrist.R": {
        "name_pt": "Retináculo dos Flexores (Ligamento Transverso do Carpo)",
        "clinical_notes": "Teto do túnel do carpo (posicionado corretamente sobre os ossos do carpo). Seccionado ulnarmente na liberação do túnel do carpo para proteger o ramo recorrente motor do mediano.",
        "danger_alert": "Atenção ao ramo recorrente motor (tenar) do nervo mediano na borda distal-radial e ao ramo cutâneo palmar (superficial).",
    },
    "fascia.extensor_retinaculum_wrist.R": {
        "name_pt": "Retináculo dos Extensores",
        "clinical_notes": "Divide o dorso do punho nos 6 compartimentos extensores (1º: APL/EPB — De Quervain; 3º: EPL no tubérculo de Lister).",
    },
    "fascia.palmar_aponeurosis.R": {
        "name_pt": "Aponeurose Palmar",
        "clinical_notes": "Expansão triangular contínua com o tendão do palmar longo (corrigida via Live Anatomy Atlas). Acometida na contratura de Dupuytren.",
    },
    "fascia.clavipectoral.R": {
        "name_pt": "Fáscia Clavipeitoral",
        "clinical_notes": "Envolve subclávio e peitoral menor. Perfurada pela veia cefálica, a. toracoacromial e nervo peitoral lateral.",
    },
    "pulley.a1_pulley_of_fingers_of_hand.R": {
        "name_pt": "Polias A1 dos Dedos (2º–5º)",
        "clinical_notes": "Nível da articulação metacarpofalangeana. Local de estenose no dedo em gatilho (tenossinovite estenosante).",
    },
    "pulley.a2_pulley_of_fingers_of_hand.R": {
        "name_pt": "Polias A2 dos Dedos (2º–5º)",
        "clinical_notes": "Principal polia biomecânica anti-arqueamento ('bowstringing') junto com a A4. Deve ser preservada em tenorrafias e liberações.",
    },
    "pulley.a4_pulley_of_fingers_of_hand.R": {
        "name_pt": "Polias A4 dos Dedos (2º–5º)",
        "clinical_notes": "Falange média. Fundamental junto com A2 para manter o braço de alavanca dos tendões flexores.",
    },
    "pulley.oblique_pulley_of_thumb.R": {
        "name_pt": "Polia Oblíqua do Polegar",
        "clinical_notes": "Principal polia do polegar contra arqueamento do flexor longo do polegar (FPL). Deve ser sempre preservada.",
    },
    "ligament.scapholunate_interosseous_ligament.R": {
        "name_pt": "Ligamento Interósseo Escafolunar",
        "clinical_notes": "Principal estabilizador intrínseco do carpo. Porção dorsal é a mais resistente; ruptura leva à instabilidade DISI.",
    },
    "ligament.annular_ligament_of_radius.R": {
        "name_pt": "Ligamento Anular do Rádio",
        "clinical_notes": "Estabiliza a cabeça do rádio na incisura radial da ulna. Subluxação na pronação dolorosa pediátrica.",
    },
    "ligament.radial_collateral_ligament.R": {
        "name_pt": "Ligamento Colateral Lateral (Complexo LCL / LUCL)",
        "clinical_notes": "A banda ulnar (LUCL) é o principal estabilizador contra instabilidade rotatória posterolateral (PLRI) do cotovelo.",
    },
    "ligament.ulnar_collateral_ligament.R": {
        "name_pt": "Ligamento Colateral Medial do Cotovelo (MCL)",
        "clinical_notes": "A banda anterior (AMCL) é o principal restritor primário ao estresse em valgo do cotovelo (30–120°).",
    },
    "muscle.supraspinatus.R": {
        "name_pt": "Músculo Supraespinal",
        "origin": "Fossa supraespinal da escápula",
        "insertion": "Faceta superior do tubérculo maior do úmero",
        "innervation": "Nervo supraescapular (C5–C6)",
        "action": "Abdução inicial e compressão articular glenoumeral",
    },
    "muscle.infraspinatus.R": {
        "name_pt": "Músculo Infraespinal",
        "origin": "Fossa infraespinal da escápula",
        "insertion": "Faceta média do tubérculo maior do úmero",
        "innervation": "Nervo supraescapular (C5–C6)",
        "action": "Principal rotador lateral do úmero",
    },
    "muscle.subscapularis.R": {
        "name_pt": "Músculo Subescapular",
        "origin": "Fossa subescapular",
        "insertion": "Tubérculo menor do úmero",
        "innervation": "Nervos subescapulares superior e inferior (C5–C6)",
        "action": "Principal rotador medial e estabilizador anterior",
    },
    "muscle.teres_minor.R": {
        "name_pt": "Músculo Redondo Menor",
        "origin": "Borda lateral da escápula",
        "insertion": "Faceta inferior do tubérculo maior",
        "innervation": "Nervo axilar (C5–C6)",
        "action": "Rotação lateral; limite superior do espaço quadrangular",
    },
    "muscle.deltoid_clavicular.R": {
        "name_pt": "Deltoide — Porção Clavicular (Anterior)",
        "innervation": "Nervo axilar (C5–C6)",
        "clinical_notes": "Forma a parede lateral do sulco deltopeitoral (junto ao peitoral maior).",
    },
    "muscle.deltoid_acromial.R": {
        "name_pt": "Deltoide — Porção Acromial (Média)",
        "innervation": "Nervo axilar (C5–C6)",
        "danger_alert": "Zona segura para split transdeltoideo: até 5 cm distal à borda lateral do acrômio (n. axilar passa a 5–7 cm).",
    },
    "muscle.brachioradialis.R": {
        "name_pt": "Músculo Braquiorradial",
        "innervation": "Nervo radial (C5–C6)",
        "clinical_notes": "Limite lateral da via volar de Henry e da fossa cubital. Cobre o ramo superficial do nervo radial e a artéria radial.",
    },
    "muscle.flexor_carpi_radialis.R": {
        "name_pt": "Músculo Flexor Radial do Carpo (FCR)",
        "innervation": "Nervo mediano (C6–C7)",
        "clinical_notes": "Guia anatômico da via de Henry modificada no punho (incisão na bainha do FCR protegendo a artéria radial lateralmente e o ramo palmar do mediano ulnarmente).",
    },
    "muscle.pronator_quadratus.R": {
        "name_pt": "Músculo Pronador Quadrado",
        "innervation": "Nervo interósseo anterior — NIA (C8–T1)",
        "clinical_notes": "Última camada muscular antes da face volar do rádio distal na via de Henry. Liberado em 'L' para placa volar bloqueada.",
    },
    "muscle.palmaris_longus.R": {
        "name_pt": "Músculo Palmar Longo",
        "innervation": "Nervo mediano (C7–C8)",
        "clinical_notes": "Corrigido via Live Anatomy Atlas: corre superficialmente ao retináculo flexor e se continua na aponeurose palmar. O nervo mediano situa-se imediatamente radial/profundo a ele.",
    },
    "nerve.axillary.R": {
        "name_pt": "Nervo Axilar",
        "clinical_notes": "Ramo do fascículo posterior (C5–C6). Atravessa o espaço quadrangular com a a. circunflexa umeral posterior (~5–7 cm distal ao acrômio).",
        "danger_alert": "ESTRUTURA CRÍTICA: risco nas vias transdeltoidea, deltopeitoral estendida e posterior de Judet.",
    },
    "nerve.musculocutaneous.R": {
        "name_pt": "Nervo Musculocutâneo",
        "clinical_notes": "Ramo do fascículo lateral (C5–C7). Perfura o coracobraquial 5–8 cm distal ao processo coracoide (atenção à retração medial vigorosa na via deltopeitoral).",
        "danger_alert": "ESTRUTURA CRÍTICA: evitar afastamento medial excessivo do tendão conjunto na via deltopeitoral.",
    },
    "nerve.radial.R": {
        "name_pt": "Nervo Radial",
        "clinical_notes": "Ramo do fascículo posterior (C5–T1). Passa pelo intervalo triangular e sulco do radial na face posterior do úmero (risco nas fraturas de Holstein-Lewis).",
        "danger_alert": "ESTRUTURA CRÍTICA no terço distal da diáfise umeral e na fossa cubital anterior.",
    },
    "nerve.posterior_interosseous.R": {
        "name_pt": "Nervo Interósseo Posterior (NIP)",
        "clinical_notes": "Ramo motor profundo do n. radial. Penetra a Arcada de Frohse e o músculo supinador.",
        "danger_alert": "ESTRUTURA CRÍTICA na via de Kocher/Kaplan: PRONAR o antebraço para deslocar o NIP medial/anteriormente e afastá-lo do campo cirúrgico!",
    },
    "nerve.superficial_radial.R": {
        "name_pt": "Ramo Superficial do Nervo Radial",
        "clinical_notes": "Puramente sensitivo. Desce sob o ventre do braquiorradial até o terço distal do rádio.",
        "danger_alert": "Risco na via volar de Henry proximal/média e na abordagem do 1º compartimento extensor (De Quervain).",
    },
    "nerve.median.R": {
        "name_pt": "Nervo Mediano",
        "clinical_notes": "Corrigido via Live Anatomy Atlas: percorre o túnel do carpo diretamente abaixo do retináculo flexor e superficial aos tendões flexores. Ramo cutâneo palmar nasce ~5 cm proximal à prega do punho.",
        "danger_alert": "ESTRUTURA CRÍTICA na liberação do túnel do carpo e na via de Henry distal (evitar afastamento ulnar forçado).",
    },
    "nerve.anterior_interosseous.R": {
        "name_pt": "Nervo Interósseo Anterior (NIA)",
        "clinical_notes": "Ramo motor puro do n. mediano. Inerva FPL, FDP (2º–3º) e pronador quadrado. Avaliado pelo sinal de 'OK' (Kiloh-Nevin).",
    },
    "nerve.ulnar.R": {
        "name_pt": "Nervo Ulnar",
        "clinical_notes": "Passa posterior ao epicôndilo medial (túnel cubital) e entra no canal de Guyon superficialmente ao retináculo flexor.",
        "danger_alert": "Risco nas vias mediais/posteriores do cotovelo e incisões muito ulnares no túnel do carpo.",
    },
    "artery.anterior_circumflex_humeral.R": {
        "name_pt": "Artéria Circunflexa Umeral Anterior",
        "clinical_notes": "Forma as 'três irmãs' na borda inferior do subescapular. Ramo ascendente (a. arqueada) é importante fonte vascular da cabeça umeral.",
        "danger_alert": "Ligada/cauterizada com cautela na borda inferior do subescapular durante a via deltopeitoral.",
    },
    "artery.posterior_circumflex_humeral.R": {
        "name_pt": "Artéria Circunflexa Umeral Posterior",
        "clinical_notes": "Principal fonte arterial da cabeça umeral (64% via ramo posteromedial). Acompanha o n. axilar no espaço quadrangular.",
    },
    "artery.radial.R": {
        "name_pt": "Artéria Radial",
        "clinical_notes": "Atravessa o antebraço lateralmente entre braquiorradial e FCR. Continua-se no arco palmar profundo.",
        "danger_alert": "ESTRUTURA CRÍTICA na via volar de Henry — sempre retraída radialmente com o braquiorradial.",
    },
    "artery.ulnar.R": {
        "name_pt": "Artéria Ulnar",
        "clinical_notes": "Corrigida via Live Anatomy Atlas: cruza superficialmente ao retináculo flexor no canal de Guyon para formar o arco palmar superficial.",
    },
    "vein.cephalic.R": {
        "name_pt": "Veia Cefálica",
        "clinical_notes": "Referência superficial principal do sulco deltopeitoral. Habitualmente retraída lateralmente junto ao deltoide (preserva tributárias).",
        "danger_alert": "Identificar e proteger no início da via deltopeitoral.",
    },
    "skin.upper_limb_thorax.R": {
        "name_pt": "Pele — Hemitórax e Membro Superior Direito",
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
    n = re.sub(r"\.r$", "", za_name)
    n = re.sub(r"\s*\(reconstructed\)\s*", "", n, flags=re.I)
    n = re.sub(r"\s*\(welded\)\s*", "", n, flags=re.I)
    n = n.strip("() ").strip()
    return n


def translate_name(atlas_id, za_name, terms_pt, ta2_la, ta2_pt):
    if atlas_id in CLINICAL_DB and CLINICAL_DB[atlas_id].get("name_pt"):
        en = clean_en_name(za_name)
        la = ta2_la.get(en.lower(), "")
        return CLINICAL_DB[atlas_id]["name_pt"], en, la

    en = clean_en_name(za_name)
    en_l = en.lower()
    en_no_muscle = re.sub(r"\s+muscles?$", "", en_l).strip()
    en_no_bone = re.sub(r"\s+bone$", "", en_l).strip()
    en_no_right = re.sub(r"^right\s+", "", en_l).strip()

    pt = None
    la = ""
    for cand in (en_l, en_no_muscle, en_no_bone, en_no_right):
        if not pt and cand in terms_pt:
            pt = terms_pt[cand]
        if not pt and cand in ta2_pt:
            pt = ta2_pt[cand]
        if not la and cand in ta2_la:
            la = ta2_la[cand]
    if not pt:
        # Basic deterministic fallback keeping readable capitalized PT-ish term
        pt = en
    return pt, en, la


def project_curve_onto_skin(skin_obj, control_pts, out_offset=0.0032):
    """Projects Blender Z-up 3D polyline points radially outward onto the actual skin surface."""
    pts = []
    for raw in control_pts:
        p = Vector(raw)
        hit, loc, norm, _idx = skin_obj.closest_point_on_mesh(p)
        if hit:
            # Ensure outward offset along normal away from bone core (assume bone axis roughly medial/posterior/inside)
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

    # Load master .blend briefly to project incision curves onto real skin surface
    bpy.ops.wm.open_mainfile(filepath=MASTER_BLEND)
    skin_obj = bpy.data.objects.get("skin.upper_limb_thorax.R")
    if skin_obj is None:
        raise RuntimeError("skin.upper_limb_thorax.R missing in master blend!")

    def center_m(aid):
        o = bpy.data.objects.get(aid)
        if not o or o.type != "MESH":
            return Vector((0, 0, 0))
        vs = [o.matrix_world @ v.co for v in o.data.vertices]
        return Vector((
            (min(v.x for v in vs) + max(v.x for v in vs)) * 0.5,
            (min(v.y for v in vs) + max(v.y for v in vs)) * 0.5,
            (min(v.z for v in vs) + max(v.z for v in vs)) * 0.5,
        ))

    def cast_skin_along_ray(origin, direction, fallback):
        ok, loc, norm, _idx = skin_obj.ray_cast(origin, direction.normalized(), distance=0.25)
        if ok:
            p = loc + direction.normalized() * 0.0025
            return [round(float(p.x), 4), round(float(p.y), 4), round(float(p.z), 4)]
        return project_curve_onto_skin(skin_obj, [fallback], out_offset=0.003)[0]

    # Key bone/structure anchors in Blender Z-up meters
    piv = report["joint_pivots_mm"]
    p_gh = Vector(piv["shoulder_gh"]) / 1000.0
    p_el = Vector(piv["elbow_trochlea"]) / 1000.0
    p_wr = Vector(piv["wrist_radiocarpal"]) / 1000.0
    lm_map = {r["label_en"]: Vector(r["pos_mm"]) / 1000.0 for r in report["landmarks"]}
    cor = lm_map.get("Coracoid process", p_gh + Vector((0.03, -0.03, 0.01)))
    acr = lm_map.get("Acromion", p_gh + Vector((-0.02, 0.0, 0.045)))
    fr_c = center_m("fascia.flexor_retinaculum_wrist.R")

    # Project 6 accurate surgical incision lines onto actual skin surface (raycast from interior bone toward surface!)
    inc_deltopec = [
        cast_skin_along_ray(cor + Vector((0.005, 0.0, 0.015)), Vector((-0.18, -1.0, 0.12)), cor + Vector((0, -0.06, 0.02))),
        cast_skin_along_ray(cor + Vector((-0.010, 0.0, -0.025)), Vector((-0.25, -1.0, 0.0)), cor + Vector((-0.01, -0.06, -0.03))),
        cast_skin_along_ray(p_gh + Vector((-0.022, 0.0, -0.075)), Vector((-0.32, -1.0, -0.05)), p_gh + Vector((-0.02, -0.06, -0.08))),
        cast_skin_along_ray(p_gh + Vector((-0.030, 0.0, -0.115)), Vector((-0.38, -1.0, -0.08)), p_gh + Vector((-0.03, -0.06, -0.12))),
    ]
    inc_lat_deltoid = [
        cast_skin_along_ray(acr + Vector((0.0, 0.0, 0.002)), Vector((-1.0, -0.08, 0.1)), acr + Vector((-0.05, 0, 0.0))),
        cast_skin_along_ray(acr + Vector((0.0, 0.0, -0.022)), Vector((-1.0, -0.08, 0.0)), acr + Vector((-0.05, 0, -0.022))),
        cast_skin_along_ray(acr + Vector((0.0, 0.0, -0.045)), Vector((-1.0, -0.08, 0.0)), acr + Vector((-0.05, 0, -0.045))),
    ]
    inc_judet = [
        cast_skin_along_ray(p_gh + Vector((0.03, 0.0, 0.03)), Vector((-0.15, 1.0, 0.08)), p_gh + Vector((0.03, 0.08, 0.03))),
        cast_skin_along_ray(p_gh + Vector((0.08, 0.0, 0.02)), Vector((0.05, 1.0, 0.05)), p_gh + Vector((0.08, 0.08, 0.02))),
        cast_skin_along_ray(p_gh + Vector((0.10, 0.0, -0.04)), Vector((0.10, 1.0, 0.0)), p_gh + Vector((0.10, 0.08, -0.04))),
        cast_skin_along_ray(p_gh + Vector((0.09, 0.0, -0.10)), Vector((0.10, 1.0, -0.05)), p_gh + Vector((0.09, 0.08, -0.10))),
    ]
    inc_kocher = [
        cast_skin_along_ray(p_el + Vector((-0.015, 0.0, 0.035)), Vector((-0.95, 0.25, 0.0)), p_el + Vector((-0.05, 0.01, 0.035))),
        cast_skin_along_ray(p_el + Vector((-0.022, 0.0, 0.002)), Vector((-0.95, 0.28, 0.0)), p_el + Vector((-0.05, 0.01, 0.0))),
        cast_skin_along_ray(p_el + Vector((-0.028, 0.0, -0.035)), Vector((-0.95, 0.35, 0.0)), p_el + Vector((-0.055, 0.02, -0.035))),
    ]
    inc_henry = [
        cast_skin_along_ray(p_wr + Vector((-0.010, 0.0, 0.115)), Vector((-0.18, -1.0, 0.0)), p_wr + Vector((-0.01, -0.04, 0.115))),
        cast_skin_along_ray(p_wr + Vector((-0.013, 0.0, 0.075)), Vector((-0.18, -1.0, 0.0)), p_wr + Vector((-0.013, -0.04, 0.075))),
        cast_skin_along_ray(p_wr + Vector((-0.015, 0.0, 0.035)), Vector((-0.18, -1.0, 0.0)), p_wr + Vector((-0.015, -0.04, 0.035))),
        cast_skin_along_ray(p_wr + Vector((-0.018, 0.0, 0.002)), Vector((-0.18, -1.0, 0.0)), p_wr + Vector((-0.018, -0.04, 0.002))),
    ]
    inc_carpal = [
        cast_skin_along_ray(fr_c + Vector((0.0, 0.01, 0.016)), Vector((0.05, -1.0, 0.0)), fr_c + Vector((0, -0.025, 0.016))),
        cast_skin_along_ray(fr_c + Vector((0.0, 0.01, -0.004)), Vector((0.05, -1.0, 0.0)), fr_c + Vector((0, -0.025, -0.004))),
        cast_skin_along_ray(fr_c + Vector((0.0, 0.01, -0.024)), Vector((0.05, -1.0, 0.0)), fr_c + Vector((0, -0.025, -0.024))),
    ]

    # Build enriched structures array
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

    # Layer manifest metadata (exact order displayed in UI)
    layer_meta_defs = [
        ("L1", "Ossos (32 estruturas)", "Ossos", "#DCC79E", True, 1.0, "Todos os 32 ossos do membro superior selados para cortes de fratura."),
        ("L2", "Cartilagem, Labrum e CFCT", "Cartilagem", "#8CBED6", True, 1.0, "Cartilagem hialina glenoumeral, lábio glenoidal, discos AC/EC e CFCT."),
        ("L3", "Ligamentos, Cápsulas e Polias", "Ligamentos", "#DED4BA", False, 1.0, "Inclui as 12 polias flexoras reais (A1–A5, C1–C3, polegar) e membrana interóssea."),
        ("L4a", "Músculos Superficiais", "Músc. Sup.", "#9B2F26", False, 1.0, "Deltoide, peitoral maior, bíceps, braquiorradial, FCR, palmar longo, FDS e extensores."),
        ("L4b", "Músculos Profundos e Mão", "Músc. Prof.", "#7D231C", False, 1.0, "Manguito rotador, braquial, tríceps, FDP, FPL, pronador quadrado e intrínsecos."),
        ("L5", "Artérias", "Artérias", "#BE1A20", False, 1.0, "Subclávia, axilar, braquial, radial, ulnar, interósseas e arcos palmares."),
        ("L6", "Veias", "Veias", "#1D4A94", False, 1.0, "Cefálica, basílica, braquiais, radiais, ulnares e rede venosa dorsal/palmar."),
        ("L7", "Nervos e Plexo Braquial", "Nervos", "#E2AE14", False, 1.0, "Plexo completo, axilar, musculocutâneo, radial/NIP, mediano/NIA e ulnar."),
        ("L8a", "Fáscias e Retináculos", "Fáscias", "#E8E1CF", False, 0.72, "Peitoral, clavipeitoral, braquial, antebraquial, aponeurose palmar e retináculos."),
        ("L8b", "Pele e Unhas", "Pele", "#D9A78B", False, 0.65, "Envelope cutâneo contínuo soldado de 32 regiões anatômicas."),
        ("L1_contexto", "Contexto Torácico (opcional)", "Tórax", "#CFC7B4", False, 0.45, "Esterno e costelas 1–5 para orientação anatômica."),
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

    # 6 Surgical Approaches x 5 Steps (Skin -> Fascia -> Superficial -> Deep/Danger -> Bone/Capsule)
    surgical_approaches = [
        {
            "id": "deltopectoral",
            "title_pt": "Via Deltopeitoral",
            "region_pt": "Ombro Anterior",
            "indications_pt": "Úmero proximal, Latarjet, artroplastia do ombro",
            "internervous_plane_pt": "Deltoide (n. axilar) × Peitoral maior (nn. peitorais lateral e medial)",
            "danger_structures": ["vein.cephalic.R", "nerve.musculocutaneous.R", "artery.anterior_circumflex_humeral.R", "nerve.axillary.R"],
            "incision_curve_m": inc_deltopec,
            "camera_focus": {
                "target_bl_m": [round(p_gh.x + 0.015, 4), round(p_gh.y - 0.01, 4), round(p_gh.z - 0.03, 4)],
                "view_dir_bl": [-0.36, -0.92, 0.14],
                "distance_m": 0.42,
            },
            "steps": [
                {
                    "step": 1, "layer_badge": "Pele L8b", "title_pt": "Incisão Cutânea",
                    "description_pt": "Incisão linear de 10–14 cm do processo coracoide em direção à inserção deltoidea.",
                    "visible_layers": ["L1", "L2", "L4a", "L4b", "L5", "L6", "L7", "L8a", "L8b"],
                    "layer_opacities": {"L8b": 0.92}, "show_incision": True, "highlight_ids": [],
                },
                {
                    "step": 2, "layer_badge": "Fáscia L8a", "title_pt": "Fáscia e Veia Cefálica",
                    "description_pt": "Dissecção subcutânea até a fáscia peitoral/deltoidea para localizar a veia cefálica no sulco deltopeitoral.",
                    "visible_layers": ["L1", "L2", "L4a", "L4b", "L5", "L6", "L7", "L8a"],
                    "layer_opacities": {"L8a": 0.55}, "highlight_ids": ["vein.cephalic.R"],
                },
                {
                    "step": 3, "layer_badge": "Plano Sup. L4a", "title_pt": "Intervalo Deltopeitoral",
                    "description_pt": "Afasta-se o deltoide (com a v. cefálica) lateralmente e o peitoral maior medialmente.",
                    "visible_layers": ["L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7"],
                    "ghost_ids": ["muscle.deltoid_clavicular.R", "muscle.pectoralis_major_clavicular.R", "muscle.pectoralis_major_sternocostal.R"],
                    "highlight_ids": ["vein.cephalic.R"],
                },
                {
                    "step": 4, "layer_badge": "Profundo & Risco", "title_pt": "Fáscia Clavipeitoral e Nervos em Risco",
                    "description_pt": "Incisão da fáscia clavipeitoral lateral ao tendão conjunto. Atenção ao n. musculocutâneo (5–8 cm do coracoide) e às 'três irmãs' (vasos circunflexos ant.).",
                    "visible_layers": ["L1", "L2", "L3", "L4b", "L5", "L6", "L7"],
                    "ghost_ids": ["muscle.subscapularis.R", "muscle.coracobrachialis.R"],
                    "highlight_ids": ["nerve.musculocutaneous.R", "artery.anterior_circumflex_humeral.R", "nerve.axillary.R"],
                },
                {
                    "step": 5, "layer_badge": "Cápsula & Osso", "title_pt": "Exposição Glenoumeral",
                    "description_pt": "Tenotomia ou osteotomia do tubérculo menor + capsulotomia anterior expondo cabeça umeral, lábio e glenoide.",
                    "visible_layers": ["L1", "L2", "L3", "L5", "L7"],
                    "hide_ids": ["capsule.glenohumeral.R", "bursa.subdeltoid.R", "bursa.subacromial.R"],
                    "highlight_ids": ["nerve.axillary.R"],
                },
            ],
        },
        {
            "id": "lateral_transdeltoid",
            "title_pt": "Via Transdeltoidea Lateral",
            "region_pt": "Ombro Lateral",
            "indications_pt": "Reparo do manguito rotador, fixação de tubérculo maior",
            "internervous_plane_pt": "Não internervosa (split no deltoide acromial — limite de 5 cm)",
            "danger_structures": ["nerve.axillary.R", "artery.posterior_circumflex_humeral.R"],
            "incision_curve_m": inc_lat_deltoid,
            "camera_focus": {
                "target_bl_m": [round(p_gh.x - 0.01, 4), round(p_gh.y, 4), round(p_gh.z, 4)],
                "view_dir_bl": [-0.98, -0.15, 0.12],
                "distance_m": 0.36,
            },
            "steps": [
                {
                    "step": 1, "layer_badge": "Pele L8b", "title_pt": "Incisão Lateral de MacKenzie",
                    "description_pt": "Incisão de 4–5 cm partindo da borda anterolateral do acrômio em sentido distal.",
                    "visible_layers": ["L1", "L2", "L4a", "L4b", "L5", "L7", "L8a", "L8b"],
                    "layer_opacities": {"L8b": 0.92}, "show_incision": True,
                },
                {
                    "step": 2, "layer_badge": "Fáscia L8a", "title_pt": "Fáscia Deltoidea",
                    "description_pt": "Abertura da fáscia deltoidea preservando a origem acromial.",
                    "visible_layers": ["L1", "L2", "L4a", "L4b", "L5", "L7", "L8a"],
                    "layer_opacities": {"L8a": 0.55},
                },
                {
                    "step": 3, "layer_badge": "Plano Sup. L4a", "title_pt": "Split do Deltoide (≤ 5 cm)",
                    "description_pt": "Divisão longitudinal romba das fibras do deltoide acromial. Não ultrapassar 5 cm distal ao acrômio!",
                    "visible_layers": ["L1", "L2", "L3", "L4a", "L4b", "L5", "L7"],
                    "ghost_ids": ["muscle.deltoid_acromial.R"],
                    "highlight_ids": ["nerve.axillary.R"],
                },
                {
                    "step": 4, "layer_badge": "Profundo & Risco", "title_pt": "Bursa Subdeltoidea e Nervo Axilar",
                    "description_pt": "Exposição do manguito rotador com destaque para o trajeto transversal do nervo axilar e a. circunflexa posterior.",
                    "visible_layers": ["L1", "L2", "L3", "L4b", "L5", "L7"],
                    "hide_ids": ["bursa.subdeltoid.R", "bursa.subacromial.R"],
                    "highlight_ids": ["nerve.axillary.R", "artery.posterior_circumflex_humeral.R"],
                },
                {
                    "step": 5, "layer_badge": "Osso L1", "title_pt": "Tubérculo Maior e Acrômio",
                    "description_pt": "Visão direta do footprint do supraespinal no tubérculo maior e arco coracoacromial.",
                    "visible_layers": ["L1", "L2", "L3", "L5", "L7"],
                    "highlight_ids": ["nerve.axillary.R"],
                },
            ],
        },
        {
            "id": "posterior_judet",
            "title_pt": "Via Posterior de Judet",
            "region_pt": "Escápula / Ombro Posterior",
            "indications_pt": "Fraturas de escápula, colo/glenoide posterior",
            "internervous_plane_pt": "Infraespinal (n. supraescapular) × Redondo menor (n. axilar)",
            "danger_structures": ["nerve.axillary.R", "nerve.suprascapular.R", "artery.posterior_circumflex_humeral.R"],
            "incision_curve_m": inc_judet,
            "camera_focus": {
                "target_bl_m": [round(p_gh.x + 0.04, 4), round(p_gh.y + 0.02, 4), round(p_gh.z - 0.04, 4)],
                "view_dir_bl": [-0.15, 0.98, 0.12],
                "distance_m": 0.44,
            },
            "steps": [
                {
                    "step": 1, "layer_badge": "Pele L8b", "title_pt": "Incisão em 'J' Invertido",
                    "description_pt": "Inicia ao longo da espinha da escápula e desce pela borda medial até o ângulo inferior.",
                    "visible_layers": ["L1", "L2", "L4a", "L4b", "L5", "L7", "L8a", "L8b"],
                    "layer_opacities": {"L8b": 0.92}, "show_incision": True,
                },
                {
                    "step": 2, "layer_badge": "Fáscia L8a", "title_pt": "Fáscia Deltoidea Posterior",
                    "description_pt": "Elevação do retalho fasciocutâneo lateralmente expondo a porção espinal do deltoide.",
                    "visible_layers": ["L1", "L2", "L4a", "L4b", "L5", "L7", "L8a"],
                    "layer_opacities": {"L8a": 0.55},
                },
                {
                    "step": 3, "layer_badge": "Plano Sup. L4a", "title_pt": "Rebatimento do Deltoide Posterior",
                    "description_pt": "Desinserção parcial ou rebatimento súpero-lateral do deltoide espinal.",
                    "visible_layers": ["L1", "L2", "L4a", "L4b", "L5", "L7"],
                    "ghost_ids": ["muscle.deltoid_spinal.R", "muscle.trapezius_descending.R", "muscle.trapezius_transverse.R"],
                },
                {
                    "step": 4, "layer_badge": "Profundo & Risco", "title_pt": "Plano Infraespinal × Redondo Menor",
                    "description_pt": "Intervalo internervoso seguro. Proteger n. supraescapular medialmente na incisura espinoglenoidal e n. axilar inferiormente.",
                    "visible_layers": ["L1", "L2", "L4b", "L5", "L7"],
                    "ghost_ids": ["muscle.infraspinatus.R"],
                    "highlight_ids": ["nerve.suprascapular.R", "nerve.axillary.R", "artery.posterior_circumflex_humeral.R"],
                },
                {
                    "step": 5, "layer_badge": "Osso L1", "title_pt": "Borda Lateral e Glenoide Posterior",
                    "description_pt": "Exposição ampla da fossa infraespinal, colo da escápula e rebordo posterior da glenoide.",
                    "visible_layers": ["L1", "L2", "L5", "L7"],
                    "highlight_ids": ["nerve.suprascapular.R", "nerve.axillary.R"],
                },
            ],
        },
        {
            "id": "kocher_elbow",
            "title_pt": "Via Lateral de Kocher",
            "region_pt": "Cotovelo Lateral",
            "indications_pt": "Fratura/prótese de cabeça do rádio, reconstrução do LUCL",
            "internervous_plane_pt": "Ancôneo (n. radial) × Extensor ulnar do carpo / ECU (NIP)",
            "danger_structures": ["nerve.posterior_interosseous.R", "ligament.radial_collateral_ligament.R"],
            "incision_curve_m": inc_kocher,
            "camera_focus": {
                "target_bl_m": [round(p_el.x - 0.015, 4), round(p_el.y, 4), round(p_el.z - 0.01, 4)],
                "view_dir_bl": [-0.96, 0.25, 0.10],
                "distance_m": 0.34,
            },
            "steps": [
                {
                    "step": 1, "layer_badge": "Pele L8b", "title_pt": "Incisão Lateral Oblíqua",
                    "description_pt": "De 3 cm proximal ao epicôndilo lateral em direção à crista subcutânea da ulna.",
                    "visible_layers": ["L1", "L3", "L4a", "L4b", "L5", "L7", "L8a", "L8b"],
                    "layer_opacities": {"L8b": 0.92}, "show_incision": True,
                },
                {
                    "step": 2, "layer_badge": "Fáscia L8a", "title_pt": "Fáscia Antebraquial Lateral",
                    "description_pt": "Identificação da faixa adiposa entre o ancôneo e o ECU através da fáscia antebraquial.",
                    "visible_layers": ["L1", "L3", "L4a", "L4b", "L5", "L7", "L8a"],
                    "layer_opacities": {"L8a": 0.55},
                },
                {
                    "step": 3, "layer_badge": "Plano Sup. L4a", "title_pt": "Intervalo Ancôneo × ECU",
                    "description_pt": "Mantém-se o antebraço em PRONAÇÃO completa para afastar o nervo interósseo posterior (NIP) da cabeça do rádio.",
                    "visible_layers": ["L1", "L3", "L4a", "L4b", "L5", "L7"],
                    "ghost_ids": ["muscle.anconeus.R", "muscle.humeral_head_of_extensor_carpi_ulnaris.R", "muscle.ulnar_head_of_extensor_carpi_ulnaris.R"],
                    "highlight_ids": ["nerve.posterior_interosseous.R"],
                },
                {
                    "step": 4, "layer_badge": "Profundo & Risco", "title_pt": "Supinador, NIP e Complexo LCL",
                    "description_pt": "Exposição do ligamento anular e cápsula lateral. Evitar dissecação anterior excessiva ao equador do complexo LCL/LUCL.",
                    "visible_layers": ["L1", "L3", "L4b", "L5", "L7"],
                    "ghost_ids": ["muscle.supinator.R"],
                    "highlight_ids": ["nerve.posterior_interosseous.R", "ligament.radial_collateral_ligament.R"],
                },
                {
                    "step": 5, "layer_badge": "Cápsula & Osso", "title_pt": "Cabeça do Rádio e Capítulo",
                    "description_pt": "Abertura articular longitudinal anterior ao LUCL para visualização da cabeça do rádio e capítulo.",
                    "visible_layers": ["L1", "L3", "L7"],
                    "hide_ids": ["capsule.articular_capsule_of_elbow_joint.R"],
                    "highlight_ids": ["nerve.posterior_interosseous.R"],
                },
            ],
        },
        {
            "id": "henry_volar",
            "title_pt": "Via Volar de Henry",
            "region_pt": "Antebraço / Rádio Distal",
            "indications_pt": "Placa volar bloqueada no rádio distal, fratura diafisária do rádio",
            "internervous_plane_pt": "Braquiorradial (n. radial) × Flexor radial do carpo / FCR (n. mediano)",
            "danger_structures": ["artery.radial.R", "nerve.superficial_radial.R", "nerve.median.R"],
            "incision_curve_m": inc_henry,
            "camera_focus": {
                "target_bl_m": [round(p_wr.x, 4), round(p_wr.y - 0.01, 4), round(p_wr.z + 0.06, 4)],
                "view_dir_bl": [-0.14, -0.98, 0.08],
                "distance_m": 0.34,
            },
            "steps": [
                {
                    "step": 1, "layer_badge": "Pele L8b", "title_pt": "Incisão sobre o Tendão do FCR",
                    "description_pt": "Incisão longitudinal volar de ~8 cm diretamente sobre o trajeto palpável do flexor radial do carpo.",
                    "visible_layers": ["L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7", "L8a", "L8b"],
                    "layer_opacities": {"L8b": 0.92}, "show_incision": True,
                },
                {
                    "step": 2, "layer_badge": "Fáscia L8a", "title_pt": "Fáscia Antebraquial e Bainha do FCR",
                    "description_pt": "Abertura do assoalho e teto da bainha do FCR; protege o ramo cutâneo palmar do mediano (ulnar).",
                    "visible_layers": ["L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7", "L8a"],
                    "layer_opacities": {"L8a": 0.55},
                    "highlight_ids": ["artery.radial.R", "nerve.palmar_branch_of_median_nerve.R"],
                },
                {
                    "step": 3, "layer_badge": "Plano Sup. L4a", "title_pt": "Intervalo BR × FCR",
                    "description_pt": "Artéria radial e ramo superficial do n. radial são afastados lateralmente com o braquiorradial; FCR e n. mediano, medialmente.",
                    "visible_layers": ["L1", "L2", "L3", "L4a", "L4b", "L5", "L7"],
                    "ghost_ids": ["muscle.brachioradialis.R", "muscle.flexor_carpi_radialis.R"],
                    "highlight_ids": ["artery.radial.R", "nerve.superficial_radial.R"],
                },
                {
                    "step": 4, "layer_badge": "Profundo & Risco", "title_pt": "Pronador Quadrado e Espaço de Parona",
                    "description_pt": "Retração medial do FPL expondo o pronador quadrado na face volar do rádio distal.",
                    "visible_layers": ["L1", "L2", "L3", "L4b", "L5", "L7"],
                    "ghost_ids": ["muscle.flexor_pollicis_longus.R", "muscle.pronator_quadratus.R"],
                    "highlight_ids": ["artery.radial.R", "nerve.median.R"],
                },
                {
                    "step": 5, "layer_badge": "Osso L1", "title_pt": "Watershed Line do Rádio Distal",
                    "description_pt": "Elevação do pronador quadrado em 'L' expondo toda a superfície volar do rádio distal proximal à watershed line.",
                    "visible_layers": ["L1", "L2", "L3", "L5", "L7"],
                    "highlight_ids": ["artery.radial.R"],
                },
            ],
        },
        {
            "id": "carpal_tunnel",
            "title_pt": "Liberação do Túnel do Carpo",
            "region_pt": "Punho / Palma da Mão",
            "indications_pt": "Síndrome do túnel do carpo (descompressão do nervo mediano)",
            "internervous_plane_pt": "Seção ulnar do retináculo dos flexores (proteção do ramo recorrente tenar)",
            "danger_structures": ["nerve.median.R", "nerve.palmar_branch_of_median_nerve.R", "artery.superficial_palmar_arch.R"],
            "incision_curve_m": inc_carpal,
            "camera_focus": {
                "target_bl_m": [round(fr_c.x, 4), round(fr_c.y - 0.01, 4), round(fr_c.z - 0.01, 4)],
                "view_dir_bl": [0.04, -0.99, -0.05],
                "distance_m": 0.25,
            },
            "steps": [
                {
                    "step": 1, "layer_badge": "Pele L8b", "title_pt": "Incisão Palmar (Linha de Kaplan)",
                    "description_pt": "Incisão alinhada à borda radial do 4º dedo, proximal à linha cardinal de Kaplan.",
                    "visible_layers": ["L1", "L3", "L4a", "L4b", "L5", "L7", "L8a", "L8b"],
                    "layer_opacities": {"L8b": 0.90}, "show_incision": True,
                },
                {
                    "step": 2, "layer_badge": "Fáscia L8a", "title_pt": "Aponeurose Palmar",
                    "description_pt": "Divisão longitudinal da aponeurose palmar (corrigida) protegendo o arco palmar superficial distalmente.",
                    "visible_layers": ["L1", "L3", "L4a", "L4b", "L5", "L7", "L8a"],
                    "layer_opacities": {"L8a": 0.65},
                    "highlight_ids": ["artery.superficial_palmar_arch.R", "nerve.palmar_branch_of_median_nerve.R"],
                },
                {
                    "step": 3, "layer_badge": "Retináculo L8a", "title_pt": "Retináculo dos Flexores",
                    "description_pt": "Exposição do ligamento transverso do carpo (posicionado sobre os ossos carpais). Incisão sempre na borda ulnar.",
                    "visible_layers": ["L1", "L3", "L5", "L7", "L8a"],
                    "ghost_ids": ["fascia.palmar_aponeurosis.R"],
                    "highlight_ids": ["fascia.flexor_retinaculum_wrist.R", "nerve.median.R"],
                },
                {
                    "step": 4, "layer_badge": "Profundo & Risco", "title_pt": "Descompressão do Nervo Mediano",
                    "description_pt": "Abertura completa do retináculo revelando o nervo mediano diretamente superficial aos 9 tendões flexores.",
                    "visible_layers": ["L1", "L3", "L4b", "L5", "L7"],
                    "highlight_ids": ["nerve.median.R", "artery.superficial_palmar_arch.R"],
                },
                {
                    "step": 5, "layer_badge": "Túnel Ósseo", "title_pt": "Assoalho Carpal e Polias",
                    "description_pt": "Visualização do arco carpal ósseo (piso/paredes) e das polias flexoras distais intactas.",
                    "visible_layers": ["L1", "L2", "L3", "L7"],
                    "highlight_ids": ["nerve.median.R"],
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
        raise RuntimeError(f"BROKEN atlas_id REFERENCES IN APPROACHES: {broken_refs}")
    print("Approach ID validation: 100% valid across all 6 approaches x 5 steps!")

    catalog = {
        "region_id": "01_membro_superior",
        "title_pt": "Membro Superior Direito Completo",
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

    # Update local atlas_index.json (Drive IDs populated during Drive sync)
    index = {}
    if os.path.exists(OUT_INDEX):
        with open(OUT_INDEX, "r", encoding="utf-8") as f:
            index = json.load(f)
    index["version"] = "2.0.0"
    index["github_repo"] = "https://github.com/charlesx010/open-ortho-atlas"
    index["web_app_url"] = "https://charlesx010.github.io/open-ortho-atlas/"
    modules = [m for m in index.get("modules", []) if m.get("region_id") != "01_membro_superior"]
    modules.insert(0, {
        "region_id": "01_membro_superior",
        "title_pt": "Membro Superior Direito Completo (10 camadas editáveis)",
        "status": "publicado_v2",
        "canonical_side": "R",
        "meshes": report["total_meshes"],
        "landmarks": report["total_landmarks"],
        "master_blend_mb": report["master_blend_mb"],
        "total_meshopt_glb_mb": report["total_meshopt_glb_mb"],
        "drive_ids": {},
    })
    index["modules"] = modules
    with open(OUT_INDEX, "w", encoding="utf-8") as f:
        json.dump(index, f, indent=2, ensure_ascii=False)
    print(f"Updated index -> {OUT_INDEX}")


if __name__ == "__main__":
    main()
