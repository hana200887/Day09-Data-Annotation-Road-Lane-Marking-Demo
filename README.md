# Day 9 — Road Elements Demo (CVAT, local)

A ready-to-run demo for the **Day 9 "Road Elements"** lecture + practice, built
from the handbook `road-elements-labeling-guidelines-cvat-practice.pdf`.

Four tasks on your local CVAT — one per road element — each with the geometry and
label schema the handbook prescribes, and **each with a golden ground-truth job**
so student work is scored by **IoU + label** in CVAT's quality report. Traffic
Sign GT is the GTSDB benchmark CSV; Lane / Drivable / Traffic-Light GT is derived
from the real BDD100K per-pixel labels (the Day-5 seg masks).

Everything is reproducible by a human or an AI agent from `run.sh`.

---

## What this builds

| Task | CVAT name | Geometry | Data | Golden GT | Teaches |
|---|---|---|---|---|---|
| **1. Lane Marking** | `Day9 - Lane Marking (BDD)` | **Polyline** | 6 BDD100K street images | road-curb polylines (12) | laneTypes/style/direction/visibility, endpoint/occlusion, curb as its own category |
| **2. Drivable Area** | `Day9 - Drivable Area (BDD)` | **Polygon / Mask** | 6 BDD + 1 obstacle frame | road polygons (9) + **obstacle-hole mask (1)** | functional-area-not-color, direct vs alternative, **holes → mask workflow** |
| **3. Traffic Light** | `Day9 - Traffic Light (BDD)` | **Rectangle** | same 6 BDD images | traffic-light boxes (20) | tight box on signal head not pole; state + relevance (DTLD upgrade) |
| **4. Traffic Sign** | `Day9 - Traffic Sign (GTSDB)` | **Rectangle** | 20 GTSDB images | GTSDB boxes (83) | class hierarchy (family), small/far signs, readable/uncertain |

**Golden-GT sources + honest scope.** GTSDB ships an authoritative `gt.txt`
(filename;ROI;classId) → clean COCO 1.0 boxes. Lane / Drivable / Traffic-Light GT
is **derived from the real BDD100K semantic masks** (`bdd_gt_segmask.zip`):

- **Lane** = the road↔sidewalk **curb** only (a real BDD lane category). BDD
  semantic seg has no painted-lane class, so white/yellow lane lines stay a
  **side-by-side** exercise (compare against the BDD lane viewer / FiftyOne).
- **Drivable** = all road pixels as `areaType=direct`. The direct-vs-alternative
  split is not recoverable from the mask alone — treat alternative regions
  side-by-side. Plus one **synthetic obstacle-on-road frame** whose golden is a
  **mask with a hole** (road minus obstacle) — the handbook §2.1/§2.3 edge case.
- **Traffic Light** = boxes from the traffic-light class; `state`/`relevance` are
  set to `unknown` in the golden (not recoverable from the mask). DTLD is the real
  source but **gated** (Ulm registration, no re-host) — see the upgrade path below.

Because the geometry is derived, treat these as **teaching-grade** golden GT (good
enough to score against and discuss), not the dataset's authoritative labels.

Handbook principle (§ Nguyên tắc quan trọng): dataset-native rules and
"classroom conventions" are kept distinct. Native = GTSDB families, BDD lane /
drivable classes. Classroom-only = `visibility`, `readable`, `needs_review`.

---

## Prerequisites

This repo is **self-contained**: every input (6 BDD images + their masks, 20 GTSDB
images + ground truth) is vendored under `assets/`. No dataset download, no Kaggle
token, and no other course folder is required. You only need local CVAT + Python.

**1. Python env + deps** (any Python 3.10+; conda `ai-lab` used on the course machine):
```bash
python -m venv .venv && source .venv/bin/activate      # or: conda create -n ai-lab python=3.11
pip install -r requirements.txt
```

**2. Local CVAT running.** Two options:

- *Course machine* — the sibling `cvat/` checkout has a helper:
  ```bash
  cd ../cvat && ./start-cvat.sh up && ./start-cvat.sh superuser   # follow prompts for admin
  ```
- *Your own machine* — install CVAT from the official project (once):
  ```bash
  git clone https://github.com/cvat-ai/cvat && cd cvat
  docker compose up -d
  docker exec -it cvat_server bash -ic 'python3 ~/manage.py createsuperuser'   # make an admin
  ```
  CVAT then serves at http://localhost:8080. Full guide: https://docs.cvat.ai/docs/administration/basics/installation/

