"""The first-run demo uses reproducible calibration fixtures, never model output."""

from __future__ import annotations

from shruti.acoustics import analyze_wav
from shruti.workspace.demo import DEMO_DESCRIPTION, SIGNALS, calibration_signal, seed_demo
from shruti.workspace.hub import HubDB


def test_demo_idempotent_and_measured(tmp_path):
    hub = HubDB(tmp_path / "hub.sqlite3")
    unrelated = hub.create_dataset("Existing user dataset")
    first = seed_demo(hub, analyze_wav)
    again = seed_demo(hub, analyze_wav)
    assert first == again
    assert len(hub.datasets()) == 2
    assert hub.dataset(unrelated["id"])["sample_count"] == 0
    assert DEMO_DESCRIPTION == hub.dataset(first["dataset_id"])["description"]
    for sid, (_, frequency, gap) in zip(first["sample_ids"], SIGNALS):
        detail = hub.sample(sid)
        assert detail["source"] == "unknown" and detail["transcript"] == ""
        assert detail["annotations"] == []
        assert abs(detail["analysis"]["metrics"]["median_pitch_hz"] - frequency) < 3
        assert any(abs(p["duration_seconds"] - gap) < 0.1 for p in detail["analysis"]["pauses"])
        assert hub.read_audio(sid) == calibration_signal(frequency, gap)
    hub.delete_sample(first["sample_ids"][1])
    repaired = seed_demo(hub, analyze_wav)
    assert repaired["sample_ids"][0] == first["sample_ids"][0]
    assert len(hub.samples(first["dataset_id"])) == 2
