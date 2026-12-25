"""Synthetic acoustic fixtures test repeated-series grouping, not real speech."""

from __future__ import annotations

import csv
import io
import json

import pytest

from shruti.stress import analyze_series, stress_csv, stress_json


def sample(
    n, source="human", *, duration=4.0, metrics=None, candidates=None, annotations=None, digest=None
):
    return {
        "id": f"{n:032x}",
        "name": f"Recording {n}",
        "source": source,
        "sha256": digest or f"{n:064x}",
        "transcript": "Private transcript not exported",
        "analysis": {
            "version": "acoustics-v1",
            "duration_seconds": duration,
            "sample_rate": 16000,
            "channels": 1,
            "metrics": {
                "median_pitch_hz": 180,
                "rms_dbfs": -20,
                "pause_count": 1,
                **(metrics or {}),
            },
            "settings": {"clipping_abs_threshold": 0.999, "energy_frame_ms": 20},
            "pauses": [{"start": 1, "end": 1.2, "duration_seconds": 0.2}],
            "breath_candidates": candidates if candidates is not None else [],
            "pitch": [{"hz": 180, "time": 0}],
        },
        "annotations": annotations if annotations is not None else [],
    }


def test_recording_groups_and_pooled_region_distributions():
    a = sample(
        1,
        metrics={"median_pitch_hz": 150, "rms_dbfs": -24},
        candidates=[{"start": 0.1, "end": 0.2, "mean_dbfs": -35}],
    )
    b = sample(
        2,
        metrics={"median_pitch_hz": 190, "rms_dbfs": -20},
        candidates=[
            {"start": 0.2, "end": 0.5, "mean_dbfs": -31},
            {"start": 0.6, "end": 0.8, "mean_dbfs": -32},
        ],
    )
    c = sample(3, "synthetic", metrics={"median_pitch_hz": 200, "rms_dbfs": None})
    result = analyze_series([a, b, c], name="Breath variability")
    assert result["schema_version"] == "stress-v1"
    assert result["recording_count"] == result["unique_audio_count"] == 3
    assert [r["ordinal"] for r in result["recordings"]] == [1, 2, 3]
    human = result["groups"]["human"]
    assert human["recording_count"] == 2
    pitch = human["measurements"]["median_pitch_hz"]
    assert pitch == {
        "count": 2,
        "unavailable_count": 0,
        "mean": 170.0,
        "min": 150,
        "max": 190,
        "stddev": pytest.approx(28.284271),
    }
    regions = human["regions"]["breath_candidates"]
    assert regions["region_count"] == 3
    assert regions["count_per_recording"]["mean"] == 1.5
    assert regions["duration_seconds"]["mean"] == pytest.approx(0.2)
    assert regions["duration_seconds"]["stddev"] == pytest.approx(0.1)
    assert regions["level_dbfs"]["mean"] == pytest.approx(-98 / 3)
    assert regions["level_dbfs"]["min"] == -35
    assert result["groups"]["synthetic"]["measurements"]["median_pitch_hz"]["stddev"] is None
    assert result["groups"]["synthetic"]["measurements"]["rms_dbfs"]["count"] == 0
    assert result["groups"]["synthetic"]["regions"]["breath_candidates"]["region_count"] == 0
    assert result["groups"]["unknown"]["regions"]["breath_candidates"]["region_count"] is None
    assert result["groups"]["unknown"]["recording_count"] == 0
    assert result["overall"]["regions"]["pauses"]["region_count"] == 3
    assert "Private transcript" not in stress_json(result)


def test_manual_verified_intervals_are_distinct_nonconflicted_and_optional():
    a = sample(
        1,
        annotations=[
            {"id": "1", "label": "verified", "start_seconds": 0.1, "end_seconds": 0.3},
            {"id": "2", "label": "verified", "start_seconds": 0.1, "end_seconds": 0.3},
            {"id": "3", "label": "verified", "start_seconds": 0.4, "end_seconds": 0.7},
            {"id": "4", "label": "rejected", "start_seconds": 0.4, "end_seconds": 0.7},
            {"id": "5", "label": "verified", "start_seconds": 4.1, "end_seconds": 4.2},
            {
                "id": "6",
                "label": "verified",
                "start_seconds": 0.2,
                "end_seconds": 0.3,
                "sample_id": "a" * 32,
            },
        ],
    )
    b = sample(2)
    result = analyze_series([a, b])
    first, second = result["recordings"]
    assert first["events"]["verified_breaths"] == [
        {
            "start_seconds": 0.1,
            "end_seconds": 0.3,
            "duration_seconds": 0.2,
            "mean_dbfs": None,
        }
    ]
    review = first["events"]["manual_breath_review"]
    assert review["verified"] == 3
    assert review["rejected"] == 1
    assert review["unresolved"] == 1
    assert review["conflicting_regions"] == 1
    assert first["events"]["invalid_intervals"]["manual_annotations"] == 2
    assert second["events"]["verified_breaths"] is None
    regions = result["groups"]["human"]["regions"]["verified_breaths"]
    assert regions["recordings_with_data"] == 1
    assert regions["recordings_without_data"] == 1
    assert regions["region_count"] == 1
    assert regions["count_per_recording"]["mean"] == 1.0
    assert regions["duration_seconds"]["stddev"] is None


