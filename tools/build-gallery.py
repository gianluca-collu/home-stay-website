"""Genera le gallerie del sito a partire dalle cartelle "pubblicate".

Struttura attesa per ogni alloggio:

    site/fotos/<alloggio>/pubblicate/<NN nome gruppo>/<NN>.jpg

L'ordine in galleria è: cartelle in ordine alfabetico/numerico, poi file in
ordine numerico. Per ogni foto vengono create le versioni ridimensionate in
web/ (strip, thumbnails, medium, gallery) e viene aggiornata la lista
"gallery" (e la foto di copertina "image") in site/data/properties.json.
Gli alloggi senza cartella "pubblicate" non vengono toccati.

Uso:  python tools/build-gallery.py
"""

import json
import os
import re
import sys
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
PROPERTIES = SITE / "data" / "properties.json"
SOURCE_DIR = "pubblicate"
OUTPUT_DIR = "web"
EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".avif"}
# cartella -> (lato lungo in px, qualità JPEG)
# strip: miniature della galleria, medium: foto principale, thumbnails: card,
# gallery: schermo intero su desktop
SIZES = {"strip": (320, 78), "thumbnails": (720, 80), "medium": (1000, 80), "gallery": (1600, 82)}


def natural_key(text):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", text)]


def slug(text):
    return re.sub(r"[^a-z0-9.]+", "-", text.lower()).strip("-")


def collect_photos(source):
    photos = []
    for group in sorted((d for d in source.iterdir() if d.is_dir()), key=lambda d: natural_key(d.name)):
        files = [f for f in group.iterdir() if f.is_file() and f.suffix.lower() in EXTENSIONS]
        for file in sorted(files, key=lambda f: natural_key(f.stem)):
            photos.append((file, f"{slug(group.name)}__{slug(file.stem)}.jpg"))
    return photos


def render(source, target, max_side, quality):
    # La data della copia è allineata a quella dell'originale: se cambia, si rigenera
    if target.exists() and target.stat().st_mtime_ns == source.stat().st_mtime_ns:
        return
    with Image.open(source) as image:
        image = ImageOps.exif_transpose(image).convert("RGB")
        image.thumbnail((max_side, max_side), Image.LANCZOS)
        image.save(target, "JPEG", quality=quality, optimize=True, progressive=True)
    stat = source.stat()
    os.utime(target, ns=(stat.st_atime_ns, stat.st_mtime_ns))


def build_property(folder):
    source = SITE / folder / SOURCE_DIR
    output = SITE / folder / OUTPUT_DIR
    photos = collect_photos(source)
    if not photos:
        sys.exit(f"Nessuna foto trovata in {source}")

    expected = {name for _, name in photos}
    for kind, (max_side, quality) in SIZES.items():
        (output / kind).mkdir(parents=True, exist_ok=True)
        for stale in (output / kind).iterdir():
            if stale.name not in expected:
                stale.unlink()
        for file, name in photos:
            render(file, output / kind / name, max_side, quality)

    return [f"{folder}/{OUTPUT_DIR}/gallery/{name}" for _, name in photos]


def update_properties(text, property_id, image, gallery):
    start = text.index(f'"id": "{property_id}"')
    image_match = re.compile(r'("image":\s*)"[^"]*"').search(text, start)
    text = text[: image_match.start()] + f'{image_match.group(1)}"{image}"' + text[image_match.end():]

    gallery_match = re.compile(r'("gallery":\s*\[)[^\]]*(\])').search(text, start)
    items = ",\n".join(f'        "{path}"' for path in gallery)
    replacement = f"{gallery_match.group(1)}\n{items}\n      {gallery_match.group(2)}"
    return text[: gallery_match.start()] + replacement + text[gallery_match.end():]


def main():
    text = PROPERTIES.read_text(encoding="utf-8")
    for prop in json.loads(text)["properties"]:
        folder = "/".join(prop["image"].split("/")[:2])
        if not (SITE / folder / SOURCE_DIR).is_dir():
            print(f"{prop['id']}: nessuna cartella '{SOURCE_DIR}', salto")
            continue
        gallery = build_property(folder)
        text = update_properties(text, prop["id"], gallery[0], gallery)
        print(f"{prop['id']}: {len(gallery)} foto")
    PROPERTIES.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
