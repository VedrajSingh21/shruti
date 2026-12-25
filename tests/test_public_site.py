"""Keep the hackathon-facing website independent from private research sessions."""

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
