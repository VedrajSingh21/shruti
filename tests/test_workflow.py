import base64
import io
import json
import wave

import httpx
import pytest

from shruti.experiment import matched_report, run_one
from shruti.models import RunSettings, Sentence
from shruti.provider import ProviderError, Sarvam
from shruti.store import Store, approved, sentence_digest


def fixture(rep="baseline", review=True):
    x = Sentence(
        case_id="EX01",
        representation=rep,
        text="आपकी किस्त सौ रुपये है।" if rep == "baseline" else "आपकी किस्त ₹100 है।",
        assertions=[
            {
                "type": "currency",
                "target_role": "installment",
                "expected": "100",
                "unit": "INR",
                "anchors": ["आपकी किस्त"],
            }
        ],
    )
    if review:
        x = Sentence.model_validate(
            {
                **x.model_dump(exclude={"review"}),
                "review": {
                    "reviewer": "fixture-reviewer",
                    "approved_at": "2026-12-25T00:00:00Z",
                    "independent_human": True,
                    "approved": True,
                    "sentence_sha256": sentence_digest(x),
                },
            }
        )
    return x


def test_review_hash():
    x = fixture()
    assert approved(x)
    x.text += " बदला"
    assert not approved(x)


def test_no_key_or_request_on_unreviewed(tmp_path):
    calls = []
    api = Sarvam("test-placeholder", httpx.MockTransport(lambda r: calls.append(r)))
    s = Store(tmp_path)
    with pytest.raises(ValueError):
        run_one(
            s,
            api,
            fixture(review=False),
            RunSettings(model="fixture-model", speaker="fixture-speaker"),
            "screening",
            "pair",
            1,
            1,
        )
    assert not calls
    s.close()
    api.close()


def mock_wav():
    # Non-speech empty/zero PCM fixture for transport and persistence tests only.
    # It is never used as experiment evidence or ASR control.
    f = io.BytesIO()
    with wave.open(f, "wb") as w:
        w.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        w.writeframes(b"\0" * 320)
    return f.getvalue()


def test_full_mock_transport_and_budget(tmp_path):
    calls = []
    raw = mock_wav()

    def fake(req):
        calls.append(req.url.path)
        assert req.headers["api-subscription-key"] == "fixture-key"
        if req.url.path == "/text-to-speech":
            body = json.loads(req.content)
            assert body["model"] == "fixture-model" and body["speaker"] == "fixture-voice"
            assert "enable_cached_responses" not in body
            return httpx.Response(
                200,
                json={
                    "request_id": "mock-tts",
                    "audios": [base64.b64encode(raw).decode()],
                    "warnings": ["fixture warning"],
                },
            )
        assert req.url.path == "/speech-to-text"
        assert b"verbatim" in req.content and b"keyterms" not in req.content
        return httpx.Response(
            200, json={"request_id": "mock-asr", "transcript": "आपकी किस्त सौ रुपये है"}
        )

    api = Sarvam("fixture-key", httpx.MockTransport(fake))
    s = Store(tmp_path)
    settings = RunSettings(model="fixture-model", speaker="fixture-voice")
    rid = run_one(s, api, fixture(), settings, "screening", "pair", 1, 1)
    ev = s.evidence(rid)
    assert ev["events"][-1]["data"]["status"] == "automated_pass"
    assert (s.audio / f"{rid}.wav").read_bytes() == raw
    assert calls == ["/text-to-speech", "/speech-to-text"]
    assert "fixture-key" not in str(ev)
    with pytest.raises(ValueError):
        run_one(s, api, fixture("format"), settings, "screening", "newpair", 1, 1)
    assert len(calls) == 2
    s.close()
    api.close()


