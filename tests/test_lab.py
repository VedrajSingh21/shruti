from pathlib import Path

import pytest

from shruti.lab import eligible_pairs, plan_pair, read_pair, record_pair_review
from shruti.models import RunSettings, Sentence
from shruti.starter import prepare_pair
from shruti.store import Store, approved, sentence_digest


def test_review_and_budget_planning(tmp_path: Path):
    corpus = tmp_path / "sentences"
    prepare_pair(corpus)
    assert eligible_pairs(corpus) == [("P01", "number_format")]
    b, v = read_pair(corpus, "P01", "number_format")
    s = Store(tmp_path / "evidence")
    settings = RunSettings(model="fixture-model", speaker="fixture-voice")
    try:
        with pytest.raises(ValueError, match="review"):
            plan_pair(s, b, v, settings, "screening", {})
        with pytest.raises(ValueError, match="changed"):
            record_pair_review(corpus, b, v, "reviewer", ("bad", "bad"))
        assert (
            record_pair_review(
                corpus, b, v, "fixture-reviewer", (sentence_digest(b), sentence_digest(v))
            )
            == 2
        )
        b, v = read_pair(corpus, "P01", "number_format")
        assert approved(b) and approved(v)
        assert (
            record_pair_review(corpus, b, v, "other", (sentence_digest(b), sentence_digest(v))) == 0
        )
        plan = plan_pair(s, b, v, settings, "screening", {})
        assert plan["tts_cap"] == plan["asr_cap"] == 2 and not plan["reverse"]
        rid = s.start(b, settings.model_dump(mode="json"), "screening", plan["pair_id"])
        s.reserve(rid, "tts", 2)
        with pytest.raises(ValueError, match="budget"):
            plan_pair(s, b, v, settings, "screening", {})
        with pytest.raises(ValueError, match="incomplete|already attempted"):
            plan_pair(
                s,
                b,
                v,
                settings,
                "screening",
                {"SHRUTI_MAX_TTS_CALLS": "10", "SHRUTI_MAX_ASR_CALLS": "10"},
            )
    finally:
        s.close()


def test_confirmation_repeats_are_bounded_and_alternated(tmp_path: Path):
    corpus = tmp_path / "sentences"
    prepare_pair(corpus)
    b, v = read_pair(corpus, "P01", "number_format")
    record_pair_review(corpus, b, v, "fixture-reviewer", (sentence_digest(b), sentence_digest(v)))
    b, v = read_pair(corpus, "P01", "number_format")
    cfg = {"SHRUTI_MAX_TTS_CALLS": "12", "SHRUTI_MAX_ASR_CALLS": "12"}
    settings = RunSettings(model="fixture-model", speaker="fixture-voice")
    s = Store(tmp_path / "evidence")
    try:
        for repeat in range(5):
            p = plan_pair(s, b, v, settings, "confirmation", cfg)
            assert p["reverse"] == bool(repeat % 2)
            assert p["completed_repeats"] == repeat
            for sentence in (v, b) if p["reverse"] else (b, v):
                rid = s.start(
                    sentence, settings.model_dump(mode="json"), "confirmation", p["pair_id"]
                )
                s.reserve(rid, "tts", 12)
                s.reserve(rid, "asr", 12)
                s.event(rid, "asr", {"fixture": True})
        with pytest.raises(ValueError, match="complete"):
            plan_pair(s, b, v, settings, "confirmation", cfg)
    finally:
        s.close()


def test_pair_selector_rejects_held_or_mismatched_assertions(tmp_path: Path):
    prepare_pair(tmp_path)
    _, v = read_pair(tmp_path, "P01", "number_format")
    held = v.model_copy(update={"case_id": "P06"})
    (tmp_path / "P06-number_format.json").write_text(held.model_dump_json(), encoding="utf-8")
    with pytest.raises(ValueError):
        read_pair(tmp_path, "P06", "number_format")
    with pytest.raises(ValueError):
        read_pair(tmp_path, "../private", "number_format")
    p = tmp_path / "P01-number_format.json"
    payload = v.model_dump()
    payload["assertions"][0]["expected"] = "200"
    p.write_text(Sentence.model_validate(payload).model_dump_json(), encoding="utf-8")
    assert eligible_pairs(tmp_path) == []
