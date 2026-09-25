"""Build golden ground truth for the BDD tasks (Lane / Drivable / Traffic Light).

Source = the Day-5 BDD segmentation masks (real Cityscapes-style per-pixel labels
for the same 6 images). We derive:

  Lane        road-edge (road curb) polylines  -> data/bdd/gt/lane.xml   (CVAT 1.1)
  Drivable    road-region polygons             -> data/bdd/gt/drivable.json (COCO 1.0)
  Traffic Lt  boxes from the traffic-light class-> data/bdd/gt/traffic_light.json (COCO 1.0)

Plus one SYNTHETIC drivable frame with an obstacle sitting on the road; its golden
is a MASK with a hole (road minus obstacle) — the handbook §2.1/§2.3 edge case
"holes -> mask workflow, not a self-intersecting polygon".

Honest scope: BDD semantic seg has no painted-lane class, so Lane golden is the
road/sidewalk *curb* only (a real BDD lane category); painted white/yellow lines
stay a side-by-side exercise. Drivable golden = all road pixels as areaType=direct
(direct-vs-alternative split is not recoverable from the mask alone).
"""
import io
import json
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import cv2
import numpy as np
from PIL import Image
from pycocotools import mask as mask_utils

from _common import ASSETS, BDD_PICKS, DATA

BDD = DATA / "bdd"
IMG_DIR = BDD / "images"
GT_DIR = BDD / "gt"
# Real BDD per-pixel masks: vendored in assets/, else the Day-5 demo (maintainer regen).
ASSET_SEGZIP = ASSETS / "bdd" / "bdd_gt_segmask.zip"
DAY5_SEGZIP = DATA.parent.parent / "day5-segmentation-demo" / "data" / "bdd100k" / "bdd_gt_segmask.zip"
SEGZIP = ASSET_SEGZIP if ASSET_SEGZIP.exists() else DAY5_SEGZIP

ROAD = (128, 64, 128)
SIDEWALK = (244, 35, 232)
TL = (250, 170, 30)

OBSTACLE_IMG = "zz_obstacle_on_road.png"   # sorts last -> highest frame index


# ---- geometry helpers --------------------------------------------------------

def _mask(rgb, color):
    return np.all(rgb == color, axis=-1).astype(np.uint8)


