"""Production V4.2 Video Bridge renderer for `@ortop.residentes` (Blender 4.2 LTS).

Reads a JSON shot recipe and renders crisp RGBA Cycles OIDN `ACCURATE` plates in
`9:16` (`1080x1920`) and/or `16:9` (`1920x1080`), automatically generating:
- `plates_9x16/*.png`
- `plates_16x9/*.png`
- `video_pack_manifest.json` (2D screen-space callout coordinates, axis checks, mandatory attribution)
- `contact_sheet_audit.png` (dark surgical slate composite to audit alpha edges)

Usage:
  blender -b --factory-startup --python pipeline/blender/render_video_pack.py -- \
    --recipe pipeline/video_recipes/01_umero_proximal_deltopeitoral.json \
    --out /tmp/video_pack_out [--preview]
"""
import argparse
import json
import os
import subprocess
import sys

ATTRIBUTION = (
    "Z-Anatomy (CC BY-SA 4.0) · Live Anatomy Atlas (CC BY-SA 4.0) · "
    "BodyParts3D (DBCLS, CC BY 4.0) · Anatomy Studio (MIT) · "
    "Rig Biomechanics inspired by human-muscle-rig (CC BY 4.0)"
)


def _parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--recipe", required=False)
    ap.add_argument("--out", required=False)
    ap.add_argument("--preview", action="store_true", help="Faster preview samples (16 spp, 540x960 / 960x540)")
    ap.add_argument("--compose-only", dest="compose_only", required=False, help="Build contact_sheet_audit.png from an existing manifest JSON")
    return ap.parse_args(argv)


