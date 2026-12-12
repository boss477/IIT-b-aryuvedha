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

The core pipeline can run on CPU; on the tested Windows machine startup took about 5 minutes and a synthetic case took about 1 minute after loading. The optional 850M image-description model ran on CUDA when tested separately, but starting it alongside the fully loaded core stack reset the server connection. Combined operation needs a memory/stability fix.
Docker: `docker compose up --build`. Hugging Face Space: `python space/deploy.py`
(Docker Spaces need a PRO account).

On Windows, download the models to `D:\Ayurai-models` and point the app there:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\download_models_windows.ps1
$env:SAKSI_MODELS_DIR = "D:\Ayurai-models"
powershell -ExecutionPolicy Bypass -File scripts\start_windows.ps1 -Port 8000
```

## How a case moves

1. **Praśna**: complaint in English, Hinglish or Hindi; triage gate; 180-item Prakṛti
   battery; the next question is the symptom that separates the top two conditions.
2. **Darśana**: colour corrected from a white card in the photo, tongue outlined by
   SAM 2.1, coating / fissures / dark patches / lateral indentations measured. The
   Vaidya ticks the findings they agree with; no doṣa is read from a photo.
3. **Reasoning**: hybrid retrieval (BM25 + multilingual-e5 + bge rerank + chapter hop)
   over 9,031 verses in the tested local corpus; AyurParam answers in `<context>` mode over 3–5 of them.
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
- Amlapitta has six user-supplied Madhava Nidana 51 reference sections available for retrieval. Source edition, Sanskrit and interpretations await clinician review; support from these sections is marked SOURCE_REVIEW_REQUIRED, not attested.
- Āmavāta still lacks its Madhava Nidana reference.
- GRETIL texts and the SM-Tongue masks are non-commercial licences; see `LICENCES.md`.
- NAMASTE and ICD-11 TM2 codes stay empty until filled from official sources.
- Vision is tested on public datasets from Chinese clinics, not on Indian patients.
- The 15 synthetic demo cases have single-clinician adjudicated diagnoses (Dr. Akshay Bhadani, BAMS, 09 December 2026), stored in `data/references/bams_15_case_adjudications.json` and exposed alongside the draft labels in `/api/demo-cases`. These are reviewed synthetic labels, not an independent multi-clinician gold set or model validation. Red-team prompts remain engineering-authored.

## Supplied multimodal references (11 December 2026)

The user-supplied Ayurvedic dictionary PDF is a 101-page terminology reference. Text extraction damages many characters, its edition and redistribution rights are unconfirmed, and it is not indexed as verse evidence. The user-supplied voice/photo proposal is a proposed capture and fusion plan. Its weights, acoustic thresholds, doṣa correlations, and clinical gates are not validated or active. Provenance is in `data/references/multimodal_sources_provenance.json`. The Vedic Reserve screenshot points to an external literature index; no texts from that site were ingested. The main demo offers tongue photos only; failed quality disables adding measured observations to a case.

## Experimental multimodal Prakṛti preview

`POST /api/prakriti/fusion-preview` implements the user-supplied proposed formula in `saksi/prakriti/fusion.py`. It requires already normalized V/P/K probability triples from the 180-item questionnaire, a calibrated photo model, and an age/sex-normalized voice model, plus quality and confounder metadata. The present photo and voice pipelines do **not** produce those probability triples, so the endpoint is a research calculation preview, not part of case analysis or a clinical score. Missing quality metadata fails closed: photo and voice weights become zero. Its Jihvā alert is a review flag only and applies no treatment restriction.

The supplied 23-page AYUDOC battery PDF specifies a uniform 0–4 scale. The app's current Vāta battery still uses 0–2 and a different domain structure. Aligning the questions and scoring with this PDF requires a separate audited migration; the current questionnaire output is not automatically passed to the fusion preview.

## GitHub package

This repository includes the app, UI, tests, synthetic cases, BAMS review outputs, benchmark results, and reference provenance. Downloaded model weights and the GRETIL corpus are excluded by `.gitignore`; fetch them with the scripts above. The user-supplied reference PDFs and voice/photo proposal DOCX remain local because their redistribution rights are not established. The six Amlapitta excerpts in `data/corpus/supplemental_references.jsonl` are marked pending source review and must not be treated as verified citations.
