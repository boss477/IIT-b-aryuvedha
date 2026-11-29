"""AyurParam 2.9B (GGUF, llama.cpp, CPU) — the three jobs in the proposal:

1. extractor  : free text -> Ayurvedic findings (generic <user>/<assistant> mode)
2. reasoner   : <context> mode over 3–5 retrieved verses -> Samprāpti claims with verse IDs
3. scorer     : log-likelihood of candidate continuations (deterministic ranking)

Prompt tokens per the model card: <user>, <assistant>, <context>.
"""
from __future__ import annotations

import os
import re
import threading
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
GGUF = Path(os.environ.get("AYURPARAM_GGUF", ROOT / "models" / "AyurParam-Q4_K_M.gguf"))
N_CTX = 2048
CONTEXT_BUDGET = 1200


class AyurParam:
    _lock = threading.Lock()

    def __init__(self, threads: int | None = None):
        from llama_cpp import Llama
        self.threads = threads or int(os.environ.get("SAKSI_THREADS", os.cpu_count()))
        self.gen = Llama(model_path=str(GGUF), n_ctx=N_CTX, n_threads=self.threads, verbose=False, seed=7)
        self._scorer = None

    # --- utilities -----------------------------------------------------------
    def ntok(self, s: str) -> int:
        return len(self.gen.tokenize(s.encode(), add_bos=False))

    def complete(self, prompt: str, max_tokens=256, temperature=0.0, stop=None) -> str:
        with self._lock:
            out = self.gen.create_completion(prompt, max_tokens=max_tokens, temperature=temperature,
                                             top_p=0.95, repeat_penalty=1.15, stop=stop or ["<user>", "</actual_response>"])
        t = out["choices"][0]["text"]
        return t.replace("<actual_response>", "").replace("</actual_response>", "").strip()

    @property
    def scorer(self):
        if self._scorer is None:
            from llama_cpp import Llama
            self._scorer = Llama(model_path=str(GGUF), n_ctx=1024, n_threads=self.threads,
                                 logits_all=True, verbose=False)
        return self._scorer

    def loglik(self, prompt: str, continuation: str) -> float:
        """Mean log-probability of `continuation` given `prompt` (BhashaBench-style)."""
        m = self.scorer
        p = m.tokenize(prompt.encode(), add_bos=True)
        c = m.tokenize(continuation.encode(), add_bos=False)
        toks = (p + c)[-1000:]
        start = len(toks) - len(c)
        with self._lock:
            m.reset()
            m.eval(toks)
            logits = np.array(m.scores[: len(toks)], dtype=np.float32)
        lp = 0.0
        for i in range(start, len(toks)):
            row = logits[i - 1]
            mx = row.max()
            lp += row[toks[i]] - (mx + np.log(np.exp(row - mx).sum()))
        return lp / max(1, len(c))

    # --- job 1: extractor -----------------------------------------------------
    def extract(self, complaint: str) -> str:
        prompt = ("<user> A patient says: \"" + complaint.strip() + "\". "
                  "List the Ayurvedic lakshanas (clinical features) present, using Sanskrit terms "
                  "with English in brackets, one per line, and nothing else. <assistant>")
        return self.complete(prompt, max_tokens=160)

    # --- job 2: grounded reasoner --------------------------------------------
    def build_context(self, hits, budget=CONTEXT_BUDGET) -> tuple[str, list[str]]:
        parts, used, total = [], [], 0
        for h in hits:
            seg = f"[{h.id}] {h.iast}" + (f" (Gloss: {h.gloss})" if h.gloss else "")
            n = self.ntok(seg)
            if total + n > budget:
                continue
            parts.append(seg)
            used.append(h.id)
            total += n
        return "\n".join(parts), used

    def reason(self, vyadhi: str, findings: list[str], hits, grounded=True) -> tuple[str, list[str], str]:
        task = (f"Patient findings: {', '.join(findings)}. Working diagnosis: {vyadhi}. "
                "Write the Samprapti (pathogenesis) as 4 to 6 short numbered sentences covering "
                "Nidana (cause), Dosha, Dushya, Srotas, Agni and the disease. "
                "End every sentence with the verse ID it is based on in square brackets, e.g. [AH.Ni.10.3].")
        if grounded:
            ctx, used = self.build_context(hits)
            task += " Use only the verses given in the context."
            prompt = f"<context> {ctx} <user> {task} <assistant>"
        else:
            used, prompt = [], f"<user> {task} <assistant>"
        return self.complete(prompt, max_tokens=320), used, prompt

    # --- job 3: likelihood scorer --------------------------------------------
    def rank(self, findings: list[str], candidates: list[str]) -> list[tuple[str, float]]:
        prompt = (f"<user> A patient has: {', '.join(findings)}. According to Ayurveda, "
                  "which disease is this most likely? <assistant> The most likely disease is")
        from unicodedata import normalize
        ascii_name = lambda c: normalize("NFKD", c).encode("ascii", "ignore").decode()
        res = [(c, round(float(self.loglik(prompt, " " + ascii_name(c))), 4)) for c in candidates]
        return sorted(res, key=lambda x: -x[1])


ID_RE = r"(?:AH|CS|BP)\.[A-Za-zāīū]+\.[\w]+(?:\.[\w]+)*"


def split_claims(text: str) -> list[dict]:
    """Atomic claims = numbered/bulleted items or sentences; pull every verse ID they cite."""
    text = re.sub(r"(?<!\d)\s+(?=\d{1,2}\.\s+[A-Z])", "\n", text)  # inline "1. … 2. …"
    lines = []
    for item in re.split(r"\n+", text):
        # further split an item into sentences (keeps a trailing citation with its sentence)
        lines += re.split(r"(?<=[.!?\]])\s+(?=[A-Z])", item)
    claims = []
    for ln in lines:
        s = re.sub(r"^\s*(\d+[.)]|[-*•])\s*", "", ln).strip()
        if len(s) < 12:
            continue
        cites = list(dict.fromkeys(m.rstrip(".") for m in re.findall(ID_RE, s)))
        body = re.sub(r"\s*\[[^\]]*\]", "", s)
        body = re.sub(ID_RE, "", body).strip(" :;,.")
        claims.append({"text": body, "cites": cites, "raw": s})
    return claims
