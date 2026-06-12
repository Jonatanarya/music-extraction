"""Audio feature extraction using librosa (+ optional essentia).

This module turns a decoded audio signal into a structured feature dict that
matches the JSON contract used by the prompt builder and the web UI.
"""
from __future__ import annotations

import os
import numpy as np
import librosa

ENABLE_ESSENTIA = os.environ.get("ENABLE_ESSENTIA", "0") == "1"

PITCH_CLASSES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# Krumhansl-Schmuckler key profiles (major / minor).
KS_MAJOR = np.array(
    [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
)
KS_MINOR = np.array(
    [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]
)


def _clamp01(x: float) -> float:
    return float(max(0.0, min(1.0, x)))


def estimate_key(chroma_mean: np.ndarray):
    """Krumhansl-Schmuckler key estimation from a 12-bin chroma vector."""
    best = None
    cm = chroma_mean / (np.sum(chroma_mean) + 1e-9)
    for mode_name, profile in (("major", KS_MAJOR), ("minor", KS_MINOR)):
        prof = profile / np.sum(profile)
        for shift in range(12):
            rotated = np.roll(prof, shift)
            # Pearson correlation
            corr = np.corrcoef(cm, rotated)[0, 1]
            if best is None or corr > best[0]:
                best = (corr, PITCH_CLASSES[shift], mode_name)
    corr, root, mode = best
    confidence = _clamp01((corr + 1) / 2)
    return f"{root} {mode}", confidence


def _triad_for_chroma(chroma_frame: np.ndarray) -> str:
    """Very small template-matching chord guess (maj/min triads)."""
    best_score = -1e9
    best_label = "N"
    for root in range(12):
        for qual, intervals in (("", [0, 4, 7]), ("m", [0, 3, 7])):
            template = np.zeros(12)
            for iv in intervals:
                template[(root + iv) % 12] = 1.0
            score = float(np.dot(chroma_frame, template))
            if score > best_score:
                best_score = score
                best_label = PITCH_CLASSES[root] + qual
    return best_label


def estimate_chords(y: np.ndarray, sr: int, beat_times: np.ndarray):
    """Beat-synchronous chord guess. Returns a list of {start,end,chord}."""
    if beat_times is None or len(beat_times) < 2:
        return [], ""
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
    frame_times = librosa.times_like(chroma, sr=sr)

    chords = []
    labels = []
    for i in range(len(beat_times) - 1):
        t0, t1 = beat_times[i], beat_times[i + 1]
        mask = (frame_times >= t0) & (frame_times < t1)
        if not np.any(mask):
            continue
        seg = np.mean(chroma[:, mask], axis=1)
        seg = seg / (np.max(seg) + 1e-9)
        label = _triad_for_chroma(seg)
        chords.append({"start_sec": float(t0), "end_sec": float(t1), "chord": label})
        labels.append(label)

    # Collapse consecutive duplicates for a readable summary (first 8 unique-ish).
    summary = []
    for lab in labels:
        if not summary or summary[-1] != lab:
            summary.append(lab)
    progression_summary = "-".join(summary[:8])
    return chords, progression_summary


def estimate_swing(onset_env: np.ndarray, sr: int, hop_length: int, beat_frames: np.ndarray):
    """Rough swing estimate: how off-grid the mid-beat onsets sit (0=straight,1=heavy swing)."""
    if beat_frames is None or len(beat_frames) < 3:
        return 0.0
    diffs = np.diff(beat_frames)
    if len(diffs) == 0:
        return 0.0
    # Coefficient of variation of inter-beat intervals as a proxy.
    cv = float(np.std(diffs) / (np.mean(diffs) + 1e-9))
    return _clamp01(cv * 2.0)


def extract_features(y: np.ndarray, sr: int, stems: dict | None = None) -> dict:
    """Main entry point. `y` is mono float32. `stems` optional: {name: (signal, sr)}."""
    duration = float(len(y) / sr)
    hop_length = 512

    # --- Rhythm ---
    onset_env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop_length)
    tempo, beat_frames = librosa.beat.beat_track(
        onset_envelope=onset_env, sr=sr, hop_length=hop_length
    )
    tempo = float(np.atleast_1d(tempo)[0])
    beat_times = librosa.frames_to_time(beat_frames, sr=sr, hop_length=hop_length)
    swing = estimate_swing(onset_env, sr, hop_length, beat_frames)

    groove_tags = []
    if tempo >= 125:
        groove_tags.append("driving")
    elif tempo <= 85:
        groove_tags.append("laid-back")
    groove_tags.append("swung" if swing > 0.35 else "straight")

    # --- Drums (use drums stem if available) ---
    drum_signal = y
    if stems and "drums" in stems:
        drum_signal = stems["drums"][0]
    drum_onsets = librosa.onset.onset_detect(
        y=drum_signal, sr=sr, hop_length=hop_length, backtrack=True
    )
    n_bars = max(1.0, (tempo / 60.0) * duration / 4.0)
    density_hits_per_bar = float(len(drum_onsets) / n_bars)

    # Spectral split for kick/snare/hat emphasis.
    S = np.abs(librosa.stft(drum_signal, n_fft=2048, hop_length=hop_length))
    freqs = librosa.fft_frequencies(sr=sr, n_fft=2048)
    low = S[freqs < 150].sum()
    mid = S[(freqs >= 150) & (freqs < 2000)].sum()
    high = S[freqs >= 6000].sum()
    tot = low + mid + high + 1e-9
    kick_emphasis = _clamp01(low / tot * 1.6)
    snare_emphasis = _clamp01(mid / tot * 1.2)
    hihat_activity = _clamp01(high / tot * 2.2)

    onset_strength_norm = _clamp01(float(np.percentile(onset_env, 90) / (np.mean(onset_env) + 1e-9) - 1) / 3)

    # --- Harmony ---
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
    chroma_mean = np.mean(chroma, axis=1)
    key_str, key_conf = estimate_key(chroma_mean)
    chords, progression_summary = estimate_chords(y, sr, beat_times)

    # --- Timbre / mix ---
    centroid = float(np.mean(librosa.feature.spectral_centroid(y=y, sr=sr)))
    nyq = sr / 2.0
    brightness = _clamp01(centroid / nyq)

    Sfull = np.abs(librosa.stft(y, n_fft=2048, hop_length=hop_length))
    bass_weight = _clamp01(float(Sfull[freqs < 200].sum() / (Sfull.sum() + 1e-9)) * 2.0)

    rms = librosa.feature.rms(y=y)[0]
    rms_mean = float(np.mean(rms))
    rms_db = float(20 * np.log10(rms_mean + 1e-9))
    p95 = float(np.percentile(rms, 95))
    p20 = float(np.percentile(rms, 20))
    dynamic_range_db = float(20 * np.log10((p95 + 1e-9) / (p20 + 1e-9)))
    compression_amount = _clamp01(1.0 - dynamic_range_db / 14.0)

    vocal_presence = 0.0
    if stems and "vocals" in stems:
        v = stems["vocals"][0]
        v_energy = float(np.mean(librosa.feature.rms(y=v)[0]))
        vocal_presence = _clamp01(v_energy / (rms_mean + 1e-9))

    energy_level = _clamp01((rms_db + 40) / 40.0)

    return {
        "technical": {
            "duration_sec": round(duration, 2),
            "sample_rate": int(sr),
        },
        "rhythm": {
            "tempo_bpm": round(tempo, 1),
            "time_signature": "4/4 (assumed)",
            "swing_amount_0_1": round(swing, 3),
            "groove_tags": groove_tags,
            "beat_count": int(len(beat_times)),
        },
        "drums": {
            "drum_hit_strength_0_1": round(onset_strength_norm, 3),
            "density_hits_per_bar": round(density_hits_per_bar, 2),
            "kick_emphasis_0_1": round(kick_emphasis, 3),
            "snare_emphasis_0_1": round(snare_emphasis, 3),
            "hihat_activity_0_1": round(hihat_activity, 3),
        },
        "harmony": {
            "key": key_str,
            "key_confidence_0_1": round(key_conf, 3),
            "chords": chords[:64],
            "progression_summary": progression_summary,
        },
        "timbre_mix": {
            "brightness_0_1": round(brightness, 3),
            "bass_weight_0_1": round(bass_weight, 3),
            "vocal_presence_0_1": round(vocal_presence, 3),
            "energy_0_1": round(energy_level, 3),
            "dynamic_range_db": round(dynamic_range_db, 2),
            "loudness_rms_db": round(rms_db, 2),
            "compression_amount_0_1": round(compression_amount, 3),
        },
    }
