"""Create the Day-9 road-elements demo tasks on local CVAT.

Task 1  "Day9 - Lane Marking (BDD)"     polyline,  media-only (side-by-side GT)
Task 2  "Day9 - Drivable Area (BDD)"    polygon,   media-only (side-by-side GT)
Task 3  "Day9 - Traffic Light (BDD)"    rectangle, media-only (DTLD upgrade path)
Task 4  "Day9 - Traffic Sign (GTSDB)"   rectangle, + golden GT job (COCO 1.0, IoU)

Only Task 4 gets a Ground Truth job: GTSDB ships an authoritative CSV, so student
boxes can be scored per-object IoU + family label against the golden GT. Tasks 1-3
follow the handbook's side-by-side recommendation (no naive BDD->COCO conversion).

Run AFTER prepare_gtsdb.py and prepare_bdd.py. Pass --recreate to delete existing
demo tasks first; --only {lane,drivable,light,sign} to build one.
"""
import argparse
import time

from cvat_sdk import make_client
from cvat_sdk.api_client import models
from cvat_sdk.core.proxies.tasks import ResourceType

from _common import (DATA, cvat_conn, drivable_labels, lane_labels, load_env,
                     traffic_light_labels, traffic_sign_labels)

BDD = DATA / "bdd"
GTSDB = DATA / "gtsdb"

LANE_TASK = "Day9 - Lane Marking (BDD)"
DRIVABLE_TASK = "Day9 - Drivable Area (BDD)"
LIGHT_TASK = "Day9 - Traffic Light (BDD)"
SIGN_TASK = "Day9 - Traffic Sign (GTSDB)"


def delete_task_by_name(client, name):
    tasks, _ = client.api_client.tasks_api.list(search=name, page_size=100)
    for t in tasks.results:
        if t.name == name:
            print(f"  deleting existing task #{t.id} '{t.name}'")
            client.api_client.tasks_api.destroy(t.id)


def wait_task_ready(client, task_id, timeout=300):
    for _ in range(timeout):
        t = client.tasks.retrieve(task_id)
        if getattr(t, "size", 0):
            return t
        time.sleep(1)
    raise TimeoutError(f"task {task_id} never became ready")


def create_task(client, name, labels, image_paths, gt_format=None, gt_file=None):
    print(f"\n=== {name} ===")
    task = client.tasks.create_from_data(
        spec={"name": name, "labels": labels},
        resource_type=ResourceType.LOCAL,
        resources=[str(p) for p in image_paths],
    )
    task = wait_task_ready(client, task.id)
    n = task.size
    print(f"  task #{task.id} created with {n} frames")

    gt_job = None
    if gt_format and gt_file:
        gt_job, _ = client.api_client.jobs_api.create(
            models.JobWriteRequest(
                task_id=task.id,
                type=models.JobType("ground_truth"),
                frame_selection_method=models.FrameSelectionMethod("manual"),
                frames=list(range(n)),
            )
        )
        print(f"  ground-truth job #{gt_job.id} created over {n} frames")
        job = client.jobs.retrieve(gt_job.id)
        print(f"  importing golden GT ({gt_format}) from {gt_file.name} ...")
        job.import_annotations(gt_format, filename=str(gt_file))
        print("  GT import done")
    return task, gt_job


def bdd_images():
    imgs = sorted(BDD.glob("images/*.jpg"))
    if not imgs:
        raise SystemExit("no BDD images; run prepare_bdd.py first")
    return imgs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--recreate", action="store_true", help="delete existing demo tasks first")
    ap.add_argument("--only", choices=["lane", "drivable", "light", "sign"],
                    help="build only one task")
    args = ap.parse_args()

    want = lambda k: args.only in (None, k)

    load_env()
    url, user, pw = cvat_conn()
    with make_client(host=url, credentials=(user, pw)) as client:
        me = client.api_client.users_api.retrieve_self()[0]
        print(f"connected to {url} as {me.username}")

        if args.recreate:
            if want("lane"):     delete_task_by_name(client, LANE_TASK)
            if want("drivable"): delete_task_by_name(client, DRIVABLE_TASK)
            if want("light"):    delete_task_by_name(client, LIGHT_TASK)
            if want("sign"):     delete_task_by_name(client, SIGN_TASK)

        gtd = BDD / "gt"
        results = []
        if want("lane"):
            results.append(create_task(client, LANE_TASK, lane_labels(), bdd_images(),
                                       "CVAT 1.1", gtd / "lane.xml"))
        if want("drivable"):
            # drivable media = 6 BDD frames + the synthetic obstacle-on-road frame
            imgs = bdd_images() + sorted(BDD.glob("images/*.png"))
            results.append(create_task(client, DRIVABLE_TASK, drivable_labels(), imgs,
                                       "COCO 1.0", gtd / "drivable.json"))
        if want("light"):
            results.append(create_task(client, LIGHT_TASK, traffic_light_labels(), bdd_images(),
                                       "COCO 1.0", gtd / "traffic_light.json"))
        if want("sign"):
            imgs = sorted(GTSDB.glob("images/*.png"))
            if not imgs:
                raise SystemExit("no GTSDB images; run prepare_gtsdb.py first")
            results.append(create_task(
                client, SIGN_TASK, traffic_sign_labels(), imgs,
                "COCO 1.0", GTSDB / "gt" / "instances_gtsdb.json"))

        print("\nDONE. Open these in CVAT:")
        for task, gt in results:
            tail = f"   (GT job #{gt.id})" if gt else "   (media-only, side-by-side GT)"
            print(f"  {url}/tasks/{task.id}{tail}")


if __name__ == "__main__":
    main()
