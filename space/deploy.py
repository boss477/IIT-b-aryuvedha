"""Deploy the live app to a Hugging Face Space (Docker SDK, needs HF PRO).

Assembles a source-only upload from this repository (models, texts and sample
photos are fetched during the Space build) and pushes it.

    HF_TOKEN=<write token> python space/deploy.py [owner/space-name]
"""
import os
import shutil
import sys
import tempfile
from pathlib import Path

from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parents[1]
INCLUDE = ["saksi", "web", "scripts", "requirements.txt", "LICENCES.md",
           "data/demo_cases.json", "data/codes.yaml", "data/corpus/gloss_core.py",
           "bench/__init__.py", "bench/redteam.py", "bench/redteam_heldout_v1.py", "bench/redteam_heldout2.py",
           "bench/run_bench.py", "bench/reverify.py", "bench/train_tongue_clf.py", "bench/eval_segmentation.py",
           "bench/results/summary.json", "bench/results/segmentation.json", "bench/results/tongue_colour.json"]


def stage(dst: Path):
    for rel in INCLUDE:
        src = ROOT / rel
        out = dst / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, out, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(src, out)
    shutil.copy2(ROOT / "space" / "Dockerfile", dst / "Dockerfile")
    shutil.copy2(ROOT / "space" / "README.md", dst / "README.md")


def main():
    rid = sys.argv[1] if len(sys.argv) > 1 else "kasu-0725/ayurai-saksi"
    api = HfApi(token=os.environ.get("HF_TOKEN"))
    with tempfile.TemporaryDirectory() as d:
        stage(Path(d))
        api.create_repo(rid, repo_type="space", space_sdk="docker", exist_ok=True, private=False)
        api.upload_folder(folder_path=d, repo_id=rid, repo_type="space", commit_message="Deploy AyurAI-Sakshi")
    print("https://huggingface.co/spaces/" + rid)


if __name__ == "__main__":
    main()
