from edgar_pipeline.parse import html_to_text, split_sections

BIZ = " ".join(["We design and sell devices."] * 60)
RISK = " ".join(["Supply chain disruption is a material risk."] * 60)
HTML = (
    "<html><body><p>Table of Contents</p>"
    "<p>Item 1. Business</p><p>Item 1A. Risk Factors</p>"
    f"<p>Item 1. Business</p><p>{BIZ}</p>"
    f"<p>Item 1A. Risk Factors</p><p>{RISK}</p>"
    "<p>Item 2. Properties</p><p>Short.</p>"
    "</body></html>"
)


def test_html_to_text_strips_tags_and_scripts():
    text = html_to_text("<html><script>x=1</script><p>Hello   world</p></html>")
    assert "Hello world" in text
    assert "x=1" not in text


def test_split_sections_drops_toc_and_short_items():
    sections = split_sections(html_to_text(HTML))
    labels = [name for name, _ in sections]
    assert labels == ["1", "1A"]
    assert "We design and sell devices" in dict(sections)["1"]
    assert "Supply chain disruption" in dict(sections)["1A"]


def test_full_document_fallback_when_no_items():
    text = " ".join(["plain prose"] * 100)
    assert split_sections(text) == [("FULL", text)]
