"""FastAPI worker (Railway).

Receives /analyze from Vercel, runs the analysis pipeline in a background task,
uploads the result JSON to R2, then calls back the Vercel app.
"""
from __future__ import annotations

import json
import os
import traceback

import boto3
import requests
from botocore.client import Config
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException
from pydantic import BaseModel

from analyzer.pipeline import analyze

app = FastAPI(title="Music to Suno Worker")

WORKER_SHARED_SECRET = os.environ.get("WORKER_SHARED_SECRET", "")
R2_BUCKET = os.environ.get("R2_BUCKET", "")
R2_ENDPOINT = os.environ.get("R2_ENDPOINT", "")
R2_PUBLIC_BASE_URL = os.environ.get("R2_PUBLIC_BASE_URL", "").rstrip("/")


def _s3():
    return boto3.client(
        "s3",
        endpoint_url=R2_ENDPOINT,
        aws_access_key_id=os.environ.get("R2_ACCESS_KEY_ID"),
        aws_secret_access_key=os.environ.get("R2_SECRET_ACCESS_KEY"),
        config=Config(signature_version="s3v4"),
        region_name="auto",
    )


class AnalyzeOptions(BaseModel):
    separateStems: bool = False
    extractChords: bool = True
    extractKey: bool = True


class AnalyzeRequest(BaseModel):
    jobId: str
    audioUrl: str
    callbackUrl: str
    options: AnalyzeOptions = AnalyzeOptions()


def _callback(callback_url: str, payload: dict):
    try:
        requests.post(
            callback_url,
            json=payload,
            headers={"x-worker-secret": WORKER_SHARED_SECRET},
            timeout=30,
        )
    except Exception as e:  # noqa: BLE001
        print("callback failed:", e)


def _process(req: AnalyzeRequest):
    try:
        _callback(req.callbackUrl, {"jobId": req.jobId, "status": "processing"})

        result = analyze(req.audioUrl, req.options.model_dump())

        key = f"results/{req.jobId}.json"
        body = json.dumps(result["features"], indent=2).encode("utf-8")
        _s3().put_object(
            Bucket=R2_BUCKET,
            Key=key,
            Body=body,
            ContentType="application/json",
        )
        result_json_url = f"{R2_PUBLIC_BASE_URL}/{key}"

        _callback(
            req.callbackUrl,
            {
                "jobId": req.jobId,
                "status": "done",
                "promptText": result["promptText"],
                "resultJsonUrl": result_json_url,
            },
        )
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        _callback(
            req.callbackUrl,
            {"jobId": req.jobId, "status": "error", "error": str(e)},
        )


@app.get("/")
def health():
    return {"ok": True, "service": "music-suno-worker"}


@app.post("/analyze")
def analyze_endpoint(
    req: AnalyzeRequest,
    background_tasks: BackgroundTasks,
    x_worker_secret: str | None = Header(default=None),
):
    if x_worker_secret != WORKER_SHARED_SECRET:
        raise HTTPException(status_code=401, detail="unauthorized")
    background_tasks.add_task(_process, req)
    return {"jobId": req.jobId, "status": "queued"}
