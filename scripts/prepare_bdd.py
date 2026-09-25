"""Prepare the BDD100K street images used media-only by Tasks 1-3.

Lane / Drivable / Traffic-Light tasks upload media only (handbook §5.1 method A,
side-by-side): students draw, then compare against the BDD viewer / FiftyOne.
No GT is imported for these — BDD poly2d/segmentation must not be naively
converted to COCO (handbook §1.2 caution + §5.1 recommendation).

Reuses the 6 Day-5 BDD picks. Copies them in if absent, writes a manifest.
"""
import csv
import shutil

from _common import ASSETS, BDD_PICKS, DATA

BDD = DATA / "bdd"
IMG_DIR = BDD / "images"
# Prefer the vendored assets (self-contained); fall back to the Day-5 demo if a
# maintainer is regenerating from the original download.
ASSET_BDD = ASSETS / "bdd" / "images"
DAY5_BDD = DATA.parent.parent / "day5-segmentation-demo" / "data" / "bdd100k" / "images"


def main() -> None:
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    missing = []
    for stem in BDD_PICKS:
        dst = IMG_DIR / f"{stem}.jpg"
        if dst.exists() and dst.stat().st_size > 0:
            continue
        src = ASSET_BDD / f"{stem}.jpg"
        if not src.exists():
            src = DAY5_BDD / f"{stem}.jpg"
        if src.exists():
            shutil.copy2(src, dst)
        else:
            missing.append(stem)
    if missing:
        raise SystemExit(
            "BDD images not found: " + ", ".join(missing) +
            f"\nExpected under {ASSET_BDD} (vendored) or {DAY5_BDD} (Day-5). "
            "Restore assets/ or drop the .jpg files into data/bdd/images/ manually.")

    with open(BDD / "manifest.csv", "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["file_name", "teaches"])
        for stem, why in BDD_PICKS.items():
            wr.writerow([f"{stem}.jpg", why])
    print(f"BDD media ready: {len(BDD_PICKS)} images in {IMG_DIR}")
    print(f"wrote {BDD / 'manifest.csv'}")


if __name__ == "__main__":
    main()
