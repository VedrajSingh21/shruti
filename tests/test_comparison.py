"""Synthetic measured records only; no recordings, providers, or invented findings."""

from __future__ import annotations

import csv
import io
import json

import pytest

from shruti.comparison import compare_audio, comparison_csv, comparison_json


def _analysis(**metrics):
    return {
        "version": "acoustics-v1",
        "duration_seconds": 4.0,
        "sample_rate": 16000,
        "channels": 1,
        "metrics": {
            "rms_dbfs": -20.0,
            "peak_dbfs": -10.0,
            "clipping_ratio": 0.0,
            "silence_ratio": 0.1,
            "speech_like_ratio": 0.9,
            "pause_count": 2,
            "mean_pause_seconds": 0.2,
            "median_pitch_hz": 180.0,
            "pitch_min_hz": 150.0,
            "pitch_max_hz": 200.0,
            "intensity_range_db": 12.0,
            **metrics,
        },
        "pauses": [{"start": 1.0, "end": 1.1}, {"start": 2.0, "end": 2.3}],
        "breath_candidates": [{"start": 0.2, "end": 0.4, "verification": "unverified"}],
        "warnings": ["synthetic fixture"],
    }


def _row(report, key):
    return next(row for row in report["metrics"] if row["key"] == key)


def test_measurements_have_exact_signed_deltas_and_units():
    a = _analysis()
    b = _analysis(silence_ratio=0.3, rms_dbfs=-23.5, pause_count=4, median_pitch_hz=None)
    report = compare_audio(
        a,
        b,
        context={
            "comparison_type": "human / synthetic",
            "text_matched": True,
            "secret": "not-in-report",
        },
    )
    assert report["schema_version"] == "comparison-v1"
    assert _row(report, "silence_ratio") == {
        "key": "silence_ratio",
        "label": "Estimated silence fraction",
        "unit": "ratio",
        "left": 0.1,
        "right": 0.3,
        "delta": 0.2,
        "left_statistic": "recording",
        "right_statistic": "recording",
    }
    assert _row(report, "rms_dbfs")["delta"] == -3.5
    assert _row(report, "pause_count")["delta"] == 2
    assert _row(report, "median_pitch_hz")["right"] is None
    assert _row(report, "median_pitch_hz")["delta"] is None
    assert report["context"] == {"comparison_type": "human / synthetic", "text_matched": True}
    assert "not-in-report" not in comparison_json(report)
    assert "quality score" in " ".join(report["limitations"])


def test_events_distinguish_candidates_from_actual_manual_annotations():
    a = _analysis()
    b = _analysis()
    b["pauses"] = []
    b["breath_candidates"] = []
    annotations = [
        {"id": "v1", "status": "verified", "start_seconds": 0.1, "end_seconds": 0.3},
        {"id": "v1", "status": "verified", "start_seconds": 0.1, "end_seconds": 0.3},
        {"id": "v2", "status": "verified", "start": 0.4, "end": 0.8},
        {"status": "rejected", "start": 0.2, "end": 0.3},
        {"status": "verified", "duration_seconds": 1},  # not an interval
        {"status": "verified", "start": 1, "end": 0},
        {"status": "unresolved"},
        {"status": {"malformed": True}},
    ]
    report = compare_audio(a, b, left_annotations=annotations)
    assert report["events"]["left"]["pauses"]["count"] == 2
    assert report["events"]["left"]["pauses"]["total_duration_seconds"] == 0.4
    assert report["events"]["left"]["pauses"]["median_duration_seconds"] == 0.2
    assert report["events"]["left"]["breath_candidates"]["count"] == 1
    assert report["events"]["right"]["pauses"]["count"] == 0
    assert report["events"]["right"]["breath_candidates"]["mean_duration_seconds"] is None
    review = report["events"]["left"]["manual_breath_review"]
    assert review["provided"] is True
    assert review["verified"] == 2
    assert review["rejected"] == 1
    assert review["unresolved"] == 4
    assert review["verified_regions"]["mean_duration_seconds"] == 0.3
    assert review["verified_regions"]["total_duration_seconds"] == 0.6
    assert report["events"]["right"]["manual_breath_review"]["verified"] is None
    # A declared candidate on its own is not a verified human breath.
    assert compare_audio(a, b)["events"]["left"]["manual_breath_review"]["verified"] is None


def test_profile_statistics_and_unknown_metrics_are_explicit():
    profile = {
        "version": "acoustics-v1",
        "sample_count": 3,
        "metrics": {
            "duration_seconds": {"median": 4.2, "mean": 4.0},
            "median_pitch_hz": {"median": 175, "mean": 172.5},
            "rms_dbfs": {"mean": -18.0},
            "silence_ratio": {"median": float("nan")},
            "pause_count": True,
        },
    }
    report = compare_audio(profile, _analysis(), left_label="Profile")
    assert report["left"]["sample_count"] == 3
    assert _row(report, "median_pitch_hz")["left"] == 175
    assert _row(report, "median_pitch_hz")["left_statistic"] == "median"
    assert _row(report, "duration_seconds")["delta"] == -0.2
    assert _row(report, "rms_dbfs")["left_statistic"] == "mean"
    assert _row(report, "silence_ratio")["left"] is None
    assert _row(report, "pause_count")["left"] is None
    assert _row(report, "peak_dbfs")["delta"] is None
    assert report["events"]["left"]["pauses"]["count"] is None
    assert "profile aggregate" in " ".join(report["limitations"])
    assert "NaN" not in comparison_json(report)


