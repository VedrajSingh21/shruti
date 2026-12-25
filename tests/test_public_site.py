"""Keep the hackathon-facing website independent from private research sessions."""

import json
import re
from html.parser import HTMLParser
from pathlib import Path


class StaticDocument(HTMLParser):
    def __init__(self):
        super().__init__()
        self.assets = []
        self.ids = set()
        self.fragments = []
        self.forms = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            assert a["id"] not in self.ids
            self.ids.add(a["id"])
        if tag in ("script", "img"):
            self.assets.append(a["src"])
        if tag == "link":
            self.assets.append(a["href"])
        if tag == "a" and a.get("href", "").startswith("#") and a["href"] != "#":
            self.fragments.append(a["href"][1:])
        if tag == "form":
            self.forms += 1


def test_site_is_static_and_local_assets_exist():
    docs = Path(__file__).resolve().parents[1] / "docs"
    html = (docs / "index.html").read_text(encoding="utf-8")
    page = StaticDocument()
    page.feed(html)
    assert not page.forms
    assert set(page.fragments) <= page.ids
    assert "connect-src 'none'" in html and "form-action 'none'" in html
    assert "no published live performance findings" in html
    for asset in page.assets:
        assert asset.startswith("assets/") and (docs / asset).is_file()
    script = (docs / "assets" / "demo.js").read_text(encoding="utf-8")
    for forbidden in (
        "fetch(",
        "XMLHttpRequest",
        "localStorage",
        "sessionStorage",
        "api-subscription-key",
    ):
        assert forbidden not in script
    assert "textContent" in script
    assert {
        "role-engineer",
        "role-researcher",
        "role-developer",
        "journey-title",
        "windows-setup",
        "unix-setup",
    } <= page.ids
    assert "navigator.clipboard.writeText" in script


def test_public_acoustic_demo_matches_actual_calibration_measurements():
    from shruti.acoustics import analyze_wav
    from shruti.workspace.demo import SIGNALS, calibration_signal

    path = Path(__file__).resolve().parents[1] / "docs" / "assets" / "acoustic-demo.js"
    source = path.read_text(encoding="utf-8")
    examples = json.loads(re.search(r"const ACOUSTIC_EXAMPLES = (.+);", source).group(1))
    assert len(examples) == len(SIGNALS) == 2
    for example, (_, hz, gap) in zip(examples, SIGNALS):
        actual = analyze_wav(calibration_signal(hz, gap))
        assert example["duration"] == actual["duration_seconds"]
        assert example["pitch"] == actual["metrics"]["median_pitch_hz"]
        assert example["pause"] == actual["metrics"]["mean_pause_seconds"]
        assert example["level"] == actual["metrics"]["rms_dbfs"]
    assert "not speech or model performance" in source


def test_public_model_claim_matches_packaged_calibration_evidence():
    from shruti.acoustic_model import model_info

    html = (Path(__file__).resolve().parents[1] / "docs" / "index.html").read_text(encoding="utf-8")
    info = model_info()
    held = info["evaluation"]["held_out"]
    assert f"{info['training']['train_count']:,} original artificial non-speech windows" in html
    assert f"{held['correct']}/{held['count']} correct" in html
    assert f"{held['count'] - held['accepted']} unresolved" in html
    assert "Real speech accuracy is unknown." in html