def _build_contact_sheet(rendered_shots, out_path):
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        print("WARN Pillow not installed; skipping contact_sheet_audit.png")
        return None
    if not rendered_shots:
        return None
    cols = min(3, len(rendered_shots))
    rows = (len(rendered_shots) + cols - 1) // cols
    tw, th = 420, 420
    pad, header_h, lbl_h, footer_h = 20, 70, 32, 40
    W = cols * tw + (cols + 1) * pad
    H = header_h + rows * (th + lbl_h) + (rows + 1) * pad + footer_h
    bg = (18, 22, 30)
    canvas = Image.new("RGB", (W, H), bg)
    draw = ImageDraw.Draw(canvas)
    try:
        f_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
        f_lbl = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14)
        f_foot = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 11)
    except Exception:
        f_title = f_lbl = f_foot = ImageFont.load_default()

    draw.text((pad, 18), "Open Ortho Atlas v3.1 — Contact Sheet RGBA (Video Pack)", fill=(241, 245, 249), font=f_title)
    draw.line([(pad, header_h - 8), (W - pad, header_h - 8)], fill=(51, 65, 85), width=2)

    # Dark checker background for alpha edge auditing
    chk = Image.new("RGB", (tw, th), (24, 30, 40))
    cd = ImageDraw.Draw(chk)
    step = 20
    for yy in range(0, th, step):
        for xx in range(0, tw, step):
            if ((xx // step) + (yy // step)) % 2 == 0:
                cd.rectangle([xx, yy, xx + step - 1, yy + step - 1], fill=(38, 46, 60))

    for i, s in enumerate(rendered_shots):
        r, c = divmod(i, cols)
        x = pad + c * (tw + pad)
        y = header_h + pad + r * (th + lbl_h + pad)
        tile = chk.copy()
        im = Image.open(s["path"]).convert("RGBA")
        # Draw projected 2D callout pins directly on thumbnail copy for visual verification
        im_draw = ImageDraw.Draw(im)
        for cid, pt in s.get("projected_callouts", {}).items():
            if pt.get("in_frame"):
                px, py = pt["px"], pt["py"]
                rad = max(6, int(min(im.size) * 0.014))
                im_draw.ellipse([px - rad, py - rad, px + rad, py + rad], outline=(0, 229, 200, 255), width=4)
        im.thumbnail((tw - 10, th - 10), Image.Resampling.LANCZOS)
        ox = (tw - im.width) // 2
        oy = (th - im.height) // 2
        tile.paste(im, (ox, oy), im)
        canvas.paste(tile, (x, y))
        draw.rectangle([x, y, x + tw, y + th], outline=(71, 85, 105), width=2)
        draw.text((x + 4, y + th + 6), f"{s['id']} ({s['format']} · {s['resolution'][0]}x{s['resolution'][1]})", fill=(56, 189, 248), font=f_lbl)

    draw.text((pad, H - footer_h + 12), ATTRIBUTION, fill=(148, 163, 184), font=f_foot)
    canvas.save(out_path, "PNG")
    return out_path


def main():
    args = _parse_args()
    if args.compose_only:
        with open(args.compose_only, "r", encoding="utf-8") as f:
            manifest = json.load(f)
        contact_path = os.path.join(os.path.dirname(os.path.abspath(args.compose_only)), "contact_sheet_audit.png")
        sheet = _build_contact_sheet(manifest.get("shots", []), contact_path)
        manifest["contact_sheet"] = sheet
        with open(args.compose_only, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2, ensure_ascii=False)
        print(f"[video_pack] Contact sheet composed -> {sheet}")
        return

    if not args.recipe or not args.out:
        raise SystemExit("Usage: render_video_pack.py --recipe <path> --out <dir> [--preview] | --compose-only <manifest>")

    script_dir = os.path.dirname(os.path.abspath(__file__))
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)
    import atlas_loader as atlas

    with open(args.recipe, "r", encoding="utf-8") as f:
        recipe = json.load(f)

    os.makedirs(os.path.join(args.out, "plates_9x16"), exist_ok=True)
    os.makedirs(os.path.join(args.out, "plates_16x9"), exist_ok=True)

    region_id = recipe["region_id"]
    side = recipe.get("side", "R")
    style = recipe.get("style", "surgical_dark")
    shots_out = []

    for shot in recipe.get("shots", []):
        sid = shot["id"]
        fmt = shot.get("format", "9:16")
        if args.preview:
            res = (540, 960) if fmt == "9:16" else (960, 540)
            samples = 16
        else:
            res = (1080, 1920) if fmt == "9:16" else (1920, 1080)
            samples = int(shot.get("samples", 36))

        aspect = (9, 16) if fmt == "9:16" else (16, 9)
        subdir = "plates_9x16" if fmt == "9:16" else "plates_16x9"
        png_path = os.path.join(args.out, subdir, f"{sid}.png")

        print(f"\n[video_pack] Rendering shot '{sid}' ({fmt}, {res[0]}x{res[1]}, {samples} spp)...")
        atlas.load_region(region_id, side=side, include_context=bool(shot.get("include_context", False)), style=style)

        # Layer setup or surgical approach step
        if shot.get("approach_id"):
            atlas.set_surgical_approach(shot["approach_id"], step=shot.get("step", 4))
        elif shot.get("layers"):
            atlas.reset_materials()
            for lc in atlas.LAYER_COLLECTIONS:
                if lc != "L0":
                    atlas.set_layer_visibility(lc, False)
            for lc in shot["layers"]:
                atlas.set_layer_visibility(lc, True)

        if shot.get("hide_ids"):
            atlas.set_objects_visibility(shot["hide_ids"], False)
        if shot.get("show_ids"):
            atlas.set_objects_visibility(shot["show_ids"], True)

        # Editable skin cutout window
        if shot.get("cut_window"):
            cw = shot["cut_window"]
            atlas.cut_skin_window(
                cw["approach_id"],
                width_mm=float(cw.get("width_mm", 52.0)),
                depth_mm=float(cw.get("depth_mm", 65.0)),
                include_fascia=bool(cw.get("include_fascia", True)),
            )

        # Editable fracture cut (non-destructive, preserves ARMATURE!)
        if shot.get("fracture"):
            fr = shot["fracture"]
            atlas.fracture_bone(
                fr["bone_id"],
                plane_co=fr["plane_co"],
                plane_no=fr["plane_no"],
                displacement_mm=fr.get("displacement_mm", (0, 0, 0)),
                rotation_deg=fr.get("rotation_deg", (0, 0, 0)),
            )

        # Real orthopedic implants from @ortop.residentes library
        for imp in shot.get("implants", []):
            atlas.load_implant(
                imp["name"],
                location=imp.get("location", (0, 0, 0)),
                rotation_deg=imp.get("rotation_deg", (0, 0, 0)),
                scale=float(imp.get("scale", 1.0)),
                material=imp.get("material", "titanium"),
                parent_to=imp.get("parent_to"),
            )

        # Pose AFTER optional fracture/implant setup so evaluated depsgraph places everything cleanly
        if shot.get("pose_preset"):
            atlas.set_pose_preset(shot["pose_preset"])
        elif shot.get("pose_deg"):
            atlas.set_pose(shot["pose_deg"], reset=True)

        # Ghosts & danger highlights
        for g in shot.get("ghosts", []):
            atlas.set_ghost(g["ids"], alpha=float(g.get("alpha", 0.24)))
        for h in shot.get("highlights", []):
            atlas.highlight(h["ids"], color=h.get("color", "alert"), strength=float(h.get("strength", 0.65)))

        atlas.frame_camera(
            view=shot.get("view", "anterior"),
            target=shot.get("target"),
            margin=float(shot.get("margin", 1.24)),
            aspect=aspect,
            lens_mm=float(shot.get("lens_mm", 62.0)),
            resolution=res,
        )

        # Measure metrics while scene is configured
        metrics_path = os.path.join(args.out, f"_metrics_{sid}.json")
        metrics = atlas.export_scene_metrics(metrics_path)
        try:
            os.remove(metrics_path)
        except OSError:
            pass

        info = atlas.render_plate(
            png_path,
            resolution=res,
            samples=samples,
            transparent=bool(shot.get("transparent", True)),
            callout_ids=shot.get("callout_ids"),
        )
        info["id"] = sid
        info["format"] = fmt
        info["all_axis_checks_passed"] = metrics.get("all_axis_checks_passed")
        info["axis_checks"] = metrics.get("axis_checks")
        shots_out.append(info)

    contact_path = os.path.join(args.out, "contact_sheet_audit.png")
    sheet = _build_contact_sheet(shots_out, contact_path)

    manifest = {
        "recipe_id": recipe.get("recipe_id", os.path.basename(args.recipe)),
        "title_pt": recipe.get("title_pt", ""),
        "region_id": region_id,
        "side": side,
        "preview_mode": bool(args.preview),
        "attribution": ATTRIBUTION,
        "all_shots_axis_ok": all(s.get("all_axis_checks_passed") is not False for s in shots_out),
        "contact_sheet": sheet,
        "shots": shots_out,
    }
    manifest_path = os.path.join(args.out, "video_pack_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    if sheet is None:
        subprocess.run(["python3", os.path.abspath(__file__), "--compose-only", manifest_path], check=True)
        with open(manifest_path, "r", encoding="utf-8") as f:
            sheet = json.load(f).get("contact_sheet")

    print(f"\n[video_pack] COMPLETE! Manifest -> {manifest_path}")
    if sheet:
        print(f"[video_pack] Contact sheet -> {sheet}")


if __name__ == "__main__":
    main()
