"""Re-verify the saved AyurParam outputs of a benchmark run with the current verifier.

AyurParam is not re-run, so every verifier version is scored on the *same* model
outputs. Writes bench/results/faith_reverified.jsonl and patches summary.json's
faithfulness block (the old block is kept as faithfulness_v1).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from saksi import kg  # noqa: E402
from saksi.atomize import atomize_claims  # noqa: E402
from saksi.llm import split_claims  # noqa: E402
from saksi.retrieval import Retriever, load_gloss  # noqa: E402
from saksi.verifier import GlossIndex, MiniCheck, verify  # noqa: E402
from bench.run_bench import summarise, SUPPORTED  # noqa: E402

RES = ROOT / "bench" / "results"


def main():
    rows = [json.loads(l) for l in (RES / "runs.jsonl").open()]
    ret = Retriever(use_rerank=False)
    gloss = load_gloss()
    mc, gi, V = MiniCheck(), GlossIndex(ret.enc, gloss), kg.load_verses()
    out = []
    for r in rows:
        if r["track"] != "faithfulness":
            continue
        full = r["mode"] == "saksi"
        claims = atomize_claims(split_claims(r["raw_output"] or ""), r["expected"])
        v = verify(claims, V, gloss, mc, retriever=ret if full else None,
                   context_ids=r["retrieved"] if full else None, gloss_index=gi if full else None,
                   vyadhi=r["expected"] if full else None)
        cl = v["claims"]
        own = sum(x["status"] == "ATTESTED" for x in cl)
        sup = sum(SUPPORTED(x["status"]) for x in cl)
        n = dict(r, claims=cl, n_claims=len(cl), cited=sum(bool(x["cited"]) for x in cl),
                 own_citation_attested=own, supported_after_system=sup, unsupported=len(cl) - sup,
                 unsupported_shown_unflagged=(len(cl) - own) if not full else 0,
                 invented=sum("INVENTED" in x["status"] for x in cl),
                 misquoted=sum("MISQUOTED" in x["status"] for x in cl),
                 withheld=v["withheld"] if full else None)
        out.append(n)
        print(f"{r['case']} {r['mode']:5s} claims={len(cl)} sup={sup}", flush=True)
    with (RES / "faith_reverified.jsonl").open("w") as fh:
        for n in out:
            fh.write(json.dumps(n, ensure_ascii=False, default=float) + "\n")
    S = json.loads((RES / "summary.json").read_text())
    S.setdefault("faithfulness_v1", S["faithfulness"])
    S["faithfulness"] = summarise(out, [{"expected": 1, "lexicon_top1": 1, "loglik_top1": 1}], [], {}, None)["faithfulness"]
    for m in S["faithfulness"]:  # latency comes from the real runs, not the re-verification
        for k in ("latency_p50", "latency_p95"):
            S["faithfulness"][m][k] = S["faithfulness_v1"][m][k]
    (RES / "summary.json").write_text(json.dumps(S, indent=1, ensure_ascii=False, default=float))
    print(json.dumps(S["faithfulness"], indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
