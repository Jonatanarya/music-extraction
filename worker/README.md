# worker (FastAPI — Railway, Docker)

Heavy audio processing service. Receives `/analyze` from Vercel, runs the
pipeline, uploads `results/<jobId>.json` to R2, and calls back the web app.

## Endpoints
- `GET /` — health check.
- `POST /analyze` — body: `{ jobId, audioUrl, callbackUrl, options }`. Requires header `x-worker-secret`.

## Local run
```bash
cd worker
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill values, then `export $(cat .env | xargs)`
uvicorn main:app --reload --port 8000
```

## Deploy to Railway
1. Push the repo to GitHub.
2. Railway → **New Project** → **Deploy from GitHub repo**.
3. Set **Root Directory** to `worker` (Settings → Service → Root Directory).
4. Railway auto-detects the `Dockerfile`. No start command needed (the image runs uvicorn on `$PORT`).
5. Add environment variables (Settings → Variables):
   - `WORKER_SHARED_SECRET` (same as Vercel)
   - `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`, `R2_ENDPOINT`, `R2_PUBLIC_BASE_URL`
   - optional: `ENABLE_ESSENTIA=1`, `ENABLE_DEMUCS=1`
6. Deploy, then copy the public URL into Vercel's `WORKER_URL`.

## $5 trial tips
- Keep `ENABLE_DEMUCS=0` (demucs pulls torch and is the heaviest step).
- The base image already gives you BPM, beat grid, key, chords, drum feel,
  energy, and mix descriptors via librosa — enough for strong Suno prompts.
- Turn demucs on only for occasional high-accuracy runs.
