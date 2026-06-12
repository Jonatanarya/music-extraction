# web (Next.js — Vercel)

## Local dev
```bash
cd web
npm install
cp .env.example .env.local   # fill values
npm run dev
```

## Environment variables (set in Vercel → Project → Settings → Environment Variables)
- `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`, `R2_ENDPOINT`, `R2_PUBLIC_BASE_URL`
- `WORKER_URL` (your Railway service URL)
- `WORKER_SHARED_SECRET` (same value as the worker)
- `NEXT_PUBLIC_APP_URL` (your deployed Vercel URL, e.g. https://music-suno.vercel.app)
- Vercel KV: add the **KV** integration from the Vercel dashboard; it injects `KV_REST_API_URL` and `KV_REST_API_TOKEN` automatically.

## Deploy
1. Push this repo to GitHub.
2. In Vercel, **New Project** → import the repo → set **Root Directory** to `web`.
3. Add the env vars above + connect the **KV** storage integration.
4. Deploy. Then set `NEXT_PUBLIC_APP_URL` to the final URL and redeploy.

## CORS for R2 (required for browser PUT upload)
In the R2 bucket settings, add a CORS policy allowing your Vercel origin:
```json
[
  {
    "AllowedOrigins": ["https://your-app.vercel.app", "http://localhost:3000"],
    "AllowedMethods": ["PUT", "GET"],
    "AllowedHeaders": ["*"],
    "ExposeHeaders": ["ETag"],
    "MaxAgeSeconds": 3600
  }
]
```
