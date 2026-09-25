#!/usr/bin/env bash
#
# run.sh — one-shot build of the Day-9 road-elements demo on local CVAT.
#
# Self-contained: all inputs are vendored in assets/ (no dataset download, no
# Day-5 sibling needed). Builds 4 tasks, each with a golden ground-truth job.
#
#   ./run.sh                 # build all 4 tasks from assets/
#   ./run.sh --recreate      # delete existing Day9 tasks first, then rebuild
#   ./run.sh --only sign     # build just one {lane,drivable,light,sign}
#
# Maintainers who want to re-pick the GTSDB subset from the full 1.66GB archive:
#   see "Regenerate assets" in README.md (download + `prepare_gtsdb.py --regen`).
#
# Prereqs:
#   - local CVAT running (see README "Prerequisites") with an admin account
#   - Python env with requirements.txt installed
#   - CVAT_URL / CVAT_ADMIN_USER / CVAT_ADMIN_PASSWORD in .env (this folder) or ../cvat/.env

set -euo pipefail
cd "$(dirname "$0")"

PY="${PY:-$HOME/miniconda3/envs/ai-lab/bin/python}"
[ -x "$PY" ] || { echo "python not found at $PY (set PY=/path/to/python)"; exit 1; }
[ -d assets ] || { echo "assets/ missing — this repo is not self-contained without it"; exit 1; }

echo ">> preparing Traffic-Sign (GTSDB) assets + golden GT (from assets/) ..."
"$PY" scripts/prepare_gtsdb.py
echo ">> staging BDD media (lane / drivable / traffic-light) ..."
"$PY" scripts/prepare_bdd.py
echo ">> building BDD golden GT (curb polylines / road polygons / light boxes + obstacle-hole) ..."
"$PY" scripts/prepare_bdd_gt.py
echo ">> creating CVAT tasks + a golden ground-truth job for each ..."
"$PY" scripts/setup_cvat.py "$@"

echo ">> ALL DONE. Open the task URLs printed above in your browser."
