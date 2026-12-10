"""COCO duomenų rinkinio vertinimas Raspberry Pi 5: kiekvienai nuotraukai
paleidžia MoveNet + pėdos taisyklę (pose_uart.py funkcijos) ir įrašo
prognozę, laiką bei kulkšnių/klubų koordinates į CSV."""
import csv
import time
from pathlib import Path

import cv2

from pose_uart import MODEL_PATH, classify_foot, detect_pose, load_model

ROOT = Path(__file__).parent
model = load_model(MODEL_PATH)                     # vienas modelis visam rinkiniui
rows = list(csv.DictReader(open(ROOT / "coco_eval_list.csv")))
out = []
for i, r in enumerate(rows):
    img = cv2.imread(str(ROOT / "coco_images" / r["file"]))
    if img is None:                                # neatsisiuntė / sugadinta
        continue
    t0 = time.perf_counter()
    pts = detect_pose(*model, img)                 # 17 x (x, y, score) pikseliais
    ms = (time.perf_counter() - t0) * 1000
    state, info = classify_foot(pts)
    out.append(dict(split=r["split"], file=r["file"], gt=r["gt"], gt_ratio=r["gt_ratio"],
                    leg=r["leg"], pred=state, info=info, ms=round(ms, 2),
                    **{f"{n}{c}": round(float(pts[k, j]), 2)
                       for k, n in [(11, "lh"), (12, "rh"), (15, "la"), (16, "ra")]
                       for j, c in [(0, "x"), (1, "y"), (2, "s")]}))
    if i % 200 == 0:
        print(i, "/", len(rows), flush=True)
with open(ROOT / "coco_predictions.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)
print("done", len(out))
