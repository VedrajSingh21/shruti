"""Original artificial calibration signals for the guided product tour.

The signals are deliberately non-speech and non-musical. They illustrate measured
waveform, frequency and gap behavior, never human or AI voice performance.
"""

from __future__ import annotations

import hashlib
import io
import math
import struct
import wave

DEMO_NAME = "Explore Shruti · test signals"
DEMO_DESCRIPTION = "Built-in non-speech calibration fixtures (not Sarvam output, human speech or research evidence)."
DEMO_LICENSE = "Original artificial calibration signals; local demonstration only."
RATE = 16000
SIGNALS = (
    ("Demo signal A · 180 Hz / 0.30 s gap", 180, 0.30),
    ("Demo signal B · 240 Hz / 0.55 s gap", 240, 0.55),
)


def calibration_signal(frequency: int, gap: float) -> bytes:
    """Generate two bounded sine bursts separated by a known gap."""
    frames = []
    section = int(RATE * 0.65)
    gap_frames = int(RATE * gap)
    fade = int(RATE * 0.025)
    for _ in range(2):
        for i in range(section):
            envelope = min(1.0, i / fade, (section - 1 - i) / fade)
            frames.append(round(8500 * envelope * math.sin(2 * math.pi * frequency * i / RATE)))
        if len(frames) == section:
            frames.extend([0] * gap_frames)
    out = io.BytesIO()
    with wave.open(out, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes(struct.pack("<" + "h" * len(frames), *frames))
    return out.getvalue()


def seed_demo(hub, analyze):
    # Exact names *and* digest protect other user datasets and samples.
    dataset = next(
        (
            d
            for d in hub.datasets()
            if d["name"] == DEMO_NAME and d["description"] == DEMO_DESCRIPTION
        ),
        None,
    )
    if dataset is None:
        dataset = hub.create_dataset(DEMO_NAME, DEMO_DESCRIPTION, "und", DEMO_LICENSE)
    existing = hub.samples(dataset["id"])
    ids = []
    for name, frequency, gap in SIGNALS:
        raw = calibration_signal(frequency, gap)
        digest = hashlib.sha256(raw).hexdigest()
        current = next((s for s in existing if s["name"] == name and s["sha256"] == digest), None)
        if current is None:
            current = hub.add_sample(
                dataset["id"],
                name,
                raw,
                analyze(raw),
                source="unknown",
                rights_confirmed=True,
                transcript="",
                provenance={"origin": "upload"},
            )
        ids.append(current["id"])
    return {
        "dataset_id": dataset["id"],
        "sample_ids": ids,
        "notice": DEMO_DESCRIPTION,
    }
