"""Synthetic PCM fixtures validate the DSP implementation, not speech quality."""

from __future__ import annotations

import io
import json
import math
import random
import struct
import wave

import pytest

from shruti.acoustics import (
    MAX_SPECTROGRAM_COLUMNS,
    MAX_TIMELINE_POINTS,
    MAX_WAV_BYTES,
    MAX_WAVEFORM_POINTS,
    analyze_wav,
)


def _wav(frames, *, rate=8000, channels=1, bits=16):
    buffer = io.BytesIO()
    data = b"".join(
        (bytes([v + 128]) if bits == 8 else int(v).to_bytes(bits // 8, "little", signed=True))
        for v in frames
    )
    with wave.open(buffer, "wb") as w:
        w.setparams((channels, bits // 8, rate, 0, "NONE", "not compressed"))
        w.writeframes(data)
    return buffer.getvalue()


def _tone(seconds, *, frequency=200, amplitude=0.5, rate=8000, bits=16):
    return [
        round(amplitude * ((1 << (bits - 1)) - 1) * math.sin(2 * math.pi * frequency * i / rate))
        for i in range(round(seconds * rate))
    ]


def _replace(raw, offset, replacement):
    return raw[:offset] + replacement + raw[offset + len(replacement) :]


def test_tone_silence_and_spectrogram_are_measured():
    rate = 16000
    samples = _tone(0.4, rate=rate) + [0] * 3200 + _tone(0.4, rate=rate)
    raw = _wav(samples, rate=rate)
    report = analyze_wav(raw)
    assert report["version"] == "acoustics-v1"
    assert report["duration_seconds"] == 1
    assert report["sample_rate"] == rate and report["analysis_sample_rate"] == 8000
    metrics = report["metrics"]
    assert metrics["median_pitch_hz"] == pytest.approx(200, abs=2)
    assert metrics["peak_dbfs"] == pytest.approx(-6.02, abs=0.2)
    assert metrics["silence_ratio"] == pytest.approx(0.2)
    assert metrics["speech_like_ratio"] == pytest.approx(0.8)
    assert report["pauses"] == [{"start": 0.4, "end": 0.6, "duration_seconds": 0.2}]
    assert report["breath_candidates"] == []
    wave_points = report["waveform"]
    assert len(wave_points) <= MAX_WAVEFORM_POINTS
    assert all(-1 <= p["min"] <= p["max"] <= 1 for p in wave_points)
    spec = report["spectrogram"]
    assert 1 <= len(spec["times"]) <= MAX_SPECTROGRAM_COLUMNS
    assert len(spec["values_db"]) == len(spec["times"])
    assert all(len(row) == len(spec["frequencies_hz"]) for row in spec["values_db"])
    row = spec["values_db"][10]
    strongest = spec["frequencies_hz"][row.index(max(row))]
    assert strongest == pytest.approx(200, abs=90)
    assert len(report["energy"]) <= MAX_TIMELINE_POINTS
    assert len(report["pitch"]) <= MAX_TIMELINE_POINTS
    # Deterministic, and every JSON number is finite.
    assert json.dumps(report, allow_nan=False) == json.dumps(analyze_wav(raw), allow_nan=False)


def test_silent_recording_reports_no_invented_pitch():
    report = analyze_wav(_wav([0] * 8000))
    metrics = report["metrics"]
    assert metrics["rms_dbfs"] == -120
    assert metrics["peak_dbfs"] == -120
    assert metrics["silence_ratio"] == 1
    assert metrics["median_pitch_hz"] is None
    assert metrics["pitch_min_hz"] is None
    assert metrics["candidate_breath_count"] == 0
    assert all(point["hz"] is None for point in report["pitch"])
    assert all(v == -120 for row in report["spectrogram"]["values_db"] for v in row)


def test_noise_like_candidate_is_explicitly_unverified():
    # Deterministic noise is not a breath recording. It is used solely to
    # validate the corresponding heuristic's unverified candidate contract.
    rng = random.Random(19)
    noise = [rng.randrange(-1100, 1100) for _ in range(1600)]
    raw = _wav(_tone(0.3) + noise + _tone(0.3))
    report = analyze_wav(raw)
    assert report["breath_candidates"], "quiet adjacent stochastic signal exercises heuristic"
    candidate = report["breath_candidates"][0]
    assert candidate["verification"] == "unverified"
    assert candidate["start"] == pytest.approx(0.3, abs=0.02)
    assert candidate["duration_seconds"] == pytest.approx(0.2, abs=0.04)
    assert any("unverified" in warning for warning in report["warnings"])
    assert report["metrics"]["candidate_breath_count"] == len(report["breath_candidates"])


@pytest.mark.parametrize("bits", [8, 16, 24, 32])
def test_pcm_bit_widths_and_full_scale(bits):
    maximum = (1 << (bits - 1)) - 1
    raw = _wav([maximum] * 800 + [-maximum - 1] * 800, bits=bits)
    report = analyze_wav(raw)
    assert report["bits_per_sample"] == bits
    assert report["metrics"]["clipping_ratio"] == pytest.approx(1.0)
    assert report["metrics"]["peak_dbfs"] == pytest.approx(0.0, abs=0.2)


def test_stereo_downmix_keeps_per_channel_clip_detection():
    mono = _tone(0.4, amplitude=0.9)
    frames = [value for sample in mono for value in (sample, -sample)]
    report = analyze_wav(_wav(frames, channels=2))
    assert report["channels"] == 2
    assert report["metrics"]["silence_ratio"] == 1
    assert any("out-of-phase" in warning for warning in report["warnings"])


def test_non_integer_rate_and_tiny_audio_have_bounded_times():
    report = analyze_wav(_wav([1] * 4, rate=44100))
    assert report["duration_seconds"] > 0
    assert all(p["time"] <= report["duration_seconds"] for p in report["energy"])
    assert report["metrics"]["median_pitch_hz"] is None


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda raw: raw[:40], "44 bytes"),
        (lambda raw: b"RIFX" + raw[4:], "RIFF/WAVE"),
        (lambda raw: raw[:-1], "RIFF size"),
        (lambda raw: raw + b"junk", "RIFF size"),
        (lambda raw: _replace(raw, 20, struct.pack("<H", 3)), "integer PCM"),
        (lambda raw: _replace(raw, 22, struct.pack("<H", 5)), "mono or stereo"),
        (lambda raw: _replace(raw, 24, struct.pack("<I", 4000)), "Sample rate"),
        (lambda raw: _replace(raw, 28, struct.pack("<I", 1)), "alignment"),
        (lambda raw: _replace(raw, 32, struct.pack("<H", 1)), "alignment"),
        (lambda raw: _replace(raw, 40, struct.pack("<I", 0xFFFFFFFF)), "Truncated"),
    ],
)
def test_malformed_and_unsupported_wavs_rejected(mutate, message):
    valid = _wav([0] * 100)
    with pytest.raises(ValueError, match=message):
        analyze_wav(mutate(valid))


def test_exact_incomplete_pcm_frame_rejected():
    valid = _wav([0] * 100)
    data = bytearray(valid[:-1])
    data[4:8] = struct.pack("<I", len(data) - 8)
    data[40:44] = struct.pack("<I", len(data) - 44)
    with pytest.raises(ValueError, match="complete"):
        analyze_wav(bytes(data))


def test_size_and_duration_caps_reject_before_analysis():
    with pytest.raises(ValueError, match="16 MiB"):
        analyze_wav(b"X" * (MAX_WAV_BYTES + 1))
    # 8-bit mono can exceed the duration cap without exceeding the byte cap.
    with pytest.raises(ValueError, match="60 seconds"):
        analyze_wav(_wav([0] * 480001, bits=8))
    with pytest.raises(ValueError, match="non-empty"):
        analyze_wav(_wav([]))


def test_ancillary_wav_chunk_is_accepted_without_analysis_side_effect():
    raw = _wav(_tone(0.1))
    # Add a padded unknown chunk between standard fmt and data.
    padded = raw[:36] + b"JUNK" + struct.pack("<I", 3) + b"abc\x00" + raw[36:]
    padded = _replace(padded, 4, struct.pack("<I", len(padded) - 8))
    assert analyze_wav(padded) == analyze_wav(raw)
