"""Turn one Help Center article (HTML) into clean, citable Markdown."""

import re
import unicodedata

from bs4 import BeautifulSoup, Comment, Tag
from markdownify import MarkdownConverter

NOISE_TAGS = ["script", "style", "noscript", "nav", "form", "button", "svg", "colgroup"]
HEADING_TAGS = ["h1", "h2", "h3", "h4", "h5", "h6"]
MEDIA_TAGS = ["img", "iframe", "video"]
CELL_TAGS = ["td", "th"]
BOLD_TAGS = ["strong", "b"]
# markdownify drops images in tables and headings unless their parent is listed here.
IMAGE_PARENTS = [*CELL_TAGS, *HEADING_TAGS, *BOLD_TAGS, "p", "div", "figure", "a", "li", "em"]


class ArticleConverter(MarkdownConverter):
    """markdownify with one addition: literal <placeholders> stay visible."""

    def escape(self, text, parent_tags):
        # Unescaped, "<your tenant>" reads as an HTML tag and disappears.
        return re.sub(r"<(?=[A-Za-z/])", r"\\<", super().escape(text, parent_tags))  # pyright: ignore[reportAttributeAccessIssue]


def slugify(title: str) -> str:
    """'How to Add a Video?' -> 'how-to-add-a-video'"""
    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_title.lower()).strip("-")


def article_to_markdown(article: dict) -> str:
    """Return the full file: title, citation line, then the converted body."""
    title = " ".join(article["title"].split())
    body = html_to_markdown(article["body"] or "")
    return f"# {title}\n\nArticle URL: {article['html_url']}\n\n{body}".rstrip() + "\n"


def html_to_markdown(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    _clean(soup)
    markdown = ArticleConverter(
        heading_style="ATX",
        bullets="-",
        escape_underscores=False,  # keep names like SITE_ID searchable
        table_infer_header=True,
        keep_inline_images_in=IMAGE_PARENTS,
        code_language_callback=_code_language,
    ).convert_soup(soup)
    return _tidy(markdown)


def _clean(soup: BeautifulSoup) -> None:
    for comment in soup.find_all(string=lambda text: isinstance(text, Comment)):
        comment.extract()
    for tag in soup.find_all(NOISE_TAGS):
        tag.decompose()

    for tag in soup.find_all(["span", "font", "u"]):
        tag.unwrap()  # styling only

    _replace_embeds(soup)
    _fix_code_blocks(soup)
    _callouts_to_quotes(soup)
    _simplify_headings(soup)
    _remove_empty(soup)
    _join_bold(soup)


def _replace_embeds(soup: BeautifulSoup) -> None:
    """Players cannot run in Markdown, so keep them as links."""
    for embed in soup.find_all(["iframe", "video"]):
        source = embed.get("src")
        if not isinstance(source, str) or not source:
            embed.decompose()
            continue
        if source.startswith("//"):
            source = "https:" + source
        link = soup.new_tag("a", href=source)
        title = embed.get("title")
        if not isinstance(title, str) or not title:
            is_video = embed.name == "video" or _is_video(source)
            title = "Watch video" if is_video else "View embedded content"
        link.string = title
        paragraph = soup.new_tag("p")
        paragraph.append(link)
        embed.replace_with(paragraph)


def _is_video(url: str) -> bool:
    return any(host in url for host in ("youtube", "vimeo", "wistia"))


def _fix_code_blocks(soup: BeautifulSoup) -> None:
    """Drop syntax-highlighting markup but keep the line breaks."""
    for block in soup.find_all("pre"):
        for line_break in block.find_all("br"):
            line_break.replace_with("\n")
        code = block.find("code")
        language = next(
            (name for name in (code.get("class") or []) if name.startswith("language-")), ""
        ) if code else ""
        block.string = block.get_text()
        block["data-language"] = language.removeprefix("language-").replace("auto", "")


def _code_language(block) -> str:
    return block.get("data-language", "")


def _callouts_to_quotes(soup: BeautifulSoup) -> None:
    """The site draws NOTE/TIP boxes as one-column tables. Make them quotes."""
    for table in soup.find_all("table"):
        rows = table.find_all("tr")
        if any(len(row.find_all(CELL_TAGS, recursive=False)) > 1 for row in rows):
            continue  # a real data table
        for cell in table.find_all(CELL_TAGS):
            cell.name = "div"
        for wrapper in table.find_all(["thead", "tbody", "tr"]):
            wrapper.unwrap()
        table.name = "blockquote"


def _simplify_headings(soup: BeautifulSoup) -> None:
    for heading in soup.find_all(HEADING_TAGS):
        if not heading.get_text(strip=True):
            heading.name = "p"  # only an image, or empty (removed later)
            continue
        for tag in heading.find_all(BOLD_TAGS):
            tag.unwrap()


def _remove_empty(soup: BeautifulSoup) -> None:
    """Remove tags with no text or media, such as <a name="..."> and <p>&nbsp;</p>."""
    keep = {"br", "hr", *MEDIA_TAGS, *CELL_TAGS}
    # Reversed order visits children first, so emptied parents go too.
    for tag in reversed(soup.find_all(True)):
        if tag.name not in keep and not tag.get_text(strip=True) and not tag.find(MEDIA_TAGS):
            if tag.name in ("strong", "em", "b", "i", "a"):
                tag.unwrap()  # keep the space or line break it may hold
            else:
                tag.decompose()


def _join_bold(soup: BeautifulSoup) -> None:
    """Merge nested or touching bold tags, which would become '**a****b**'."""
    for bold in soup.find_all(BOLD_TAGS):
        if bold.find_parent(BOLD_TAGS):
            bold.unwrap()
    soup.smooth()
    for bold in soup.find_all(BOLD_TAGS):
        previous = bold.previous_sibling
        if isinstance(previous, Tag) and previous.name in BOLD_TAGS:
            previous.extend(list(bold.contents))
            bold.replace_with("")
            soup.smooth()


def _tidy(markdown: str) -> str:
    markdown = markdown.replace("\u00a0", " ").replace("\u200b", "").replace("\ufeff", "")
    markdown = "\n".join(line.rstrip() for line in markdown.splitlines())
    markdown = re.sub(r"(?:^>\n){2,}", ">\n", markdown, flags=re.MULTILINE)
    return re.sub(r"\n{3,}", "\n\n", markdown).strip()
