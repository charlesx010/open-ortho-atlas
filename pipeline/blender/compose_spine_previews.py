"""Composes 3 labeled visual audit plates for `03_coluna_vertebral` using Pillow.

Usage:
  python3 pipeline/blender/compose_spine_previews.py
"""
import os
from PIL import Image, ImageDraw, ImageFont, ImageOps

PREV_DIR = "/home/antigravity/atlas-ortopedico-3d/regioes/03_coluna_vertebral/previews"
RAW_DIR = os.path.join(PREV_DIR, "raw")
CREDIT = (
    "Open Ortho Atlas v3.0 · Z-Anatomy (CC BY-SA 4.0) · Live Anatomy Atlas (CC BY-SA 4.0) · "
    "BodyParts3D (CC BY 4.0) · Rig Biomechanics inspired by human-muscle-rig (CC BY 4.0)"
)
BG = (242, 236, 224)
INK = (36, 31, 27)
MUTED = (102, 92, 82)
LINE = (210, 198, 180)
ACCENT = (155, 47, 38)


def get_font(size, bold=False):
    cands = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for p in cands:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def build_sheet(out_name, title, subtitle, panels, cols, tile_size):
    valid = [(lbl, os.path.join(RAW_DIR, fn)) for lbl, fn in panels if os.path.exists(os.path.join(RAW_DIR, fn))]
    if not valid:
        print(f"SKIP {out_name}")
        return
    rows = (len(valid) + cols - 1) // cols
    tw, th = tile_size
    pad, header_h, label_h, footer_h = 22, 84, 34, 48
    W = cols * tw + (cols + 1) * pad
    H = header_h + rows * (th + label_h) + (rows + 1) * pad + footer_h
    canvas = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(canvas)
    draw.text((pad, 18), title, fill=INK, font=get_font(25, bold=True))
    draw.text((pad, 52), subtitle, fill=MUTED, font=get_font(14))
    draw.line([(pad, header_h - 4), (W - pad, header_h - 4)], fill=LINE, width=2)
    f_lbl = get_font(16, bold=True)
    for idx, (lbl, path) in enumerate(valid):
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = header_h + pad + r * (th + label_h + pad)
        im = ImageOps.fit(Image.open(path).convert("RGB"), (tw, th), method=Image.Resampling.LANCZOS)
        canvas.paste(im, (x, y))
        draw.rectangle([x, y, x + tw, y + th], outline=LINE, width=2)
        draw.text((x + 6, y + th + 8), lbl, fill=ACCENT, font=f_lbl)
    draw.line([(pad, H - footer_h + 4), (W - pad, H - footer_h + 4)], fill=LINE, width=1)
    draw.text((pad, H - footer_h + 15), CREDIT, fill=MUTED, font=get_font(12))
    out = os.path.join(PREV_DIR, out_name)
    canvas.save(out, "PNG")
    print(f"Saved spine plate -> {out} ({W}x{H})")


def main():
    build_sheet(
        "01_full_spine_progression.png",
        "Coluna Vertebral Completa (C1–Cóccix) — Progressão das 10 Camadas",
        "Combinações independentes: Só Osso+Discos · Osso+Vascular · Osso+Vasc+Medula · Músc+Vasc+Nervo · Completo+Pele",
        [
            ("1. Osso + Discos (L1+L2)", "prog_1_bones.png"),
            ("2. Osso + Vascular (L5+L6)", "prog_2_bones_vasc.png"),
            ("3. Osso + Vasc + Medula (L7)", "prog_3_bones_vasc_nerve.png"),
            ("4. Músculos + Vasc + Nervo", "prog_4_all_no_skin.png"),
            ("5. Completo + Fáscia + Pele", "prog_5_full_skin.png"),
        ],
        cols=5,
        tile_size=(380, 684),
    )
    build_sheet(
        "02_spine_regional_closeups.png",
        "Auditoria Regional da Coluna — C1–C2, Toracolombar, L4–L5 e ALIF L5–S1",
        "Artéria vertebral (V3) · Cone medular · Disco/Núcleo pulposo/Lig. amarelo/Cauda equina · Bifurcação aorto-ilíaca",
        [
            ("1. C1–C2 (Odontoide & A. Vertebral)", "close_c1c2.png"),
            ("2. Toracolombar T12–L1 (Medula)", "close_t12l1.png"),
            ("3. Lombar L4–L5 (Disco, Amarelo & Cauda)", "close_l4l5.png"),
            ("4. ALIF L5–S1 (Aorta & V. Ilíaca Esq.)", "close_l5s1_alif.png"),
        ],
        cols=2,
        tile_size=(580, 580),
    )
    build_sheet(
        "03_spine_articulation_poses.png",
        "Coluna Vertebral v3.0 — Articulação Biomecânica Editável",
        "Armadura Atlas_Rig (5 ossos: root, lumbar_lower, lumbar_upper, thoracic, cervical) · Eixos anatômicos validados",
        [
            ("1. Flexão Lombar (32° + 12°)", "pose_1_lumbar_flex.png"),
            ("2. Extensão Cervical (ACDF -22°)", "pose_2_cervical_acdf.png"),
            ("3. Rotação Axial Direita (T22° / C40°)", "pose_3_axial_rot.png"),
            ("4. Flexão Lombar + Fáscia/Pele (Ghost)", "pose_4_flex_skin.png"),
        ],
        cols=2,
        tile_size=(580, 580),
    )


if __name__ == "__main__":
    main()
