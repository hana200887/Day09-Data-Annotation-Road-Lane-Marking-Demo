# AGENTS.md — runbook for an AI agent

Deterministic steps to recreate the Day-9 road-elements labeling tasks on a local
CVAT from this self-contained repo. Follow in order; verify at each gate.

## Goal

Create 4 CVAT tasks, each with a golden ground-truth (GT) job:

| Task name | Geometry | Frames | GT job shapes (expected) |
|---|---|---|---|
| `Day9 - Lane Marking (BDD)` | polyline | 6 | 12 polyline |
| `Day9 - Drivable Area (BDD)` | polygon + mask | 7 | 9 polygon + 1 mask |
| `Day9 - Traffic Light (BDD)` | rectangle | 6 | 20 rectangle |
| `Day9 - Traffic Sign (GTSDB)` | rectangle | 20 | 83 rectangle |

All inputs are vendored in `assets/`. Do **not** download datasets; do **not**
depend on any sibling course folder. `data/` and `labels/` are build outputs.

## Preconditions (verify before building)

1. **Working dir** = this folder (`day9-road-elements-demo/`).
2. **assets/ present**: `test -d assets/bdd/images && test -f assets/gtsdb/gt_subset.txt`.
3. **Python 3.10+ with deps**:
   ```bash
   PY="${PY:-$(command -v python)}"
   "$PY" -m pip install -r requirements.txt
   "$PY" -c "import cv2, pycocotools, PIL, numpy, dotenv, cvat_sdk; print('deps ok')"
   ```
4. **Local CVAT reachable** at `CVAT_URL` (default http://localhost:8080):
   ```bash
   curl -s -o /dev/null -w '%{http_code}\n' http://localhost:8080/api/server/about   # expect 200
   ```
   If not 200, start CVAT (course machine: `cd ../cvat && ./start-cvat.sh up`; or
   official install per README Prerequisites) and create an admin superuser.
5. **Credentials** in `./.env` or `../cvat/.env`:
   `CVAT_URL`, `CVAT_ADMIN_USER`, `CVAT_ADMIN_PASSWORD`. If missing, `cp .env.example .env`
   and fill it. `setup_cvat.py` exits with `CVAT_ADMIN_PASSWORD missing` otherwise.

## Build

```bash
./run.sh --recreate            # idempotent: deletes any existing Day9 tasks first
# non-default interpreter: PY=/path/to/python ./run.sh --recreate
```

Expected: four `=== Day9 - ... ===` blocks, each printing `task #<id> created`,
`ground-truth job #<id> created`, and `GT import done`, then a `DONE. Open these in
CVAT:` list of task URLs. **Read those printed ids — they increase on every
`--recreate`. Never hard-code an id.**

## Verify (required gate)

```bash
"$PY" - <<'PY'
import sys; sys.path.insert(0,"scripts")
from collections import Counter
from cvat_sdk import make_client
from _common import cvat_conn, load_env
load_env(); url,u,pw=cvat_conn()
want={"Day9 - Lane Marking (BDD)":("polyline",12),
      "Day9 - Drivable Area (BDD)":("mixed",10),
      "Day9 - Traffic Light (BDD)":("rectangle",20),
      "Day9 - Traffic Sign (GTSDB)":("rectangle",83)}
ok=True
with make_client(host=url,credentials=(u,pw)) as c:
    tasks,_=c.api_client.tasks_api.list(search="Day9",page_size=100)
    for t in tasks.results:
        if t.name not in want: continue
        gt=[j for j in c.api_client.jobs_api.list(task_id=t.id,page_size=100)[0].results
            if str(getattr(j.type,'value',j.type))=="ground_truth"]
        if not gt: print("NO GT JOB:",t.name); ok=False; continue
        a=c.api_client.jobs_api.retrieve_annotations(gt[0].id)[0]
        n=len(a.shapes); exp=want[t.name][1]
        types=dict(Counter(str(getattr(s.type,'value',s.type)) for s in a.shapes))
        flag="OK" if n==exp else "MISMATCH"
        if n!=exp: ok=False
        print(f"{flag} {t.name}: {n} shapes (expect {exp}) {types}  task#{t.id} gt#{gt[0].id}")
print("ALL GOOD" if ok else "CHECK FAILED")
PY
```

Pass = every row `OK` and final `ALL GOOD`. Drivable must show `{'polygon':9,'mask':1}`
— the single `mask` is the obstacle-on-road golden (a road region with a hole).

Optional deeper check — the obstacle hole is real:
```bash
"$PY" - <<'PY'
import json,numpy as np
from pycocotools import mask as M
d=json.load(open("data/bdd/gt/drivable.json"))
a=[x for x in d["annotations"] if isinstance(x["segmentation"],dict)][0]
m=M.decode(a["segmentation"])
assert m[553,640]==0 and m[650,300]==1, "obstacle hole missing"
print("obstacle-hole OK")
PY
```

## Idempotency & partial builds

- `./run.sh --recreate` is safe to re-run; it deletes the 4 Day9 tasks by name, then
  rebuilds. Without `--recreate`, duplicate tasks of the same name may accumulate.
- One task only: `./run.sh --only sign` (or `lane` / `drivable` / `light`).
- Prepare steps write to `data/`; delete `data/` to force a clean rebuild from `assets/`.

## Troubleshooting

| Symptom | Cause → fix |
|---|---|
| `CVAT_ADMIN_PASSWORD missing` | No creds → create `./.env` from `.env.example`. |
| `certificate verify failed` | Use `CVAT_URL=http://localhost:8080` (http, not https). |
| HTTP != 200 on `/api/server/about` | CVAT not up → start it, wait for the server container. |
| `vendored GTSDB subset not found` | `assets/gtsdb/` was removed → restore it, or `--regen` after downloading the archive (README "Regenerate assets"). |
| Drivable import rejects the mask | `drivable_area` label must be type `any` (set in `_common.py:drivable_labels`); rebuild with `--recreate`. |
| `ModuleNotFoundError: cv2`/`pycocotools` | `pip install -r requirements.txt` into the interpreter you pass as `PY`. |

## Do NOT

- Do not commit `data/` or `labels/` (git-ignored build output).
- Do not add gated datasets (DTLD) or full datasets to `assets/`.
- Do not hard-code task/job ids in scripts or docs — always read them at runtime.