**3. Credentials.** Copy `.env.example` → `.env` (in this folder) and set your admin
login:
```bash
cp .env.example .env      # then edit CVAT_ADMIN_USER / CVAT_ADMIN_PASSWORD
```
(The scripts also read `../cvat/.env` if present; a local `.env` here overrides it.)

---

## Build it (one command)

```bash
./run.sh                 # build all 4 tasks + golden GT from assets/ (seconds)
./run.sh --recreate      # delete existing Day9 tasks and rebuild
./run.sh --only sign     # build just one {lane,drivable,light,sign}
```

If your Python is not the course default, pass it:
`PY=$(which python) ./run.sh`.

`run.sh` runs four re-runnable steps, all reading `assets/` and writing build
outputs to `data/` (git-ignored):

1. `scripts/prepare_gtsdb.py` — copy the 20 vendored GTSDB images, build golden GT
   (COCO 1.0, families) from `assets/gtsdb/gt_subset.txt`
2. `scripts/prepare_bdd.py` — stage the 6 BDD images
3. `scripts/prepare_bdd_gt.py` — derive lane/drivable/light golden GT from the BDD
   masks + generate the obstacle-on-road frame
4. `scripts/setup_cvat.py` — create the 4 tasks; add a GT job (all frames) + import
   golden GT for **every** task

**AI agents:** follow [AGENTS.md](AGENTS.md) — a deterministic, verifiable runbook.

---

## Label schemas (from the handbook)

**Task 1 · lane_marking (polyline)** — attributes
`laneTypes` {crosswalk, double other/white/yellow, road curb, single other/white/yellow},
`laneStyle` {solid, dashed}, `laneDirection` {parallel, vertical},
`visibility` {visible, partially_occluded, faded, truncated}, `needs_review`.
Draw rule (§1.3): one visible marking/road-edge segment; add points only where
curvature changes; don't bridge occluders unless the SOP allows; crosswalk/curb
are their own categories — don't collapse everything to "lane line".

**Task 2 · drivable_area (polygon)** — attribute `areaType` {direct, alternative},
`needs_review`. Rule (§2.3): functional area, not asphalt colour; separate direct
vs alternative regions; log intersection/merge decisions; multiple polygons for
disconnected regions.

**Task 3 · traffic_light (rectangle)** — attributes `state` {red, yellow, green,
off, red_yellow, unknown} (mutable), `relevance` {relevant, not_relevant, unknown}
(mutable), `pictogram`, `occluded`. Rule (§3.3): tight box on the signal head, not
the pole/gantry; relevance follows the ego's planned route; flag `unknown` instead
of guessing.

**Task 4 · traffic_sign (rectangle, one label per family)** — labels
{prohibitory, mandatory, danger, other}; attributes `readable` {yes, no,
uncertain}, `sign_class` (text, exact GTSDB class when readable), `occluded`,
`truncated`, `relevant_to_ego`. Rule (§4.3): tight box on the sign face, not the
pole; two passes (geometry, then family/class); keep `other`/`uncertain` for tiny
signs instead of zoom-guessing.

Family map (GTSDB corrected competition IDs): prohibitory =
[0,1,2,3,4,5,7,8,9,10,15,16]; mandatory = [33,34,35,36,37,38,39,40]; danger =
[11,18,19,20,21,22,23,24,25,26,27,28,29,30,31]; everything else = other.

---

## The golden-GT quality loop (all 4 tasks)

Same payoff as the Day-5 demo, now for every road element.

1. A student annotates the **annotation job** of any Day9 task and saves.
2. Trigger the quality report (task **Actions → Quality → refresh**, or the API below).
3. CVAT scores each student shape vs the golden GT: **per-object IoU**, plus
   *Extra / Missing annotation* and *Mismatching label*. Polylines are scored with a
   tolerance/envelope, boxes/polygons/masks with IoU.

```bash
~/miniconda3/envs/ai-lab/bin/python - <<'PY'
import sys; sys.path.insert(0, "scripts")
from cvat_sdk import make_client
from _common import cvat_conn, load_env
load_env(); url,u,pw=cvat_conn()
with make_client(host=url, credentials=(u,pw)) as c:
    tasks,_ = c.api_client.tasks_api.list(search="Day9 - Traffic Sign", page_size=100)
    tid = tasks.results[0].id
    rq = c.api_client.quality_api.create_report(quality_report_create_request={"task_id":tid})
    print("report queued for task", tid, ":", rq)
PY
```

Suggested IoU threshold: **0.5** for small signs (GTSDB signs are 16–128 px; a few
pixels of slop tanks IoU on a 16 px sign — that's the §4 "small/far" lesson made
concrete), and review **recall** (missed small signs) before class-ID accuracy.

