"""HTML filing -> plain text -> Item-level sections."""
import re

from bs4 import BeautifulSoup

# Matches headings such as "Item 1A. Risk Factors" or "ITEM 7 - MD&A".
ITEM_RE = re.compile(r"^\s*item\s+(\d{1,2}[a-c]?)\s*[\.\:\-—]?\s*(.*)$", re.IGNORECASE | re.MULTILINE)


def html_to_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    raw = soup.get_text("\n")
    lines = (" ".join(line.split()) for line in raw.splitlines())
    return "\n".join(line for line in lines if line)


def split_sections(text: str, min_chars: int = 200) -> list:
    """Return [(item_label, body)]. Table-of-contents entries are dropped because their bodies are empty or short."""
    matches = list(ITEM_RE.finditer(text))
    if not matches:
        return [("FULL", text)] if len(text) >= min_chars else []
    sections = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[m.end():end].strip()
        if len(body) >= min_chars:
            sections.append((m.group(1).upper(), body))
    return sections
