"""Make corpus/python-docs.jsonl from the HTML documentation bundled with Python.

    python scripts/extract_corpus.py "C:/.../Python314/Doc/html"

Takes the tutorial, the how-to guides and the FAQs. Each headed section becomes
one document. The result is committed, so you only need this to update it.
"""

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

FOLDERS = ("tutorial", "howto", "faq")
SITE = "https://docs.python.org/3.14/"
MIN_WORDS = 15
HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
BLOCKS = HEADINGS | {"p", "div", "li", "ul", "ol", "dl", "dt", "dd", "pre", "table", "tr", "td", "th"}
VOID = {"br", "hr", "img", "input", "link", "meta", "col", "wbr"}


class Sections(HTMLParser):
    """Collect each <section>'s own text, leaving nested sections to themselves."""

    def __init__(self) -> None:
        super().__init__()
        self.sections: list[dict] = []
        self.open: list[dict] = []
        self.heading = False
        self.skipping: list[str] = []  # tags open inside something we ignore

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        classes = (attributes.get("class") or "").split()
        if self.skipping:
            if tag not in VOID:
                self.skipping.append(tag)
        elif tag in ("script", "style") or {"headerlink", "section-number"} & set(classes):
            self.skipping.append(tag)
        elif tag == "section":
            section = {"id": attributes.get("id", ""), "title": "", "body": ""}
            self.sections.append(section)
            self.open.append(section)
        elif self.open:
            self.heading = self.heading or tag in HEADINGS
            if tag in BLOCKS or tag == "br":
                self.add(" ")

    def handle_endtag(self, tag):
        if self.skipping:
            self.skipping.pop()
        elif tag == "section":
            self.open.pop()
        elif self.open:
            if tag in HEADINGS:
                self.heading = False
            elif tag in BLOCKS:
                self.add(" ")

    def handle_data(self, data):
        if self.open and not self.skipping:
            self.add(data)

    def add(self, text: str) -> None:
        self.open[-1]["title" if self.heading else "body"] += text


def tidy(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def extract(root: Path):
    for folder in FOLDERS:
        for path in sorted((root / folder).glob("*.html")):
            parser = Sections()
            parser.feed(path.read_text(encoding="utf-8"))
            if not parser.sections:
                continue
            page = tidy(parser.sections[0]["title"])
            for section in parser.sections:
                body = tidy(section["body"])
                if len(body.split()) >= MIN_WORDS:
                    url = f"{SITE}{folder}/{path.name}#{section['id']}"
                    yield {"url": url, "title": tidy(section["title"]), "page": page, "body": body}


if __name__ == "__main__":
    target = Path(__file__).parents[1] / "corpus" / "python-docs.jsonl"
    documents = list(extract(Path(sys.argv[1])))
    with target.open("w", encoding="utf-8", newline="\n") as file:
        for document in documents:
            file.write(json.dumps(document, ensure_ascii=False) + "\n")
    print(f"{len(documents)} sections written to {target}")