def test_provider_error_does_not_leak_key(tmp_path):
    api = Sarvam(
        "fixture-key",
        httpx.MockTransport(
            lambda _: httpx.Response(403, json={"error": {"message": "fixture-key"}})
        ),
    )
    s = Store(tmp_path)
    with pytest.raises(ProviderError) as err:
        run_one(
            s,
            api,
            fixture(),
            RunSettings(model="fixture-model", speaker="fixture-speaker"),
            "screening",
            "p",
            1,
            1,
        )
    assert "fixture-key" not in str(err.value)
    assert s.db.execute("SELECT count(*) FROM reservations").fetchone()[0] == 1
    s.close()
    api.close()


def test_human_verdict_and_denominator(tmp_path):
    s = Store(tmp_path)
    settings = {"model": "fixture", "speaker": "fixture"}
    b = s.start(fixture(), settings, "screening", "p")
    v = s.start(fixture("format"), settings, "screening", "p")
    for rid in (b, v):
        s.write_audio(rid, mock_wav())
    assert matched_report(s)["N"] == 0
    with pytest.raises(ValueError):
        s.verdict(b, "reviewer", "human_verified_pass")
    s.blind_listen(b, "reviewer", "heard baseline")
    s.verdict(b, "reviewer", "human_verified_pass")
    s.blind_listen(v, "reviewer", "heard variant")
    s.verdict(v, "reviewer", "human_confirmed_speech_failure")
    r = matched_report(s)
    assert r["B"] == r["N"] == 1 and r["regression_rate"] == 1
    s.close()


def test_llm_candidate_output_only():
    def fake(r):
        body = json.loads(r.content)
        assert r.url.path == "/v2/chat/completions" and body["model"] == "fixture-chat-model"
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                [{"representation": "number_format", "text": "आपकी किस्त ₹100 है।"}]
                            )
                        }
                    }
                ]
            },
        )

    api = Sarvam("fixture-key", httpx.MockTransport(fake))
    items, _ = api.propose_variants(
        "आपकी किस्त सौ रुपये है।", [{"type": "currency", "expected": "100"}], "fixture-chat-model"
    )
    assert items[0]["representation"] == "number_format"
    api.close()


def test_controls_report_real_truth_and_duplicate_exclusion(tmp_path):
    from shruti.controls import control_report

    s = Store(tmp_path)
    for truth, status, sha in [
        ("correct", "automated_pass", "a"),
        ("correct", "suspected_mismatch", "b"),
        ("incorrect", "automated_pass", "c"),
        ("incorrect", "suspected_mismatch", "d"),
        ("incorrect", "unresolved_evaluation", "e"),
        ("incorrect", "suspected_mismatch", "d"),
    ]:
        r = s.start(fixture(), {"source": "mock_control"}, "control", "control")
        s.event(r, "control_truth", {"ground_truth": truth, "sha256": sha})
        s.event(r, "screen", {"status": status})
    x = control_report(s)
    assert x["TP"] == x["TN"] == x["FP"] == x["FN"] == 1 and x["unresolved_incorrect"] == 2
    assert x["false_alarm_rate"] == x["miss_rate"] == 0.5
    s.close()


@pytest.mark.parametrize("audio", [None, [], ["bad", "extra"], [123], ["not base64!"]])
def test_invalid_provider_audio_is_rejected(audio):
    api = Sarvam(
        "fixture-key", httpx.MockTransport(lambda _: httpx.Response(200, json={"audios": audio}))
    )
    try:
        with pytest.raises(ProviderError, match="invalid_audio"):
            api.synthesize(
                "synthetic fixture", RunSettings(model="fixture-model", speaker="fixture-voice")
            )
    finally:
        api.close()


def test_truncated_wav_is_not_saved():
    encoded = base64.b64encode(mock_wav()[:-20]).decode()
    api = Sarvam(
        "fixture-key",
        httpx.MockTransport(lambda _: httpx.Response(200, json={"audios": [encoded]})),
    )
    try:
        with pytest.raises(ProviderError, match="invalid_audio"):
            api.synthesize(
                "synthetic fixture", RunSettings(model="fixture-model", speaker="fixture-voice")
            )
    finally:
        api.close()
