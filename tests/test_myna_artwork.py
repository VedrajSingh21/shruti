"""Keep mascot artwork local, original, layered and reduced-motion friendly."""

from pathlib import Path
from xml.etree import ElementTree


def test_myna_layers_and_public_animation():
    docs = Path(__file__).resolve().parents[1] / "docs"
    static = ElementTree.parse(docs / "assets" / "myna.svg").getroot()
    animated = ElementTree.parse(docs / "assets" / "myna-hero.svg").getroot()
    assert static.attrib["viewBox"] == animated.attrib["viewBox"]
    parts = {
        "data-myna-body",
        "data-myna-head",
        "data-myna-tail",
        "data-myna-eye",
        "data-myna-wing",
        "data-myna-legs",
    }
    for art in (static, animated):
        attrs = {k for el in art.iter() for k in el.attrib}
        assert parts <= attrs
        ids = [el.attrib["id"] for el in art.iter() if "id" in el.attrib]
        assert len(ids) == len(set(ids))
        assert all(not el.tag.endswith("script") for el in art.iter())
        assert not any(k.endswith("href") for k in attrs)

    # Animated portrait uses the same authored shapes, not a substituted asset.
    def paths(root):
        return [e.attrib.get("d") for e in root.iter() if e.tag.endswith("path")]

    assert paths(static) == paths(animated)
    styles = [e.text for e in animated.iter() if e.tag.endswith("style")]
    assert len(styles) == 1
    assert "prefers-reduced-motion: no-preference" in styles[0]
    assert "natural-blink" in styles[0] and "soft-breath" in styles[0]
    assert "style" not in [e.tag.rsplit("}", 1)[-1] for e in static.iter()]
    public_html = (docs / "index.html").read_text(encoding="utf-8")
    assert 'media="(prefers-reduced-motion: reduce)" srcset="assets/myna.svg"' in public_html
