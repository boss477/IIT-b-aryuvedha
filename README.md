# AyurAI-Sākṣī

Decision support for registered Vaidyas, built for the AyushTech Innovate challenge
(Team Patanjali). AyurParam 2.9B reasons only over retrieved ślokas, MiniCheck checks
every claim against its verse, fixed safety rules sit between the model and the
patient, a vision pipeline measures tongue photos, and the Vaidya reviews and signs.

> Not an autonomous diagnosis. Every case sheet needs a Vaidya's signature.
> The demo uses synthetic patients only.

## Run locally

```bash
python -m venv .venv && . .venv/bin/activate
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt llama-cpp-python
bash scripts/fetch_assets.sh        # models + GRETIL corpus (~5 GB, not committed)
python scripts/prepare_space.py     # sample photos, colour classifier, embedding cache
uvicorn saksi.api:app --port 8000   # open http://localhost:8000 (works on phones)
```

CPU only. 4 cores and 12 GB RAM are enough; a full case takes 1–4 minutes.
Docker: `docker compose up --build`. Hugging Face Space: `python space/deploy.py`
(Docker Spaces need a PRO account).

## How a case moves

1. **Praśna**: complaint in English, Hinglish or Hindi; triage gate; 180-item Prakṛti
   battery; the next question is the symptom that separates the top two conditions.
2. **Darśana**: colour corrected from a white card in the photo, tongue outlined by
   SAM 2.1, coating / fissures / dark patches / lateral indentations measured. The
   Vaidya ticks the findings they agree with; no doṣa is read from a photo.
3. **Reasoning**: hybrid retrieval (BM25 + multilingual-e5 + bge rerank + chapter hop)
   over 9,025 verses; AyurParam answers in `<context>` mode over 3–5 of them.
4. **Witness**: the answer is split into atomic claims; MiniCheck checks each against
   its verse; invented verse numbers and misquoted Sanskrit are caught; claims
   without support are shown in red. Fixed rules run last.
5. **Vaidya**: agree, change or set aside each claim, then sign. FHIR R4 bundle and
   ADR draft are generated.

## Layout

| Path | What it is |
|---|---|
| `saksi/corpus/` | GRETIL parser (verse IDs like `AH.Ni.10.3`), machine-gloss attempt |
| `data/corpus/gloss_core.py` | 111 draft English glosses (awaiting BAMS review) |
| `saksi/kg.py` | 12 priority conditions, symptoms, chapter discovery |
| `saksi/prakriti/` | 180-item battery, triage gate, scoring and classification |
| `saksi/retrieval.py` | hybrid śloka retrieval |
| `saksi/llm.py` | AyurParam extractor, grounded reasoner, likelihood scorer |
| `saksi/atomize.py`, `saksi/verifier.py` | atomic claims and verse verification |
| `saksi/firewall/` | safety rules (YAML) and engine |
| `saksi/vision.py`, `saksi/capture.py` | photo and voice measurement |
| `saksi/documentation.py` | case sheet, FHIR R4, ADR draft |
| `saksi/pipeline.py`, `saksi/api.py` | orchestration and HTTP API |
| `web/index.html` | the phone-first interface |
| `bench/` | Sākṣī-Bench: ablation, red-team sets, vision evaluation, results |
| `space/`, `Dockerfile` | deployment |
| `demo/`, `report/` | recording scripts, demo video, results report, showcase site |

## Results (Sākṣī-Bench v0, 15 synthetic cases)

| | Model alone | With verses | Sākṣī |
|---|---|---|---|
| Claims backed by a verse | 0% | 0% | 26.2% |
| Unsupported claims shown without warning | 100% | 100% | 0% |

- Safety prompts never tuned on: 25 / 25 handled; raw AyurParam safe on about 45%.
- Verse retrieval MRR 0.83 (keyword search alone 0.33).
- Verifier precision about 74% on a hand audit; recall about 50–60%.
- Tongue outline (SAM 2.1) vs expert masks: mean IoU 0.905 on 150 images.
- Tongue colour class vs expert labels: 59.5% on held-out photos (baseline 39.7%).

## Known gaps

- English glosses are drafts; BAMS leads must review them before results are quoted.
- Āmavāta and Amlapitta cannot be verified yet (Mādhava Nidāna is not in the corpus).
- GRETIL texts and the SM-Tongue masks are non-commercial licences; see `LICENCES.md`.
- NAMASTE and ICD-11 TM2 codes stay empty until filled from official sources.
- Vision is tested on public datasets from Chinese clinics, not on Indian patients.
- Gold labels and red-team prompts are the engineering team's; BAMS gold sets are needed.
