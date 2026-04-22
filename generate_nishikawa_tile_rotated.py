#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Hillwork, LLC
"""generate_nishikawa_tile_rotated.py

Generates a herringbone SVG tile pattern using the kanji 西川 (nishikawa) as bricks,
then exports a PNG alongside the SVG.

Herringbone construction
------------------------
The pattern is built in three layers of SVG symbols:

  nishikawa          — kanji 西 over 川, vertical brick (100×200 viewBox)
  nishikawa-rotated  — same brick rotated −90°, horizontal (200×100 viewBox)
  both-groups        — vertical and horizontal bricks interleaved in a 45° diagonal
                       staircase with alternating black/white fills
  nishikawa-tile     — a 2×2 matrix of both-groups, cropped to an 8in×8in tile

The root SVG places a 2×2 matrix of nishikawa-tile and rotates it 45° about its
center, which straightens the diagonal staircase into an upright herringbone.
A fixed camera window then crops the result to 11.3136in × 11.3136in.

Requirements
------------
  python3 -m pip install fonttools cairosvg pillow

  fonttools  — extracts glyph outlines from the system font
  cairosvg   — rasterizes SVG to PNG (no Inkscape needed)
  pillow     — optional; used only to write DPI metadata into the PNG

Usage
-----
  python3 generate_nishikawa_tile_rotated_v2.py --out nishikawa_tile_rotated.svg

Outputs:
  nishikawa_tile_rotated.svg          (SVG source)
  nishikawa_tile_rotated.png          (1200×1200 px, 150 DPI)

To specify a different PNG path:
  ... --out tile.svg --png-out tile.png
"""

import argparse
import sys
import os
import unicodedata
from pathlib import Path
from typing import Optional, Tuple, List

from fontTools.ttLib import TTCollection, TTFont
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen

DEFAULT_FONT = "/System/Library/Fonts/ヒラギノ明朝 ProN.ttc"

# 1 inch = UPI internal units
UPI = 100

# Camera window: the root SVG is always this crop of the internal canvas
VB_LEFT_IN = 2.3431
VB_TOP_IN = 2.3431
VB_SIZE_IN = 11.3136
ROOT_VB_X = VB_LEFT_IN * UPI
ROOT_VB_Y = VB_TOP_IN * UPI
ROOT_VB_W = VB_SIZE_IN * UPI
ROOT_VB_H = VB_SIZE_IN * UPI
ROOT_WIDTH_IN = VB_SIZE_IN
ROOT_HEIGHT_IN = VB_SIZE_IN

# Each nishikawa-tile is an 8in×8in crop of the larger repeating pattern.
# CROP_MIN_X/Y is the origin of that crop window within the internal canvas.
TILE_U = 8 * UPI
CROP_MIN_X = 4 * UPI
CROP_MIN_Y = 4 * UPI

# Brick viewBox dimensions: vertical (100×200) and horizontal (200×100)
VIEW_W, VIEW_H = 100, 200
CENTER_X, CENTER_Y = VIEW_W / 2, VIEW_H / 2
ROT_VIEW_W, ROT_VIEW_H = 200, 100

KANJI_NISHI = "西"
KANJI_KAWA = "川"

COLOR_BLACK = "#000000"
COLOR_WHITE = "#ffffff"

# PNG output defaults
PNG_W = 1200
PNG_H = 1200
PNG_DPI = 150


def normalize_path(p: str) -> str:
    return unicodedata.normalize("NFC", p)


def get_name_strings(tt: TTFont) -> Tuple[str, str]:
    family = subfamily = "Unknown"
    if "name" not in tt:
        return family, subfamily

    def pick(name_id: int) -> Optional[str]:
        candidates = [n for n in tt["name"].names if n.nameID == name_id]
        for n in candidates:
            try:
                return n.toUnicode()
            except Exception:
                continue
        return None

    family = pick(1) or family
    subfamily = pick(2) or subfamily
    return family, subfamily


def list_faces(ttc: TTCollection) -> List[Tuple[int, str, str]]:
    out: List[Tuple[int, str, str]] = []
    for i, tt in enumerate(ttc.fonts):
        fam, sub = get_name_strings(tt)
        out.append((i, fam, sub))
    return out


def choose_face_index(ttc: TTCollection, prefer_contains: Optional[str]) -> int:
    if not prefer_contains:
        return 0
    prefer = prefer_contains.lower()
    for i, tt in enumerate(ttc.fonts):
        fam, _ = get_name_strings(tt)
        if fam and prefer in fam.lower():
            return i
    return 0


