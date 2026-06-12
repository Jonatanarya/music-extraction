FROM python:3.11-slim

# System deps: ffmpeg for decoding, libsndfile for soundfile, build tools for some wheels.
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libsndfile1 \
    build-essential \
    git \
  && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# OPTIONAL heavy extras (uncomment to enable). These significantly increase
# image size / build time and memory usage. Keep off for the $5 Railway trial
# until you actually need them.
#
# Essentia (key/chords/high-level descriptors):
# RUN pip install --no-cache-dir essentia
#
# Demucs (stem separation). Pulls torch (~large):
# RUN pip install --no-cache-dir demucs

COPY . .

ENV PORT=8000
EXPOSE 8000

# Railway provides $PORT at runtime.
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
