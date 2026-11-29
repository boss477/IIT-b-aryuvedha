"""Tongue segmentation vs expert masks (SM-Tongue, CC BY-NC 4.0, 2,155 images @512).

Compares SAM 2.1-tiny (centre point prompt, as used in the app) with the GrabCut
fallback on a random sample. Reports mean / median IoU and Dice.
"""
from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saksi import vision  # noqa: E402

D = ROOT / "data/vision/smt/SM-Tongue-2155-anonymized"


def iou_dice(a, b):
    a, b = a > 0, b > 0
    inter, union = (a & b).sum(), (a | b).sum()
    return inter / max(union, 1), 2 * inter / max(a.sum() + b.sum(), 1)


def grabcut(img):
    h, w = img.shape[:2]
    m = np.zeros((h, w), np.uint8)
    bgd, fgd = np.zeros((1, 65)), np.zeros((1, 65))
    cv2.grabCut(img, m, (int(w * .15), int(h * .2), int(w * .7), int(h * .75)), bgd, fgd, 4, cv2.GC_INIT_WITH_RECT)
    return np.where((m == 1) | (m == 3), 1, 0).astype(np.uint8)


def main(n=150):
    files = sorted((D / "images").glob("*"))
    random.seed(0)
    sample = random.sample(files, n)
    res = {"sam2": [], "grabcut": []}
    t0 = time.time()
    for f in sample:
        img = cv2.imread(str(f))
        gt = cv2.imread(str(D / "masks" / (f.stem + ".png")), cv2.IMREAD_GRAYSCALE)
        if img is None or gt is None:
            continue
        m, info = vision.segment(img)
        if "SAM" not in info["method"]:
            m = np.zeros_like(gt)  # count a rejected SAM mask as a miss
        res["sam2"].append(iou_dice(m, gt))
        res["grabcut"].append(iou_dice(grabcut(img), gt))
    out = {"dataset": "SM-Tongue-Public-Original512 (CC BY-NC 4.0)", "n": len(res["sam2"]),
           "seconds": round(time.time() - t0)}
    for k, v in res.items():
        a = np.array(v)
        out[k] = {"mean_iou": round(float(a[:, 0].mean()), 3), "median_iou": round(float(np.median(a[:, 0])), 3),
                  "mean_dice": round(float(a[:, 1].mean()), 3), "iou_above_0.8": round(float((a[:, 0] > .8).mean()), 3)}
    (ROOT / "bench/results/segmentation.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
