"""Turns the feature dict into an English Suno AI prompt."""
from __future__ import annotations


def _level(x: float, low: str, mid: str, high: str) -> str:
    if x < 0.33:
        return low
    if x < 0.66:
        return mid
    return high


def build_suno_prompt(f: dict) -> str:
    rhythm = f["rhythm"]
    drums = f["drums"]
    harmony = f["harmony"]
    tm = f["timbre_mix"]

    bpm = rhythm["tempo_bpm"]
    time_sig = rhythm["time_signature"]
    groove = ", ".join(rhythm["groove_tags"])
    swing = rhythm["swing_amount_0_1"]
    swing_text = _level(swing, "straight/no swing", "light swing", "heavy swing")

    drum_feel = _level(
        drums["drum_hit_strength_0_1"],
        "soft, rounded transients",
        "punchy drums",
        "very punchy, hard-hitting drums",
    )
    kick_level = _level(drums["kick_emphasis_0_1"], "light", "solid", "heavy")
    snare_level = _level(drums["snare_emphasis_0_1"], "subtle", "present", "cracking")
    hihat_level = _level(drums["hihat_activity_0_1"], "sparse", "steady", "busy")

    key = harmony["key"]
    prog = harmony["progression_summary"] or "diatonic progression"

    brightness_level = _level(tm["brightness_0_1"], "dark", "balanced", "bright")
    bass_level = _level(tm["bass_weight_0_1"], "light bass", "moderate bass", "bass-heavy")
    energy_level = _level(tm["energy_0_1"], "low energy / mellow", "medium energy", "high energy")
    comp_level = _level(
        tm["compression_amount_0_1"],
        "open and dynamic",
        "moderately compressed modern master",
        "loud, heavily compressed master",
    )
    vocal_level = _level(tm["vocal_presence_0_1"], "instrumental / minimal vocals", "vocals present", "vocal-forward")

    lines = [
        "Create an original track that matches the musical fingerprint of the reference (do NOT copy the melody).",
        "",
        f"Tempo: around {bpm:.0f} BPM, {time_sig}, {groove} groove, {swing_text}.",
        f"Key/harmony: {key}; progression feel: {prog}.",
        f"Drums: {drum_feel}; kick {kick_level}, snare {snare_level}, hi-hats {hihat_level}.",
        f"Low end: {bass_level}, tight and controlled.",
        f"Tone: {brightness_level} tonal balance, {energy_level}.",
        f"Vocals: {vocal_level}.",
        f"Mix/master: {comp_level}; keep the same overall energy and groove pocket.",
        "",
        "Style tags: " + ", ".join(
            rhythm["groove_tags"]
            + [brightness_level, bass_level, drum_feel.split(",")[0]]
        ),
    ]
    return "\n".join(lines)
