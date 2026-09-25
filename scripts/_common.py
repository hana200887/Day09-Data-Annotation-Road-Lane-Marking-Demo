"""Shared helpers for the Day-9 road-elements demo scripts.

Schemas + curated picks come straight from the Day-9 handbook
(road-elements-labeling-guidelines-cvat-practice.pdf). Two kinds of content are
kept separate, per the handbook's "Nguyên tắc quan trọng":
  - dataset-native rules (GTSDB class ids/families, BDD lane/drivable classes);
  - classroom conventions (readable/visibility/needs_review) added for QC.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

# repo layout: <demo>/scripts/_common.py  ->  DEMO_ROOT = <demo>
DEMO_ROOT = Path(__file__).resolve().parent.parent
DATA = DEMO_ROOT / "data"        # build outputs (git-ignored)
ASSETS = DEMO_ROOT / "assets"    # committed, self-contained inputs (see assets/README.md)

# .env lives in the sibling cvat/ checkout by default (holds CVAT creds).
DEFAULT_ENV = DEMO_ROOT.parent / "cvat" / ".env"


def load_env(env_file: str | None = None) -> None:
    path = Path(env_file) if env_file else DEFAULT_ENV
    if path.exists():
        load_dotenv(path)
    local = DEMO_ROOT / ".env"
    if local.exists():
        load_dotenv(local, override=True)


def cvat_conn() -> tuple[str, str, str]:
    url = os.environ.get("CVAT_URL", "http://localhost:8080")
    user = os.environ.get("CVAT_ADMIN_USER", "admin")
    pw = os.environ.get("CVAT_ADMIN_PASSWORD", "")
    if not pw:
        raise SystemExit("CVAT_ADMIN_PASSWORD missing. Put it in cvat/.env (see .env.example).")
    return url, user, pw


# ==============================================================================
# Task 4 — Traffic Sign (GTSDB)  — the one task with importable golden GT
# ==============================================================================
# GTSDB ships gt.txt: "<img>.ppm;x1;y1;x2;y2;classId" (0..42). Official competition
# family grouping (per the corrected category IDs on the benchmark site, echoed in
# the handbook §4.1). Everything not listed -> "other" (do not guess a family).
GTSDB_FAMILY = {
    "prohibitory": [0, 1, 2, 3, 4, 5, 7, 8, 9, 10, 15, 16],
    "mandatory":   [33, 34, 35, 36, 37, 38, 39, 40],
    "danger":      [11, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31],
}
GTSDB_FAMILIES = ["prohibitory", "mandatory", "danger", "other"]


def gtsdb_family(class_id: int) -> str:
    for fam, ids in GTSDB_FAMILY.items():
        if class_id in ids:
            return fam
    return "other"


# Human-readable GTSDB class names (ReadMe of the archive). Used only to fill the
# per-object `sign_class` reference note in the manifest; not required for import.
GTSDB_CLASS_NAME = {
    0: "speed limit 20", 1: "speed limit 30", 2: "speed limit 50", 3: "speed limit 60",
    4: "speed limit 70", 5: "speed limit 80", 6: "end speed limit 80", 7: "speed limit 100",
    8: "speed limit 120", 9: "no overtaking", 10: "no overtaking (trucks)",
    11: "priority next intersection", 12: "priority road", 13: "give way", 14: "stop",
    15: "no vehicles", 16: "no trucks", 17: "no entry", 18: "danger", 19: "curve left",
    20: "curve right", 21: "double curve", 22: "bumpy road", 23: "slippery road",
    24: "road narrows", 25: "road works", 26: "traffic signals", 27: "pedestrians",
    28: "children crossing", 29: "bicycles crossing", 30: "ice/snow", 31: "wild animals",
    32: "end all limits", 33: "turn right ahead", 34: "turn left ahead", 35: "ahead only",
    36: "go straight or right", 37: "go straight or left", 38: "keep right", 39: "keep left",
    40: "roundabout", 41: "end no overtaking", 42: "end no overtaking (trucks)",
}


# ==============================================================================
# Tasks 1-3 — BDD100K street images reused media-only (side-by-side GT, §5.1-A)
# ==============================================================================
# The handbook recommends side-by-side for lane/drivable (BDD poly2d must not be
# naively converted to COCO), so these tasks upload media only — students draw,
# then compare against the BDD viewer / FiftyOne. The 6 images are the Day-5 BDD
# picks; each already exercises the road-element edge cases below.
BDD_PICKS = {
    "7f15d319-36d724e0": "Crosswalk + cars + people + poles + traffic light — lane/crosswalk mix, drivable at junction.",
    "802fc65c-d32f4149": "Strong road/sidewalk curb + vegetation — 'where the road ends' (drivable boundary + road curb lane).",
    "7d89b471-5b76bdb4": "Cars + overhead traffic sign (small) + building — sign small/far + lane edges.",
    "833d3e64-00000000": "Clear curb + pedestrian + thin poles — road curb lane marking, drivable edge.",
    "82af45bd-00000000": "Wide drivable road + gas station — drivable area (direct vs alternative).",
    "81a3df53-a7cf2d9b": "Road/sidewalk curb + cars + person — mixed occlusion, lane truncation.",
}


# ---- Label schemas (from handbook §1.3, §2.3, §3.3, §4.3) ---------------------

def lane_labels():
    """Task 1 — Lane Marking. Polyline. BDD100K laneTypes/style/direction + QC."""
    return [{
        "name": "lane_marking",
        "type": "polyline",
        "color": "#ffd400",
        "attributes": [
            _select("laneTypes", ["crosswalk", "double other", "double white",
                                  "double yellow", "road curb", "single other",
                                  "single white", "single yellow"]),
            _select("laneStyle", ["solid", "dashed"]),
            _select("laneDirection", ["parallel", "vertical"]),
            _select("visibility", ["visible", "partially_occluded", "faded", "truncated"]),
            _checkbox("needs_review"),
        ],
    }]


def drivable_labels():
    """Task 2 — Drivable Area. Polygon. BDD direct/alternative (background omitted)."""
    return [{
        "name": "drivable_area",
        "type": "any",  # 'any' so the obstacle-hole golden can import as a mask (§2.1)
        "color": "#7cff00",
        "attributes": [
            _select("areaType", ["direct", "alternative"]),
            _checkbox("needs_review"),
        ],
    }]


def traffic_light_labels():
    """Task 3 — Traffic Light. Rectangle. State/relevance (DTLD-style)."""
    return [{
        "name": "traffic_light",
        "type": "rectangle",
        "color": "#00d0ff",
        "attributes": [
            _select("state", ["red", "yellow", "green", "off", "red_yellow", "unknown"],
                    mutable=True),
            _select("relevance", ["relevant", "not_relevant", "unknown"], mutable=True),
            _select("pictogram", ["circle", "arrow_left", "arrow_right", "arrow_straight",
                                  "pedestrian", "bicycle", "unknown"]),
            _checkbox("occluded"),
        ],
    }]


def traffic_sign_labels():
    """Task 4 — Traffic Sign. Rectangle, one label per GTSDB family + QC attrs.

    Family labels (not one label + attribute) so CVAT's COCO 1.0 GT import matches
    by category name and the quality report scores label + IoU. sign_class stays a
    free-text attribute for the exact GTSDB class when readable (handbook §4.1 L2).
    """
    palette = {"prohibitory": "#ff3b30", "mandatory": "#00d0ff",
               "danger": "#ffd400", "other": "#a05aff"}
    attrs = [
        _select("readable", ["yes", "no", "uncertain"]),
        _text("sign_class"),
        _checkbox("occluded"),
        _checkbox("truncated"),
        _checkbox("relevant_to_ego"),
    ]
    return [{"name": fam, "type": "rectangle", "color": palette[fam], "attributes": attrs}
            for fam in GTSDB_FAMILIES]


# ---- CVAT attribute-spec builders --------------------------------------------

def _select(name, values, mutable=False):
    return {"name": name, "mutable": mutable, "input_type": "select",
            "default_value": values[0], "values": values}


def _checkbox(name, mutable=False):
    return {"name": name, "mutable": mutable, "input_type": "checkbox",
            "default_value": "false", "values": ["false", "true"]}


def _text(name, mutable=False):
    return {"name": name, "mutable": mutable, "input_type": "text",
            "default_value": "", "values": [""]}
