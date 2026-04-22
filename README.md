# herringbone

Generates a herringbone tile pattern using the kanji **西川** (nishikawa) as bricks.
The pattern is exported as both an SVG and a PNG.

## How it works

The script builds the pattern in layers of SVG `<symbol>` elements:

1. **`nishikawa`** — kanji 西 over 川, a vertical brick (100×200 viewBox)
2. **`nishikawa-rotated`** — the same brick rotated −90°, horizontal (200×100 viewBox)
3. **`both-groups`** — vertical and horizontal bricks interleaved in a 45° diagonal staircase with alternating black/white fills
4. **`nishikawa-tile`** — a 2×2 matrix of `both-groups`, cropped to an 8in×8in tile

The root SVG places a 2×2 matrix of `nishikawa-tile` and rotates it 45° about its center, which straightens the diagonal staircase into an upright herringbone. A fixed camera window then crops the result to 11.3136in × 11.3136in.

## Requirements

```
python3 -m pip install fonttools cairosvg pillow
```

| Package | Purpose |
|---------|---------|
| `fonttools` | Extracts glyph outlines from the system font |
| `cairosvg` | Rasterizes SVG → PNG (no Inkscape needed) |
| `pillow` | Writes DPI metadata into the PNG (optional) |

The default font is **Hiragino Mincho ProN** (`ヒラギノ明朝 ProN.ttc`), which ships with macOS.

## Usage

```bash
python3 generate_nishikawa_tile_rotated.py --out nishikawa_tile_rotated.svg
```

Outputs `nishikawa_tile_rotated.svg` and `nishikawa_tile_rotated.png` (1200×1200 px, 150 DPI).

### Options

| Flag | Default | Description |
|------|---------|-------------|
| `--out` | `nishikawa_tile_rotated.svg` | SVG output path |
| `--png-out` | *(same as `--out` with `.png`)* | PNG output path |
| `--font` | system Hiragino Mincho ProN | Path to a `.ttf` or `.ttc` font file |
| `--face` | auto | TTC face index (see `--list-faces`) |
| `--prefer` | `Hiragino Mincho ProN` | Preferred TTC face name |
| `--list-faces` | — | List all faces in the TTC and exit |
| `--groupheight` | `12` | Number of bricks in each diagonal staircase |
| `--groupwidth` | `4` | Controls staircase horizontal extent |
| `--width-frac` | `0.84` | Kanji width as a fraction of the brick width |
| `--gap` | `14` | Vertical gap between 西 and 川 (SVG units) |
| `--tile-bg` | `#d0d0d0` | Brick background color |
| `--page-bg` | `rgb(60,60,60)` | Pattern background color (`none` for transparent) |

## License

MIT © 2026 Hillwork, LLC
