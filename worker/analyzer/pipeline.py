"""End-to-end analysis pipeline: download -> decode -> (separate) -> features -> prompt."""
from __future__ import annotations

import os
import subprocess
import tempfile
import requests
import numpy as np
import librosa
import soundfile as sf

from .features import extract_features
from .prompt_builder import build_suno_prompt

TARGET_SR = 44100
ENABLE_DEMUCS = os.environ.get("ENABLE_DEMUCS", "0") == "1"


def _download(url: str, dest: str):
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(dest, "wb") as fh:
            for chunk in r.iter_content(chunk_size=1 << 16):
                fh.write(chunk)


def _to_wav(src: str, dest: str, sr: int = TARGET_SR):
    cmd = [
        "ffmpeg", "-y", "-i", src,
        "-ac", "1", "-ar", str(sr), "-f", "wav", dest,
    ]
    subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)


def _run_demucs(src_wav: str, out_dir: str, sr: int) -> dict:
    """Run demucs and load stems. Only called when separateStems and ENABLE_DEMUCS."""
    stems = {}
    try:
        subprocess.run(
            ["python", "-m", "demucs", "-o", out_dir, "--two-stems", "vocals", src_wav],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        # demucs writes out_dir/<model>/<trackname>/<stem>.wav
        for root, _dirs, files in os.walk(out_dir):
            for fn in files:
                if fn.endswith(".wav"):
                    name = fn.replace(".wav", "")
                    y, _ = librosa.load(os.path.join(root, fn), sr=sr, mono=True)
                    stems[name] = (y.astype(np.float32), sr)
    except Exception as e:  # noqa: BLE001
        print("demucs failed, continuing without stems:", e)
    return stems


def analyze(audio_url: str, options: dict) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        raw = os.path.join(tmp, "input_raw")
        wav = os.path.join(tmp, "input.wav")
        _download(audio_url, raw)
        _to_wav(raw, wav, TARGET_SR)

        y, sr = librosa.load(wav, sr=TARGET_SR, mono=True)
        y = y.astype(np.float32)

        stems = None
        if options.get("separateStems") and ENABLE_DEMUCS:
            stems = _run_demucs(wav, os.path.join(tmp, "stems"), sr)

        features = extract_features(y, sr, stems=stems)
        prompt = build_suno_prompt(features)
        return {"features": features, "promptText": prompt}
