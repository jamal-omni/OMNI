"""Check generated pages against the extensionless routes served by Sites."""
import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree as ET


class Doc(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.tags = []
        self.schemas = []
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, data):
        if self.tags and self.tags[-1][0] == "script":
            if self.tags[-1][1].get("type") == "application/ld+json" and data.strip():
                self.schemas.append(json.loads(data))

    def get(self, tag):
        return [attrs for name, attrs in self.tags if name == tag]


def check_metadata(doc, url):
    assert len(doc.get("h1")) == len(doc.get("title")) == 1, url
    assert doc.get("html")[0].get("lang") == "en", url
    assert any(a.get("name") == "description" for a in doc.get("meta")), url
    canonical = [a.get("href") for a in doc.get("link") if a.get("rel") == "canonical"]
    social = [a.get("content") for a in doc.get("meta") if a.get("property") == "og:url"]
    assert canonical == [url], (url, "canonical", canonical)
    assert social == [url], (url, "og:url", social)
    assert [item.get("url") for item in doc.schemas] == [url], (url, "JSON-LD")


def check_links(doc, url, pages, directory):
    internal = 0
    for anchor in doc.get("a"):
        target = urlsplit(urljoin(url, anchor["href"]))
        if target.netloc != urlsplit(url).netloc:
            continue
        assert target.path in pages, (url, anchor["href"])
        if target.fragment:
            ids = {attrs.get("id") for _, attrs in pages[target.path].tags}
            assert target.fragment in ids, (url, anchor["href"])
        internal += 1
    for img in doc.get("img"):
        assert img.get("alt") and (directory / img["src"].lstrip("/")).is_file(), url
    return internal


def verify(directory):
    sitemap = ET.parse(directory / "sitemap.xml")
    urls = [node.text for node in sitemap.findall(".//{*}loc")]
    origin = (directory / "robots.txt").read_text(encoding="utf-8").split("Sitemap: ")[1].strip()
    base = origin.removesuffix("/sitemap.xml")
    pages = {("/" if p.stem == "index" else "/" + p.stem): Doc(p)
             for p in directory.glob("*.html")}
    assert len(pages) == 6 and "/" in pages, "Expected six pages including home"
    links = 0
    for route, doc in sorted(pages.items()):
        check_metadata(doc, base + route)
        links += check_links(doc, base + route, pages, directory)
        print("PASS", route)
    assert sorted(urls) == sorted(base + route for route in pages), "Sitemap URL mismatch"
    print("PASS internal links", links)
    print("PASS sitemap URLs", len(urls))


if __name__ == "__main__":
    verify(Path("dist"))