def road_polygons(road):
    """External contours of the road region -> list of flat [x,y,...] polygons."""
    cnts, _ = cv2.findContours(road, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    polys = []
    for c in cnts:
        if cv2.contourArea(c) < 3000:
            continue
        approx = cv2.approxPolyDP(c, epsilon=2.0, closed=True).reshape(-1, 2)
        if len(approx) >= 3:
            polys.append(approx.astype(float))
    return polys


def curb_polylines(road):
    """Left + right road-edge polylines (BDD 'road curb'), top->bottom, simplified."""
    rows = np.where(road.any(axis=1))[0]
    if len(rows) < 40:
        return []
    left, right = [], []
    for y in rows:
        xs = np.where(road[y])[0]
        left.append((int(xs.min()), int(y)))
        right.append((int(xs.max()), int(y)))
    out = []
    for pts in (left, right):
        arr = np.array(pts, dtype=np.int32).reshape(-1, 1, 2)
        simp = cv2.approxPolyDP(arr, epsilon=3.0, closed=False).reshape(-1, 2)
        if len(simp) >= 2:
            out.append(simp.astype(float))
    return out


def tl_boxes(tl):
    n, _, stats, _ = cv2.connectedComponentsWithStats(tl, 8)
    boxes = []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if area >= 40 and w >= 4 and h >= 4:
            boxes.append((int(x), int(y), int(w), int(h)))
    return boxes


# ---- synthetic obstacle-on-road scene ---------------------------------------

def build_obstacle_scene():
    """Return (PIL.Image, road_with_hole_bool). Road trapezoid minus an obstacle box."""
    W, H = 1280, 720
    img = np.zeros((H, W, 3), np.uint8)
    img[:, :] = (135, 206, 235)                 # sky
    img[int(H * 0.42):, :] = (150, 150, 150)    # ground/sidewalk band
    road_poly = np.array([[520, 300], [760, 300], [1120, 720], [160, 720]], np.int32)
    road = np.zeros((H, W), np.uint8)
    cv2.fillPoly(road, [road_poly], 1)
    img[road.astype(bool)] = (95, 95, 95)       # asphalt
    # dashed centre line (visual only; not part of the golden)
    for y in range(320, 720, 70):
        cv2.line(img, (640, y), (640, y + 35), (230, 220, 80), 4)
    # obstacle: an orange crate sitting on the road
    ox, oy, ow, oh = 578, 505, 124, 96
    obst = np.zeros((H, W), np.uint8)
    cv2.rectangle(obst, (ox, oy), (ox + ow, oy + oh), 1, -1)
    cv2.rectangle(img, (ox, oy), (ox + ow, oy + oh), (30, 90, 200), -1)
    cv2.rectangle(img, (ox, oy), (ox + ow, oy + oh), (10, 40, 90), 3)
    cv2.line(img, (ox, oy), (ox + ow, oy + oh), (10, 40, 90), 2)
    cv2.line(img, (ox + ow, oy), (ox, oy + oh), (10, 40, 90), 2)
    road_hole = (road.astype(bool) & ~obst.astype(bool))
    return Image.fromarray(img), road_hole


# ---- COCO / CVAT-XML writers -------------------------------------------------

def coco_polygon_ann(ann_id, image_id, cat_id, poly, attrs):
    xs, ys = poly[:, 0], poly[:, 1]
    x, y = float(xs.min()), float(ys.min())
    w, h = float(xs.max() - x), float(ys.max() - y)
    return {
        "id": ann_id, "image_id": image_id, "category_id": cat_id,
        "segmentation": [poly.reshape(-1).tolist()],
        "bbox": [x, y, w, h], "area": w * h, "iscrowd": 0, "attributes": attrs,
    }


def coco_rle_ann(ann_id, image_id, cat_id, mask_bool, attrs):
    rle = mask_utils.encode(np.asfortranarray(mask_bool.astype(np.uint8)))
    rle["counts"] = rle["counts"].decode("ascii")
    x, y, w, h = (float(v) for v in mask_utils.toBbox(rle).tolist())
    return {
        "id": ann_id, "image_id": image_id, "category_id": cat_id,
        "segmentation": rle, "bbox": [x, y, w, h],
        "area": float(mask_utils.area(mask_utils.encode(np.asfortranarray(mask_bool.astype(np.uint8))))),
        "iscrowd": 0, "attributes": attrs,
    }


def write_cvat_polylines(path, frames):
    """frames: list of (frame_id, name, w, h, [ (points_ndarray, attrs_dict) ])."""
    lines = ['<?xml version="1.0" encoding="utf-8"?>', "<annotations>", "  <version>1.1</version>"]
    for fid, name, w, h, shapes in frames:
        lines.append(f'  <image id="{fid}" name="{escape(name)}" width="{w}" height="{h}">')
        for pts, attrs in shapes:
            pts_s = ";".join(f"{x:.2f},{y:.2f}" for x, y in pts)
            lines.append(f'    <polyline label="lane_marking" source="manual" '
                         f'occluded="0" points="{pts_s}" z_order="0">')
            for k, v in attrs.items():
                lines.append(f'      <attribute name="{k}">{escape(str(v))}</attribute>')
            lines.append("    </polyline>")
        lines.append("  </image>")
    lines.append("</annotations>")
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    if not SEGZIP.exists():
        raise SystemExit(f"missing {SEGZIP}; build the Day-5 BDD assets first.")
    GT_DIR.mkdir(parents=True, exist_ok=True)
    IMG_DIR.mkdir(parents=True, exist_ok=True)

    z = zipfile.ZipFile(SEGZIP)
    stems = sorted(BDD_PICKS)                     # sorted -> frame order in CVAT task
    frame_id = {s: i for i, s in enumerate(stems)}

    lane_frames = []
    driv = {"info": {"description": "Day9 drivable golden (BDD road region + obstacle-hole sample)"},
            "licenses": [], "images": [], "annotations": [],
            "categories": [{"id": 1, "name": "drivable_area", "supercategory": "road"}]}
    light = {"info": {"description": "Day9 traffic-light golden (BDD traffic-light boxes)"},
             "licenses": [], "images": [], "annotations": [],
             "categories": [{"id": 1, "name": "traffic_light", "supercategory": "road"}]}
    d_aid = l_aid = 1

    for stem in stems:
        rgb = np.array(Image.open(io.BytesIO(z.read(f"SegmentationClass/{stem}.png"))).convert("RGB"))
        h, w = rgb.shape[:2]
        road = _mask(rgb, ROAD)
        name_jpg = f"{stem}.jpg"
        fid = frame_id[stem]

        # lane: curb polylines
        shapes = [(p, {"laneTypes": "road curb", "laneStyle": "solid",
                       "laneDirection": "parallel", "visibility": "visible",
                       "needs_review": "false"}) for p in curb_polylines(road)]
        lane_frames.append((fid, name_jpg, w, h, shapes))

        # drivable: road polygons
        driv["images"].append({"id": fid + 1, "file_name": name_jpg, "width": w, "height": h})
        for poly in road_polygons(road):
            driv["annotations"].append(
                coco_polygon_ann(d_aid, fid + 1, 1, poly, {"areaType": "direct", "needs_review": "false"}))
            d_aid += 1

        # traffic light: boxes
        light["images"].append({"id": fid + 1, "file_name": name_jpg, "width": w, "height": h})
        for (x, y, bw, bh) in tl_boxes(_mask(rgb, TL)):
            light["annotations"].append({
                "id": l_aid, "image_id": fid + 1, "category_id": 1,
                "bbox": [x, y, bw, bh], "area": bw * bh, "iscrowd": 0, "segmentation": [],
                "attributes": {"state": "unknown", "relevance": "unknown"}})
            l_aid += 1

    # synthetic obstacle-on-road drivable frame (golden = road minus obstacle, as RLE mask)
    scene, road_hole = build_obstacle_scene()
    scene.save(IMG_DIR / OBSTACLE_IMG)
    oh, ow = road_hole.shape
    ofid = len(stems)                             # sorts last
    driv["images"].append({"id": ofid + 1, "file_name": OBSTACLE_IMG, "width": ow, "height": oh})
    driv["annotations"].append(
        coco_rle_ann(d_aid, ofid + 1, 1, road_hole,
                     {"areaType": "direct", "needs_review": "true"}))

    write_cvat_polylines(GT_DIR / "lane.xml", lane_frames)
    json.dump(driv, open(GT_DIR / "drivable.json", "w"))
    json.dump(light, open(GT_DIR / "traffic_light.json", "w"))

    n_lane = sum(len(s) for *_, s in lane_frames)
    print(f"lane.xml         : {n_lane} curb polylines over {len(lane_frames)} frames")
    print(f"drivable.json    : {len(driv['annotations'])} regions over {len(driv['images'])} frames "
          f"(incl. 1 obstacle-hole mask)")
    print(f"traffic_light.json: {len(light['annotations'])} boxes over {len(light['images'])} frames")
    print(f"obstacle image   : {IMG_DIR / OBSTACLE_IMG}")


if __name__ == "__main__":
    main()
