"""COCO vertinimo paveikslai: painiavos matricos (val, train) ir praleistų pavyzdžių lapas."""
import json
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import cv2
import numpy as np

ROOT = Path(__file__).parent
s = json.load(open(ROOT / "coco/coco_summary.json"))
ROWS = ["PEDA PAKELTA", "PEDA NULEISTA"]
COLS = ROWS + ["NEZINOMA"]
fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
for ax, split, title in [(axes[0], "val", "COCO val2017 (modelis nematė), n=275"),
                         (axes[1], "train", "COCO train2017 imtis, n=1000")]:
    m = np.array([[s[split]["cm"][f"{a}|{b}"] for b in COLS] for a in ROWS])
    share = m / m.sum(axis=1, keepdims=True)                  # dalis eilutėje
    ax.imshow(share, cmap="Blues", vmin=0, vmax=1)
    for i in range(2):
        for j in range(3):
            ax.text(j, i, f"{m[i, j]}\n({share[i, j]:.0%})", ha="center", va="center",
                    color="white" if share[i, j] > 0.55 else "#1a1a1a", fontsize=10)
    ax.set_xticks(range(3), ["PAKELTA", "NULEISTA", "NEŽINOMA"])
    ax.set_yticks(range(2), ["PAKELTA", "NULEISTA"])
    ax.set_xlabel("Nustatyta (MoveNet, Pi 5)")
    ax.set_ylabel("Tikroji (COCO anotacija)")
    ax.set_title(title, fontsize=10.5)
fig.tight_layout()
(ROOT / "figures").mkdir(exist_ok=True)
fig.savefig(ROOT / "figures/4_coco_matricos.png", dpi=180)

# Praleistų „pakelta“ pavyzdžių lapas: žalia – žmogaus pažymėtos kulkšnys, raudona – MoveNet.
# Nuotraukos (coco/sample/, sąrašas missed.txt) parsiųstos iš Pi; į repozitoriją neįtrauktos.
gt = {r["file"]: r for r in csv.DictReader(open(ROOT / "coco/coco_eval_list.csv"))}
pr = {r["file"]: r for r in csv.DictReader(open(ROOT / "coco/coco_predictions.csv"))}
tiles = []
for f in (ROOT / "coco/sample/missed.txt").read_text().split():
    im = cv2.imread(str(ROOT / "coco/sample" / f))
    for k in ("la", "ra"):                                     # kairė, dešinė kulkšnis
        cv2.circle(im, (int(float(gt[f][k + "x"])), int(float(gt[f][k + "y"]))), 9, (0, 255, 0), 3)
        cv2.circle(im, (int(float(pr[f][k + "x"])), int(float(pr[f][k + "y"]))), 6, (0, 0, 255), -1)
    sc = 300 / max(im.shape[:2])                               # telpa į 300 x 300 langelį
    im = cv2.resize(im, None, fx=sc, fy=sc)
    tile = np.full((300, 300, 3), 255, np.uint8)
    tile[:im.shape[0], :im.shape[1]] = im
    cv2.putText(tile, f"gt {gt[f]['gt_ratio']}", (5, 290), 0, 0.6, (0, 0, 0), 2)
    tiles.append(tile)
sheet = np.vstack([np.hstack(tiles[i:i + 4]) for i in range(0, 12, 4)])
cv2.imwrite(str(ROOT / "figures/5_coco_praleisti.jpg"), sheet)
