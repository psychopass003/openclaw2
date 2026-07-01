FROM python:3.11-slim

# ---- system deps ----
# (no rclone/fuse needed -- HF's native bucket volume mount handles storage)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential cmake git supervisor \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
# CPU-only build of llama-cpp-python, no CUDA -- matches the 2vCPU/16GB box
RUN CMAKE_ARGS="-DGGML_NATIVE=OFF" pip install --no-cache-dir -r requirements.txt

# Copy files directly into the flat /app/ directory
COPY main.py agent.py storage.py auth.py /app/
COPY supervisord.conf /etc/supervisor/conf.d/supervisord.conf

# HF Spaces always run as a non-root user with uid 1000
RUN useradd -m -u 1000 hfuser \
    && mkdir -p /data \
    && chown -R hfuser:hfuser /app /data

# /data is a plain local directory by default (wiped on restart). Once you
# attach a Storage Bucket as a volume mounted at /data in Space settings,
# the platform backs this same path with the bucket instead -- no code or
# image change needed either way. Nothing sensitive is ever written here.
ENV PYTHONUNBUFFERED=1 \
    HF_HOME=/data/hf_cache \
    MODEL_DIR=/data/models \
    CHAT_DB=/data/chat_history.sqlite3

EXPOSE 7860

USER hfuser
CMD ["/usr/bin/supervisord", "-c", "/etc/supervisor/conf.d/supervisord.conf"]