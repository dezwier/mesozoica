from app.features.ingestion.application.dinosaur_enrichment.prompt import (
    _article_plain_text,
    build_enrichment_prompt,
)


def test_article_plain_text_strips_html_and_truncates():
    html = "<p>" + ("word " * 60_000) + "</p>"
    text = _article_plain_text(html, max_chars=1_000)
    assert "<" not in text
    assert len(text) <= 1_000
    assert text.endswith("...")


def test_build_enrichment_prompt_uses_article_text_not_raw_html():
    _system, user = build_enrichment_prompt(
        name="Demo",
        article="<p>A short carnivore from North America.</p><script>x()</script>",
    )
    assert "article_text" in user
    assert "article_html" not in user
    assert "<script" not in user.lower()
    assert "short carnivore" in user
