"""Machine English glosses for the priority subset of verses.

The proposal has BAMS leads write/check English+Hindi glosses. Until they exist,
we machine-translate Devanāgarī -> English so MiniCheck (English NLI) can run.
Translator: NLLB-200-distilled-600M (san_Deva -> eng_Latn, CC-BY-NC-4.0).
IndicTrans2 (MIT) is the intended model; it is gated on Hugging Face and needs a
token, so it is a drop-in swap (TRANSLATOR env var) once access is granted.
Every gloss is tagged reviewer=null, method=machine.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from saksi import kg  # noqa: E402

OUT = ROOT / "data" / "corpus" / "gloss.jsonl"
MODEL = ROOT / "models" / "nllb-200-distilled-600M"


def priority_chapters() -> set[str]:
    # the Nidāna/Cikitsā/Sūtra chapters discovered for the 12 priority Vyādhis
    chaps = {"AH.Su.3", "AH.Su.11", "AH.Su.12", "AH.Su.18"}
    for v, lst in kg.vyadhi_chapters().items():
        chaps |= {c for c, _ in lst[:2]}
    return chaps


def main(limit: int | None = None):
    import torch
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
    torch.set_num_threads(4)
    verses = kg.load_verses()
    chaps = priority_chapters()
    todo = [v for vid, v in verses.items() if ".".join(vid.split(".")[:3]) in chaps ]
    done = set()
    if OUT.exists():
        done = {json.loads(l)["id"] for l in OUT.open(encoding="utf-8")}
    todo = [v for v in todo if v["id"] not in done][: limit or None]
    print(f"chapters={len(chaps)} to_gloss={len(todo)} already={len(done)}", flush=True)
    tok = AutoTokenizer.from_pretrained(str(MODEL), src_lang="san_Deva")
    model = AutoModelForSeq2SeqLM.from_pretrained(str(MODEL)).eval()
    eng = tok.convert_tokens_to_ids("eng_Latn")
    t0, B = time.time(), 16
    with OUT.open("a", encoding="utf-8") as fh:
        for i in range(0, len(todo), B):
            batch = todo[i:i + B]
            x = tok([v["devanagari"] for v in batch], return_tensors="pt", padding=True, truncation=True, max_length=128)
            with torch.no_grad():
                y = model.generate(**x, forced_bos_token_id=eng, max_new_tokens=96, num_beams=1)
            for v, en in zip(batch, tok.batch_decode(y, skip_special_tokens=True)):
                fh.write(json.dumps({"id": v["id"], "en": en, "method": "machine:nllb-200-distilled-600M",
                                     "reviewer": None}, ensure_ascii=False) + "\n")
            fh.flush()
            if (i // B) % 10 == 0:
                print(f"{i + len(batch)}/{len(todo)} {time.time() - t0:.0f}s", flush=True)
    print("GLOSS_DONE", flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
