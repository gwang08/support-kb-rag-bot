from src.scraper.html_to_markdown import html_to_markdown

BASE = "https://support.optisigns.com"


def test_keeps_headings_links_and_code_blocks():
    html = (
        '<h2>Add a video</h2><p>See <a href="/hc/en-us/articles/1-Setup">setup</a>.</p>'
        '<pre><code class="language-bash">curl -s https://x.io | sh</code></pre>'
    )
    md = html_to_markdown(html, BASE)
    assert "## Add a video" in md
    assert "[setup](https://support.optisigns.com/hc/en-us/articles/1-Setup)" in md
    assert "```bash" in md
    assert "curl -s https://x.io | sh" in md


def test_drops_navigation_scripts_and_ads():
    html = (
        "<nav>Home | Pricing</nav>"
        '<div class="ad-banner">Buy now</div>'
        "<script>alert(1)</script>"
        "<p>Real content</p>"
    )
    md = html_to_markdown(html, BASE)
    assert "Real content" in md
    assert "Home | Pricing" not in md
    assert "Buy now" not in md
    assert "alert" not in md


def test_empty_body_returns_newline_only():
    assert html_to_markdown("", BASE).strip() == ""
