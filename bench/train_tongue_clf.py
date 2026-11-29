"""Train/evaluate the tongue body-colour classifier on TongueProjectTCM (MIT).

The dataset gives 5 one-hot colour classes without names. We name each class by
its measured mean CIELAB (so names are descriptive, not the dataset authors').
Features: Lab statistics of the segmented, calibrated tongue (saksi.vision.lab_features).
"""
from __future__ import annotations

import io
import json
import pickle
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saksi.vision import CLF_PATH, calibrate, lab_features, segment  # noqa: E402


def feats(df):
    X, y = [], []
    for img, lab in zip(df.image, df.label):
        pil = Image.open(io.BytesIO(img["bytes"])).convert("RGB")
        pil.thumbnail((400, 400))
        bgr = cv2.cvtColor(np.asarray(pil), cv2.COLOR_RGB2BGR)
        m, _ = segment(bgr)
        cal, _ = calibrate(bgr, None)
        X.append(lab_features(cal, m))
        y.append(int(np.argmax(lab)))
    return np.array(X), np.array(y)


def main():
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    tr = pd.read_parquet(ROOT / "data/vision/tongue_train.parquet")
    va = pd.read_parquet(ROOT / "data/vision/tongue_val.parquet")
    Xtr, ytr = feats(tr)
    Xva, yva = feats(va)
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=5000, C=0.05, class_weight="balanced"))
    model.fit(Xtr, ytr)
    pred = model.predict(Xva)
    acc = accuracy_score(yva, pred)
    f1 = f1_score(yva, pred, average="macro")
    maj = np.bincount(yva).max() / len(yva)
    names = []
    for k in range(5):
        L, a, b = Xtr[ytr == k][:, :3].mean(0)
        names.append(f"class {k} (L* {L:.0f}, a* {a:.0f}, b* {b:.0f})")
    order = np.argsort([Xtr[ytr == k][:, 1].mean() for k in range(5)])
    summary = {"val_accuracy": round(acc, 3), "val_macro_f1": round(f1, 3), "majority_baseline": round(float(maj), 3),
               "n_train": len(ytr), "n_val": len(yva), "class_names": names,
               "classes_by_redness": [int(i) for i in order],
               "confusion": confusion_matrix(yva, pred).tolist()}
    CLF_PATH.write_bytes(pickle.dumps({"model": model, "names": names, "val_acc": round(acc, 3),
                                       "source": "TongueProjectTCM/color-classification-opensource (MIT), 807 train / 121 val"}))
    out = ROOT / "bench/results/tongue_colour.json"
    out.write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
