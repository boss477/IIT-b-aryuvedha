"""Darśana (photo) and Śravaṇa (voice) capture — observations only, never a diagnosis.

Darśana: image quality checks (resolution, blur, exposure, colour cast). The
proposal names "Mirage" as the vision model; no such model is wired in here yet,
so visual descriptors come from the Vaidya's checklist and are marked as such.

Śravaṇa: librosa acoustic features from a ~20 s sample. Exploratory only — per
the proposal they are never mapped to a Doṣa without validation.
"""
from __future__ import annotations

import io

import numpy as np

DARSANA_CHECKLIST = {
    "tongue": ["coating: none", "coating: thin white", "coating: thick white", "coating: yellow", "colour: pale",
               "colour: pink", "colour: red", "cracks", "tooth marks (scalloped edges)", "dry", "moist"],
    "eye": ["sclera: clear", "sclera: reddish", "sclera: yellowish", "conjunctiva: pale", "dry", "watery"],
    "skin": ["dry/rough", "oily", "pale", "patches/lesions", "scaling", "normal"],
    "nail": ["pale nail bed", "pink nail bed", "brittle", "ridged", "spooning", "normal"],
}


def image_quality(data: bytes) -> dict:
    from PIL import Image, ImageFilter, ImageStat
    img = Image.open(io.BytesIO(data)).convert("RGB")
    w, h = img.size
    g = img.convert("L")
    lap = np.asarray(g.filter(ImageFilter.FIND_EDGES), dtype=np.float32)
    sharp = float(lap.var())
    bright = float(ImageStat.Stat(g).mean[0])
    r, gg, b = ImageStat.Stat(img).mean
    cast = max(r, gg, b) - min(r, gg, b)
    issues = []
    if min(w, h) < 480:
        issues.append(f"low resolution ({w}×{h}); need ≥ 480 px on the short side")
    if sharp < 60:
        issues.append("blurry (low edge variance); retake with the phone steady")
    if bright < 60:
        issues.append("too dark; use daylight or a white light")
    if bright > 215:
        issues.append("over-exposed")
    if cast > 60:
        issues.append("strong colour cast; avoid yellow/coloured lighting (affects tongue colour)")
    return {"width": w, "height": h, "sharpness": round(sharp, 1), "brightness": round(bright, 1),
            "colour_cast": round(cast, 1), "ok": not issues, "issues": issues}


def voice_features(data: bytes) -> dict:
    import librosa
    import soundfile as sf
    y, sr = sf.read(io.BytesIO(data), dtype="float32", always_2d=False)
    if y.ndim > 1:
        y = y.mean(axis=1)
    if sr != 16000:
        y = librosa.resample(y, orig_sr=sr, target_sr=16000)
        sr = 16000
    dur = len(y) / sr
    f0, voiced, _ = librosa.pyin(y, fmin=60, fmax=500, sr=sr, frame_length=1024)
    f0v = f0[voiced & ~np.isnan(f0)] if f0 is not None else np.array([])
    rms = librosa.feature.rms(y=y)[0]
    out = {"duration_s": round(dur, 1), "voiced_fraction": round(float(np.mean(voiced)) if voiced is not None else 0, 3)}
    if len(f0v) > 5:
        periods = 1 / f0v
        out["pitch_mean_hz"] = round(float(np.mean(f0v)), 1)
        out["pitch_sd_hz"] = round(float(np.std(f0v)), 1)
        out["jitter_local_pct"] = round(float(np.mean(np.abs(np.diff(periods))) / np.mean(periods) * 100), 2)
    amp = rms[rms > np.percentile(rms, 30)]
    if len(amp) > 5:
        out["shimmer_proxy_pct"] = round(float(np.mean(np.abs(np.diff(amp))) / np.mean(amp) * 100), 2)
    out["energy_db"] = round(float(20 * np.log10(np.mean(rms) + 1e-9)), 1)
    onsets = librosa.onset.onset_detect(y=y, sr=sr)
    out["onset_rate_per_s"] = round(len(onsets) / max(dur, 1e-3), 2)
    issues = []
    if dur < 10:
        issues.append("sample shorter than 10 s")
    if out["voiced_fraction"] < 0.2:
        issues.append("little voiced speech detected")
    out["quality_ok"] = not issues
    out["issues"] = issues
    out["note"] = "Exploratory acoustic features. Not mapped to any Doṣa without validation."
    return out
