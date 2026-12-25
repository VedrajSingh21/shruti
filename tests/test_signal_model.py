"""Signal model regression and scope tests using original non-speech fixtures."""

import hashlib
import io
import math
import random
import struct
import wave

import pytest
from typer.testing import CliRunner

from shruti.acoustic_model import LABELS, MAX_WINDOWS, inspect_signal, model_info
from shruti.cli import app


def fixture(kind, seconds=0.8):
    rng = random.Random(71131)
    stream = io.BytesIO()
    with wave.open(stream, "wb") as wav:
        wav.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        vals = []
        for i in range(round(seconds * 8000)):
            x = (
                0
                if kind == "quiet_signal"
                else 0.18 * math.sin(2 * math.pi * 233 * i / 8000)
                if kind == "periodic_signal"
                else 0.12 * rng.uniform(-1, 1)
            )
            vals.append(struct.pack("<h", round(x * 32768)))
        wav.writeframes(b"".join(vals))
    return stream.getvalue()


@pytest.mark.parametrize("label", LABELS)
def test_independent_signal_windows(label):
    raw = fixture(label)
    result = inspect_signal(raw)
    assert result["audio_sha256"] == hashlib.sha256(raw).hexdigest()
    assert result["counts"][label] >= 8
    assert result["evaluated_windows"] == 10
    assert sum(result["counts"].values()) == 10
    assert all(0 <= w["model_score"] <= 1 for w in result["windows"])
    assert result == inspect_signal(raw)


def test_model_metadata_and_test_set():
    info = model_info()
    assert len(info["sha256"]) == 64
    assert info["training"]["synthetic_only"]
    assert info["training"]["unique_pcm_windows"] == 2040
    assert len(set(info["training"]["split_seeds"].values())) == 3
    e = info["evaluation"]["held_out"]
    assert e["count"] == 480
    assert e["accuracy_including_abstentions"] >= 0.9
    assert e["accepted"] >= e["correct"]
    assert sum(sum(row.values()) for row in e["confusion"].values()) == e["count"]
    assert "not validated" in info["scope"].lower()


def test_window_bounds_and_short_audio():
    short = inspect_signal(fixture("quiet_signal", 0.04))
    assert short["evaluated_windows"] == 0
    result = inspect_signal(fixture("quiet_signal", 60))
    assert result["total_full_windows"] == 750
    assert result["evaluated_windows"] == MAX_WINDOWS
    assert result["windows"][0]["start_seconds"] == 0
    assert result["windows"][-1]["end_seconds"] == 60
    with pytest.raises(ValueError):
        inspect_signal(b"not a WAV")


def test_cli_commands(tmp_path):
    path = tmp_path / "sample.wav"
    path.write_bytes(fixture("periodic_signal"))
    runner = CliRunner()
    assert runner.invoke(app, ["model-info"]).exit_code == 0
    inspected = runner.invoke(app, ["model-inspect", str(path)])
    assert inspected.exit_code == 0, inspected.output
    assert "shruti-signal-v1" in inspected.output
    assert runner.invoke(app, ["model-inspect", str(tmp_path / "missing.wav")]).exit_code == 2
