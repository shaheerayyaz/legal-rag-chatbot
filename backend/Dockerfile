FROM python:3.11-slim

ENV HF_HOME=/app/.cache/huggingface

WORKDIR /app/backend

# --- CPU-only torch (build-time, installed FIRST and separately) ---
RUN pip install --no-cache-dir --default-timeout=120 torch --index-url https://download.pytorch.org/whl/cpu

# --- Remaining dependencies (build-time) ---
COPY backend/requirements.txt .
RUN pip install --no-cache-dir --default-timeout=120 -r requirements.txt

# --- Application code (build-time) ---
COPY backend/app ./app
COPY backend/scripts ./scripts

# --- Chroma index (build-time, COPY = baked into image layer) ---
COPY data/index /app/data/index

# --- Model pre-download (build-time, NOT runtime) ---
RUN python scripts/prefetch_models.py

# --- Runtime-only setting: skip online version-check, trust the
# baked-in cache directly. Placed AFTER prefetch (which needs real
# network access to download) and right before CMD, so this small
# change doesn't invalidate any of the expensive cached layers above.
ENV HF_HUB_OFFLINE=1

EXPOSE 7860

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]