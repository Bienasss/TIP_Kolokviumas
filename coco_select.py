"""COCO 2017: pick single-person photos with visible hips and ankles and compute
the ground-truth label (foot raised / lowered) from the hand-annotated keypoints
with the same rule as pose_uart.py.

Output coco/coco_eval_list.csv:
  - all qualifying val2017 photos (MoveNet did not see them in training)
  - 500 raised + 500 lowered random train2017 photos (seen in training)
"""
import csv
import json
import random
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).parent
RAISE_RATIO = 0.30
random.seed(42)


def select(split):
    d = json.load(open(ROOT / f"coco/annotations/person_keypoints_{split}2017.json"))
    imgs = {i["id"]: i for i in d["images"]}
    by_img = {}
    for a in d["annotations"]:
        by_img.setdefault(a["image_id"], []).append(a)
    rows = []
    for iid, anns in by_img.items():
        img = imgs[iid]
        people = [a for a in anns if not a["iscrowd"]]
        if len(people) != 1 or any(a["iscrowd"] for a in anns):
            continue                                    # exactly one person
        a = people[0]
        kp = np.array(a["keypoints"], dtype=float).reshape(17, 3)
        if np.any(kp[[11, 12, 15, 16], 2] == 0):
            continue                                    # hips/ankles annotated
        if a["bbox"][3] < 0.4 * img["height"]:
            continue                                    # person big enough
        leg = (np.linalg.norm(kp[15, :2] - kp[11, :2])
               + np.linalg.norm(kp[16, :2] - kp[12, :2])) / 2
        ratio = abs(kp[16, 1] - kp[15, 1]) / max(leg, 1.0)
        rows.append(dict(split=split, file=img["file_name"], url=img["coco_url"],
                         gt="PEDA PAKELTA" if ratio > RAISE_RATIO else "PEDA NULEISTA",
                         gt_ratio=round(ratio, 3), leg=round(leg, 1),
                         lhx=kp[11, 0], lhy=kp[11, 1], rhx=kp[12, 0], rhy=kp[12, 1],
                         lax=kp[15, 0], lay=kp[15, 1], rax=kp[16, 0], ray=kp[16, 1]))
    return rows


val = select("val")
train = select("train")
raised = [r for r in train if r["gt"] == "PEDA PAKELTA"]
lowered = [r for r in train if r["gt"] == "PEDA NULEISTA"]
train_sample = random.sample(raised, 500) + random.sample(lowered, 500)
rows = val + train_sample
with open(ROOT / "coco/coco_eval_list.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print("val", Counter(r["gt"] for r in val), "| train sample", Counter(r["gt"] for r in train_sample))
print("total", len(rows))
