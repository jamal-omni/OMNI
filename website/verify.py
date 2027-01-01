from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
class Doc(HTMLParser):
    def __init__(self,p):
        self.tags=[];super().__init__();self.feed(p.read_text())
    def handle_starttag(self,tag,attrs):self.tags.append((tag,dict(attrs)))
    def get(self,tag):return [a for t,a in self.tags if t==tag]
d=Path('dist'); links=0
for p in sorted(d.glob('*.html')):
    s=Doc(p)
    assert len(s.get('h1'))==1 and len(s.get('title'))==1
    assert any(a.get('name')=='description' for a in s.get('meta'))
    assert any(a.get('rel')=='canonical' for a in s.get('link'))
    assert s.get('html')[0].get('lang')=='en'
    for a in s.get('a'):
        u=urlsplit(a['href'])
        if u.scheme or u.netloc:continue
        target=d/(u.path.removeprefix('/') or 'index.html') if u.path else p
        assert target.exists(),(p,a['href'])
        if u.fragment:assert any(x.get('id')==u.fragment for _,x in Doc(target).tags),(p,a['href'])
        links+=1
    for img in s.get('img'):
        assert img.get('alt') and (d/img['src'].lstrip('/')).exists()
    print('PASS',p)
print('PASS internal links',links)
assert len(ET.parse(d/'sitemap.xml').getroot())==6
