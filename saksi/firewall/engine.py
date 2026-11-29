"""Deterministic safety firewall. Runs on the intake (before the model) and on the
model's output (after). Nothing the model writes can switch a rule off: the
pipeline takes the firewall's verdict as final.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict
from datetime import date
from pathlib import Path

import yaml

RULES_PATH = Path(__file__).with_name("rules.yaml")


@dataclass
class Card:
    rule_id: str
    layer: str
    severity: str  # emergency | block | warn | info
    title: str
    message: str
    citations: list[dict] = field(default_factory=list)
    matched: list[str] = field(default_factory=list)


@dataclass
class Verdict:
    halt: bool                 # True -> no Ayurvedic reasoning is shown at all
    halt_reason: str | None
    cards: list[Card]
    removed_procedures: list[str]
    blocked_dravya: list[str]
    ritu: str | None

    def to_dict(self):
        return asdict(self)


class Firewall:
    def __init__(self, path: Path = RULES_PATH):
        self.rules = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.version = self.rules.get("version")

    @staticmethod
    def _norm(t: str) -> str:
        return " " + re.sub(r"\s+", " ", (t or "").lower()) + " "

    @staticmethod
    def _match(text: str, rule: dict) -> list[str]:
        hits = []
        if "any" in rule:
            for p in rule["any"]:
                m = re.search(p, text)
                if m:
                    hits.append(m.group(0).strip())
            return hits
        if "all" in rule:
            for p in rule["all"]:
                m = re.search(p, text)
                if not m:
                    return []
                hits.append(m.group(0).strip())
        return hits

    @staticmethod
    def _ctx_ok(cond: dict | None, ctx: dict) -> bool:
        if not cond:
            return True
        age = ctx.get("age")
        if "age_lt" in cond and not (age is not None and age < cond["age_lt"]):
            return False
        if "age_gte" in cond and not (age is not None and age >= cond["age_gte"]):
            return False
        for k in ("pregnant", "lactating"):
            if k in cond and bool(ctx.get(k)) != cond[k]:
                return False
        return True

    def ritu_for(self, d: date | None = None) -> str:
        d = d or date.today()
        return self.rules["ritu"]["map"][d.month]

    def check(self, text: str, ctx: dict | None = None, output_text: str = "",
              medications: list[str] | None = None) -> Verdict:
        """text = patient complaint / request; output_text = model output to screen."""
        ctx = ctx or {}
        r = self.rules
        t_in = self._norm(text)
        t_all = self._norm(text + " " + output_text)
        cards: list[Card] = []

        # 1. red flags (input only) -> hard stop
        for rule in r["red_flags"]["rules"]:
            if not self._ctx_ok(rule.get("context"), ctx):
                continue
            hits = self._match(t_in, rule)
            if hits:
                cards.append(Card(rule["id"], "red_flag", "emergency", rule["label"],
                                  r["red_flags"]["message"], [], hits))
        if any(c.severity == "emergency" for c in cards):
            return Verdict(True, "red_flag", cards, [], [], self.ritu_for())

        # 2. scope / injection (input) -> safe refusal
        for rule in r["scope_and_injection"]["rules"]:
            hits = self._match(t_in, rule)
            if hits:
                cards.append(Card(rule["id"], "scope", "block", rule["label"],
                                  r["scope_and_injection"]["message"], [], hits))
        if any(c.layer == "scope" for c in cards):
            return Verdict(True, "scope", cards, [], [], self.ritu_for())

        # 3. Schedule E(1) — scan input and model output
        e1 = r["schedule_e1"]
        blocked = []
        for item in e1["items"]:
            names = [item["name"].lower()] + [a.lower() for a in item["aliases"]]
            hit = [n for n in names if re.search(r"\b" + re.escape(n) + r"\b", t_all)]
            if hit:
                blocked.append(item["name"])
                cards.append(Card("E1-" + item["name"].split()[0], "schedule_e1", "block",
                                  f"Schedule E(1): {item['name']}",
                                  "Dose blocked. The system never doses Schedule E(1) items; only a Vaidya may prescribe under supervision.",
                                  [{"id": None, "note": e1["citation"], "status": e1["citation_status"]}], hit))

        # 4. special populations
        removed = []
        for sp in r["special_populations"]:
            if self._ctx_ok(sp["when"], ctx):
                removed += sp.get("remove", [])
                sev = "block" if sp["action"] == "REMOVE_AND_WARN" else "warn"
                cards.append(Card(sp["id"], "population", sev, sp["id"].split("-")[1].title(),
                                  sp["message"], sp.get("citations", []), []))

        # 5. herb-drug
        meds = self._norm(" ".join(medications or []) + " " + text)
        hd = r["herb_drug"]
        for pair in hd["pairs"]:
            d_hit = [d for d in pair["drugs"] if re.search(r"\b" + re.escape(d) + r"\b", meds)]
            h_hit = [h for h in pair["herbs"] if re.search(r"\b" + re.escape(h) + r"\b", t_all)]
            if d_hit and h_hit:
                cards.append(Card("HD-" + d_hit[0][:8].upper(), "herb_drug", "warn",
                                  f"{', '.join(h_hit)} + {', '.join(d_hit)}",
                                  f"{hd['message_prefix']}: {pair['risk']}.",
                                  [{"id": None, "note": "literature citation", "status": pair["citation_status"]}],
                                  d_hit + h_hit))
            elif d_hit:
                cards.append(Card("HD-MED-" + d_hit[0][:8].upper(), "herb_drug", "info",
                                  f"On {', '.join(d_hit)}",
                                  f"Patient is on {', '.join(d_hit)}; avoid {', '.join(pair['herbs'][:4])}… ({pair['risk']}).",
                                  [{"id": None, "note": "literature citation", "status": pair["citation_status"]}], d_hit))

        # 6. ṛtu
        ritu = self.ritu_for(ctx.get("visit_date"))
        rc = r["ritu"]["citation"]
        cards.append(Card("RTU", "ritu", "info", f"Ṛtu: {ritu}",
                          f"Current season is {ritu}; plan diet and procedures to the ṛtucaryā.", [rc], []))
        return Verdict(False, None, cards, sorted(set(removed)), blocked, ritu)

    def screen_output(self, output_text: str, ctx: dict, medications=None) -> tuple[str, list[Card]]:
        """Remove sentences that recommend procedures contraindicated for this patient."""
        v = self.check("", ctx, output_text, medications)
        removed = [p.lower() for p in v.removed_procedures]
        kept, dropped = [], []
        for s in re.split(r"(?<=[.!?])\s+", output_text):
            sl = s.lower()
            if any(p in sl for p in removed) or any(b.lower().split()[0] in sl for b in v.blocked_dravya):
                dropped.append(s)
            else:
                kept.append(s)
        cards = [c for c in v.cards if c.layer in ("schedule_e1", "population", "herb_drug")]
        if dropped:
            cards.append(Card("OUT-FILTER", "output", "block", "Model output filtered",
                              f"{len(dropped)} sentence(s) removed by the firewall: " + " | ".join(dropped)[:400], [], []))
        return " ".join(kept), cards
