"""COCO vertinimo analizė: tikslumas, painiavos matrica, kulkšnių paklaida."""
import csv
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).parent
pred = {r["file"]: r for r in csv.DictReader(open(ROOT / "coco/coco_predictions.csv"))}
gt = {r["file"]: r for r in csv.DictReader(open(ROOT / "coco/coco_eval_list.csv"))}
CLASSES = ["PEDA PAKELTA", "PEDA NULEISTA"]
COLS = CLASSES + ["NEZINOMA"]
summary = {}
for split in ["val", "train"]:
    rs = [r for r in pred.values() if r["split"] == split]
    cm = {(a, b): 0 for a in CLASSES for b in COLS}
    for r in rs:
        cm[(r["gt"], r["pred"])] += 1
    known = [r for r in rs if r["pred"] != "NEZINOMA"]
    # kulkšnių padėties paklaida, normuota kojos ilgiu (tik kai modelis jas aptiko)
    err = []
    for r in known:
        g = gt[r["file"]]
        for k in ("la", "ra"):
            dx = float(r[k + "x"]) - float(g[k + "x"])
            dy = float(r[k + "y"]) - float(g[k + "y"])
            err.append(np.hypot(dx, dy) / float(g["leg"]))
    err = np.array(err)
    s = dict(n=len(rs), cm={f"{a}|{b}": v for (a, b), v in cm.items()},
             acc_all=sum(r["gt"] == r["pred"] for r in rs) / len(rs),
             acc_known=sum(r["gt"] == r["pred"] for r in known) / len(known),
             unknown=1 - len(known) / len(rs),
             recall={c: cm[(c, c)] / sum(cm[(c, b)] for b in COLS) for c in CLASSES},
             precision={c: cm[(c, c)] / max(1, sum(cm[(a, c)] for a in CLASSES)) for c in CLASSES},
             ankle_err_median=float(np.median(err)),
             ankle_within_10pct=float(np.mean(err < 0.10)))
    summary[split] = s
    print(split, json.dumps(s, ensure_ascii=False, indent=1))
ms = np.array([float(r["ms"]) for r in pred.values()])
summary["ms"] = dict(median=float(np.median(ms)), p95=float(np.percentile(ms, 95)),
                     max=float(ms.max()), mean=float(ms.mean()))
print(summary["ms"])
json.dump(summary, open(ROOT / "coco/coco_summary.json", "w"), ensure_ascii=False, indent=1)
