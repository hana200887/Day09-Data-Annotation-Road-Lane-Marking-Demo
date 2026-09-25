"""Prepare the Traffic-Sign (GTSDB) demo assets with golden ground truth.

Two paths, same output:

  DEFAULT (students) — build from the vendored subset in assets/gtsdb/
    (20 chosen PNGs + gt_subset.txt). No download; runs in seconds.

  --regen (maintainers) — re-pick 20 images from the full GTSDB archive
    data/gtsdb/FullIJCNN2013.zip (1.66 GB, fetched by run.sh), PPM -> PNG.

Outputs under data/gtsdb/:
  images/<img>.png                 curated subset (PPM/PNG copied, no resize)
  gt/instances_gtsdb.json          golden GT (COCO 1.0), categories = GTSDB families
  manifest.csv                     image -> signs it teaches

GTSDB gt line: "<img>.ppm;x1;y1;x2;y2;classId"  (classId 0..42; left,top,right,bottom).
"""
import argparse
import csv
import io
import json
import zipfile
from pathlib import Path

from PIL import Image

from _common import (ASSETS, DATA, GTSDB_CLASS_NAME, GTSDB_FAMILIES,
                     gtsdb_family)

GT = DATA / "gtsdb"
ZIP = GT / "FullIJCNN2013.zip"
IMG_DIR = GT / "images"
GT_DIR = GT / "gt"
ASSET_GTSDB = ASSETS / "gtsdb"
N_IMAGES = 20
INNER = "FullIJCNN2013"  # top-level folder inside the archive


def parse_lines(text: str) -> dict[str, list[tuple[int, int, int, int, int]]]:
    per_img: dict[str, list] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        img, x1, y1, x2, y2, cid = line.split(";")
        per_img.setdefault(img, []).append(
            (int(x1), int(y1), int(x2), int(y2), int(cid)))
    return per_img


def choose_images(per_img: dict) -> list[str]:
    """Deterministic subset: multi-sign + small-sign coverage, all families present."""
    def min_area(boxes):
        return min((x2 - x1) * (y2 - y1) for x1, y1, x2, y2, _ in boxes)

    ranked = sorted(per_img.items(), key=lambda kv: (-len(kv[1]), min_area(kv[1]), kv[0]))
    chosen, seen = [], set()
    for img, boxes in ranked:
        fams = {gtsdb_family(c) for *_, c in boxes}
        if len(chosen) < N_IMAGES and (fams - seen or len(chosen) < N_IMAGES // 2):
            chosen.append(img)
            seen |= fams
        if len(chosen) >= N_IMAGES:
            break
    for img, _ in ranked:
        if len(chosen) >= N_IMAGES:
            break
        if img not in chosen:
            chosen.append(img)
    return sorted(chosen)


def build(chosen: list[str], per_img: dict, load_rgb) -> None:
    """Write PNGs + COCO golden GT + manifest. load_rgb(img_name) -> PIL.Image RGB."""
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    GT_DIR.mkdir(parents=True, exist_ok=True)

    categories = [{"id": i + 1, "name": fam, "supercategory": "traffic_sign"}
                  for i, fam in enumerate(GTSDB_FAMILIES)]
    cat_id = {c["name"]: c["id"] for c in categories}

    images, annotations = [], []
    ann_id = 1
    for idx, img in enumerate(chosen, start=1):
        stem = Path(img).stem
        png_name = f"{stem}.png"
        im = load_rgb(img)
        im.save(IMG_DIR / png_name)
        w, h = im.size
        images.append({"id": idx, "file_name": png_name, "width": w, "height": h})
        for x1, y1, x2, y2, cid in per_img[img]:
            bw, bh = x2 - x1, y2 - y1
            annotations.append({
                "id": ann_id, "image_id": idx, "category_id": cat_id[gtsdb_family(cid)],
                "bbox": [x1, y1, bw, bh], "area": bw * bh, "iscrowd": 0, "segmentation": [],
            })
            ann_id += 1

    gt = {
        "info": {"description": "Day9 road-elements demo — GTSDB traffic-sign subset (families)"},
        "licenses": [], "images": images,
        "annotations": annotations, "categories": categories,
    }
    json.dump(gt, open(GT_DIR / "instances_gtsdb.json", "w"))
    print(f"wrote {GT_DIR / 'instances_gtsdb.json'}  ({len(images)} images, "
          f"{len(annotations)} signs, {len(categories)} families)")

    with open(GT / "manifest.csv", "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["file_name", "n_signs", "families", "gtsdb_classes"])
        for img in chosen:
            boxes = per_img[img]
            fams = sorted({gtsdb_family(c) for *_, c in boxes})
            names = "; ".join(sorted({GTSDB_CLASS_NAME.get(c, str(c)) for *_, c in boxes}))
            wr.writerow([f"{Path(img).stem}.png", len(boxes), "; ".join(fams), names])
    print(f"wrote {GT / 'manifest.csv'}")


def from_assets() -> None:
    sub = ASSET_GTSDB / "gt_subset.txt"
    imgdir = ASSET_GTSDB / "images"
    if not (sub.exists() and imgdir.exists()):
        raise SystemExit(f"vendored GTSDB subset not found under {ASSET_GTSDB}; "
                         "restore assets/ or run with --regen after run.sh downloads the archive.")
    per_img = parse_lines(sub.read_text())
    chosen = sorted(per_img)               # subset is already the locked 20
    print(f"building from vendored assets: {len(chosen)} GTSDB images")

    def load(img):
        p = imgdir / f"{Path(img).stem}.png"
        if not p.exists():                 # tolerate .ppm in assets too
            p = imgdir / img
        return Image.open(p).convert("RGB")
    build(chosen, per_img, load)


def from_archive() -> None:
    if not ZIP.exists():
        raise SystemExit(f"missing {ZIP}; run.sh downloads it, or drop it there, then --regen.")
    with zipfile.ZipFile(ZIP) as zf:
        per_img = parse_lines(zf.read(f"{INNER}/gt.txt").decode("utf-8", "replace"))
        chosen = choose_images(per_img)
        print(f"re-picking from archive: {len(chosen)} of {len(per_img)} annotated images")

        def load(img):
            with zf.open(f"{INNER}/{img}") as fh:
                return Image.open(io.BytesIO(fh.read())).convert("RGB")
        build(chosen, per_img, load)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--regen", action="store_true",
                    help="re-pick 20 images from the full GTSDB archive instead of the vendored subset")
    args = ap.parse_args()
    if args.regen:
        from_archive()
    else:
        from_assets()


if __name__ == "__main__":
    main()