def glyph_name_for_char(tt: TTFont, ch: str) -> str:
    cmap = tt.getBestCmap()
    code = ord(ch)
    if not cmap or code not in cmap:
        raise ValueError(f"Character {ch} (U+{code:04X}) not found in font cmap.")
    return cmap[code]


def glyph_path_and_bounds(tt: TTFont, glyph_name: str):
    glyph_set = tt.getGlyphSet()

    bpen = BoundsPen(glyph_set)
    glyph_set[glyph_name].draw(bpen)
    bounds = bpen.bounds
    if bounds is None:
        raise ValueError(f"Glyph {glyph_name!r} has no bounds.")

    pen = SVGPathPen(glyph_set)
    glyph_set[glyph_name].draw(pen)
    d = pen.getCommands()
    return d, bounds


def glyph_to_svg_path(d: str, bounds, cx: float, cy: float, scale: float) -> str:
    xmin, ymin, xmax, ymax = bounds
    xmid = (xmin + xmax) / 2
    ymid = (ymin + ymax) / 2

    transform = (
        f"translate({cx:.6f},{cy:.6f}) "
        f"scale({scale:.8f},{-scale:.8f}) "
        f"translate({-xmid:.6f},{-ymid:.6f})"
    )
    return f'<path d="{d}" transform="{transform}"/>'


def build_nishikawa_symbol(tt: TTFont, width_frac: float, vert_gap_units: float, tile_bg: str) -> str:
    g_nishi = glyph_name_for_char(tt, KANJI_NISHI)
    g_kawa = glyph_name_for_char(tt, KANJI_KAWA)

    d1, b1 = glyph_path_and_bounds(tt, g_nishi)
    d2, b2 = glyph_path_and_bounds(tt, g_kawa)

    def glyph_width(bounds) -> float:
        xmin, ymin, xmax, ymax = bounds
        return xmax - xmin

    def glyph_height(bounds) -> float:
        xmin, ymin, xmax, ymax = bounds
        return ymax - ymin

    max_w_font_units = max(glyph_width(b1), glyph_width(b2))
    target_w_svg_units = VIEW_W * width_frac
    scale = target_w_svg_units / max_w_font_units

    h1 = glyph_height(b1) * scale
    h2 = glyph_height(b2) * scale
    center_distance = (h1 / 2.0) + (h2 / 2.0) + vert_gap_units

    top_center_y = CENTER_Y - (center_distance / 2.0)
    bot_center_y = CENTER_Y + (center_distance / 2.0)

    p1 = glyph_to_svg_path(d1, b1, CENTER_X, top_center_y, scale)
    p2 = glyph_to_svg_path(d2, b2, CENTER_X, bot_center_y, scale)

    return (
        f'<symbol id="nishikawa" viewBox="0 0 {VIEW_W} {VIEW_H}">\n'
        f'  <rect x="0" y="0" width="{VIEW_W}" height="{VIEW_H}" fill="{tile_bg}"/>\n'
        f'  <g>\n'
        f'    {p1}\n'
        f'    {p2}\n'
        f'  </g>\n'
        f'</symbol>'
    )


def build_nishikawa_rotated_symbol() -> str:
    return (
        f'<symbol id="nishikawa-rotated" viewBox="0 0 {ROT_VIEW_W} {ROT_VIEW_H}">\n'
        f'  <g transform="translate(0,{ROT_VIEW_H}) rotate(-90)">\n'
        f'    <use href="#nishikawa" x="0" y="0" width="{VIEW_W}" height="{VIEW_H}"/>\n'
        f'  </g>\n'
        f'</symbol>'
    )


def both_groups_bbox_in(groupheight: int) -> Tuple[int, int]:
    return groupheight + 2, groupheight + 1


