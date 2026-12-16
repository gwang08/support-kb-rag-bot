"""Convert Zendesk article HTML into clean Markdown.

Keeps headings, links (made absolute), code blocks and lists.
Drops navigation, scripts, ads and other chrome before conversion.
"""

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag
from markdownify import markdownify

# Tags that never carry article content.
DROP_TAGS = ["script", "style", "noscript", "iframe", "nav", "header", "footer", "aside", "form", "button"]
# Class/id fragments typical of ads, navigation and related-content widgets.
DROP_CLASS_RE = re.compile(r"(^|[\s_-])(ad|ads|advert|nav|navigation|sidebar|share|related|breadcrumb|vote)([\s_-]|$)", re.I)


def _clean_soup(html: str, base_url: str) -> BeautifulSoup:
    soup = BeautifulSoup(html or "", "html.parser")
    for tag in soup.find_all(DROP_TAGS):
        tag.decompose()
    for tag in soup.find_all(True):
        if not isinstance(tag, Tag) or tag.attrs is None:
            continue
        marks = " ".join(tag.get("class", []) + [tag.get("id", "")])
        if marks.strip() and DROP_CLASS_RE.search(marks):
            tag.decompose()
    for a in soup.find_all("a", href=True):
        a["href"] = urljoin(base_url, a["href"])
    for img in soup.find_all("img"):
        img.decompose()  # images carry no text for retrieval; avoids broken links
    return soup


def _collapse_blank_lines(md: str) -> str:
    md = re.sub(r"[ \t]+\n", "\n", md)
    return re.sub(r"\n{3,}", "\n\n", md).strip() + "\n"


def html_to_markdown(html: str, base_url: str) -> str:
    """Return clean Markdown for one article body."""
    soup = _clean_soup(html, base_url)
    md = markdownify(
        str(soup),
        heading_style="ATX",
        bullets="-",
        code_language_callback=lambda el: _code_lang(el),
    )
    return _collapse_blank_lines(md)


def _code_lang(pre) -> str:
    """Language hint from 'language-x' class on <pre> or its child <code>."""
    candidates = [pre]
    code = pre.find("code") if hasattr(pre, "find") else None
    if code is not None:
        candidates.append(code)
    for el in candidates:
        for cls in el.get("class", []) or []:
            if cls.startswith("language-"):
                return cls.removeprefix("language-")
    return ""
