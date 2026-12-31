"""Composes 3 labeled visual audit plates from raw Cycles renders using Pillow (system python3).

Usage:
  python3 pipeline/blender/compose_previews.py
"""
import os
from PIL import Image, ImageDraw, ImageFont

PREV_DIR = "/home/antigravity/atlas-ortopedico-3d/regioes/01_membro_superior/previews"
RAW_DIR = os.path.join(PREV_DIR, "raw")
CREDIT = "Open Ortho Atlas · Z-Anatomy (CC BY-SA 4.0) · Live Anatomy Atlas (CC BY-SA 4.0) · BodyParts3D (DBCLS, CC BY 4.0)"

BG = (242, 236, 224)
INK = (36, 31, 27)
MUTED = (102, 92, 82)
LINE = (210, 198, 180)
ACCENT = (155, 47, 38)


def get_font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def build_sheet(out_name, title, subtitle, panels, cols=None, tile_size=None):
    valid = [(lbl, os.path.join(RAW_DIR, fn)) for lbl, fn in panels if os.path.exists(os.path.join(RAW_DIR, fn))]
    if not valid:
        print(f"SKIP {out_name}: no raw images found")
        return
    cols = cols or len(valid)
    rows = (len(valid) + cols - 1) // cols
    sample = Image.open(valid[0][1])
    tw, th = tile_size or sample.size
    pad = 22
    header_h = 84
    label_h = 34
    footer_h = 48
    W = cols * tw + (cols + 1) * pad
    H = header_h + rows * (th + label_h) + (rows + 1) * pad + footer_h
    canvas = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(canvas)

    draw.text((pad, 18), title, fill=INK, font=get_font(28, bold=True))
    draw.text((pad, 52), subtitle, fill=MUTED, font=get_font(16))
    draw.line([(pad, header_h - 4), (W - pad, header_h - 4)], fill=LINE, width=2)

    f_lbl = get_font(16, bold=True)
    for idx, (lbl, path) in enumerate(valid):
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = header_h + pad + r * (th + label_h + pad)
        im = Image.open(path).convert("RGB")
        if im.size != (tw, th):
            im.thumbnail((tw, th), Image.Resampling.LANCZOS)
            box = Image.new("RGB", (tw, th), BG)
            box.paste(im, ((tw - im.width) // 2, (th - im.height) // 2))
            im = box
        canvas.paste(im, (x, y))
        draw.rectangle([x, y, x + tw, y + th], outline=LINE, width=2)
        draw.text((x + 6, y + th + 8), lbl, fill=ACCENT, font=f_lbl)

    draw.line([(pad, H - footer_h + 4), (W - pad, H - footer_h + 4)], fill=LINE, width=1)
    draw.text((pad, H - footer_h + 15), CREDIT, fill=MUTED, font=get_font(13))
    out_path = os.path.join(PREV_DIR, out_name)
    canvas.save(out_path, "PNG")
    print(f"Saved audit plate -> {out_path} ({W}x{H})")


def main():
    build_sheet(
        "01_full_upper_limb_progression.png",
        "Membro Superior Direito Completo — Progressão das 10 Camadas",
        "Combinações independentes: Só Osso · Osso+Vascular · Osso+Vasc+Nervo · Osso+Músc+Vasc+Nervo · Completo+Fáscia+Pele",
        [
            ("1. Só Osso (L1+L2)", "prog_1_bones.png"),
            ("2. Osso + Vascular (L5+L6)", "prog_2_bones_vasc.png"),
            ("3. Osso + Vasc + Nervo (L7)", "prog_3_bones_vasc_nerve.png"),
            ("4. Osso + Músc + Vasc + Nervo", "prog_4_all_no_skin.png"),
            ("5. Completo + Fáscia + Pele", "prog_5_full_skin.png"),
        ],
        cols=5,
        tile_size=(380, 684),
    )
    build_sheet(
        "02_regional_closeups_4views.png",
        "Auditoria Regional — Continuidade Neurovascular, Polias e Túnel do Carpo",
        "Ombro (sem peitoral maior/deltoide ant.) · Cotovelo (fossa cubital) · Antebraço (Henry) · Punho/Mão (túnel do carpo + polias)",
        [
            ("Ombro Anterior (manguito + plexo)", "close_shoulder_ant.png"),
            ("Cotovelo / Fossa Cubital", "close_elbow_ant.png"),
            ("Rádio Distal / Via Volar de Henry", "close_forearm_henry.png"),
            ("Túnel do Carpo, Arcos & Polias", "close_hand_carpal.png"),
        ],
        cols=2,
        tile_size=(580, 580),
    )
    build_sheet(
        "03_skin_fascia_surgical_window.png",
        "Camadas L8a (Fáscias), L8b (Pele Soldada) e Janela Cirúrgica Booleana",
        "Pele anterior/posterior contínua · Fáscias profundas · Janela deltopeitoral editável no Blender",
        [
            ("Pele L8b — Anterior", "skin_ant.png"),
            ("Pele L8b — Posterior", "skin_post.png"),
            ("Fáscias L8a sobre Músculos", "fascia_ant.png"),
            ("Janela Cirúrgica (Deltopeitoral)", "window_deltopec.png"),
        ],
        cols=4,
        tile_size=(400, 680),
    )


if __name__ == "__main__":
    main()