def test_exports_are_stable_safe_and_include_event_metrics():
    a = _analysis()
    b = _analysis()
    report = compare_audio(a, b, left_label="=SUM(1,2)", context={"left_source": "@formula"})
    encoded = comparison_json(report)
    assert encoded == comparison_json(
        compare_audio(a, b, left_label="=SUM(1,2)", context={"left_source": "@formula"})
    )
    assert json.loads(encoded) == report
    exported = comparison_csv(report)
    assert exported == comparison_csv(report)
    rows = list(csv.DictReader(io.StringIO(exported)))
    assert any(row["section"] == "breath_candidates" and row["metric"] == "count" for row in rows)
    assert any(
        row["section"] == "manual_breath_review"
        and row["metric"] == "verified"
        and row["left"] == ""
        and row["right"] == ""
        for row in rows
    )
    label = next(row for row in rows if row["section"] == "metadata" and row["metric"] == "label")
    assert label["left"] == "'=SUM(1,2)"
    context = next(row for row in rows if row["section"] == "context")
    assert context["left"] == "'@formula"
    assert any(row["section"] == "limitation" for row in rows)
    assert any(row["metric"] == "report_sha256" and len(row["left"]) == 64 for row in rows)


def test_incompatible_inputs_are_explicit_and_not_coerced():
    a = _analysis(median_pitch_hz=float("inf"), peak_dbfs="123")
    b = _analysis()
    b["sample_rate"] = 48000
    b["version"] = "another-method"
    report = compare_audio(a, b)
    assert _row(report, "median_pitch_hz")["delta"] is None
    assert _row(report, "peak_dbfs")["left"] is None
    assert "versions" in " ".join(report["limitations"])
    assert "Sampling rate" in " ".join(report["limitations"])
    with pytest.raises(ValueError):
        compare_audio([], b)


def test_hub_profile_records_shared_rate_and_provenance():
    sources = [
        {
            "sample_id": "a" * 32,
            "sha256": "b" * 64,
            "analysis_version": "acoustics-v1",
            "sample_rate": 16000,
            "channels": 1,
        },
        {
            "sample_id": "c" * 32,
            "sha256": "d" * 64,
            "analysis_version": "acoustics-v1",
            "sample_rate": 16000,
            "channels": 1,
        },
    ]
    profile = {
        "kind": "acoustic_reference",
        "sources": sources,
        "metrics": {
            "duration_seconds": {"mean": 3.5, "min": 3, "max": 4, "count": 2},
            "rms_dbfs": {"mean": -24, "min": -28, "max": -20, "count": 2},
        },
    }
    report = compare_audio(
        profile,
        _analysis(),
        context={
            "right_id": "f" * 32,
            "right_sha256": "e" * 64,
            "left_sha256": "not-a-digest",
        },
    )
    assert report["left"]["sample_count"] == 2
    assert report["left"]["analysis_version"] == "acoustics-v1"
    assert _row(report, "sample_rate")["left"] == 16000
    assert _row(report, "channels")["left_statistic"] == "common"
    assert _row(report, "duration_seconds")["delta"] == 0.5
    assert report["left"]["profile_source_refs"] == [
        {"sample_id": "a" * 32, "sha256": "b" * 64},
        {"sample_id": "c" * 32, "sha256": "d" * 64},
    ]
    assert len(report["left"]["input_sha256"]) == 64
    assert report["context"] == {"right_id": "f" * 32, "right_sha256": "e" * 64}
    profile["sources"][1]["sample_rate"] = 44100
    assert _row(compare_audio(profile, _analysis()), "sample_rate")["left"] is None


def test_manual_conflicts_exclude_duplicate_or_disputed_intervals_from_verified_region_counts():
    annotations = [
        {"id": "1", "label": "verified", "start_seconds": 0.1, "end_seconds": 0.2},
        {"id": "2", "label": "verified", "start_seconds": 0.1, "end_seconds": 0.2},
        {"id": "3", "label": "verified", "start_seconds": 0.4, "end_seconds": 0.6},
        {"id": "4", "label": "rejected", "start_seconds": 0.4, "end_seconds": 0.6},
    ]
    review = compare_audio(_analysis(), _analysis(), left_annotations=annotations)["events"][
        "left"
    ]["manual_breath_review"]
    assert review["verified"] == 3  # annotation records, not unique acoustic events
    assert review["rejected"] == 1
    assert review["conflicting_regions"] == 1
    assert review["verified_regions"]["count"] == 1
    assert review["verified_regions"]["total_duration_seconds"] == 0.1


def test_candidate_region_variability_and_settings_are_descriptive():
    a, b = _analysis(candidate_breath_count=2), _analysis(candidate_breath_count=1)
    a["settings"] = {
        "silence_threshold_dbfs": -45,
        "pitch_search_hz": [65, 500],
        "secret": "not exported",
    }
    b["settings"] = {"silence_threshold_dbfs": -40, "pitch_search_hz": [65, 500]}
    a["breath_candidates"] = [
        {"start": 0.1, "end": 0.2, "mean_dbfs": -34.0},
        {"start": 0.4, "end": 0.7, "mean_dbfs": -30.0},
    ]
    report = compare_audio(a, b)
    candidate = report["events"]["left"]["breath_candidates"]
    assert candidate["count"] == 2
    assert candidate["min_duration_seconds"] == 0.1
    assert candidate["max_duration_seconds"] == 0.3
    assert candidate["duration_stddev_seconds"] == pytest.approx(0.141421356)
    assert candidate["mean_region_dbfs"] == -32
    assert candidate["region_level_range_db"] == 4
    assert _row(report, "candidate_breath_count")["delta"] == -1
    assert report["left"]["analysis_settings"] == {
        "silence_threshold_dbfs": -45,
        "pitch_search_hz": [65, 500],
    }
    assert "thresholds differ" in " ".join(report["limitations"])
    assert "not exported" not in comparison_json(report)
