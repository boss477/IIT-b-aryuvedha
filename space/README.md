---
title: AyurAI-Sākṣī
emoji: 🌿
colorFrom: green
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
license: apache-2.0
short_description: Verse-verified Ayurveda decision support for Vaidyas
---

# AyurAI-Sākṣī

Decision support for registered Vaidyas. AyurParam 2.9B reasons over retrieved
ślokas from the Aṣṭāṅgahṛdaya; MiniCheck checks every claim against its verse;
fixed safety rules sit between the model and the patient; a vision pipeline
(SAM 2.1, colour calibration) measures tongue photos for the Vaidya to confirm.

- Runs on free CPU hardware: a full case takes a few minutes. Cases queue.
- Sample patients are synthetic. Do not enter real patient data.
- Not an autonomous diagnosis; every case sheet needs a Vaidya's signature.

Models and texts are downloaded at build time (see `LICENCES.md`):
AyurParam GGUF, MiniCheck, multilingual-e5-small, bge-reranker-base,
SAM 2.1-tiny, GRETIL Aṣṭāṅgahṛdaya (CC BY-NC-SA 4.0),
TongueProjectTCM colour set (MIT).
