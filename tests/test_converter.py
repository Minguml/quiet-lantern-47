from converter import article_to_markdown, html_to_markdown, slugify


def test_file_starts_with_title_and_url():
    article = {"title": "Add a  Video", "html_url": "https://example.com/1", "body": "<p>Hi</p>"}
    assert article_to_markdown(article) == "# Add a Video\n\nArticle URL: https://example.com/1\n\nHi\n"


def test_keeps_headings_and_relative_links():
    markdown = html_to_markdown('<h2>Setup</h2><p><a href="/hc/en-us/articles/1">Guide</a></p>')
    assert markdown == "## Setup\n\n[Guide](/hc/en-us/articles/1)"


def test_keeps_code_blocks_and_line_breaks():
    markdown = html_to_markdown('<pre><code class="language-json">{<br>  "a": 1<br>}</code></pre>')
    assert markdown == '```json\n{\n  "a": 1\n}\n```'


def test_removes_navigation_scripts_and_empty_elements():
    html = "<nav>Menu</nav><script>track()</script><p>&nbsp;</p><h2></h2><p>Text</p>"
    assert html_to_markdown(html) == "Text"


def test_slugify():
    assert slugify("How to Add a Vidéo?") == "how-to-add-a-video"