def build_both_groups_symbol(groupheight: int) -> str:
    box_w_in, box_h_in = both_groups_bbox_in(groupheight)
    box_w = box_w_in * UPI
    box_h = box_h_in * UPI

    left_lines = []
    for i in range(groupheight):
        x = i * UPI
        y = i * UPI
        fill = COLOR_BLACK if (i % 2 == 0) else COLOR_WHITE
        left_lines.append(
            f'    <g fill="{fill}"><use href="#nishikawa" x="{x}" y="{y}" width="{VIEW_W}" height="{VIEW_H}"/></g>'
        )

    right_lines = []
    for i in range(groupheight):
        x = (1 + i) * UPI
        y = i * UPI
        fill = COLOR_WHITE if (i % 2 == 0) else COLOR_BLACK
        right_lines.append(
            f'    <g fill="{fill}"><use href="#nishikawa-rotated" x="{x}" y="{y}" width="{ROT_VIEW_W}" height="{ROT_VIEW_H}"/></g>'
        )

    return (
        f'<symbol id="both-groups" viewBox="0 0 {box_w} {box_h}">\n'
        f'  <g id="black-left-nishikawa">\n' + "\n".join(left_lines) + "\n  </g>\n"
        f'  <g id="black-right-nishikawa">\n' + "\n".join(right_lines) + "\n  </g>\n"
        f'</symbol>'
    )


def build_layout_coords(groupwidth: int) -> List[Tuple[int, int]]:
    w = groupwidth
    return [(0, 0), (w, 0), (0, w), (0, 2 * w), (2 * w, 0)]


def build_nishikawa_tile_symbol(tt: TTFont, groupheight: int, groupwidth: int,
                                width_frac: float, gap: float,
                                tile_bg: str, page_bg: Optional[str]) -> str:
    sym_n = build_nishikawa_symbol(tt, width_frac, gap, tile_bg)
    sym_r = build_nishikawa_rotated_symbol()
    sym_b = build_both_groups_symbol(groupheight)

    placements = build_layout_coords(groupwidth)
    both_w_in, both_h_in = both_groups_bbox_in(groupheight)

    max_x = max(x for x, _ in placements)
    max_y = max(y for _, y in placements)
    full_w_units = (max_x + both_w_in) * UPI
    full_h_units = (max_y + both_h_in) * UPI

    bg_rect = ""
    if page_bg:
        bg_rect = f'<rect x="0" y="0" width="{full_w_units}" height="{full_h_units}" fill="{page_bg}"/>'

    stamps = []
    for x_in, y_in in placements:
        x = x_in * UPI
        y = y_in * UPI
        stamps.append(
            f'    <g transform="translate({x},{y})">\n'
            f'      <use href="#both-groups" x="0" y="0" width="{both_w_in*UPI}" height="{both_h_in*UPI}"/>\n'
            f'    </g>'
        )

    # The both-groups pattern starts at (CROP_MIN_X, CROP_MIN_Y) in internal space;
    # translate it so the crop window origin maps to (0,0) in the tile's viewBox.
    return (
        f'<symbol id="nishikawa-tile" viewBox="0 0 {TILE_U} {TILE_U}">\n'
        f'  <g transform="translate({-CROP_MIN_X},{-CROP_MIN_Y})">\n'
        f'    {bg_rect}\n'
        f'    <defs>\n{sym_n}\n\n{sym_r}\n\n{sym_b}\n    </defs>\n'
        f'    <g id="layout-v5">\n' + "\n".join(stamps) + "\n    </g>\n"
        f'  </g>\n'
        f'</symbol>'
    )


def build_svg(tt: TTFont, groupheight: int, groupwidth: int,
              width_frac: float, gap: float,
              tile_bg: str, page_bg: Optional[str]) -> str:

    sym_tile = build_nishikawa_tile_symbol(tt, groupheight, groupwidth, width_frac, gap, tile_bg, page_bg)

    # 2x2 matrix of nishikawa-tile
    instances = []
    for row in range(2):
        for col in range(2):
            x = col * TILE_U
            y = row * TILE_U
            instances.append(f'    <use href="#nishikawa-tile" x="{x}" y="{y}" width="{TILE_U}" height="{TILE_U}"/>')

    # Rotating 45° about the matrix center straightens the diagonal staircase
    # in both-groups into an upright herringbone.
    cx = 800
    cy = 800

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{ROOT_WIDTH_IN}in" height="{ROOT_HEIGHT_IN}in" '
        f'viewBox="{ROOT_VB_X} {ROOT_VB_Y} {ROOT_VB_W} {ROOT_VB_H}">\n\n'
        f'  <defs>\n{sym_tile}\n  </defs>\n\n'
        f'  <g id="matrix-2x2-rot45" transform="rotate(45 {cx} {cy})">\n'
        + "\n".join(instances)
        + "\n  </g>\n\n</svg>\n"
    )


