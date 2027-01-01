"""Composes labeled 2x2 articulation audit plates for BOTH limbs using Pillow.

Usage:
  python3 pipeline/blender/compose_articulation_previews.py
"""
import os
from PIL import Image, ImageDraw, ImageFont, ImageOps

ATLAS_ROOT = "/home/antigravity/atlas-ortopedico-3d"
CREDIT = (
    "Open Ortho Atlas v2.2 · Z-Anatomy (CC BY-SA 4.0) · Live Anatomy Atlas (CC BY-SA 4.0) · "
    "BodyParts3D (CC BY 4.0) · Rig Biomechanics inspired by human-muscle-rig (CC BY 4.0)"
)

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


def build_plate(raw_dir, out_path, title, subtitle, panels, cols=2, tile_size=(580, 580)):
    valid = [(lbl, os.path.join(raw_dir, fn)) for lbl, fn in panels if os.path.exists(os.path.join(raw_dir, fn))]
    if not valid:
        print(f"SKIP {out_path}: no raw images found")
        return
    rows = (len(valid) + cols - 1) // cols
    tw, th = tile_size
    pad = 22
    header_h = 84
    label_h = 34
    footer_h = 48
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
        im = Image.open(path).convert("RGB")
        if im.size != (tw, th):
            im = ImageOps.fit(im, (tw, th), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
        canvas.paste(im, (x, y))
        draw.rectangle([x, y, x + tw, y + th], outline=LINE, width=2)
        draw.text((x + 6, y + th + 8), lbl, fill=ACCENT, font=f_lbl)

    draw.line([(pad, H - footer_h + 4), (W - pad, H - footer_h + 4)], fill=LINE, width=1)
    draw.text((pad, H - footer_h + 15), CREDIT, fill=MUTED, font=get_font(12))
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    canvas.save(out_path, "PNG")
    print(f"Saved articulation plate -> {out_path} ({W}x{H})")


def main():
    build_plate(
        os.path.join(ATLAS_ROOT, "regioes/01_membro_superior/previews/raw_art"),
        os.path.join(ATLAS_ROOT, "regioes/01_membro_superior/previews/04_upper_limb_articulation_poses.png"),
        "Membro Superior v2.2 — Articulação Biomecânica Editável",
        "Armadura Anatômica Atlas_Rig (5 ossos) · Presets cirúrgicos aplicados em tempo real sem perder malhas individuais",
        [
            ("1. Abdução 90° (Ombro)", "ul_1_abd90.png"),
            ("2. Kocher — Cotovelo 90° + Pronação 80°", "ul_2_kocher_pron80.png"),
            ("3. Cadeira de Praia + Fáscia/Pele (Ghost)", "ul_3_beach_chair_skin.png"),
            ("4. Flexão 100° — Osso + Vascular + Nervo", "ul_4_flex100_neurovasc.png"),
        ],
    )
    build_plate(
        os.path.join(ATLAS_ROOT, "regioes/02_membro_inferior/previews/raw_art"),
        os.path.join(ATLAS_ROOT, "regioes/02_membro_inferior/previews/04_lower_limb_articulation_poses.png"),
        "Membro Inferior v2.2 — Articulação Biomecânica Editável",
        "Armadura Anatômica Atlas_Rig (6 ossos c/ Patela Acoplada) · Presets cirúrgicos editáveis no Blender e WebGL",
        [
            ("1. Kocher-Langenbeck (Ciático Protegido)", "ll_1_kocher_langenbeck.png"),
            ("2. ATJ — Joelho a 90° (Patela Acoplada)", "ll_2_tka_knee90.png"),
            ("3. FABER / Patrick + Fáscia/Pele (Ghost)", "ll_3_faber_skin.png"),
            ("4. Tornozelo — Plantiflexão 25° + Inversão 20°", "ll_4_ankle_inv.png"),
        ],
    )


if __name__ == "__main__":
    main()
