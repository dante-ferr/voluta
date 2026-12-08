#!/usr/bin/env python3
"""Slice the login-scene artwork sheets into trimmed, named sprites.

Usage: tools/slice_scene.py SOURCE_DIR [OUTPUT_DIR]

SOURCE_DIR holds the generated sheets (transparent PNGs). Each sheet below is
split into its separate figures by alpha connectivity, sorted top-to-bottom
then left-to-right, and saved untinted under wallust/assets/scene/. The
surfaces publisher tints them per palette, like the other frame artwork.
"""
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
PREFIX = 'Gemini_Generated_Image_'
# Sheet file → sprite names in reading order (rows top-to-bottom, left-to-right).
SHEETS = {
    'x96vrtx96vrtx96v.png': ['portal'],
    'x96vrtx96vrtx96v (1).png': ['archangel-key'],
    'x96vrtx96vrtx96v (2).png': ['archangel-lantern'],
    'vgmyzyvgmyzyvgmy.png': ['angel-trumpet'],
    'vgmyzyvgmyzyvgmy (1).png': ['putto-cloud', 'putto-ribbon', 'putto-ledge', 'putto-halo'],
    'vgmyzyvgmyzyvgmy (2).png': ['putto-back', 'putto-orb', 'putto-tumble', 'putto-mask'],
    'vgmyzyvgmyzyvgmy (3).png': ['volute', 'cartouche', 'column', 'rosette', 'halo', 'cherub-head',
                                 'garland', 'key', 'shell', 'medallion', 'finial', 'corbel'],
    # The two upper drapes overlap and stay one piece.
    'vgmyzyvgmyzyvgmy (4).png': ['drapery', 'ribbon', 'curtain', 'ribbon-long', 'mist',
                                 'cloud-small', 'cloud', 'cloud-tiny'],
}
SCALE = 4          # label on a reduced mask
MIN_AREA = 120     # reduced pixels; drops specks
MERGE = 7          # reduced-pixel dilation that joins a figure's loose parts


def components(image):
    alpha = image.getchannel('A')
    small = alpha.resize((image.width // SCALE, image.height // SCALE), Image.Resampling.BOX)
    mask = small.point(lambda value: 255 if value > 24 else 0).filter(ImageFilter.MaxFilter(MERGE))
    boxes = []
    for y in range(mask.height):
        for x in range(mask.width):
            if mask.getpixel((x, y)) != 255:
                continue
            ImageDraw.floodfill(mask, (x, y), 128)
            region = mask.point(lambda value: 255 if value == 128 else 0)
            box = region.getbbox()
            area = sum(region.histogram()[255:])
            mask.paste(64, mask=region)
            if box and area >= MIN_AREA:
                boxes.append((box, region))
    return boxes, small.size


def reading_order(boxes):
    rows = []
    for item in sorted(boxes, key=lambda entry: entry[0][1]):
        box = item[0]
        middle = (box[1] + box[3]) / 2
        for row in rows:
            top, bottom = row['span']
            if top <= middle <= bottom or box[1] <= (top + bottom) / 2 <= box[3]:
                row['items'].append(item)
                row['span'] = (min(top, box[1]), max(bottom, box[3]))
                break
        else:
            rows.append({'span': (box[1], box[3]), 'items': [item]})
    return [item for row in rows for item in sorted(row['items'], key=lambda entry: entry[0][0])]


def slice_sheet(path, names, output):
    with Image.open(path) as source:
        image = source.convert('RGBA')
    boxes, _ = components(image)
    ordered = reading_order(boxes)
    if len(ordered) != len(names):
        raise SystemExit(f'{path.name}: found {len(ordered)} figures, expected {len(names)}')
    for name, (box, region) in zip(names, ordered):
        mask = region.resize(image.size, Image.Resampling.NEAREST).filter(ImageFilter.MaxFilter(5))
        sprite = Image.new('RGBA', image.size)
        sprite.paste(image, mask=mask)
        sprite = sprite.crop(sprite.getchannel('A').point(lambda v: 255 if v > 8 else 0).getbbox())
        pad = Image.new('RGBA', (sprite.width + 8, sprite.height + 8))
        pad.paste(sprite, (4, 4))
        pad.save(output / f'{name}.png', optimize=True)
        print(f'{name}: {pad.width}x{pad.height}')


def main(argv):
    if len(argv) not in (2, 3):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    source = Path(argv[1])
    output = Path(argv[2]) if len(argv) == 3 else ROOT / 'wallust/assets/scene'
    output.mkdir(parents=True, exist_ok=True)
    for sheet, names in SHEETS.items():
        slice_sheet(source / (PREFIX + sheet), names, output)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