def test_missing_metrics_and_unavailable_intervals_do_not_become_zero():
    a = sample(1, "unknown", metrics={"median_pitch_hz": float("inf"), "rms_dbfs": True})
    b = sample(2, "unknown", metrics={"median_pitch_hz": None, "rms_dbfs": -20})
    a["analysis"].pop("breath_candidates")
    a["analysis"].pop("pauses")
    a.pop("annotations")
    b["analysis"]["pauses"] = [{"start": 0.2, "end": 100}]
    report = analyze_series([a, b])
    first, second = report["recordings"]
    assert first["analysis_sha256"] is None
    assert first["metrics"]["rms_dbfs"] is None
    assert first["events"]["breath_candidates"] is None
    assert first["events"]["manual_breath_review"]["provided"] is False
    assert second["events"]["invalid_intervals"]["pauses"] == 1
    unknown = report["groups"]["unknown"]
    assert unknown["measurements"]["median_pitch_hz"]["count"] == 0
    assert unknown["measurements"]["median_pitch_hz"]["unavailable_count"] == 2
    assert unknown["regions"]["breath_candidates"]["recordings_without_data"] == 1
    assert unknown["regions"]["breath_candidates"]["region_count"] == 0
    assert "Infinity" not in stress_json(report)


def test_repeated_hashes_are_reported_and_conditions_not_asserted():
    a, b = sample(1), sample(2, "synthetic", digest=f"{1:064x}")
    b["analysis"]["version"] = "another-version"
    b["analysis"]["settings"]["energy_frame_ms"] = 40
    b["analysis"]["sample_rate"] = 48000
    report = analyze_series([a, b], context={"text_matched": True, "conditions_matched": "guess"})
    assert report["unique_audio_count"] == 1
    assert report["recording_count"] == 2
    assert report["duplicate_audio"] == [
        {
            "sha256": "0" * 63 + "1",
            "sample_ids": [a["id"], b["id"]],
            "source_types": ["human", "synthetic"],
        }
    ]
    assert report["context"]["operator_attested"]["text_matched"] is True
    assert report["context"]["operator_attested"]["conditions_matched"] is None
    assert report["context"]["independently_verified"] is False
    text = " ".join(report["limitations"])
    assert "mixed or missing" in text
    assert "thresholds differ" in text
    assert "channel counts differ" in text
    assert "independence is not established" in text


def test_csv_and_json_are_stable_and_preserve_provenance():
    a, b = sample(1), sample(2)
    a["name"] = "=formula()"
    report = analyze_series([a, b], name="@title")
    encoded = stress_json(report)
    exported = stress_csv(report)
    assert json.loads(encoded) == report
    assert encoded == stress_json(analyze_series([a, b], name="@title"))
    assert exported == stress_csv(report)
    rows = list(csv.DictReader(io.StringIO(exported)))
    assert (
        next(r for r in rows if r["section"] == "metadata" and r["metric"] == "name")["value"]
        == "'@title"
    )
    assert (
        next(r for r in rows if r["section"] == "recording_metadata" and r["metric"] == "name")[
            "value"
        ]
        == "'=formula()"
    )
    assert any(
        r["section"] == "group_measurements"
        and r["metric"] == "median_pitch_hz"
        and r["source"] == "human"
        and r["count"] == "2"
        for r in rows
    )
    assert any(
        r["section"] == "pauses" and r["metric"] == "duration_seconds" and r["start_seconds"] == "1"
        for r in rows
    )
    assert any(
        r["section"] == "metadata" and r["metric"] == "report_sha256" and len(r["value"]) == 64
        for r in rows
    )
    assert not any("Private transcript" in r["notes"] for r in rows)


def test_invalid_inputs_fail_closed():
    with pytest.raises(ValueError, match="Select two"):
        analyze_series([sample(1)])
    with pytest.raises(ValueError, match="Select two"):
        analyze_series([sample(n) for n in range(1, 34)])
    with pytest.raises(ValueError, match="distinct"):
        analyze_series([sample(1), sample(1)])
    bad = sample(2)
    bad["id"] = "../../../not-a-sample"
    with pytest.raises(ValueError, match="identifier"):
        analyze_series([sample(1), bad])
    bad = sample(2)
    bad["sha256"] = "unknown"
    with pytest.raises(ValueError, match="audio digest"):
        analyze_series([sample(1), bad])


def test_real_dsp_and_persisted_hub_shape(tmp_path):
    import io
    import struct
    import wave

    from shruti.acoustics import analyze_wav
    from shruti.workspace.hub import HubDB

    def test_signal(frames):
        # Non-speech PCM fixture: verifies plumbing only, not voice behavior.
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as writer:
            writer.setnchannels(1)
            writer.setsampwidth(2)
            writer.setframerate(8000)
            writer.writeframes(struct.pack("<h", 0) * frames)
        return buffer.getvalue()

    hub = HubDB(tmp_path / "hub.sqlite3")
    dataset = hub.create_dataset("Artificial stress test")
    samples = []
    for i, frames in enumerate((4000, 6000), start=1):
        raw = test_signal(frames)
        saved = hub.add_sample(
            dataset["id"],
            f"Fixture {i}",
            raw,
            analyze_wav(raw),
            source="synthetic",
            rights_confirmed=True,
        )
        samples.append(hub.sample(saved["id"]))
    report = analyze_series(samples)
    assert report["groups"]["synthetic"]["recording_count"] == 2
    assert report["groups"]["synthetic"]["measurements"]["duration_seconds"]["mean"] == 0.625
    assert report["groups"]["synthetic"]["measurements"]["median_pitch_hz"]["count"] == 0
    assert report["groups"]["synthetic"]["regions"]["verified_breaths"]["region_count"] is None
    assert report["unique_audio_count"] == 2
    assert report["recordings"][0]["sha256"] == samples[0]["sha256"]