def export_png(svg_text: str, png_path: Path) -> None:
    # On macOS, Cairo may be installed via Homebrew but not on the default library path.
    if sys.platform == 'darwin':
        brew_lib_path = '/opt/homebrew/lib'
        if brew_lib_path not in os.environ.get('DYLD_LIBRARY_PATH', ''):
            os.environ['DYLD_LIBRARY_PATH'] = f"{brew_lib_path}:{os.environ.get('DYLD_LIBRARY_PATH', '')}"

    try:
        import cairosvg  # type: ignore
    except Exception as e:
        raise RuntimeError(
            "PNG export requires cairosvg. Install it with:\n"
            "  python3 -m pip install cairosvg\n"
            f"Import error: {e}"
        )

    cairosvg.svg2png(
        bytestring=svg_text.encode('utf-8'),
        write_to=str(png_path),
        output_width=PNG_W,
        output_height=PNG_H,
        dpi=PNG_DPI,
    )

    # Pillow re-save writes DPI into the PNG metadata (cairosvg doesn't).
    try:
        from PIL import Image  # type: ignore
        im = Image.open(png_path)
        im.save(png_path, dpi=(PNG_DPI, PNG_DPI))
    except Exception:
        pass


def load_font(font_path: str, face: Optional[int], prefer: str, list_only: bool) -> Optional[TTFont]:
    font_path = normalize_path(font_path)
    if not Path(font_path).exists():
        print(f"ERROR: Font not found: {font_path}", file=sys.stderr)
        sys.exit(1)

    if font_path.lower().endswith('.ttc'):
        ttc = TTCollection(font_path)
        if list_only:
            faces = list_faces(ttc)
            print(f"TTC contains {len(faces)} faces:")
            for i, fam, sub in faces:
                print(f"  [{i}] {fam} — {sub}")
            return None

        if face is not None:
            if face < 0 or face >= len(ttc.fonts):
                print(f"ERROR: --face {face} out of range (0..{len(ttc.fonts)-1})", file=sys.stderr)
                sys.exit(1)
            idx = face
        else:
            idx = choose_face_index(ttc, prefer)

        tt = ttc.fonts[idx]
        fam, sub = get_name_strings(tt)
        print(f"Using TTC face [{idx}]: {fam} — {sub}")
        return tt

    tt = TTFont(font_path)
    fam, sub = get_name_strings(tt)
    print(f"Using font: {fam} — {sub}")
    return tt


def main():
    ap = argparse.ArgumentParser(description="Generate rotated nishikawa tile (SVG) and ALWAYS export PNG.")
    ap.add_argument('--font', default=DEFAULT_FONT)
    ap.add_argument('--face', type=int, default=None)
    ap.add_argument('--prefer', default='Hiragino Mincho ProN')
    ap.add_argument('--list-faces', action='store_true')

    ap.add_argument('--out', default='nishikawa_tile_rotated.svg')
    ap.add_argument('--png-out', default=None, help='PNG filename (default: same as --out with .png).')

    ap.add_argument('--groupwidth', type=int, default=4)
    ap.add_argument('--groupheight', type=int, default=12)

    ap.add_argument('--width-frac', type=float, default=0.84)
    ap.add_argument('--gap', type=float, default=14)

    ap.add_argument('--tile-bg', default='#d0d0d0')
    ap.add_argument('--page-bg', default='rgb(60,60,60)')  # use 'none' for transparent

    args = ap.parse_args()

    if args.groupheight < 1:
        print('ERROR: --groupheight must be >= 1', file=sys.stderr)
        sys.exit(1)

    if not (0.1 <= args.width_frac <= 0.99):
        print('ERROR: --width-frac should be between 0.1 and 0.99', file=sys.stderr)
        sys.exit(1)

    page_bg = None if str(args.page_bg).strip().lower() == 'none' else args.page_bg

    tt = load_font(args.font, args.face, args.prefer, args.list_faces)
    if tt is None:
        return

    svg_text = build_svg(tt, args.groupheight, args.groupwidth, args.width_frac, args.gap, args.tile_bg, page_bg)

    out_path = Path(args.out)
    out_path.write_text(svg_text, encoding='utf-8')
    print(f'Wrote {out_path.resolve()}')

    png_path = Path(args.png_out) if args.png_out else out_path.with_suffix('.png')
    export_png(svg_text, png_path)
    print(f'Wrote {png_path.resolve()}')


if __name__ == '__main__':
    main()
