# Music → Suno Prompt Analyzer

Monorepo:
- `web/` — Next.js app deployed to **Vercel** (UI + lightweight orchestration API).
- `worker/` — FastAPI service deployed to **Railway** via Docker (ffmpeg + librosa + essentia + demucs heavy processing).
- Storage: **Cloudflare R2** (S3-compatible) for audio uploads + result JSON.
- Job state: **Vercel KV** (Upstash Redis).

## High-level flow
1. Browser asks Vercel for a presigned R2 PUT URL → uploads the audio directly to R2.
2. Browser calls `POST /api/jobs` on Vercel → creates a job in Vercel KV → calls the Railway worker `/analyze`.
3. Worker downloads the audio from R2, runs the analysis pipeline, uploads `results/<jobId>.json` to R2, then calls back Vercel `/api/jobs/callback`.
4. Browser polls `GET /api/jobs/:jobId` → shows status, the Suno prompt, and the full feature JSON.

```
Browser ──presigned PUT──▶ R2
   │
   ├─ POST /api/jobs ─▶ Vercel (KV: status=queued) ─▶ Railway /analyze
   │                                                       │
   │                                          download audio from R2
   │                                          ffmpeg → demucs → essentia → librosa
   │                                          upload results/<jobId>.json to R2
   │                                                       │
   │            Vercel /api/jobs/callback ◀── POST (status=done, promptText, resultJsonUrl)
   │
   └─ GET /api/jobs/:jobId (poll) ◀─ status + prompt + json
```

## Quick start
See `web/README.md` and `worker/README.md`.

## Cost note (Railway $5 trial)
- `demucs` stem separation is the most expensive step (CPU + RAM + time). Keep `separateStems` **off** while testing and only enable it for real runs.
- Essentia/librosa-only analysis is much cheaper and still gives key, chords, BPM, beat grid, energy, and mix descriptors.
