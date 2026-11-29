"""Case sheet, dual coding, FHIR R4 bundle (ABDM-ready shape) and ADR draft.

Codes: NAMASTE and ICD-11 TM2 codes must come from the official sources
(namaste.ayush.gov.in; WHO ICD-API, which needs client credentials). Neither is
reachable/credentialed in this build, so every code slot is left EMPTY with
status "lookup_pending" instead of being guessed. Fill data/codes.yaml from the
official tables and the case sheet picks them up.
"""
from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CODES = ROOT / "data" / "codes.yaml"
ICD11_SYSTEM = "http://id.who.int/icd/release/11/mms"
NAMASTE_SYSTEM = "urn:in:ayush:namaste"  # replace with the official system URI


def load_codes() -> dict:
    if CODES.exists():
        return yaml.safe_load(CODES.read_text(encoding="utf-8")) or {}
    return {}


def codes_for(vyadhi: str) -> dict:
    c = load_codes().get(vyadhi, {})
    out = {}
    for k in ("namaste", "icd11_tm2"):
        e = c.get(k) or {}
        out[k] = {"code": e.get("code"), "display": e.get("display"),
                  "status": "verified" if e.get("code") and e.get("source") else "lookup_pending",
                  "source": e.get("source")}
    return out


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def fhir_bundle(case: dict) -> dict:
    pid, eid = str(uuid.uuid4()), str(uuid.uuid4())
    entries = []
    p = case["patient"]
    entries.append({"fullUrl": f"urn:uuid:{pid}", "resource": {
        "resourceType": "Patient", "id": pid,
        "meta": {"tag": [{"system": "urn:saksi", "code": "synthetic-demo"}]},
        "identifier": [{"system": "urn:saksi:demo-id", "value": p.get("id", "DEMO")}],
        "gender": {"F": "female", "M": "male"}.get(p.get("sex"), "unknown"),
        "extension": [{"url": "urn:saksi:age-years", "valueInteger": p.get("age")}]}})
    entries.append({"fullUrl": f"urn:uuid:{eid}", "resource": {
        "resourceType": "Encounter", "id": eid, "status": "finished",
        "class": {"system": "http://terminology.hl7.org/CodeSystem/v3-ActCode", "code": "AMB"},
        "subject": {"reference": f"urn:uuid:{pid}"}}})
    pr = case.get("prakriti")
    if pr:
        entries.append({"fullUrl": f"urn:uuid:{uuid.uuid4()}", "resource": {
            "resourceType": "Observation", "status": "final" if not pr.get("provisional") else "preliminary",
            "code": {"text": "Prakṛti (180-item Tridoṣa battery)"},
            "subject": {"reference": f"urn:uuid:{pid}"}, "encounter": {"reference": f"urn:uuid:{eid}"},
            "valueString": f"{pr['classification']}: {pr['label']}",
            "component": [{"code": {"text": f"{k}% share"}, "valueQuantity": {"value": v, "unit": "%"}}
                          for k, v in pr["share_pct"].items()]}})
    for f in case.get("findings", []):
        entries.append({"fullUrl": f"urn:uuid:{uuid.uuid4()}", "resource": {
            "resourceType": "Observation", "status": "final", "code": {"text": f["term"]},
            "subject": {"reference": f"urn:uuid:{pid}"}, "valueString": f.get("evidence", "")}})
    dx = case.get("diagnosis")
    if dx:
        codes = codes_for(dx["vyadhi"])
        coding = []
        for k, sys in (("namaste", NAMASTE_SYSTEM), ("icd11_tm2", ICD11_SYSTEM)):
            if codes[k]["code"]:
                coding.append({"system": sys, "code": codes[k]["code"], "display": codes[k]["display"]})
        entries.append({"fullUrl": f"urn:uuid:{uuid.uuid4()}", "resource": {
            "resourceType": "Condition",
            "verificationStatus": {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-ver-status",
                                               "code": "confirmed" if dx.get("vaidya_agreed") else "provisional"}]},
            "code": {"coding": coding, "text": dx["vyadhi"]},
            "subject": {"reference": f"urn:uuid:{pid}"}, "encounter": {"reference": f"urn:uuid:{eid}"},
            "note": [{"text": "Samprāpti: " + "; ".join(c["text"] + (f" [{c['best_id']}]" if c.get("best_id") else "")
                                                        for c in case.get("samprapti", []))}]}})
    sig = case.get("signature")
    if sig:
        entries.append({"fullUrl": f"urn:uuid:{uuid.uuid4()}", "resource": {
            "resourceType": "Provenance", "recorded": sig["signed_at"],
            "target": [{"reference": f"urn:uuid:{eid}"}],
            "agent": [{"who": {"display": sig["vaidya"]}, "type": {"text": "Registered Vaidya"}}],
            "signature": [{"type": [{"system": "urn:iso-astm:E1762-95:2013", "code": "1.2.840.10065.1.12.1.1"}],
                           "when": sig["signed_at"], "who": {"display": sig["vaidya"]},
                           "data": sig["digest"]}]}})
    return {"resourceType": "Bundle", "type": "document", "timestamp": _now(), "entry": entries}


def sign(case: dict, vaidya: str, reg_no: str) -> dict:
    payload = repr(sorted((k, repr(v)) for k, v in case.items() if k != "signature")).encode()
    return {"vaidya": f"{vaidya} ({reg_no})", "signed_at": _now(),
            "digest": hashlib.sha256(payload).hexdigest()}


def adr_draft(case: dict, suspected: str, reaction: str, onset: str = "", outcome: str = "") -> dict:
    """Pre-filled draft for the Ayush Suraksha / pharmacovigilance form. Never auto-submitted."""
    p = case["patient"]
    return {
        "form": "ADR report (draft) — for Ayush Suraksha / National Pharmacovigilance Programme for ASU&H",
        "status": "DRAFT — Vaidya must review and submit manually",
        "patient": {"initials_or_id": p.get("id"), "age": p.get("age"), "sex": p.get("sex"),
                    "pregnant": p.get("pregnant", False)},
        "suspected_product": suspected,
        "reaction": reaction, "onset": onset, "outcome": outcome,
        "concomitant_medicines": case.get("medications", []),
        "relevant_history": [f["term"] for f in case.get("findings", [])],
        "reporter": (case.get("signature") or {}).get("vaidya", "<Vaidya name, Reg. No.>"),
        "created": _now(),
    }
