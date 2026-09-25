# assets/ — vendored, self-contained inputs

These files let `run.sh` rebuild the demo with **no dataset download and no other
course folder**. They are a small teaching subset, committed on purpose. `data/`
(the build output) is git-ignored and regenerated from here.

## Contents

| Path | What | Source |
|---|---|---|
| `bdd/images/*.jpg` (6) | BDD100K street images | BDD100K (Berkeley DeepDrive) |
| `bdd/bdd_gt_segmask.zip` | Cityscapes-style per-pixel masks for those 6 images (CVAT "Segmentation mask 1.1" export). Source of the Lane/Drivable/Traffic-Light golden GT. | BDD100K semantic-seg labels |
| `gtsdb/images/*.png` (20) | GTSDB traffic-sign images (PPM→PNG, not resized) | GTSDB (German Traffic Sign Detection Benchmark) |
| `gtsdb/gt_subset.txt` (83 lines) | `gt.txt` lines for those 20 images: `img.ppm;x1;y1;x2;y2;classId` | GTSDB ground truth |

## Provenance / license

- **GTSDB** — German Traffic Sign Detection Benchmark, Institut für Neuroinformatik,
  Ruhr-Universität Bochum. Public benchmark, free for research/teaching.
  Dataset: https://benchmark.ini.rub.de/gtsdb_dataset.html ·
  corrected category IDs: https://benchmark.ini.rub.de/gtsdb_news.html
- **BDD100K** — Berkeley DeepDrive, UC Berkeley. Released for
  non-commercial research/education under the BDD100K terms.
  Portal: https://bdd-data.berkeley.edu/ · toolkit: https://github.com/bdd100k/bdd100k

This subset is included **for classroom use only**. It is not the full datasets and
carries no additional rights. Do not redistribute beyond the course; for anything
beyond teaching, obtain the data from the official sources under their terms. Do
**not** add gated datasets (e.g. DTLD) here — see the DTLD note in the top-level
README.

## Regenerating

`assets/` is refreshed only by maintainers — see "Regenerate assets" in
`../README.md`. Students and the build never modify it.