For the parts the derived golden does **not** cover (painted lane lines, direct-vs-
alternative, real light state): open the same image in the BDD viewer or FiftyOne
(`fiftyone.utils.huggingface.load_from_hub("dgural/bdd100k")`) and log ≥1
disagreement in a decision log rather than copying the GT.

**Obstacle-on-road drivable frame** (`zz_obstacle_on_road.png`, last frame of the
Drivable task): the golden is a **mask with a hole** cut around the crate. Students
must reproduce it with the **brush/mask** tool (polygon can't hold a hole — §2.1);
a polygon that swallows the obstacle, or a self-intersecting "keyhole", scores low
against the golden mask. This is the one frame to demo the mask workflow on.

---

## Frame map

**Tasks 1–3 — BDD (6 frames, `data/bdd/manifest.csv`):** each image was picked for
a road-element edge case — crosswalk + poles + light, strong road/sidewalk curb,
small overhead sign, wide drivable road, mixed occlusion.

**Task 4 — GTSDB (20 frames, `data/gtsdb/manifest.csv`):** chosen deterministically
from `gt.txt` to favour multi-sign scenes and small signs, with every family
present. The manifest lists per-image sign count, families, and exact GTSDB class
names for reference.

---

## DTLD upgrade path (real Traffic-Light GT)

DTLD (DriveU Traffic Light Dataset) is the handbook's real source for Task 3 but is
**gated**: register at Ulm University, and do **not** re-host the raw data in a class
repo. To upgrade Task 3 from the BDD stand-in to real DTLD GT:

1. Download + accept DTLD terms; use the `dtld_parsing` repo to read JSON v2.
2. Take one approach sequence (~20–30 consecutive frames, 2–4 heads, one state
   transition). Convert TIFF→PNG **without resizing** (bbox stays pixel-exact).
3. Convert the DTLD boxes to COCO 1.0 (label `traffic_light`, keep state/relevance
   as attributes), then extend `setup_cvat.py` to import it as a GT job — the same
   pattern as the Traffic-Sign task.

Keep DTLD media/GT out of git (`data/` is git-ignored).

---

## File map

```
day9-road-elements-demo/
  README.md               this playbook
  AGENTS.md               deterministic runbook for an AI agent
  run.sh                  one-shot build (reads assets/, writes data/)
  requirements.txt        python deps
  .env.example            copy to ./.env and set your CVAT admin login
  assets/                 COMMITTED, self-contained inputs (see assets/README.md)
    README.md             provenance + license of the vendored data
    bdd/images/*.jpg      6 BDD street images
    bdd/bdd_gt_segmask.zip real BDD per-pixel masks (source of lane/drivable/light GT)
    gtsdb/images/*.png    20 GTSDB images
    gtsdb/gt_subset.txt   GTSDB gt.txt lines for those 20 images
  scripts/
    _common.py            schemas (labels+attributes), GTSDB families, BDD picks, env/conn
    prepare_gtsdb.py      build GTSDB golden GT from assets (--regen re-picks from full archive)
    prepare_bdd.py        stage the 6 BDD images + manifest
    prepare_bdd_gt.py     derive lane/drivable/light golden GT from BDD masks + obstacle frame
    setup_cvat.py         create the 4 tasks + a golden GT job for each
  data/                   (git-ignored) build outputs — regenerated by run.sh
  labels/                 (git-ignored) drop CVAT exports here for offline scoring
```

## Rebuild on another machine

```bash
# 1. local CVAT + admin  (see Prerequisites for the official-install option)
# 2. deps + creds
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env       # set CVAT_ADMIN_USER / CVAT_ADMIN_PASSWORD
# 3. build
./run.sh --recreate
```

The `assets/` subset is locked, so a rebuild produces the identical demo. Task/job
**ids increase on every `--recreate`** — always read the URLs printed at the end (or
`http://localhost:8080/tasks`) rather than hard-coding an id.

## Regenerate assets (maintainers only)

To re-pick the GTSDB subset from the full benchmark (not needed for teaching):

```bash
mkdir -p data/gtsdb
curl -L --fail -o data/gtsdb/FullIJCNN2013.zip \
  "https://sid.erda.dk/public/archives/ff17dc924eba88d5d01a807357d6614c/FullIJCNN2013.zip"   # 1.66 GB
python scripts/prepare_gtsdb.py --regen      # re-picks 20 images deterministically
```

The BDD masks come from the Day-5 demo's `prepare_bdd.py` (Kaggle). Both paths only
refresh `assets/`; students never run them.
