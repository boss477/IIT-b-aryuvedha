# Hugging Face Space (Docker SDK): AyurAI-Sākṣī, CPU only.
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential cmake curl libsndfile1 libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
RUN useradd -m -u 1000 user
WORKDIR /home/user/app

# CPU-only torch keeps the image small
RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
 && CMAKE_ARGS="-DGGML_NATIVE=OFF" pip install --no-cache-dir llama-cpp-python==0.3.38

COPY --chown=user . .
USER user
ENV HOME=/home/user PYTHONUNBUFFERED=1 SAKSI_THREADS=2 OMP_NUM_THREADS=2 HF_HUB_DISABLE_TELEMETRY=1
# Models and the GRETIL corpus are fetched at build time, never committed.
RUN bash scripts/fetch_assets.sh \
 && python scripts/prepare_space.py

EXPOSE 7860
CMD ["uvicorn", "saksi.api:app", "--host", "0.0.0.0", "--port", "7860"]
